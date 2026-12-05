import os
from fastapi import HTTPException, status, Security, UploadFile
from fastapi.security import APIKeyHeader
from dotenv import load_dotenv
import numpy as np
import cv2
# Cargamos variables de entorno por si este archivo se importa aislado
load_dotenv()

# SEGURIDAD (API KEY)
# ==========================================
API_KEY_NAME = "X-API-Key"
# auto_error=False permite que si falta la key, nosotros manejemos el error manualmente
API_KEY_HEADER = APIKeyHeader(name=API_KEY_NAME, auto_error=False)

# Recuperamos la clave secreta del .env (o usamos una por defecto para dev)
API_KEY_PROPIA = os.getenv("API_KEY_PROPIA", "changeme")

async def validar_api_key(api_key_header: str = Security(API_KEY_HEADER)):
    """
    Valida que el header 'X-API-Key' coincida con la variable de entorno.
    """
    print(f"🔐 DEBUG AUTH:")
    print(f"   -> Clave que llegó del cliente: '{api_key_header}'")
    print(f"   -> Clave que espera el servidor: '{API_KEY_PROPIA}'")
    
    if api_key_header == API_KEY_PROPIA:
        return api_key_header
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Credenciales inválidas (API Key incorrecta o faltante)"
        )