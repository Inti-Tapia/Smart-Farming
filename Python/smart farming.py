import serial
import time
import cv2
import tkinter as tk
from tkinter import simpledialog # Para las ventanas emergentes
from threading import Thread
from PIL import Image, ImageTk
from ultralytics import YOLO
import os
from collections import deque
import mysql.connector

# --- CONFIGURACIÓN DE BASE DE DATOS ---
def conectar_db():
    try:
        return mysql.connector.connect(
            host="localhost",
            user="root",      
            password="",      
            database="smart_farming" 
        )
    except:
        return None

# --- CONFIGURACIÓN GENERAL ---
script_dir = os.path.dirname(os.path.abspath(__file__))
model_path = os.path.join(script_dir, "best sm.pt") 

traducciones = {
    "Critical Stress": "Estres Critico",
    "Non-critical Stress": "Estres No Critico",
    "HEALTHY": "Saludable"
}

historial_confianza = deque(maxlen=10)
ultima_insercion_db = 0

# Variables globales para los datos manuales
ID_PLANTA = ""
NOMBRE_PLANTA = ""

try:
    model = YOLO(model_path)
except Exception as e:
    print(f"❌ Error: {e}")
    exit()

try:
    arduino = serial.Serial('COM3', 9600, timeout=1) 
    time.sleep(2)
except:
    arduino = None

# --- MOTOR DE DECISIONES Y COLORES ---
def obtener_datos_visuales(estado, porc):
    color_gui = "#888888" # Plomo por defecto
    consejo = "OBJETO NO DETECTADO"
    
    if estado == "Ninguno":
        return consejo, color_gui

    p = int(porc)
    
    if estado == "Saludable":
        color_gui = "#00ff00" # Verde
        consejo = "PLANTA SANA: Mantener cuidados actuales."
    elif estado == "Estres Critico":
        if p >= 75:
            color_gui = "#ff4d4d" # Rojo
            consejo = "URGENTE: Nivel critico alto. Aplicar riego de emergencia."
        else:
            color_gui = "#ffff00" # Amarillo
            consejo = "AVISO: Estres detectado. Revisar humedad pronto."
    elif estado == "Estres No Critico":
        color_gui = "#ffff00" 
        consejo = "MONITOREO: Signos leves de estres."

    return consejo, color_gui

# --- GUARDAR EN BASE DE DATOS ---
def guardar_deteccion(estado, confianza, temp, hum):
    global ultima_insercion_db
    if time.time() - ultima_insercion_db < 5: 
        return
        
    # Usamos las variables globales capturadas al inicio
    if not ID_PLANTA or not NOMBRE_PLANTA:
        return

    db = conectar_db()
    if db:
        try:
            cursor = db.cursor()
            sql = "INSERT INTO detecciones (id_planta, nombre_planta, estado, confianza, temperatura, humedad, fecha) VALUES (%s, %s, %s, %s, %s, %s, NOW())"
            valores = (ID_PLANTA, NOMBRE_PLANTA, estado, confianza, temp, hum)
            cursor.execute(sql, valores)
            db.commit()
            ultima_insercion_db = time.time()
        except Exception as e:
            print(f"❌ Error DB: {e}")
        finally:
            db.close()

# --- LÓGICA DE SENSORES Y VIDEO ---
def leer_arduino():
    if not arduino: return
    while True:
        try:
            linea = arduino.readline().decode('utf-8').strip()
            if linea:
                datos = linea.split(',')
                if len(datos) >= 2:
                    ventana.after(0, lambda: lbl_temp_val.config(text=f"{datos[0]} °C"))
                    ventana.after(0, lambda: lbl_hum_val.config(text=f"{datos[1]} %"))
        except: continue

def procesar_video():
    cap = cv2.VideoCapture(1) 
    while cap.isOpened():
        ret, frame = cap.read()
        if ret:
            results = model(frame, conf=0.4)
            detectado_ahora = False
            nombre_final = "Ninguno"
            porcentaje_fijo = 0

            for result in results:
                for box in result.boxes:
                    detectado_ahora = True
                    conf = float(box.conf[0])
                    historial_confianza.append(conf)
                    promedio_conf = sum(historial_confianza) / len(historial_confianza)
                    
                    cls_id = int(box.cls[0])
                    nombre_final = traducciones.get(model.names[cls_id], model.names[cls_id])
                    porcentaje_fijo = int(promedio_conf * 100)
                    
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 0, 0), 2)

            t_curr = lbl_temp_val.cget("text").split(" ")[0]
            h_curr = lbl_hum_val.cget("text").split(" ")[0]
            consejo, color_dinamico = obtener_datos_visuales(nombre_final, porcentaje_fijo)
            
            if nombre_final != "Ninguno":
                Thread(target=guardar_deteccion, args=(nombre_final, porcentaje_fijo, t_curr, h_curr), daemon=True).start()

            ventana.after(0, lambda n=nombre_final, p=porcentaje_fijo, c=color_dinamico, txt=consejo: 
                          actualizar_gui(n, p, c, txt))

            if not detectado_ahora and len(historial_confianza) > 0:
                historial_confianza.popleft()

            img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = Image.fromarray(img).resize((640, 480), Image.LANCZOS)
            img_tk = ImageTk.PhotoImage(image=img)
            ventana.after(0, lambda: lbl_video.config(image=img_tk))
            lbl_video.img_tk = img_tk
        time.sleep(0.01)

def actualizar_gui(nombre, porc, color, consejo):
    lbl_detect_val.config(text=nombre.upper() if nombre != "Ninguno" else "BUSCANDO...", fg=color)
    lbl_conf_val.config(text=f"{porc}%", fg="#ffffff" if nombre != "Ninguno" else "#888888")
    lbl_status.config(text=f"RECOMENDACIÓN: {consejo}", fg=color)

# --- INICIO DEL PROGRAMA Y VENTANAS EMERGENTES ---
ventana = tk.Tk()
ventana.withdraw() # Ocultamos la ventana principal temporalmente

# Pedir datos manualmente en ventanas aparte
ID_PLANTA = simpledialog.askstring("Configuración", "Ingrese el ID de la Planta:", parent=ventana)
NOMBRE_PLANTA = simpledialog.askstring("Configuración", "Ingrese el Nombre de la Planta:", parent=ventana)

# Si el usuario cancela o deja vacío, asignamos valores por defecto para evitar errores
if not ID_PLANTA: ID_PLANTA = "0"
if not NOMBRE_PLANTA: NOMBRE_PLANTA = "Planta_Desconocida"

ventana.deiconify() # Mostramos la interfaz principal
ventana.title("Sistema Smart Farming - Proyecto SM")
ventana.geometry("1150x680")
ventana.configure(bg="#1a1e23")

# --- DISEÑO DE INTERFAZ ---
frame_principal = tk.Frame(ventana, bg="#1a1e23")
frame_principal.place(relx=0.5, rely=0.45, anchor="center")

lbl_video = tk.Label(frame_principal, bg="black", bd=2, relief="solid", width=640, height=480)
lbl_video.grid(row=0, column=0, padx=20)

frame_info = tk.Frame(frame_principal, bg="#1a1e23")
frame_info.grid(row=0, column=1, padx=20, sticky="n")

# Mostrar Info de Sesión (ID y Nombre)
tk.Label(frame_info, text=f"SESIÓN: {NOMBRE_PLANTA} (ID: {ID_PLANTA})", font=("Helvetica", 10, "italic"), bg="#1a1e23", fg="#55acee").pack(pady=(0,20))

tk.Label(frame_info, text="TEMPERATURA", font=("Helvetica", 11, "bold"), bg="#1a1e23", fg="#aaaaaa").pack()
lbl_temp_val = tk.Label(frame_info, text="-- °C", font=("Helvetica", 48, "bold"), bg="#1a1e23", fg="#ff4d4d")
lbl_temp_val.pack(pady=(0, 20))

tk.Label(frame_info, text="HUMEDAD", font=("Helvetica", 11, "bold"), bg="#1a1e23", fg="#aaaaaa").pack()
lbl_hum_val = tk.Label(frame_info, text="-- %", font=("Helvetica", 48, "bold"), bg="#1a1e23", fg="#3498db")
lbl_hum_val.pack(pady=(0, 20))

tk.Label(frame_info, text="DIAGNOSTICO IA", font=("Helvetica", 11, "bold"), bg="#1a1e23", fg="#aaaaaa").pack()
lbl_detect_val = tk.Label(frame_info, text="BUSCANDO...", font=("Helvetica", 18, "bold"), bg="#1a1e23", fg="#888888")
lbl_detect_val.pack()
lbl_conf_val = tk.Label(frame_info, text="0%", font=("Helvetica", 32, "bold"), bg="#1a1e23", fg="#ffffff")
lbl_conf_val.pack()

lbl_status = tk.Label(ventana, text="SISTEMA INICIALIZANDO...", font=("Helvetica", 12, "bold"), 
                      bg="#252525", fg="#888888", height=2)
lbl_status.pack(side="bottom", fill="x")

Thread(target=leer_arduino, daemon=True).start()
Thread(target=procesar_video, daemon=True).start()
ventana.mainloop()