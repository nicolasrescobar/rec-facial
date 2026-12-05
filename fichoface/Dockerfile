# Dockerfile: Definimos el entorno (versión de python y librerías necesarias)
FROM python:3.10-slim

WORKDIR /code

# Instalar dependencias de sistema para CV2
RUN apt-get update && apt-get install -y \
    libgl1 \
    libglib2.0-0 \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade -r requirements.txt

# 3. Copiamos la carpeta 'app' completa dentro de '/code/app'
COPY ./app ./app