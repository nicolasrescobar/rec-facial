import requests
import os

# --- CONFIGURACIÓN ---
# Apunta al puerto 8001 que definimos en el docker-compose para 'api_gestion'
URL_CRUD_EN_FICHOFACE = "http://localhost:8001/api/socios"
API_KEY = "changeme"

# Datos para la prueba
ID_TEST = 1
NOMBRE_REGISTRO = "Socio de Prueba Python 2"
NOMBRE_UPDATE = "Socio Actualizado"

#TRaigo la foto de prueba
directorio_actual = os.path.dirname(os.path.abspath(__file__)) #Devuelve /test
directorio_raiz = os.path.dirname(directorio_actual)#Devuelve /fichoface
RUTA_FOTO = os.path.join(directorio_raiz, "data", "socio1.jpg")

def verificar_imagen():
    if not os.path.exists(RUTA_FOTO):
        print(f"❌ ERROR: No encuentro el archivo '{RUTA_FOTO}'.")
        print("   -> Por favor, pon una imagen jpg cualquiera con ese nombre en esta carpeta.")
        exit(1)

def print_response(step, response):
    print(f"\n--- {step} ---")
    print(f"📡 Status Code: {response.status_code}")
    try:
        print(f"📄 Respuesta: {response.json()}")
    except:
        print(f"📄 Respuesta (Texto): {response.text}")
    
    if response.status_code in [200, 201]:
        print("✅ ÉXITO")
    else:
        print("❌ FALLÓ")

def test_registro():
    url = f"{URL_CRUD_EN_FICHOFACE}/registro"
    
    # Datos de texto (Form-Data)
    payload = {
        "id_socio": ID_TEST,
        "nombre_socio": NOMBRE_REGISTRO
    }
    
    # Archivo (Multipart)
    # Formato: 'nombre_campo': ('nombre_archivo', objeto_archivo, 'mimetype')
    files = {
        "foto": (os.path.basename(RUTA_FOTO), open(RUTA_FOTO, "rb"), "image/jpeg")
    }
    
    headers = {"X-API-Key": API_KEY}

    print(f"🚀 Enviando REGISTRO para ID {ID_TEST}...")
    response = requests.post(url, headers=headers, data=payload, files=files)
    print_response("TEST REGISTRO", response)
    
    # Es buena práctica cerrar el archivo explícitamente si no usas 'with'
    files["foto"][1].close()

def test_actualizacion():
    url = f"{URL_CRUD_EN_FICHOFACE}/{ID_TEST}"
    
    payload = {
        "nombre_socio": NOMBRE_UPDATE # Opcional, probamos cambiar el nombre también
    }
    
    files = {
        "foto": (os.path.basename(RUTA_FOTO), open(RUTA_FOTO, "rb"), "image/jpeg")
    }
    
    headers = {"X-API-Key": API_KEY}

    print(f"🔄 Enviando ACTUALIZACIÓN (PUT) para ID {ID_TEST}...")
    response = requests.put(url, headers=headers, data=payload, files=files)
    print_response("TEST ACTUALIZACIÓN", response)
    
    files["foto"][1].close()

def test_eliminacion():
    url = f"{URL_CRUD_EN_FICHOFACE}/{ID_TEST}"
    headers = {"X-API-Key": API_KEY}

    print(f"🗑️ Enviando ELIMINACIÓN (DELETE) para ID {ID_TEST}...")
    response = requests.delete(url, headers=headers)
    print_response("TEST ELIMINACIÓN", response)

if __name__ == "__main__":
    print("========================================")
    print("      INICIANDO TEST DE INTEGRACIÓN     ")
    print("========================================")
    verificar_imagen()
    
    # 1. Crear
    test_registro()
    
    # Pausa dramática (opcional)
    # import time; time.sleep(1)
    
    # 2. Editar
    #test_actualizacion()
    
    # 3. Borrar
    #test_eliminacion()
    
    print("\n✅ Test finalizado.")