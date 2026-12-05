from insightface.app import FaceAnalysis
import cv2
import numpy as np
import time
import json


class MotorReconocimiento:
    def __init__(self, model_name='buffalo_s', ctx_id=0, det_size=(640, 640)):
        """
        Inicializa el modelo de InsightFace.
        :param model_name: 'buffalo_s' (rápido) o 'buffalo_l' (preciso).
        :param ctx_id: 0 para usar CPU (o GPU si onnxruntime-gpu está instalado).
        :param det_size: Tamaño de redimensionamiento de la imagen (640x640 es estándar).
        """
        print(f"🔄 Cargando modelo {model_name}... (la primera vez descargará archivos)")
        
        # 'providers' fuerza el uso de CPU para asegurar compatibilidad inicial
        self.app = FaceAnalysis(name=model_name, providers=['CPUExecutionProvider'])
        
        # Preparamos el modelo. ctx_id=0 usa el primer dispositivo disponible (CPU)
        self.app.prepare(ctx_id=ctx_id, det_size=det_size)
        print("✅ Modelo cargado y listo.")

    def get_face_embedding(self, frame):
        """
        Detecta la cara y retorna el vector (embedding).
        Retorna:
            - embedding (numpy array): El vector de características (512 dimensiones para buffalo_s)
            - face_info (dict): Datos extra (bounding box, puntos_del_rostro) para dibujar en pantalla.
            - None: Si no encuentra cara.
        """
        # InsightFace espera la imagen en formato BGR (igual que OpenCV)
        faces = self.app.get(frame)

        if not faces:
            return None, None

        # Si hay más de una cara, nos quedamos con la más grande (la del socio frente a la cámara)
        # Ordenamos por área del bounding box (ancho * alto) descendente
        faces = sorted(faces, key=lambda x: (x.bbox[2]-x.bbox[0]) * (x.bbox[3]-x.bbox[1]), reverse=True)
        
        main_face = faces[0]     
        # El 'embedding' es lo que enviaremos a Qdrant
        return main_face.embedding, main_face

    def draw_face(self, frame, face_info):
        """
        Dibuja el recuadro y puntos clave en la cara (Solo para visualización/Debug)
        """
        if face_info is None:
            return frame
            
        box = face_info.bbox.astype(int)
        # Dibujar rectángulo (Color Verde)
        cv2.rectangle(frame, (box[0], box[1]), (box[2], box[3]), (0, 255, 0), 2)
        
        # Dibujar puntos de la cara (ojos, nariz, boca)
        if face_info.kps is not None:
            for kp in face_info.kps:
                kp = kp.astype(int)
                cv2.circle(frame, (kp[0], kp[1]), 2, (0, 0, 255), -1)
                
        return frame
    
    def calcular_ear(self, ojo_puntos):
        # ojo_puntos debe ser un array de (6, 2)
    
        # 1. Calculamos las distancias verticales (Párpados)
        # Distancia entre punto 1 (arriba-izq) y 5 (abajo-izq)
        A = np.linalg.norm(ojo_puntos[1] - ojo_puntos[5])
        # Distancia entre punto 2 (arriba-der) y 4 (abajo-der)
        B = np.linalg.norm(ojo_puntos[2] - ojo_puntos[4])

        # 2. Calculamos la distancia horizontal (Comisuras)
        # Distancia entre punto 0 (izq) y 3 (der)
        C = np.linalg.norm(ojo_puntos[0] - ojo_puntos[3])

        # 4. Fórmula EAR
        if C == 0: return 0 # Evitar división por cero
        ear = (A + B) / (2.0 * C)
        
        return ear
    
    def procesar_ingreso(self, frame, embedding, db, redis_client):
        print("😉 ¡Parpadeo Dinámico Detectado! (Persona Real)")
        id_encontrado, confianza, payload = db.buscar_socio(embedding)  
        
        if id_encontrado is not None and confianza > 0.4:
            evento = {
                "id": int(id_encontrado), # Asegurate que sea int estándar de python
                "nombre": payload.get("nombre", f"Socio {id_encontrado}"),
                "hora": time.strftime("%H:%M:%S")
                }
            activo = payload.get("activo", False)
            # 2. Enviamos DIRECTO a la API vía redis
            # Esto tarda 0.0001 segundos, no bloquea nada.
            redis_client.publish("canal_accesos", json.dumps(evento))
            
            print(f"✅ Acceso enviado a la API para ID {id_encontrado}")
            if activo:
                estado = "ACCESO CONCEDIDO", f"Bienvenido, {payload.get('nombre', id_encontrado)}", "#2CC985"
            else:
                estado = "ACCESO DENEGADO", f"Usuario inactivo: {payload.get('nombre', id_encontrado)}", "#FF4757"

            return True, estado

        else:
            estado = "NO RECONOCIDO", "Intente nuevamente", "#FF4757"
            return False, estado
