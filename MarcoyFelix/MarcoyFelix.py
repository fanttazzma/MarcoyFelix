import tkinter as tk
from tkinter import messagebox
import serial
import time
import threading
import mysql.connector
import re
from datetime import datetime

arduino_port = "COM9"
baud_rate = 9600
arduino = None
_serial_lock = threading.Lock()
last_temp = 0.0

try:
    db = mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="exapractico2"
    )
    cursor = db.cursor()
except mysql.connector.Error as err:
    messagebox.showerror("Error de Base de Datos", f"No se pudo conectar a MySQL: {err}")
    exit()

def validar_texto(t):
    if not re.match(r'^[A-Za-z ]+$', t):
        raise ValueError("Texto inválido. Use solo letras y espacios.")
    return t.strip()

def validar_fecha(f):
    try:
        datetime.strptime(f, "%Y-%m-%d")
        return f
    except ValueError:
        raise ValueError("Formato de fecha inválido (debe ser YYYY-MM-DD)")

def conectar():
    global arduino
    if arduino and arduino.is_open:
        messagebox.showinfo("Información", "Ya estás conectado.")
        return
        
    try:
        arduino = serial.Serial(arduino_port, baud_rate, timeout=1)
        time.sleep(2)
        lbEstado.config(text="Estado: Conectado", fg="green")
        messagebox.showinfo("Conexión", "Conexión establecida con Arduino")
        start_reading()
    except serial.SerialException as e:
        messagebox.showerror("Error", f"No se pudo conectar al Arduino: {e}")

def desconectar():
    global arduino
    if arduino and arduino.is_open:
        try:
            arduino.close()
        except Exception as e:
            pass
        
    arduino = None
    lbEstado.config(text="Estado: Desconectado", fg="red")
    lbTemp.config(text="--")
    messagebox.showinfo("Conexión", "Conexión terminada")


def guardar_datos():
    u = tbUsuario.get()
    n = tbNombre.get()
    a = tbApellidos.get()
    f = tbFecha.get()
    
    estado_serial = "Conectado" if arduino and arduino.is_open else "Desconectado"
    
    try:
        u_val = validar_texto(u)
        n_val = validar_texto(n)
        a_val = validar_texto(a)
        f_val = validar_fecha(f)
        
        sql = "INSERT INTO registros (usuario, nombre, apellidos, fecha, temperatura, estado_serial) VALUES (%s, %s, %s, %s, %s, %s)"
        val = (u_val, n_val, a_val, f_val, last_temp, estado_serial)
        
        cursor.execute(sql, val)
        db.commit()
        
        messagebox.showinfo("Guardado", "Datos de registro guardados correctamente")
        
    except ValueError as e:
        messagebox.showerror("Error de Validación", str(e))
    except mysql.connector.Error as err:
        messagebox.showerror("Error de Base de Datos", f"Error al guardar registro: {err}")
    except Exception as e:
        messagebox.showerror("Error", str(e))

def guardar_estado_servo(estado):
    u = tbUsuario.get()
    f = tbFecha.get()
    try:
        u_val = validar_texto(u)
        f_val = validar_fecha(f)
        
        sql = "INSERT INTO servo_estados (usuario, fecha, estado, temperatura) VALUES (%s, %s, %s, %s)"
        val = (u_val, f_val, estado, last_temp)
        
        cursor.execute(sql, val)
        db.commit()
        
    except Exception as e:
        pass


def send_cmd(cmd_bytes):
    global arduino
    if not (arduino and arduino.is_open):
        messagebox.showerror("Error", "Arduino no conectado")
        return False
    
    try:
        with _serial_lock:
            arduino.write(cmd_bytes)
            arduino.flush()
            time.sleep(0.05)
        return True
    except Exception as e:
        messagebox.showerror("Error al enviar comando", str(e))
        return False

def encender():
    if send_cmd(b"SERVO_ON\n"):
        lbServo.config(text="Servo: ON", fg="green")
        guardar_estado_servo("ON")

def apagar():
    if send_cmd(b"SERVO_OFF\n"):
        lbServo.config(text="Servo: OFF", fg="red")
        guardar_estado_servo("OFF")


def read_from_arduino():
    global arduino, last_temp
    
    while arduino and arduino.is_open:
        try:
            data = ""
            if arduino.in_waiting > 0:
                data = arduino.readline().decode('utf-8').strip()

            if data and data.replace(".", "", 1).isdigit():
                temp_c = float(data)
                temp_f = (temp_c * 9 / 5) + 32
                
                lbTemp.config(text=f"{temp_f:.2f} F")
                last_temp = temp_f
                
                try:
                    cursor.execute("INSERT INTO sensor_temp (temperatura) VALUES (%s)", (temp_f,))
                    db.commit()
                except mysql.connector.Error as db_err:
                    pass
            
            time.sleep(1)

        except (serial.SerialException, serial.serialutil.PortNotOpenError):
            lbEstado.config(text="Estado: Desconectado", fg="red")
            break
        except UnicodeDecodeError:
            pass
        except Exception as e:
            time.sleep(1)

def start_reading():
    t = threading.Thread(target=read_from_arduino, daemon=True)
    t.start()

def on_closing():
    desconectar()
    db.close()
    root.destroy()

# --- Creación de la Interfaz (UI del Script 1) ---
root = tk.Tk()
root.title("Exa Practico 2 - Combinado")
root.geometry("350x520")

tk.Label(root, text="Usuario").pack(pady=5)
tbUsuario = tk.Entry(root, width=30)
tbUsuario.pack(pady=5)

tk.Label(root, text="Nombre").pack(pady=5)
tbNombre = tk.Entry(root, width=30)
tbNombre.pack(pady=5)

tk.Label(root, text="Apellidos").pack(pady=5)
tbApellidos = tk.Entry(root, width=30)
tbApellidos.pack(pady=5)

tk.Label(root, text="Fecha (YYYY-MM-DD)").pack(pady=5)
tbFecha = tk.Entry(root, width=30)
tbFecha.pack(pady=5)

lbTempTitle = tk.Label(root, text="Temperatura (F)")
lbTempTitle.pack(pady=5)
lbTemp = tk.Label(root, text="--", font=("Arial", 18))
lbTemp.pack(pady=5)

lbEstado = tk.Label(root, text="Estado: Desconectado", fg="red")
lbEstado.pack(pady=5)

lbServo = tk.Label(root, text="Servo: OFF", fg="red")
lbServo.pack(pady=5)

tk.Button(root, text="Encender", width=20, command=encender).pack(pady=5)
tk.Button(root, text="Apagar", width=20, command=apagar).pack(pady=5)
tk.Button(root, text="Enviar Datos", width=20, command=guardar_datos).pack(pady=5)
tk.Button(root, text="Conectar", width=20, command=conectar).pack(pady=5)
tk.Button(root, text="Desconectar", width=20, command=desconectar).pack(pady=5)

root.protocol("WM_DELETE_WINDOW", on_closing)
root.mainloop()