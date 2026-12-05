import customtkinter as ctk
import cv2
from PIL import Image
import time
import collections
import numpy as np
import redis
import os
from app.core.MotorReconocimiento import MotorReconocimiento
from app.core.Database import Database
from app.core.VideoStream import VideoStream 
from dotenv import load_dotenv

# --- CONFIGURACIÓN REDIS GLOBAL ---
load_dotenv()
MOSTRAR_PANTALLA = os.getenv("MOSTRAR_PANTALLA")
host_redis = 'localhost' #El script se conecta a Redis mediante localhost:6379

try:
    redis_client = redis.Redis(host=host_redis, port=6379, db=0)
    # Ping para verificar conexión
    if redis_client.ping():
        print(f"✅ Conectado a Redis en: {host_redis}")
except Exception as e:
    print(f"❌ Error conectando a Redis: {e}")
    # Nota: Si falla redis, el programa seguirá pero dará error al intentar publicar.
    # Podrías agregar un check dentro de la clase si es crítico.


class FacialRecognitionApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # 1. Configuración de la Ventana
        self.title("Sistema de Acceso - Club")
        self.geometry("1000x800")
        ctk.set_appearance_mode("Dark")
        ctk.set_default_color_theme("blue")

        # 2. Inicializar Motores
        print("Cargando motores IA y BD...")
        self.motor = MotorReconocimiento()
        self.db = Database()

        # 3. Cámara en hilo separado
        print("Iniciando cámara...")
        self.camara = VideoStream(src=0).start()

        # --- VARIABLES DE ESTADO Y LÓGICA ---
        self.tiempo_mensaje = 0
        self.contador_frames = 0  
        
        # Variables del Parpadeo
        self.historial_ear = collections.deque(maxlen=15)
        self.estado_parpadeo = "ABIERTO"
        self.umbral_ear_diferencia = 0.12
        
        # Cache de datos
        self.ultimo_embedding = None
        self.ultimo_face_info = None

        # 4. LAYOUT
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)

        self.video_frame = ctk.CTkLabel(self, text="", fg_color="black")
        self.video_frame.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)

        self.info_panel = ctk.CTkFrame(self, height=150, corner_radius=15, fg_color="#2B2B2B")
        self.info_panel.grid(row=1, column=0, sticky="ew", padx=20, pady=(0, 20))
        
        self.lbl_titulo = ctk.CTkLabel(self.info_panel, text="ESCANER ACTIVO", font=("Roboto", 28, "bold"))
        self.lbl_titulo.pack(pady=(20, 5))
        self.lbl_subtitulo = ctk.CTkLabel(self.info_panel, text="Mire a la cámara", font=("Roboto", 18))
        self.lbl_subtitulo.pack(pady=(0, 20))

        # 5. Arrancar Loop
        self.update_video()

    def calcular_ear(self, ojo_puntos):
        A = np.linalg.norm(ojo_puntos[1] - ojo_puntos[5])
        B = np.linalg.norm(ojo_puntos[2] - ojo_puntos[4])
        C = np.linalg.norm(ojo_puntos[0] - ojo_puntos[3])
        if C == 0: return 0
        return (A + B) / (2.0 * C)

    def update_video(self):
        frame = self.camara.read()
        if frame is None:
            self.after(15, self.update_video)
            return

        # Espejo
        frame = cv2.flip(frame, 1)

        # -------- CONTADOR ÚNICO --------
        self.contador_frames += 1

        # -------- ENVÍO DE VIDEO CONTINUO --------
        if self.contador_frames % 2 == 0:
            ret, buffer = cv2.imencode(
                ".jpg",
                frame,
                [cv2.IMWRITE_JPEG_QUALITY, 70]
            )
            if ret:
                redis_client.publish("canal_video", buffer.tobytes())

        # -------- IA (cada 3 frames) --------
        procesar_ia = (self.contador_frames % 3 == 0)
        parpadeo_ok = False

        if procesar_ia:
            small_frame = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
            self.ultimo_embedding, self.ultimo_face_info = self.motor.get_face_embedding(small_frame)

            if self.ultimo_face_info is not None:
                landmarks = self.ultimo_face_info.landmark_2d_106
                if landmarks is not None:
                    indices_ojo_der = [35, 41, 40, 39, 37, 36]
                    indices_ojo_izq = [89, 95, 96, 93, 91, 90]

                    ojo_der = landmarks[indices_ojo_der]
                    ojo_izq = landmarks[indices_ojo_izq]

                    ear_der = self.calcular_ear(ojo_der)
                    ear_izq = self.calcular_ear(ojo_izq)
                    promedio_ear = (ear_der + ear_izq) / 2.0

                    self.historial_ear.append(promedio_ear)
                    ear_max = max(self.historial_ear)
                    distancia = ear_max - promedio_ear

                    if self.estado_parpadeo == "ABIERTO":
                        if distancia > self.umbral_ear_diferencia:
                            self.estado_parpadeo = "CERRANDO"
                    elif self.estado_parpadeo == "CERRANDO":
                        if distancia <= self.umbral_ear_diferencia:
                            self.estado_parpadeo = "ABIERTO"
                            parpadeo_ok = True

        # -------- ACCESO --------
        if time.time() > self.tiempo_mensaje:
            if parpadeo_ok and self.ultimo_embedding is not None:
                exito, estado = self.motor.procesar_ingreso(
                    frame,
                    self.ultimo_embedding,
                    self.db,
                    redis_client
                )

                self.cambiar_estado(*estado)
                self.tiempo_mensaje = time.time() + 3
                self.historial_ear.clear()
            else:
                self.cambiar_estado("ESCANER ACTIVO", "Mire a la cámara y parpadee", "#2B2B2B")

        # -------- UI --------
        img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        img_pil = Image.fromarray(img_rgb)

        w_win = self.video_frame.winfo_width()
        h_win = self.video_frame.winfo_height()

        if w_win > 1 and h_win > 1:
            img_tk = ctk.CTkImage(light_image=img_pil, dark_image=img_pil, size=(w_win, h_win))
            self.video_frame.configure(image=img_tk)
            self.video_frame.image = img_tk

        self.after(15, self.update_video)


    def cambiar_estado(self, titulo, subtitulo, color):
        if self.info_panel._fg_color != color:
            self.info_panel.configure(fg_color=color)
            self.lbl_titulo.configure(text=titulo)
            self.lbl_subtitulo.configure(text=subtitulo)

    def on_closing(self):
        print("Deteniendo cámara...")
        self.camara.stop()
        self.destroy()

if __name__ == "__main__":
    app = FacialRecognitionApp()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()