#Lo usamos para registrar un rostro y tiene una funcion que lo busca en la BD, pero esa funcion de busqueda se llama desde el reconocimiento
import numpy as np
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, PointIdsList
from app.core.MotorReconocimiento import MotorReconocimiento
import cv2
import os

COLLECTION_NAME = "socios_club"

# 2. Crear la "tabla" (Colección) - Solo se hace la primera vez
# El size=512 es OBLIGATORIO porque usamos InsightFace Buffalo_S
class Database:
    def __init__(self):
        # Se conecta al Docker de Qdrant
        self.host = os.getenv("QDRANT_HOST", "localhost")
        self.client = QdrantClient(host=self.host, port=6333)
        self.collection_name = COLLECTION_NAME
        
        # Si es la primera vez, crea la estructura de la base de datos
        if not self.client.collection_exists(self.collection_name):
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(size=512, distance=Distance.COSINE),
            )

    def guardar_socio(self, id_socio, vector_facial, payload: dict = None):
        """ Actualiza el vector y el nombre en la base de datos 
            Siempre debe llegar el parámetro nombre (aunque no haya sido actualizado) 
        """
        
        # 1. Validación de seguridad de la IA
        if len(vector_facial) != 512:
            print(f"⛔ BLOQUEADO: Se intentó guardar un vector de dimensión {len(vector_facial)} (ID: {id_socio})")
            return False

        # 2. Protección por si payload llega None
        if payload is None:
            payload = {
                "nombre": f"Socio {id_socio}",
                "activo": True
            }

        try: 
            # 3. Guardamos en Qdrant (Upsert sobreescribe el vector Y el payload con los datos frescos)
            self.client.upsert(
                collection_name=COLLECTION_NAME,
                points=[
                    PointStruct(
                        id=id_socio,
                        vector=vector_facial.tolist(),
                        payload=payload
                    )
                ]
            )
            
            # Obtenemos el nombre de forma segura para el print
            nombre_guardado = payload.get('nombre', 'Sin nombre')
            print(f"💾 Socio {id_socio} ({nombre_guardado}) guardado/actualizado con éxito.")
            return True

        except Exception as e:
            print(f"❌ Error al escribir en Qdrant: {e}")
            return False
    
    def actualizar_payload_socio(self, id_socio: int, payload: dict):
        """ 
        NO actualiza el vector facial.
        Actualiza solo el payload (ej. nombre) de un socio en Qdrant,
        """
        try:
            self.client.set_payload(
                collection_name=COLLECTION_NAME,
                payload=payload,
                points=[id_socio]
            )
            print(f"📝 Payload del socio {id_socio} actualizado: {payload}")
            return True
        except Exception as e:
            print(f"Error actualizando payload del socio {id_socio}: {e}")
            raise e
        
    def eliminar_socio(self, id_socio: int):
        #BAJA LÓGICA
        try:
            self.client.set_payload(
                collection_name=COLLECTION_NAME,
                payload={"activo": False},
                points=[id_socio]
            )
            return True 
        
        except Exception as e:
            print(f"❌ Error al eliminar en Qdrant: {e}")
            return False
        
    def buscar_duplicado(self, vector_facial, excluir_id: int = None, umbral: float = 0.85):
        """
        Busca si ya existe un rostro similar en la BD (para evitar duplicados).
        Retorna (id_duplicado, score, payload) si encuentra similitud >= umbral,
        o (None, 0.0, None) si no hay duplicados.
        
        :param excluir_id: En actualizaciones, excluimos el propio ID del socio para no compararse consigo mismo.
        :param umbral: Score mínimo de similitud para considerar que es un duplicado (default 0.8).
        """
        if vector_facial is None:
            return None, 0.0, None

        try:
            resultados = self.client.query_points(
                collection_name=COLLECTION_NAME,
                query=vector_facial.tolist(),
                limit=5  # Traemos varios por si el primero es el propio socio
            )

            for coincidencia in resultados.points:
                # En actualización, ignoramos la coincidencia con el propio socio
                if excluir_id is not None and coincidencia.id == excluir_id:
                    continue

                if coincidencia.score >= umbral:
                    return coincidencia.id, coincidencia.score, coincidencia.payload

            return None, 0.0, None

        except Exception as e:
            print(f"❌ Error en búsqueda de duplicados Qdrant: {e}")
            return None, 0.0, None

    def buscar_socio(self, vector_facial):
        """ Busca la cara más parecida """

        if vector_facial is None:
            return None, 0.0
        
        else:
            try:
                resultados = self.client.query_points(
                collection_name=COLLECTION_NAME,
                query=vector_facial.tolist(),
                limit=1
                )
                
                # resultado es un QueryResponse
                # resultado.points es la lista de coincidencias
                if not resultados.points:
                    return None, 0.0, None

                coincidencia = resultados.points[0]
                # Extraemos los tres datos
                id_detectado = coincidencia.id
                score = coincidencia.score
                datos_socio = coincidencia.payload # Esto contiene el dict {"nombre": "...", "activo": ...}
                
                return id_detectado, score, datos_socio
            except Exception as e:
                print(f"❌ Error en búsqueda Qdrant: {e}")
                return None, 0.0, None

# --- EJEMPLO DE USO PARA REGISTRAR Y BUSCAR UN SOCIO (Integrado con tu motor de reconocimiento) ---
if __name__ == "__main__":
    
    motor = MotorReconocimiento() # La clase de reconocimiento facial
    database = Database() #La BD

    print("Múestrate a la cámara para registrarte...")
    cap = cv2.VideoCapture(0)
    
    ret, frame = cap.read()
    vector, _ = motor.get_face_embedding(frame)
    cap.release()
    payload = {"nombre": "Nombre Apellido"}

    if vector is not None:
        # A. REGISTRAR (Descomenta esto para guardar tu cara la primera vez con ID 1)
        database.guardar_socio(1, vector, payload) 
        
        # B. BUSCAR
        id_encontrado, confianza, datos_socio = database.buscar_socio(vector)
        
        if id_encontrado:
            print(f"🎉 ¡Bienvenido: #{datos_socio.get('nombre', '')}! (Confianza: {confianza:.2f})")
        else:
            print("⛔ Acceso Denegado: Rostro no reconocido.")
    else:
        print("No se detectó ninguna cara.")