import os
import json
import asyncio
import httpx 
import cv2
import numpy as np
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
import redis.asyncio as redis 
from fastapi.concurrency import run_in_threadpool
import os
from dotenv import load_dotenv
from app.models.person import DatosPerson

load_dotenv()
URL_SISTEMA_CLUB = os.getenv('URL_SISTEMA_CLUB', 'http://localhost:5000') #(donde consultamos los datos del socio)
API_KEY_SISTEMA_CLUB = os.getenv('API_KEY_SISTEMA_CLUB', 'changeme') 

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


host_redis = os.getenv('REDIS_HOST', 'localhost')
try:
    redis_client = redis.Redis(host=host_redis, port=6379, db=0)
    if redis_client.ping():
        print(f"✅ Conectado a Redis en: {host_redis} desde mi_api")
except Exception as e:
    print(f"❌ Error conectando a Redis: {e}")

#Función que escucha el canal de video de Redis y lo manda al navegador.
async def redis_video_generator():

    pubsub = redis_client.pubsub()
    await pubsub.subscribe("canal_video")
    
    try:
        async for message in pubsub.listen():
            if message['type'] == 'message':
                frame_bytes = message['data']
                # Armamos el paquete MJPEG estándar
                yield (b'--frame\r\n'
                       b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
    except asyncio.CancelledError:
        print("Cliente de video desconectado")
        await pubsub.unsubscribe("canal_video")

@app.get("/video_feed") #Endpoint que transmite el stream del video
async def video_feed():
    # Retransmitimos lo que llega de Redis.
    return StreamingResponse(redis_video_generator(), media_type="multipart/x-mixed-replace; boundary=frame")


# --- ENDPOINT DE ALERTAS ---
@app.websocket("/ws/alertas")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    pubsub = redis_client.pubsub()
    await pubsub.subscribe("canal_accesos")

    try:
        # Creamos el cliente HTTP una sola vez para reutilizar conexiones (más rápido)
        async with httpx.AsyncClient(timeout=2.0) as client_http:
        
            async for message in pubsub.listen(): #Escuchamos si llega algún msj desde Redis
                if message['type'] == 'message':
                    # 1. Recibimos el dato crudo de Redis (lo que mandó el reconocimiento)
                    raw_data = message['data'].decode('utf-8')
                    evento_redis = json.loads(raw_data) # Convertimos a Diccionario

                    id_socio = str(evento_redis.get("id")) #(La API del club espera un str)
                    info_socio = None # Variable para guardar los datos del socio
                    
                    try:
                        headers = {"X-API-Key": API_KEY_SISTEMA_CLUB}
                        response = await client_http.get(f"{URL_SISTEMA_CLUB}/persons/{id_socio}", headers=headers)
                        if response.status_code == 200:
                            print("Se consultó a la API del club correctamente.")
                            info_socio = DatosPerson(**response.json()) #FIltramos los campos que no nos interesan
                        else:
                            print(f"⚠️ Error API Club: Status {response.status_code}")
                    
                    except httpx.RequestError as e:
                        print(f"❌ Error de conexión con API Club: {e}")
                    except Exception as e:
                        print(f"❌ Error inesperado: {e}")

                    if info_socio:
                        print("Datos del socio obtenidos:", info_socio)
                        esta_al_dia = info_socio.cuota_al_dia
                        es_miembro = info_socio.member
                        acceso_permitido = esta_al_dia and es_miembro
                        
                        if acceso_permitido:
                            #abrir_molinete() 
                            mensaje = "ACCESO PERMITIDO"
                            color = "green"
                            acceso = True
                        else:
                            # Determinamos el motivo exacto del rechazo
                            motivo = "Cuota impaga" if not esta_al_dia else "Usuario inactivo"
                            mensaje = f"ACCESO DENEGADO: {motivo}"
                            color = "red"
                            acceso = False
                        
                        datos_front = {
                            "id": info_socio.dni,
                            "nombre": info_socio.name,
                            "foto": info_socio.photo or "",
                            "mensaje": mensaje,
                            "color": color,
                            "acceso": acceso
                        }
                    else:
                        # FALLBACK: Si falló la API del club
                        datos_front = {
                            "id": id_socio,
                            "nombre": f"ID {id_socio}",
                            "foto": "",
                            "mensaje": "ERROR EN EL SISTEMA DE GESTIÓN - CONSULTAR ADMIN", #Lo más probable es que falló la API
                            "color": "orange",
                            "acceso": False
                        }
                    
                    # 4. ENVIAMOS AL NAVEGADOR
                    await websocket.send_json(datos_front)

    except WebSocketDisconnect:
        print("Cliente WS desconectado")

    except Exception as e:
        print(f"❌ Error en API: {e}")
        return {"status": "error", "message": str(e)}
