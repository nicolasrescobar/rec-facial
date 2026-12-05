#Esta clase sirve para manejar la transmision de video desde la camara
#Si usamos la función VideoCapture de OpenCV directamente, puede generar problemas de bloqueo
#por eso usamos un hilo separado para leer los frames continuamente y con otro hilo procesamos el reconocimiento facial

# video_stream.py
from threading import Thread
import cv2

class VideoStream:
    def __init__(self, src=0):
        """
        src: 0 para webcam, o "rtsp://..." para cámara IP
        """
        # Inicializamos la cámara
        self.stream = cv2.VideoCapture(src)
        self.stream.set(cv2.CAP_PROP_BUFFERSIZE, 1) # Intentamos limitar el buffer por hardware también
        
        # Leemos el primer frame para verificar
        (self.grabbed, self.frame) = self.stream.read()
        self.stopped = False

    def start(self):
        # Iniciamos el hilo aparte
        t = Thread(target=self.update, args=(), daemon=True)
        t.start()
        return self

    def update(self):
        # Bucle infinito que SOLO lee y sobrescribe
        while True:
            if self.stopped:
                self.stream.release()
                return

            (grabbed, frame) = self.stream.read()
            
            # Si leemos correctamente, actualizamos la variable self.frame
            if grabbed:
                self.frame = frame
            else:
                # Si falla la lectura (cable desconectado), paramos
                self.stopped = True

    def read(self):
        # Devuelve el ÚLTIMO frame capturado
        return self.frame

    def stop(self):
        self.stopped = True