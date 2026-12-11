import os
import sys
import tkinter as tk
from tkinter import messagebox
import customtkinter as ctk
import database
import uuid  # Librería nativa para obtener el ID único del equipo
from gui import VentanaPrincipal, VentanaLogin
from supabase import create_client, Client
import subprocess

# Importaciones para el asistente de firma digital y certificados X.509
import datetime
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

# =========================================================
# --- CONTROL DE LICENCIAS AUTOMÁTICO DESDE LA NUBE ---
# =========================================================
# Las credenciales se cargan desde variables de entorno para mayor seguridad
SUPABASE_URL = os.getenv("SUPABASE_URL", "https://tu-proyecto.supabase.co")
SUPABASE_KEY = os.getenv("SUPABASE_KEY", "tu-clave-publica-anon")

supabase: Client | None = None
if "tu-proyecto" not in SUPABASE_URL:
    try:
        supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    except Exception:
        supabase = None


def obtener_id_unico_compu() -> str:
    """Obtiene un identificador de hardware único del equipo (Placa base / Disco / MAC)."""
    try:
        if sys.platform == "win32":
            cmd = "Get-CimInstance Win32_BaseBoard | Select-Object -ExpandProperty SerialNumber"
            resultado = subprocess.check_output(["powershell", "-Command", cmd], shell=True).decode().strip()

            if not resultado or "To be filled" in resultado or "Default string" in resultado:
                cmd_disco = "Get-CimInstance Win32_DiskDrive | Select-Object -ExpandProperty SerialNumber"
                resultado = subprocess.check_output(["powershell", "-Command", cmd_disco], shell=True).decode().strip()

            id_fijo = str(resultado).strip().lower().replace(" ", "")
            return id_fijo if id_fijo else "id_auxiliar_fijo_001"
    except Exception:
        pass
    return str(hex(uuid.getnode())).lower().strip()


def verificar_licencia_online() -> None:
    """Valida contra Supabase si el ID de hardware tiene una licencia activa."""
    if __name__ != "__main__":
        return

    # Si no se configuraron variables de entorno (modo demo/desarrollo), permite iniciar
    if supabase is None:
        return

    id_hardware = obtener_id_unico_compu()

    try:
        respuesta = supabase.table("Licencias").select("cliente, activa").execute()
        registros = respuesta.data

        compu_encontrada = None
        if registros:
            for fila in registros:
                if fila.get("cliente") and str(fila["cliente"]).strip().lower() == id_hardware:
                    compu_encontrada = fila
                    break

        if compu_encontrada:
            if bool(compu_encontrada.get("activa")):
                return  # Licencia válida
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror(
                "Software Bloqueado",
                f"Su licencia ha sido pausada.\nID de Equipo: {id_hardware}\nContacte a soporte para reactivar."
            )
            sys.exit()

        root = tk.Tk()
        root.withdraw()

        def copiar_id():
            root.clipboard_clear()
            root.clipboard_append(id_hardware)
            messagebox.showinfo("Copiado", "ID copiado al portapapeles.")

        top = tk.Toplevel(root)
        top.title("Asistente de Licencia StockMaster")
        top.geometry("400x180")
        tk.Label(top, text="Esta computadora no tiene una licencia activa.", font=("Arial", 11, "bold")).pack(pady=10)
        tk.Label(top, text=f"ID de Hardware: {id_hardware}", fg="blue").pack(pady=5)
        tk.Button(top, text="Copiar ID de Equipo", command=copiar_id).pack(pady=5)
        tk.Button(top, text="Cerrar", command=sys.exit).pack(pady=5)
        top.mainloop()
        sys.exit()

    except Exception:
        root = tk.Tk()
        root.withdraw()
        messagebox.showwarning("Sin Conexión", "Se requiere conexión a internet para verificar la licencia del sistema.")
        sys.exit()


# =========================================================
# --- ASISTENTE FLOTANTE DE VINCULACIÓN ARCA (FLEXIBLE) ---
# =========================================================
class VentanaConfiguracionArca(ctk.CTkToplevel):
    def __init__(self, callback_terminado):
        super().__init__()
        self.callback_terminado = callback_terminado

        self.title("Asistente de Configuración Fiscal ARCA")
        self.geometry("500x530")
        self.resizable(False, False)
        self.attributes("-topmost", True)

        ctk.CTkLabel(self, text="⚙️ Configuración Inicial de Facturación", font=("Arial", 16, "bold")).pack(pady=15)

        # --- PASO 1: DATOS ---
        frame_datos = ctk.CTkFrame(self)
        frame_datos.pack(pady=10, padx=20, fill="x")

        ctk.CTkLabel(frame_datos, text="1. Ingrese los Datos de su Comercio:", font=("Arial", 12, "bold")).grid(
            row=0, column=0, columnspan=2, pady=5, padx=10, sticky="w"
        )

        ctk.CTkLabel(frame_datos, text="CUIT (Solo números):").grid(row=1, column=0, pady=5, padx=10, sticky="e")
        self.entry_cuit = ctk.CTkEntry(frame_datos, placeholder_text="Ej: 20123456789", width=180)
        self.entry_cuit.grid(row=1, column=1, pady=5, padx=10, sticky="w")

        ctk.CTkLabel(frame_datos, text="Punto de Venta:").grid(row=2, column=0, pady=5, padx=10, sticky="e")
        self.entry_pv = ctk.CTkEntry(frame_datos, placeholder_text="Ej: 1", width=80)
        self.entry_pv.grid(row=2, column=1, pady=5, padx=10, sticky="w")

        ctk.CTkLabel(frame_datos, text="Entorno de Trabajo:").grid(row=3, column=0, pady=5, padx=10, sticky="e")
        self.combo_entorno = ctk.CTkComboBox(frame_datos, values=["Homologación", "Producción"], width=150)
        self.combo_entorno.grid(row=3, column=1, pady=5, padx=10, sticky="w")

        # --- PASO 2: CERTIFICADO ---
        frame_cert = ctk.CTkFrame(self)
        frame_cert.pack(pady=10, padx=20, fill="x")

        ctk.CTkLabel(frame_cert, text="2. Genere su Firma Digital:", font=("Arial", 12, "bold")).pack(
            pady=5, padx=10, anchor="w"
        )

        self.btn_generar_llaves = ctk.CTkButton(
            frame_cert, text="Generar Certificado (.crt)", fg_color="#2b5797", command=self.ejecutar_generacion_llaves
        )
        self.btn_generar_llaves.pack(pady=5)

        # --- PASO 3: VALIDACIÓN ---
        frame_validar = ctk.CTkFrame(self)
        frame_validar.pack(pady=10, padx=20, fill="x")

        self.btn_validar = ctk.CTkButton(
            frame_validar,
            text="🔄 Validar y Activar Facturación",
            fg_color="#107c41",
            state="disabled",
            command=self.ejecutar_validacion_arca,
        )
        self.btn_validar.pack(pady=5)

        # --- OMITIR / CONFIGURAR MÁS TARDE ---
        self.btn_omitir = ctk.CTkButton(
            self,
            text="⏩ Omitir por ahora (Usar modo Solo Stock / No Fiscal)",
            fg_color="gray",
            hover_color="#555555",
            command=self.omitir_configuracion,
        )
        self.btn_omitir.pack(pady=15)

    def ejecutar_generacion_llaves(self):
        cuit = self.entry_cuit.get().strip()
        if len(cuit) < 11 or not cuit.isdigit():
            messagebox.showerror("Error", "Por favor, ingrese un CUIT válido de 11 dígitos antes de continuar.")
            return
        try:
            entorno = self.combo_entorno.get()
            nombre_archivo_crt = "tester.crt" if entorno == "Homologación" else "produccion.crt"
            nombre_archivo_key = "tester.key" if entorno == "Homologación" else "produccion.key"

            clave_privada = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            sujeto = x509.Name([
                x509.NameAttribute(NameOID.COUNTRY_NAME, "AR"),
                x509.NameAttribute(NameOID.ORGANIZATION_NAME, "StockMasterComercio"),
                x509.NameAttribute(NameOID.COMMON_NAME, "FacturacionElectronica"),
                x509.NameAttribute(NameOID.SERIAL_NUMBER, f"CUIT {cuit}"),
            ])

            certificado = (
                x509.CertificateBuilder()
                .subject_name(sujeto)
                .issuer_name(sujeto)
                .public_key(clave_privada.public_key())
                .serial_number(x509.random_serial_number())
                .not_valid_before(datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=1))
                .not_valid_after(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=365))
                .sign(clave_privada, hashes.SHA256())
            )

            with open(nombre_archivo_key, "wb") as f:
                f.write(
                    clave_privada.private_bytes(
                        encoding=serialization.Encoding.PEM,
                        format=serialization.PrivateFormat.TraditionalOpenSSL,
                        encryption_algorithm=serialization.NoEncryption(),
                    )
                )

            with open(nombre_archivo_crt, "wb") as f:
                f.write(certificado.public_bytes(serialization.Encoding.PEM))

            database.guardar_configuracion_comercio(cuit, self.entry_pv.get(), entorno, facturacion_activa=0)

            messagebox.showinfo("Éxito", "¡Archivos creados!\nVinculelos en la web de ARCA y luego presione Validar.")
            self.btn_validar.configure(state="normal")

        except Exception as e:
            messagebox.showerror("Error", f"No se pudo crear el certificado: {e}")

    def ejecutar_validacion_arca(self):
        import facturacion_arca
        messagebox.showinfo("Validando", "Conectando con los servidores de ARCA... Por favor aguarde.")
        exito = facturacion_arca.procesar_conexion_arca()

        if exito:
            messagebox.showinfo("🏆 ¡Excelente!", "¡Conexión aprobada por ARCA! Facturación activada.")
            self.destroy()
            self.callback_terminado()
        else:
            messagebox.showerror("❌ Falla", "ARCA rechazó el acceso. Revise el trámite web.")

    def omitir_configuracion(self):
        database.guardar_configuracion_comercio(cuit="00000000000", punto_venta=0, entorno="Homologación", facturacion_activa=2)
        messagebox.showinfo(
            "Modo Solo Stock",
            "El sistema iniciará en modo No Fiscal.\nPodrá activar ARCA en cualquier momento desde el menú de Configuración.",
        )
        self.destroy()
        self.callback_terminado()


# =========================================================
# --- ARRANQUE PRINCIPAL DEL SISTEMA ---
# =========================================================
if __name__ == "__main__":
    database.crear_tablas()
    database.inicializar_tabla_cierres()

    verificar_licencia_online()

    def arrancar_app_principal(usuario, rol):
        config = database.obtener_configuracion_comercio()

        def abrir_gui_final():
            app = VentanaPrincipal(usuario, rol)
            app.mainloop()

        if not config:
            asistente = VentanaConfiguracionArca(callback_terminado=abrir_gui_final)
            asistente.mainloop()
        else:
            abrir_gui_final()

    login = VentanaLogin(callback_exito=arrancar_app_principal)
    login.mainloop()