#API de CRUD personas para sincronizar las BDs.
import cv2
import numpy as np
import httpx
from fastapi import FastAPI, HTTPException, Security, UploadFile, File, Form, Request
from fastapi.concurrency import run_in_threadpool
from contextlib import asynccontextmanager
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from app.api.dependencies import validar_api_key
from app.core.MotorReconocimiento import MotorReconocimiento
from app.core.Database import Database
import traceback

motor = None
db = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global motor, db
    print("🚀 INICIANDO API: Cargando Motor de IA y Base de Datos...")
    
    try:
        # Aquí instanciamos las clases UNA SOLA VEZ
        motor = MotorReconocimiento() 
        db = Database() 
        print("✅ Motor y DB inicializados correctamente.")
    except Exception as e:
        print(f"❌ ERROR CRÍTICO al iniciar servicios: {e}")
        # Es mejor que falle aquí y no arranque, a que falle en el primer request
        raise e
        
    yield # <--- Aquí es donde la API está corriendo y recibiendo peticiones
    
    print("👋 APAGANDO API: Liberando recursos...")

app = FastAPI(title="API de Sincronización Qdrant", lifespan=lifespan)

# 1. Capturar errores de validación (Error 422)
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errores = exc.errors()
    print(f"❌ ERROR 422 (Validación) en {request.method} {request.url}")
    print(f"Detalles del error: {errores}")
    return JSONResponse(
        status_code=422,
        content={"error": "Datos de entrada inválidos o faltantes", "detalles": errores},
    )

# 2. Capturar cualquier otro error inesperado (Error 500)
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    print(f"🔥 ERROR INTERNO NO MANEJADO en {request.method} {request.url}")
    print(traceback.format_exc())
    return JSONResponse(
        status_code=500,
        content={"error": "Error interno del servidor en API Facial", "detalle": str(exc)},
    )

async def descargar_imagen(foto: UploadFile):
    try:
        # Leemos el stream de bytes sin bloquear el servidor
        contents = await foto.read()
        nparr = np.frombuffer(contents, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if img is None:
            raise ValueError("El archivo no es una imagen válida")
        return img
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Error procesando imagen: {str(e)}")

@app.post("/api/socios/registro", status_code=201, dependencies=[Security(validar_api_key)])
async def registro_nuevo_socio(
    # Al usar Form y File, FastAPI espera multipart/form-data, no JSON
    id_socio: int = Form(...), 
    nombre_socio: str = Form(...),
    foto: UploadFile = File(...) 
    ):

    """
    Este endpoint es llamado automáticamente por el Sistema del Club cuando registran un socio nuevo.
    Antes de persistir el socio en la BD relacional debería recibir la respuesta OK de este endpoint, con el fin de evitar persistir fotos que no tengan rostro, por ejemplo.
    """
    if id_socio is None or nombre_socio is None or foto is None:
        raise HTTPException(status_code=422, detail="No se recibieron todos los campos obligatorios (id_socio, nombre_socio, foto)")

    print(f"📨 registro recibido: Alta de socio {id_socio} ({nombre_socio})")

    # 1. Descargar la imagen desde la URL que nos enviaron
    img = await descargar_imagen(foto)

    # 2. Generar Vector Facial (Usando Threadpool para no congelar el video)
    embedding, _ = await run_in_threadpool(motor.get_face_embedding, img)
    
    if embedding is None:
        # Si la foto del sistema de gestión no tiene cara, rechazamos el registro facial
        # (El socio existirá allá, pero aquí no podrá entrar)
        print(f"⚠️ registro: Foto de socio {id_socio} sin rostro detectable.")
        raise HTTPException(status_code=400, detail="No se detectó rostro en la foto enviada") #Las fotos de perro, por ejemplo, NO las rechaza. Pero si es una foto sin ningún rostro, sí. REVISAR, pero creo que asi esta bien.

    # 3. Verificar que no exista un rostro similar ya registrado
    id_dup, score_dup, payload_dup = await run_in_threadpool(db.buscar_duplicado, embedding)
    if id_dup is not None:
        nombre_dup = payload_dup.get("nombre", f"Socio {id_dup}") if payload_dup else f"Socio {id_dup}"
        print(f"⛔ registro: Rostro duplicado detectado. Socio {id_socio} es similar al socio {id_dup} ({nombre_dup}) con score {score_dup:.2f}")
        raise HTTPException(
            status_code=409,
            detail=f"El rostro enviado ya está registrado bajo el socio '{nombre_dup}' (ID: {id_dup}, similitud: {score_dup:.2f}). No se permite registrar duplicados."
        )

    # 4. Guardar en Qdrant
    try:
        payload = {
            "nombre": nombre_socio,
            "activo": True
        }
        await run_in_threadpool(db.guardar_socio, id_socio, embedding, payload)
        
        print(f"✅ registro: Socio {nombre_socio} registrado/actualizado correctamente.")
        return {"status": "ok", "mensaje": "Socio replicado en sistema facial"}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error DB: {str(e)}")


@app.put("/api/socios/{id_socio}", dependencies=[Security(validar_api_key)])
async def actualizar_socio(
    id_socio: int,
    nombre_socio: str = Form(...), #EL NOMBRE ES OBLIGATORIO, HAYA SIDO ACTUALIZADO O NO.
    foto: UploadFile | None = File(None),
    member: bool = Form(None), #Pueden activar un socio (para desactivarlo está el DELETE)
):
    """
    Este endpoint es llamado automáticamente por el Sistema del Club cuando actualizan la foto de un socio.
    NOTA: Se debe enviar el nombre del socio como parámetro obligatoriamente (aún cuando el nombre no sea actualizado).
    """
    if id_socio is None:
        raise HTTPException(status_code=422, detail="No se recibió el campo obligatorio id_socio")
    
    print(f"🔄 Actualizando socio {id_socio}...")
    payload = {"nombre": nombre_socio}

    if member is not None:
        payload["activo"] = member

    try:
        # CASO A: El usuario envió una foto nueva (Hay que recalcular vector)
        if foto is not None:
            print(f"📸 Procesando foto nueva para el socio {id_socio}")
            
            # 1. Procesar imagen nueva
            img = await descargar_imagen(foto)
            
            # 2. Calcular nuevo vector
            embedding, _ = await run_in_threadpool(motor.get_face_embedding, img)

            if embedding is None:
                raise HTTPException(status_code=400, detail="No se detectó rostro en la nueva foto.")

            # 3. Verificar que la nueva foto no sea similar a otro socio ya registrado
            id_dup, score_dup, payload_dup = await run_in_threadpool(db.buscar_duplicado, embedding, id_socio)
            if id_dup is not None:
                nombre_dup = payload_dup.get("nombre", f"Socio {id_dup}") if payload_dup else f"Socio {id_dup}"
                print(f"⛔ actualizar: Rostro duplicado detectado. La nueva foto del socio {id_socio} es similar al socio {id_dup} ({nombre_dup}) con score {score_dup:.2f}")
                raise HTTPException(
                    status_code=409,
                    detail=f"La nueva foto es similar al rostro del socio '{nombre_dup}' (ID: {id_dup}, similitud: {score_dup:.2f}). No se permite registrar duplicados."
                )

            # 4. Actualizar vector y nombre usando guardar_socio (upsert pisa todo)
            await run_in_threadpool(db.guardar_socio, id_socio, embedding, payload)
            return {"status": "ok", "mensaje": "Biometría y datos actualizados correctamente."}

        # CASO B: El usuario NO envió foto (actualizamos nombre y/o member)
        else:
            print(f"📝 Actualizando solo los datos (sin foto) del socio {id_socio}")
            
            # Llamamos a nuestra nueva función inteligente
            await run_in_threadpool(db.actualizar_payload_socio, id_socio, payload)
            return {"status": "ok", "mensaje": "Datos actualizados correctamente (se mantuvo la biometría)."}

    except HTTPException as http_exc:
        # Dejamos pasar los errores 400 que generamos nosotros
        raise http_exc
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error actualizando: {str(e)}")

@app.delete("/api/socios/{id_socio}", dependencies=[Security(validar_api_key)])
async def eliminar_socio(id_socio: int):
    """
    Este endpoint es llamado automáticamente por el Sistema del Club cuando dan de baja (lógica o física) a un socio
    """
    try:
        resultado_eliminacion = await run_in_threadpool(db.eliminar_socio, id_socio)
        if not resultado_eliminacion:
            # Lanzamos el 404. Al lanzarlo aquí, salta directamente al cliente.
            raise HTTPException(status_code=404, detail=f"Socio con ID {id_socio} no encontrado en el sistema facial")
        
        print(f"🗑️ Socio {id_socio} eliminado.")
        return {"status": "ok", "mensaje": "Socio eliminado correctamente"}
    except HTTPException as http_exc:
        # ⚠️ MUY IMPORTANTE: Dejamos pasar el 404 que acabamos de crear arriba
        raise http_exc
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
