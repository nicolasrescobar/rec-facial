Docker
Para levantar los contenedores por primera vez:
docker compose up -d --build

Al modificar el código, hay que actualizar los contenedores:
docker-compose stop (Detiene los procesos de la BD sin romperla)
NOTA: docker-compose down ROMPE LA BD, no correr este comando
docker-compose up -d --build (Para aplicar cambios de código).


Activar el venv + pip install -r requirements.txt
(EN LINUX --> sudo apt-get install python3-tk)(Instala soporte gráfico en Ubuntu).

Prender el motor de docker
Para correr el reconocimiento facial en local:

TPI-SOPORTE-G5\fichoface>python -m app.UI.app (Se corre como módulo)

Para correr una api que simula ser la api del club:

TPI-SOPORTE-G5\fichoface\test python mock_sistema_club.py
Desde esta API consultamos los datos de cada socio.

Abrir el index.html --> Para ver la vista del portero

Para abrir la BD en el navegador: http://localhost:6333/dashboard	

.env:
MOSTRAR_PANTALLA = True #En producción lo ponemos en False (el servidor no va a tener pantalla)
API_KEY = "changeme"
# URL del sistema de gestión del club (La api que hizo el otro grupo)
URL_SISTEMA_CLUB = "http://host.docker.internal:8081/api/socios" #Se usa docker.internal cuando nos conectamos desde otro servicio que tambien corre en docker
REDIS_HOST_DOCKER = "redis_broker" #Para los contenedores Docker
REDIS_HOST_SCRIPT = "localhost"  # Para los scripts que no corren en un contenedor