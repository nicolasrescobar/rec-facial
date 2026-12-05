#Simula el server del sistema del club
from fastapi import FastAPI
import uvicorn
import os

app = FastAPI(title="Sistema de Gestión del Club (MOCK)")

#Traigo la foto de prueba
directorio_actual = os.path.dirname(os.path.abspath(__file__)) #Devuelve /test
directorio_raiz = os.path.dirname(directorio_actual)#Devuelve /fichoface
FOTO_SOCIO_1 = os.path.join(directorio_raiz, "data", "socio1.jpg")
FOTO_SOCIO_2 = os.path.join(directorio_raiz, "data", "socio2.jpg")

# Simulación de Base de Datos del Club
SOCIOS_DB = {
    12345678: {
        "nombre": "Socio Ejemplo",
        "estado": "AL_DIA",
        "apto_medico": True,
        "foto_url": FOTO_SOCIO_1,
        "motivo_bloqueo": ""
    },
    2: {
        "nombre": "Socio Deudor Ejemplo",
        "estado": "DEUDOR",
        "apto_medico": True,
        "foto_url": FOTO_SOCIO_2,
        "motivo_bloqueo": "Falta pago Marzo"
    }
}

@app.get("/api/socios/{id_socio}")
def consultar_socio(id_socio: int):
    # Si el socio existe en nuestra lista falsa
    if id_socio in SOCIOS_DB:
        return SOCIOS_DB[id_socio]
    
    else:
        return {
        "nombre": f"Socio no registrado",
        "estado": "DEUDOR",
        "apto_medico": False,
        "foto_url": "",
        "motivo_bloqueo": "No esta registrado en el sistema"
        }

# Corremos esto en el puerto 8081 (para no chocar con tu API principal que usa el 8000)
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8081)
