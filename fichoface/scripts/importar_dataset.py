# Ejecución: python -m scripts.importar_dataset (desde fichoface/)
#ESTE SCRIPT GENERA LOS EMBEDDINGS DE LOS 3000 ROSTROS DEL DATASET Y LOS GUARDA EN LA BASE DE DATOS
import os
import cv2
from app.core.MotorReconocimiento import MotorReconocimiento
from app.core.Database import Database


# --- CONFIGURACIÓN ---
# Ruta relativa desde fichoface/
CARPETA_DATASET = os.path.join("data", "fotos_empleados")
EXTENSIONES_VALIDAS = ('.jpg', '.jpeg', '.png', '.bmp')
ID_INICIAL = 2

def importar_fotos():
    # 1. Verificar que la carpeta exista
    if not os.path.exists(CARPETA_DATASET):
        print(f"❌ Error: No encuentro la carpeta: {CARPETA_DATASET}")
        print(f"👉 Ruta absoluta buscada: {os.path.abspath(CARPETA_DATASET)}")
        return

    print("⏳ Iniciando motores de IA y Base de Datos...")
    motor = MotorReconocimiento()
    db = Database()

    # 2. Listar y ordenar archivos (para que el orden de IDs sea siempre igual)
    archivos = sorted(os.listdir(CARPETA_DATASET))
    
    id_actual = ID_INICIAL
    procesados = 0
    errores = 0

    print(f"🚀 Iniciando importación desde ID {id_actual}...")
    print("-" * 50)

    for archivo in archivos:
        # Filtrar solo imágenes
        if not archivo.lower().endswith(EXTENSIONES_VALIDAS):
            continue

        ruta_completa = os.path.join(CARPETA_DATASET, archivo)

        # A. Leer imagen
        frame = cv2.imread(ruta_completa)
        if frame is None:
            print(f"⚠️  No se pudo leer la imagen: {archivo}")
            errores += 1
            continue

        # B. Obtener Embedding (Vector)
        vector, _ = motor.get_face_embedding(frame)

        if vector is None:
            print(f"👻 Ignorado (No se detectó rostro): {archivo}")
            errores += 1
            continue

        # --- VALIDACIÓN DE DIMENSIÓN ---
        if len(vector) != 512:
            print(f"⚠️ ERROR DE DIMENSIÓN en {archivo}: Se generó un vector de {len(vector)} (se esperaba 512).")
            print("   👉 Posible causa: Modelo de IA incorrecto o foto corrupta.")
            errores += 1
            continue

        # C. Generar Nombre y Guardar
        nombre_generado = f"socio{id_actual}"
        
        # Guardamos en Qdrant usando tu clase Database
        # Guardamos en Qdrant
        exito = db.guardar_socio(id_actual, vector)

        if exito:
            print(f"✅ [{archivo}] -> Guardado como: {nombre_generado} (ID: {id_actual})")
            # D. Incrementar contadores SOLO si se guardó bien
            id_actual += 1
            procesados += 1
        else:
            print(f"❌ Error al guardar en DB: {archivo}")
            errores += 1

    print("-" * 50)
    print(f"📊 RESUMEN FINAL")
    print(f"   - Total procesados correctamente: {procesados}")
    print(f"   - Total fallidos/sin rostro: {errores}")
    print(f"   - Último ID asignado: {id_actual - 1}")
    print("-" * 50)

if __name__ == "__main__":
    importar_fotos()