import customtkinter as ctk
# No necesitamos importar tkinter.messagebox para esto
from tkinter import filedialog, messagebox
import shutil
import database
import pandas as pd
import datetime
import os
from reportlab.lib.pagesizes import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

# =========================================================
# CLASE AUXILIAR PARA EVITAR ERRORES EN LINUX (OPTIMIZADA)
# =========================================================
class VentanaLogin(ctk.CTk):
    def __init__(self, callback_exito):
        super().__init__()
        
        self.callback_exito = callback_exito
        self.title("Iniciar Sesión - Stock App")
        self.geometry("380x400")
        self.resizable(False, False)
        ctk.set_appearance_mode("dark")
        
        # 1. Ocultamos la ventana inmediatamente para evitar parpadeos en Linux
        self.withdraw()

        # --- INTERFAZ DEL LOGIN ---
        frame = ctk.CTkFrame(self, corner_radius=15)
        frame.pack(pady=30, padx=30, fill="both", expand=True)

        ctk.CTkLabel(frame, text="🔒 ACCESO AL SISTEMA", font=("Roboto", 18, "bold"), text_color="#3b8ed0").pack(pady=(25, 20))

        self.entry_user = ctk.CTkEntry(frame, placeholder_text="Usuario", width=220, height=35)
        self.entry_user.pack(pady=10)

        self.entry_pass = ctk.CTkEntry(frame, placeholder_text="Contraseña", show="*", width=220, height=35)
        self.entry_pass.pack(pady=10)

        self.btn_ingresar = ctk.CTkButton(frame, text="Ingresar", width=220, height=38, font=("Roboto", 13, "bold"), command=self.intentar_login)
        self.btn_ingresar.pack(pady=25)
        
        self.lbl_error = ctk.CTkLabel(frame, text="", text_color="#e74c3c", font=("Roboto", 12))
        self.lbl_error.pack()

        # 2. Le damos 100ms al sistema operativo para estructurar los elements internos
        # y luego llamamos a la función encargada de centrar y mostrar
        self.after(100, self.centrar_y_mostrar)

    def centrar_y_mostrar(self):
        # Forzamos la actualización segura de las tareas de renderizado
        self.update_idletasks()
        
        # Ahora sí, calculamos las coordenadas con los tamaños reales
        x = (self.winfo_screenwidth() // 2) - (self.winfo_width() // 2)
        y = (self.winfo_screenheight() // 2) - (self.winfo_height() // 2)
        self.geometry(f"+{x}+{y}")
        
        # Hacemos visible la ventana de golpe, ya posicionada en el centro de tu monitor
        self.deiconify()
        self.lift()
        self.focus_force()

    def intentar_login(self):
        user = self.entry_user.get()
        pas = self.entry_pass.get()
        
        rol = database.verificar_usuario(user, pas)
        if rol:
            self.destroy() # Cerramos el login
            self.callback_exito(user, rol) # Le pasamos los datos a la app principal
        else:
            self.lbl_error.configure(text="Usuario o contraseña incorrectos")

class DialogoConfirmacion(ctk.CTkToplevel):
    def __init__(self, master, titulo, mensaje, callback_confirmar, callback_cancelar=None):
        super().__init__(master)
        
        # 1. Ocultamos la ventana temporalmente para evitar el parpadeo/cuadro negro
        self.withdraw()
        
        self.title(titulo)
        self.geometry("400x220")
        self.resizable(False, False)
        
        self.callback_confirmar = callback_confirmar
        self.callback_cancelar = callback_cancelar

        # Hacemos que sea dependiente de la principal, pero NO llamamos a grab_set() todavía
        self.transient(master)

        # 2. Contenedor principal seguro
        self.main_frame = ctk.CTkFrame(self, corner_radius=0)
        self.main_frame.pack(fill="both", expand=True)

        self.lbl_titulo = ctk.CTkLabel(self.main_frame, text=titulo.upper(), font=("Roboto", 16, "bold"), text_color="#3b8ed0")
        self.lbl_titulo.pack(pady=(20, 10))

        self.lbl_msg = ctk.CTkLabel(self.main_frame, text=mensaje, font=("Roboto", 14), wraplength=350)
        self.lbl_msg.pack(pady=10)

        self.frame_botones = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.frame_botones.pack(pady=(15, 10))

        self.btn_si = ctk.CTkButton(self.frame_botones, text="SÍ", width=100, height=35,
                                    fg_color="#3b8ed0", hover_color="#216ba5", font=("Roboto", 12, "bold"),
                                    command=self.on_si)
        self.btn_si.pack(side="left", padx=15)

        self.btn_no = ctk.CTkButton(self.frame_botones, text="NO", width=100, height=35,
                                    fg_color="#c0392b", hover_color="#a93226", font=("Roboto", 12, "bold"),
                                    command=self.on_no)
        self.btn_no.pack(side="left", padx=15)

        # 3. Esperamos 100ms a que Linux prepare el entorno gráfico antes de mostrarla
        self.after(100, self.aparecer_y_centrar)

    def desaparecer_y_centrar(self):
        self.update_idletasks()
        
        # Calcular coordenadas respecto a la principal
        master = self.master
        x = master.winfo_x() + (master.winfo_width() // 2) - (self.winfo_width() // 2)
        y = master.winfo_y() + (master.winfo_height() // 2) - (self.winfo_height() // 2)
        self.geometry(f"+{x}+{y}")
        
        # 4. Hacemos la ventana visible primero...
        self.deiconify()
        self.lift()
        self.attributes('-topmost', True)
        self.focus_force()
        
        # 5. ¡Y AHORA SÍ bloqueamos la pantalla de forma segura! Ya que es totalmente visible
        self.grab_set()

    def on_si(self):
        self.grab_release()
        self.destroy()
        self.callback_confirmar()

    def on_no(self):
        self.grab_release()
        self.destroy()
        if self.callback_cancelar:
            self.callback_cancelar()

# =========================================================
# CLASE PRINCIPAL: VENTANA PRINCIPAL
# =========================================================
class VentanaPrincipal(ctk.CTk):
    def __init__(self, usuario_activo, rol_activo):
        try: 
            super().__init__()
            
            self.usuario_activo = usuario_activo
            self.rol_activo = rol_activo

            # Configuración de la Ventana (Actualizada para Pantalla Completa Activa)
            self.title(f"STOCK APP - [{self.usuario_activo.upper()} ({self.rol_activo})]")
            
            # ─── CAMBIO CLAVE: Cambiamos el tamaño estático por el estado maximizado nativo ───
            self.after(0, lambda: self.wm_state("zoomed")) # Truco multiplataforma para maximizar de entrada
            
            # Habilitamos el redimensionamiento para que los componentes usen todo el espacio extra
            self.resizable(True, True) 
            
            ctk.set_appearance_mode("dark")
            ctk.set_default_color_theme("blue")

            # Variables de estado
            self.carrito = [] 
            self.respuesta_alerta = None

            # Layout principal de la app (Columna 0 fija para menú, Columna 1 expandible)
            self.grid_columnconfigure(0, weight=0)
            self.grid_columnconfigure(1, weight=1)
            self.grid_rowconfigure(0, weight=1)

            # =========================================================
            # --- MENU LATERAL (BASE CONTENEDORA) ---
            # =========================================================
            self.menu_lateral = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color="#1a1a1a")
            self.menu_lateral.grid(row=0, column=0, sticky="nsew")
            self.menu_lateral.grid_propagate(False)

            self.lbl_logo = ctk.CTkLabel(self.menu_lateral, text="📦 STOCK APP", font=("Roboto", 22, "bold"))
            self.lbl_logo.pack(pady=30, padx=20)

            # --- BOTONES DEL MENÚ LATERAL ---
            self.btn_dash = ctk.CTkButton(self.menu_lateral, text="🏠 Inicio", command=self.mostrar_dashboard)
            self.btn_dash.pack(pady=10, padx=20)

            self.btn_ver = ctk.CTkButton(self.menu_lateral, text="📋 Ver Inventario", command=self.mostrar_inventario)
            self.btn_ver.pack(pady=10, padx=20)

            self.btn_form = ctk.CTkButton(self.menu_lateral, text="➕ Añadir Producto", command=self.mostrar_formulario)
            self.btn_form.pack(pady=10, padx=20)

            self.btn_venta = ctk.CTkButton(self.menu_lateral, text="🛒 Nueva Venta", command=self.mostrar_venta)
            self.btn_venta.pack(pady=10, padx=20)

            self.btn_historial = ctk.CTkButton(self.menu_lateral, text="📜 Historial Ventas", command=self.mostrar_historial)
            self.btn_historial.pack(pady=10, padx=20)
            
            # ─── NUEVO BOTÓN: CONTROL DE VENCIMIENTOS POR LOTES ───
            self.btn_vencimientos = ctk.CTkButton(self.menu_lateral, text="📆 Vencimientos", 
                                                   fg_color="#2980b9", hover_color="#2471a3",
                                                   command=self.mostrar_vencimientos)
            self.btn_vencimientos.pack(pady=10, padx=20)

            # ─── BOTÓN DE REABASTECIMIENTO INTELIGENTE ───
            self.btn_reabastecer = ctk.CTkButton(self.menu_lateral, 
                                                 text="⚠️ Reabastecer", 
                                                 fg_color="#e67e22",      # Color Naranja
                                                 hover_color="#d35400",   # Naranja más oscuro al pasar el mouse
                                                 text_color="white",
                                                 font=("Roboto", 13, "bold"),
                                                 command=self.mostrar_reabastecimiento)
            self.btn_reabastecer.pack(pady=10, padx=20)

            # ─── BOTÓN DE CIERRE DE CAJA ───
            self.btn_cierre = ctk.CTkButton(self.menu_lateral, text="💰 Cierre de Caja", 
                                            fg_color="#8e44ad", hover_color="#7d3c98", 
                                            command=self.cierre_caja)
            self.btn_cierre.pack(pady=10, padx=20)

            # ─── BOTÓN HISTORIAL DE CIERRES ───
            self.btn_historial_cierres = ctk.CTkButton(self.menu_lateral, text="📊 Historial Cierres", 
                                                        fg_color="#34495e", hover_color="#2c3e50",
                                                        command=self.mostrar_historial_cierres)
            self.btn_historial_cierres.pack(pady=10, padx=20)

            # ─── BOTÓN GESTIÓN DE EMPLEADOS Y CONFIG FISCAL (SOLO PARA ADMINS) ───
            if self.rol_activo == "Administrador":
                self.btn_empleados = ctk.CTkButton(self.menu_lateral, text="👥 Gestionar Empleados", 
                                                    fg_color="#16a085", hover_color="#117a65",
                                                    font=("Roboto", 13, "bold"),
                                                    command=self.mostrar_gestion_empleados)
                self.btn_empleados.pack(pady=10, padx=20)

                # ─── NUEVO BOTÓN: CONFIGURACIÓN FISCAL ARCA (SOLO ADMINS) ───
                self.btn_config_arca = ctk.CTkButton(self.menu_lateral, text="⚙️ Configurar ARCA / AFIP",
                                                     fg_color="#2b5797", hover_color="#1e3d6b",
                                                     font=("Roboto", 13, "bold"),
                                                     command=self.abrir_asistente_desde_menu)
                self.btn_config_arca.pack(pady=10, padx=20)

            # =========================================================
            # --- CARGA DINÁMICA DE PERMISOS DESDE BASE DE DATOS ---
            # =========================================================
            self.permisos = database.obtener_permisos_usuario(self.usuario_activo)

            # Si es el usuario "admin" raíz, hereda permisos absolutos siempre
            if self.usuario_activo.lower() == "admin":
                self.permisos = {k: True for k in self.permisos}

            # Deshabilitamos los botones si el usuario no tiene la casilla tildada
            self.btn_dash.configure(state="normal" if self.permisos.get("ver_inventario") else "disabled")
            self.btn_ver.configure(state="normal" if self.permisos.get("ver_inventario") else "disabled")
            self.btn_form.configure(state="normal" if self.permisos.get("aniadir_producto") else "disabled")
            self.btn_venta.configure(state="normal" if self.permisos.get("nueva_venta") else "disabled")
            self.btn_historial.configure(state="normal" if self.permisos.get("historial_ventas") else "disabled")
            self.btn_reabastecer.configure(state="normal" if self.permisos.get("reabastecer") else "disabled")
            self.btn_cierre.configure(state="normal" if self.permisos.get("cierre_caja") else "disabled")
            self.btn_historial_cierres.configure(state="normal" if self.permisos.get("historial_cierres") else "disabled")

            # =========================================================
            # ─── SECCIÓN INFERIOR: SOPORTE Y MARCA (SPOTWEB) ───
            # =========================================================
            frame_soporte = ctk.CTkFrame(self.menu_lateral, fg_color="transparent")
            frame_soporte.pack(side="bottom", fill="x", pady=20, padx=20)

            # 1. Enlace Clickeable al Centro de Ayuda
            lbl_ayuda = ctk.CTkLabel(frame_soporte, text="❓ Centro de ayuda", 
                                     font=("Roboto", 12, "underline"), 
                                     text_color="#3498db", cursor="hand2")
            lbl_ayuda.pack(pady=(0, 5))
            lbl_ayuda.bind("<Button-1>", lambda event: self.mostrar_ventana_ayuda())

            # 2. Tu Firma Comercial Fija
            lbl_firma = ctk.CTkLabel(frame_soporte, text="Desarrollado por SpotWeb", 
                                     font=("Roboto", 10, "italic"), 
                                     text_color="#7f8c8d")
            lbl_firma.pack()

            # =========================================================
            # --- CUERPO PRINCIPAL (DERECHA) ---
            # =========================================================
            self.cuerpo = ctk.CTkFrame(self, corner_radius=15, fg_color="#1a1a1a")
            self.cuerpo.grid(row=0, column=1, padx=(10, 20), pady=20, sticky="nsew")

            # Lanzar pantalla inicial según permisos (intenta Nueva Venta primero)
            if self.permisos.get("nueva_venta"):
                self.mostrar_venta()
            elif self.permisos.get("ver_inventario"):
                self.mostrar_inventario()

            # ─── CONFIGURACIÓN MÁXIMA INTELIGENTE (WINDOWS Y LINUX) ───
            self.resizable(True, True) 
            
            import platform
            if platform.system() == "Windows":
                self.state("zoomed")
                self.deiconify()
            else:
                self.attributes("-zoomed", True)
                self.deiconify()

        except Exception as e:
            import tkinter as tk
            from tkinter import messagebox
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("Error al iniciar Ventana Principal", f"Se rompió por esto:\n\n{e}")
            raise e

    def aparecer_seguro(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() // 2) - (self.winfo_width() // 2)
        y = (self.winfo_screenheight() // 2) - (self.winfo_height() // 2)
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        self.lift()
        self.focus_force()

    def limpiar_cuerpo(self):
        for widget in self.cuerpo.winfo_children():
            widget.destroy()

    # --- FUNCIÓN DE ALERTA PERSONALIZADA (CORREGIDA PARA LINUX) ---
    def mostrar_alerta(self, titulo, mensaje, tipo="info"):
        color_titulo = "#3b8ed0" 
        if tipo == "error": color_titulo = "#e74c3c"
        elif tipo == "exito": color_titulo = "#2ecc71"
        elif tipo == "advertencia": color_titulo = "#f39c12"

        ventana_alerta = ctk.CTkToplevel(self)
        ventana_alerta.title(titulo)
        ventana_alerta.geometry("400x220")
        ventana_alerta.resizable(False, False)
        ventana_alerta.transient(self)

        # --- DISEÑO DE LA ALERTA ---
        frame_alerta = ctk.CTkFrame(ventana_alerta, corner_radius=0)
        frame_alerta.pack(fill="both", expand=True)

        ctk.CTkLabel(frame_alerta, text=titulo.upper(), font=("Roboto", 16, "bold"), text_color=color_titulo).pack(pady=(20, 10))
        ctk.CTkLabel(frame_alerta, text=mensaje, font=("Roboto", 13), wraplength=350).pack(pady=10)
        ctk.CTkButton(frame_alerta, text="Entendido", width=120, command=ventana_alerta.destroy).pack(pady=(15, 20))

        # --- FLUJO DE RENDERIZADO SEGURO ---
        ventana_alerta.wait_visibility()
        x = self.winfo_x() + (self.winfo_width() // 2) - (ventana_alerta.winfo_width() // 2)
        y = self.winfo_y() + (self.winfo_height() // 2) - (ventana_alerta.winfo_height() // 2)
        ventana_alerta.geometry(f"+{x}+{y}")

        ventana_alerta.lift()
        ventana_alerta.attributes('-topmost', True)
        ventana_alerta.focus_force()
        ventana_alerta.grab_set()

    def mostrar_confirmacion(self, titulo, mensaje, callback_confirmar, callback_cancelar=None):
        DialogoConfirmacion(self, titulo, mensaje, callback_confirmar, callback_cancelar)

    # --- DASHBOARD (ACTUALIZADO CON GANANCIA NETA, DINERO EN STOCK Y GRÁFICO) ---
    def mostrar_dashboard(self):
        self.limpiar_cuerpo()
        
        # Recibe el 4to parámetro 'dinero_stock' desde la base de datos
        total_p, bajo_s, ganancia_h, dinero_stock = database.obtener_resumen()

        ctk.CTkLabel(self.cuerpo, text="SISTEMA DE GESTIÓN", font=("Roboto", 12, "bold"), text_color="gray").pack(pady=(15, 0))
        ctk.CTkLabel(self.cuerpo, text="StockMaster v1.0", font=("Roboto", 28, "bold")).pack(pady=(0, 15))

        # Contenedor de Tarjetas
        frame_cards = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        frame_cards.pack(fill="x", padx=40, pady=5)

        # Tarjetas existentes
        self.crear_card(frame_cards, "Ganancia Neta Hoy", f"${ganancia_h:,.2f}", "#27ae60")
        color_stk = "#c0392b" if bajo_s > 0 else "#2c3e50"
        self.crear_card(frame_cards, "Stock Crítico", str(bajo_s), color_stk)
        self.crear_card(frame_cards, "Productos Totales", str(total_p), "#34495e")
        
        # 💰 Tarjeta de Valor Total de la mercadería en Stock
        self.crear_card(frame_cards, "Capital en Stock", f"${dinero_stock:,.2f}", "#2ecc71")

        # --- SECCIÓN DEL GRÁFICO ---
        frame_grafico = ctk.CTkFrame(self.cuerpo, fg_color="#2c3e50", corner_radius=12)
        frame_grafico.pack(fill="both", expand=True, padx=50, pady=15)
        
        ctk.CTkLabel(frame_grafico, text="Rendimiento de Ventas (Últimos 7 días)", font=("Roboto", 14, "bold"), text_color="#3b8ed0").pack(pady=5)

        # Pedir datos a la BD
        datos_ventas = database.obtener_ventas_ultimos_7_dias()
        fechas = [datetime.datetime.strptime(row[0], "%Y-%m-%d").strftime("%d/%m") for row in datos_ventas]
        montos = [row[1] for row in datos_ventas]

        # Configurar Matplotlib con el estilo oscuro de la app
        fig, ax = plt.subplots(figsize=(6, 2.2), facecolor='#2c3e50')
        ax.set_facecolor('#2c3e50')
        
        # Dibujar la línea de tendencias
        ax.plot(fechas, montos, marker='o', color='#2ecc71', linewidth=2, markersize=6, label="Ventas ($)")
        ax.fill_between(fechas, montos, color='#2ecc71', alpha=0.15) # Sombreado elegante

        # Estilizar ejes
        ax.tick_params(colors='white', labelsize=9)
        ax.spines['bottom'].color = '#7f8c8d'
        ax.spines['left'].color = '#7f8c8d'
        for spine in ['top', 'right']: 
            ax.spines[spine].set_visible(False)
        ax.grid(True, linestyle='--', alpha=0.2, color='white')

        # Incrustar gráfico de Matplotlib dentro del Frame de CustomTkinter
        canvas = FigureCanvasTkAgg(fig, master=frame_grafico)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=5)
        plt.close(fig) # Liberar memoria de matplotlib

    def crear_card(self, master, titulo, valor, color):
        card = ctk.CTkFrame(master, width=220, height=150, fg_color=color)
        card.pack(side="left", padx=10, expand=True)
        card.pack_propagate(False)
        ctk.CTkLabel(card, text=titulo, font=("Roboto", 16)).pack(pady=15)
        ctk.CTkLabel(card, text=valor, font=("Roboto", 28, "bold")).pack(pady=5)

    # --- INVENTARIO ---
    def mostrar_inventario(self):
        self.limpiar_cuerpo()
        ctk.CTkLabel(self.cuerpo, text="Inventario de Productos", font=("Roboto", 24, "bold")).pack(pady=10)

        self.entry_busqueda = ctk.CTkEntry(self.cuerpo, placeholder_text="Buscar por nombre o código...", width=400)
        self.entry_busqueda.pack(pady=10)
        self.entry_busqueda.bind("<KeyRelease>", self.filtrar_inventario)

        self.btn_exportar = ctk.CTkButton(self.cuerpo, text="📊 Exportar a Excel", fg_color="#1D6F42", hover_color="#145231", command=self.accion_exportar)
        self.btn_exportar.pack(pady=5)

        self.frame_tabla = ctk.CTkScrollableFrame(self.cuerpo, width=850, height=400)
        self.frame_tabla.pack(padx=20, pady=10, fill="both", expand=True)

        self.actualizar_tabla(database.obtener_productos())

    def filtrar_inventario(self, event):
        termino = self.entry_busqueda.get()
        resultados = database.buscar_productos(termino)
        self.actualizar_tabla(resultados)
        
        
    def actualizar_tabla(self, lista_productos):
        for widget in self.frame_tabla.winfo_children():
            widget.destroy()

        # =========================================================
        # 🚀 ENCABEZADO CON ANCHOS FIJOS (Simetría estricta)
        # =========================================================
        header = ctk.CTkFrame(self.frame_tabla, fg_color="transparent", height=30)
        header.pack(fill="x", pady=(10, 5), padx=10)
        header.pack_propagate(False) 

        # 📐 Definimos medidas exactas para congelar las distancias
        header.grid_columnconfigure(0, weight=0, minsize=80)   # CÓDIGO (Fijo)
        header.grid_columnconfigure(1, weight=0, minsize=140)  # BARRAS (Fijo)
        header.grid_columnconfigure(2, weight=1)               # NOMBRE (Absorbe el espacio extra)
        header.grid_columnconfigure(3, weight=0, minsize=80)   # STOCK (Fijo y compacto)
        header.grid_columnconfigure(4, weight=0, minsize=110)  # COSTO (Fijo y compacto)
        header.grid_columnconfigure(5, weight=0, minsize=110)  # PRECIO (Fijo y compacto)
        header.grid_columnconfigure(6, weight=0, minsize=90)   # BOTONES (Fijo)

        # Títulos de texto: Alineados a la izquierda ("w")
        ctk.CTkLabel(header, text="CÓDIGO", font=("Roboto", 12, "bold"), text_color="#bdc3c7").grid(row=0, column=0, padx=5, sticky="w")
        ctk.CTkLabel(header, text="BARRAS", font=("Roboto", 12, "bold"), text_color="#bdc3c7").grid(row=0, column=1, padx=5, sticky="w")
        ctk.CTkLabel(header, text="NOMBRE", font=("Roboto", 12, "bold"), text_color="#bdc3c7").grid(row=0, column=2, padx=5, sticky="w")
        
        # Títulos numéricos: CENTRADOS (Sin sticky, para que se ubiquen en el medio exacto de su columna)
        ctk.CTkLabel(header, text="STOCK", font=("Roboto", 12, "bold"), text_color="#bdc3c7").grid(row=0, column=3, padx=18)     
        ctk.CTkLabel(header, text="COSTO", font=("Roboto", 12, "bold"), text_color="#bdc3c7").grid(row=0, column=4, padx=27)
        ctk.CTkLabel(header, text="PRECIO", font=("Roboto", 12, "bold"), text_color="#bdc3c7").grid(row=0, column=5, padx=28)
        
        ctk.CTkLabel(header, text="").grid(row=0, column=6)

        # =========================================================
        # 📦 FILAS DE PRODUCTOS
        # =========================================================
        for p in lista_productos:
            id_p = p[0]
            cod_int = p[1]
            cod_barras = p[2]
            nombre = p[3]
            stock = p[4]        
            precio_costo = p[5] 
            precio_venta = p[6] 

            fila = ctk.CTkFrame(self.frame_tabla, fg_color="#2c3e50", height=38) 
            fila.pack(fill="x", pady=3, padx=10)
            fila.pack_propagate(False)

            # Misma e idéntica estructura geométrica
            fila.grid_columnconfigure(0, weight=0, minsize=80)
            fila.grid_columnconfigure(1, weight=0, minsize=140)
            fila.grid_columnconfigure(2, weight=1)
            fila.grid_columnconfigure(3, weight=0, minsize=80)
            fila.grid_columnconfigure(4, weight=0, minsize=110)
            fila.grid_columnconfigure(5, weight=0, minsize=110)
            fila.grid_columnconfigure(6, weight=0, minsize=90)
            
            # Datos de texto: Alineados a la izquierda ("w") igual que sus títulos
            ctk.CTkLabel(fila, text=str(cod_int), font=("Roboto", 12)).grid(row=0, column=0, padx=5, sticky="w")
            ctk.CTkLabel(fila, text=str(cod_barras), font=("Roboto", 11), text_color="#bdc3c7").grid(row=0, column=1, padx=5, sticky="w")
            ctk.CTkLabel(fila, text=str(nombre), font=("Roboto", 12), anchor="w").grid(row=0, column=2, padx=5, sticky="w")
            
            # Datos numéricos: CENTRADOS (Sin sticky, para que sigan el eje del título perfectamente)
            color_s = "#e74c3c" if int(stock) <= 5 else "white"
            ctk.CTkLabel(fila, text=str(stock), text_color=color_s, font=("Roboto", 12, "bold")).grid(row=0, column=3, padx=5)
            
            ctk.CTkLabel(fila, text=f"${float(precio_costo):,.2f}", text_color="#95a5a6", font=("Roboto", 12, "bold")).grid(row=0, column=4, padx=5)
            ctk.CTkLabel(fila, text=f"${float(precio_venta):,.2f}", text_color="#2ecc71", font=("Roboto", 12, "bold")).grid(row=0, column=5, padx=5)
            
            # Bloque de botones compacto al final de la fila
            frame_botones = ctk.CTkFrame(fila, fg_color="transparent")
            frame_botones.grid(row=0, column=6, sticky="e", padx=5)

            btn_mas = ctk.CTkButton(frame_botones, text="➕", width=35, height=26, fg_color="#3b8ed0", hover_color="#216ba5",
                                    command=lambda id_p=id_p, nom_p=nombre: self.abrir_dialogo_reposicion(id_p, nom_p))
            btn_mas.pack(side="left", padx=2)
            
            btn_borrar = ctk.CTkButton(frame_botones, text="🗑", width=35, height=26, fg_color="#c0392b", hover_color="#a93226",
                                       command=lambda id_p=id_p, nom_p=nombre: self.confirmar_eliminacion(id_p, nom_p))
            btn_borrar.pack(side="left", padx=2)
            
            
    def confirmar_eliminacion(self, id_producto, nombre_producto):
        def on_si():
            if database.eliminar_producto(id_producto):
                self.mostrar_alerta("Eliminado", "Producto borrado del sistema.", "advertencia")
                self.mostrar_inventario()

        self.mostrar_confirmacion("CONFIRMAR ELIMINACIÓN", f"¿Estás seguro de eliminar '{nombre_producto}'?", callback_confirmar=on_si)

    # =========================================================
    # --- FORMULARIO CON CAMPOS SEPARADOS (CÓDIGO INTERNO Y DE BARRAS) ---
    # =========================================================
    def mostrar_formulario(self):
        self.limpiar_cuerpo()
        ctk.CTkLabel(self.cuerpo, text="Registrar Nuevo Producto", font=("Roboto", 24, "bold")).pack(pady=20)
        
        container = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        container.pack(pady=10)

        # Campo de Código del Sistema tradicional (Ej: 01)
        self.entry_codigo = ctk.CTkEntry(container, placeholder_text="Código Interno de Sistema", width=300)
        self.entry_codigo.pack(pady=6)

        # 🚀 CAMPO EXCLUSIVO PARA EL CÓDIGO DE BARRAS DEL LECTOR (Ej: 779...)
        self.entry_barras = ctk.CTkEntry(container, placeholder_text="Código de Barras (Escanear aquí con lector)", width=300)
        self.entry_barras.pack(pady=6)
        
        self.entry_nombre = ctk.CTkEntry(container, placeholder_text="Nombre del Producto", width=300)
        self.entry_nombre.pack(pady=6)
        
        # NUEVO CAMPO PROVEEDOR
        self.entry_proveedor = ctk.CTkEntry(container, placeholder_text="Proveedor / Marca", width=300)
        self.entry_proveedor.pack(pady=6)
        
        self.entry_stock = ctk.CTkEntry(container, placeholder_text="Stock Inicial", width=300)
        self.entry_stock.pack(pady=6)
        self.entry_costo = ctk.CTkEntry(container, placeholder_text="Precio de Costo ($)", width=300)
        self.entry_costo.pack(pady=6)
        self.entry_precio = ctk.CTkEntry(container, placeholder_text="Precio de Venta ($)", width=300)
        self.entry_precio.pack(pady=6)
        
        # ─── FECHA DE VENCIMIENTO MEtIDA ADENTRO DE 'container' ───
        ctk.CTkLabel(container, text="Fecha de Vencimiento (Opcional - AAAA-MM-DD):", 
                     font=("Roboto", 12), text_color="#f1c40f").pack(pady=(10, 2), anchor="w")
        
        self.entry_vencimiento_alta = ctk.CTkEntry(container, 
                                                   placeholder_text="Ej: 2026-10-15 (Dejar vacío si no vence)", 
                                                   width=300)
        self.entry_vencimiento_alta.pack(pady=6)
        
        # El botón de guardar va abajo de todo para cerrar el formulario
        ctk.CTkButton(self.cuerpo, text="Guardar Producto", fg_color="#27ae60", hover_color="#219150", 
                      command=self.guardar_datos, width=200, height=40).pack(pady=20)

    def guardar_datos(self):
        cod_interno = self.entry_codigo.get().strip()
        cod_barras = self.entry_barras.get().strip() # 🚀 CAPTURAMOS LA ENTRADA INDEPENDIENTE
        nom = self.entry_nombre.get().strip()
        prov = self.entry_proveedor.get().strip() or "General"
        stk = self.entry_stock.get().strip()
        cos = self.entry_costo.get().strip()
        pre = self.entry_precio.get().strip()
        
        fecha_venc = self.entry_vencimiento_alta.get().strip()
        
        if not cod_interno or not cod_barras or not nom or not stk or not cos or not pre:
            self.mostrar_alerta("Atención", "Todos los campos (excepto vencimiento) son obligatorios.", "advertencia")
            return

        try:
            stock = int(stk)
            costo = float(cos)
            precio = float(pre)
        except ValueError:
            self.mostrar_alerta("Error", "Stock debe ser entero. Costo y Precio deben ser números.", "error")
            return

        if fecha_venc:
            partes = fecha_venc.split("-")
            if len(partes) != 3 or len(partes[0]) != 4 or len(partes[1]) != 2 or len(partes[2]) != 2:
                self.mostrar_alerta("Error", "Formato de fecha incorrecto. Usar: AAAA-MM-DD (Ej: 2026-10-15)", "error")
                return

        # ENVIAMOS A BASE DE DATOS LOS DOS PARÁMETROS SEPARADOS DE FORMA QUIRÚRGICA
        if database.agregar_producto(cod_interno, cod_barras, nom, stock, precio, costo, prov, fecha_venc):
            self.mostrar_alerta("Éxito", "Producto registrado correctamente con su lote inicial.", "exito")
            
            self.entry_codigo.delete(0, 'end')
            self.entry_barras.delete(0, 'end') # 🚀 LIMPIAMOS EL CAMPO NUEVO
            self.entry_nombre.delete(0, 'end')
            self.entry_proveedor.delete(0, 'end')
            self.entry_stock.delete(0, 'end')
            self.entry_costo.delete(0, 'end')
            self.entry_precio.delete(0, 'end')
            self.entry_vencimiento_alta.delete(0, 'end')
            
            self.mostrar_inventario()
        else:
            self.mostrar_alerta("Error", "No se pudo registrar el producto. ¿El código interno o el código de barras ya existen?", "error")

    # --- PUNTO DE VENTA (ACTUALIZADO CON SWITCH DE ARCA Y CLIENTES) ---
    def mostrar_venta(self):
        self.limpiar_cuerpo()
        self.carrito = [] 
        
        ctk.CTkLabel(self.cuerpo, text="Punto de Venta", font=("Roboto", 28, "bold")).pack(pady=20)

        frame_inputs = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        frame_inputs.pack(pady=5)

        self.entry_cod_venta = ctk.CTkEntry(frame_inputs, placeholder_text="Código o Nombre del producto", width=280)
        self.entry_cod_venta.pack(side="left", padx=5)
        
        # --- EVENTOS PARA EL BUSCADOR PREDICTIVO Y LECTOR ---
        self.entry_cod_venta.bind("<KeyRelease>", self.on_key_release_buscador)
        self.entry_cod_venta.bind("<FocusOut>", lambda e: self.cuerpo.after(200, self.cerrar_sugerencias))
        self.entry_cod_venta.bind("<Return>", lambda event: self.agregar_al_carrito())
        
        self.lista_sugerencias = None
        self.productos_encontrados = []
        
        self.entry_cant_venta = ctk.CTkEntry(frame_inputs, placeholder_text="Cant", width=80)
        self.entry_cant_venta.insert(0, "1")
        self.entry_cant_venta.pack(side="left", padx=5)

        btn_add = ctk.CTkButton(self.cuerpo, text="+ Añadir al Carrito", font=("Roboto", 13, "bold"), width=200, height=35, command=self.agregar_al_carrito)
        btn_add.pack(pady=10)

        # --- SECCIÓN DE PAGO Y FACTURACIÓN ---
        frame_pago = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        frame_pago.pack(pady=5)
        
        ctk.CTkLabel(frame_pago, text="Método de Pago: ", font=("Roboto", 13)).pack(side="left", padx=5)
        self.combo_pago = ctk.CTkOptionMenu(frame_pago, values=["Efectivo", "Tarjeta", "Transferencia"], width=150)
        self.combo_pago.pack(side="left", padx=5)

        # ─── SWITCH DE EMISIÓN FISCAL ARCA ───
        config_comercio = database.obtener_configuracion_comercio()
        facturacion_disponible = config_comercio and config_comercio.get("facturacion_activa") in [1, 0]

        self.switch_arca_var = ctk.StringVar(value="off")
        self.switch_arca = ctk.CTkSwitch(
            frame_pago, 
            text="🧾 Emitir Factura Fiscal ARCA", 
            variable=self.switch_arca_var, 
            onvalue="on", 
            offvalue="off",
            command=self.toggle_campos_cliente
        )
        self.switch_arca.pack(side="left", padx=15)
        if not facturacion_disponible:
            self.switch_arca.configure(state="disabled", text="🧾 ARCA (No Vinculado)")

        # ─── CAMPOS DE TEXTO PARA IDENTIFICAR AL CLIENTE ───
        self.frame_cliente_arca = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        
        self.entry_cuit_cliente = ctk.CTkEntry(self.frame_cliente_arca, placeholder_text="DNI / CUIT Cliente (Opcional)", width=200)
        self.entry_cuit_cliente.pack(side="left", padx=5)
        
        self.combo_tipo_comprobante = ctk.CTkOptionMenu(self.frame_cliente_arca, values=["Factura C", "Factura B", "Factura A"], width=120)
        self.combo_tipo_comprobante.pack(side="left", padx=5)

        # El cuadro grande de texto del carrito
        self.txt_carrito = ctk.CTkTextbox(self.cuerpo, width=650, height=200, font=("Courier New", 12), fg_color="#2c3e50")
        self.txt_carrito.pack(pady=10)

        self.btn_finalizar = ctk.CTkButton(self.cuerpo, text="✅ Finalizar y Cobrar", 
                                            fg_color="#2ecc71", hover_color="#27ae60", 
                                            text_color="black", font=("Roboto", 14, "bold"),
                                            command=self.solicitar_confirmacion_cobro)
        self.btn_finalizar.pack(pady=10)

    def escanear_codigo_barras(self, event):
        codigo = self.entry_cod_venta.get().strip()
        if not codigo:
            return
            
        self.cerrar_sugerencias()
        producto = database.obtener_producto_por_codigo(codigo)
        
        if producto:
            try:
                cantidad_a_sumar = int(self.entry_cant_venta.get().strip())
            except ValueError:
                cantidad_a_sumar = 1
                
            item_carrito = {
                'id': producto['id'],
                'nombre': producto['nombre'],
                'precio': producto['precio_venta'],
                'amount': cantidad_a_sumar
            }
            
            encontrado = False
            for item in self.carrito:
                if item['id'] == producto['id']:
                    item['cantidad'] += cantidad_a_sumar
                    encontrado = True
                    break
            
            if not encontrado:
                self.carrito.append(item_carrito)
                
            self.actualizar_vista_carrito() 
        else:
            self.mostrar_alerta("Producto No Encontrado", f"El código de barras '{codigo}' no pertenece a ningún producto registrado.", "advertencia")
            
        self.entry_cod_venta.delete(0, 'end')
        self.entry_cant_venta.delete(0, 'end')
        self.entry_cant_venta.insert(0, "1")
        self.entry_cod_venta.focus()

    def actualizar_vista_carrito(self):
        self.txt_carrito.delete("1.0", "end")
        for item in self.carrito:
            subtotal = item['cantidad'] * item['precio']
            self.txt_carrito.insert("end", f"• {item['cantidad']}x {item['nombre']:<18} | Subtotal: ${subtotal:>6,.2f}\n")

    def toggle_campos_cliente(self):
        if self.switch_arca_var.get() == "on":
            self.frame_cliente_arca.pack(pady=5, before=self.txt_carrito)
        else:
            self.frame_cliente_arca.pack_forget()

    def agregar_al_carrito(self):
        if hasattr(self, 'cerrar_sugerencias'):
            self.cerrar_sugerencias()

        cod = self.entry_cod_venta.get().strip()
        cant_str = self.entry_cant_venta.get().strip()
        
        if not cod or not cant_str:
            self.mostrar_alerta("Atención", "Ingresa código y cantidad.", "advertencia")
            return

        try:
            cant = int(cant_str)
            producto = database.buscar_productos(cod)

            if producto:
                p = producto[0]
                if p[3] >= cant:
                    item = {"id": p[0], "nombre": p[2], "cantidad": cant, "precio": p[4]}
                    self.carrito.append(item)
                    subtotal = cant * p[4]
                    self.txt_carrito.insert("end", f"• {cant}x {p[2]:<18} | Subtotal: ${subtotal:>6,.2f}\n")
                    self.entry_cod_venta.delete(0, 'end')
                    
                    self.entry_cant_venta.delete(0, 'end')
                    self.entry_cant_venta.insert(0, "1")
                    self.entry_cod_venta.focus()
                else:
                    self.mostrar_alerta("Stock Insuficiente", f"Solo quedan {p[3]} unidades.", "error")
            else:
                self.mostrar_alerta("No Encontrado", "El código o término no existe.", "error")
        except ValueError:
            self.mostrar_alerta("Error", "La cantidad debe ser un número válido.", "error")

    def solicitar_confirmacion_cobro(self):
        if not self.carrito:
            self.mostrar_alerta("Carrito Vacío", "No hay productos para vender.", "advertencia")
            return

        total_venta = sum(item['cantidad'] * item['precio'] for item in self.carrito)
        mensaje_cobro = f"Total: ${total_venta:,.2f}\n¿Confirmar pago del cliente?"
        self.mostrar_confirmacion("CONFIRMAR COBRO", mensaje_cobro, callback_confirmar=self.procesar_venta_final)

    def procesar_venta_final(self):
        import facturacion_arca  
        
        exito = True
        metodo = self.combo_pago.get()
        total_venta = sum(item['cantidad'] * item['precio'] for item in self.carrito)
        
        cae_obtenido = None
        vencimiento_cae = None
        num_factura_legal = None
        es_fiscal = self.switch_arca_var.get() == "on"

        if es_fiscal:
            cuit_o_dni_comprador = self.entry_cuit_cliente.get().strip()
            tipo_comprobante_texto = self.combo_tipo_comprobante.get()
            
            if total_venta >= 90000 and not cuit_o_dni_comprador:
                self.mostrar_alerta("Identificación Requerida", "ARCA exige el DNI/CUIT del comprador para montos mayores o iguales a $90.000.", "advertencia")
                return

            self.mostrar_alerta("Conectando ARCA", "Solicitando CAE de forma legal a los servidores fiscales... Aguarde un instante.", "advertencia")
            
            resultado_arca = facturacion_arca.emitir_factura_electronica(
                monto_total=total_venta, 
                tipo_cbte=tipo_comprobante_texto, 
                doc_cliente=cuit_o_dni_comprador if cuit_o_dni_comprador else "0"
            )
            
            if resultado_arca and resultado_arca.get("cae"):
                cae_obtenido = resultado_arca["cae"]
                vencimiento_cae = resultado_arca["vencimiento"]
                num_factura_legal = resultado_arca["num_comprobante"]
            else:
                self.mostrar_alerta("Operación Rehusada por ARCA", f"No se pudo emitir el comprobante fiscal. Motivo:\n{resultado_arca.get('error', 'Error Desconocido')}\n\nLa venta local NO ha sido procesada.", "error")
                return 

        productos_vendidos = list(self.carrito)
        
        for item in self.carrito:
            if database.registrar_venta(item['id'], item['cantidad'], item['precio'], metodo, self.usuario_activo):
                database.descontar_stock_vencimientos_fifo(item['id'], item['cantidad'])
            else:
                exito = False
        
        if exito:
            id_ticket_simulado = num_factura_legal if num_factura_legal else int(datetime.datetime.now().timestamp())
            
            ruta_pdf = self.generar_ticket_pdf(
                id_ticket_simulado, 
                productos_vendidos, 
                total_venta, 
                metodo,
                cae=cae_obtenido,
                cae_vto=vencimiento_cae,
                tipo_factura=self.combo_tipo_comprobante.get() if es_fiscal else "X"
            )
            
            if ruta_pdf and os.path.exists(ruta_pdf):
                self.abrir_ventana_post_venta(ruta_pdf, productos_vendidos, total_venta, id_ticket_simulado)
            else:
                self.mostrar_alerta("Venta Registrada", "La venta se cobró correctamente, pero hubo un detalle interno al estructurar el archivo PDF del ticket.", "advertencia")
            
            self.carrito.clear()
            if hasattr(self, 'txt_carrito'):
                self.txt_carrito.delete("1.0", "end")
            
            self.entry_cuit_cliente.delete(0, 'end')
            self.switch_arca.deselect()
            self.frame_cliente_arca.pack_forget()

            if self.rol_activo == "Administrador":
                self.mostrar_dashboard()
            else:
                self.mostrar_venta()
        else:
            self.mostrar_alerta("Error", "Hubo un problema en la base de datos al guardar los artículos.", "error")
    
    def abrir_ventana_post_venta(self, ruta_pdf, productos, total, nro_ticket):
        import urllib.parse
        import webbrowser

        ventana_ticket = ctk.CTkToplevel(self)
        ventana_ticket.title("Venta Procesada Exitosamente")
        ventana_ticket.geometry("460x560")
        ventana_ticket.resizable(False, False)
        ventana_ticket.grab_set()  
        ventana_ticket.lift()

        ctk.CTkLabel(ventana_ticket, text="🎉 ¡Venta Registrada!", font=("Roboto", 20, "bold"), text_color="#2ecc71").pack(pady=15)
        
        frame_preview = ctk.CTkFrame(ventana_ticket, width=400, height=260, fg_color="#2c3e50")
        frame_preview.pack(pady=10, padx=20, fill="both", expand=True)

        txt_preview = ctk.CTkTextbox(frame_preview, font=("Courier New", 11), fg_color="#1a252f", text_color="#ecf0f1")
        txt_preview.pack(fill="both", expand=True, padx=10, pady=10)
        
        preview_text = f"COMPROBANTE N°: {nro_ticket}\n"
        preview_text += f"FECHA: {datetime.datetime.now().strftime('%d/%m/%Y %H:%M')}\n"
        preview_text += "----------------------------------------\n"
        for p in productos:
            preview_text += f"{p['cantidad']}x {p['nombre'][:18]:<18} ${p['cantidad']*p['precio']:>8,.2f}\n"
        preview_text += "----------------------------------------\n"
        preview_text += f"TOTAL COBRADO: ${total:,.2f}\n"
        
        txt_preview.insert("1.0", preview_text)
        txt_preview.configure(state="disabled")

        def accion_imprimir():
            try:
                if os.name == 'nt':  
                    os.startfile(ruta_pdf, "print")
                    messagebox.showinfo("Impresora", "Enviando comando de impresión a la ticketera...", parent=ventana_ticket)
                else:  
                    os.system(f"lpr '{ruta_pdf}'")
            except Exception as e:
                messagebox.showerror("Error de Impresión", f"Fallo al conectar con la impresora predeterminada:\n{e}", parent=ventana_ticket)

        def accion_guardar_como():
            ruta_destino = filedialog.asksaveasfilename(
                initialfile=f"Ticket_{nro_ticket}.pdf",
                defaultextension=".pdf",
                filetypes=[("Archivos PDF", "*.pdf")],
                title="Elegí dónde guardar el ticket"
            )
            if ruta_destino:
                try:
                    shutil.copy(ruta_pdf, ruta_destino)
                    messagebox.showinfo("Guardado con éxito", "El archivo PDF fue guardado en la ubicación elegida.", parent=ventana_ticket)
                except Exception as e:
                    messagebox.showerror("Error", f"No se pudo guardar el archivo:\n{e}", parent=ventana_ticket)

        def accion_whatsapp():
            texto_wsp = "¡Hola! Te dejamos el resumen de tu compra en *STOCK MASTER*:\n\n"
            texto_wsp += f"*Comprobante N°:* {nro_ticket}\n"
            for p in productos:
                texto_wsp += f"• {p['cantidad']}x {p['nombre']} (${p['precio']:,.2f})\n"
            texto_wsp += f"\n*Total abonado:* ${total:,.2f}\n\n¡Muchas gracias por elegirnos! 😊"
            
            texto_codificado = urllib.parse.quote(texto_wsp)
            url_wsp = f"https://web.whatsapp.com/send?text={texto_codificado}"
            webbrowser.open(url_wsp)

        frame_botones = ctk.CTkFrame(ventana_ticket, fg_color="transparent")
        frame_botones.pack(pady=15, padx=20, fill="x")

        btn_imprimir = ctk.CTkButton(frame_botones, text="🖨️ Imprimir", fg_color="#3498db", hover_color="#2980b9", text_color="white", font=("Roboto", 12, "bold"), command=accion_imprimir)
        btn_imprimir.pack(side="left", padx=5, expand=True, fill="x")

        btn_wsp = ctk.CTkButton(frame_botones, text="📱 WhatsApp", fg_color="#2ecc71", hover_color="#27ae60", text_color="black", font=("Roboto", 12, "bold"), command=accion_whatsapp)
        btn_wsp.pack(side="left", padx=5, expand=True, fill="x")

        btn_guardar = ctk.CTkButton(frame_botones, text="💾 Guardar Como", fg_color="#e67e22", hover_color="#d35400", text_color="white", font=("Roboto", 12, "bold"), command=accion_guardar_como)
        btn_guardar.pack(side="left", padx=5, expand=True, fill="x")

        ctk.CTkButton(ventana_ticket, text="Nueva Venta ➔", fg_color="#95a5a6", hover_color="#7f8c8d", text_color="white", command=ventana_ticket.destroy).pack(pady=10)

    # --- HISTORIAL ---
    def mostrar_historial(self):
        self.limpiar_cuerpo()
        hoy = datetime.date.today().strftime("%Y-%m-%d")

        ctk.CTkLabel(self.cuerpo, text="Historial de Ventas", font=("Roboto", 24, "bold")).pack(pady=10)

        frame_filtros = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        frame_filtros.pack(pady=10)

        self.entry_desde = ctk.CTkEntry(frame_filtros, placeholder_text="Desde", width=120)
        self.entry_desde.pack(side="left", padx=5)
        self.entry_desde.insert(0, hoy)

        self.entry_hasta = ctk.CTkEntry(frame_filtros, placeholder_text="Hasta", width=120)
        self.entry_hasta.pack(side="left", padx=5)
        self.entry_hasta.insert(0, hoy)

        btn_filtrar = ctk.CTkButton(frame_filtros, text="🔍 Filtrar", width=80, command=self.aplicar_filtro_ventas)
        btn_filtrar.pack(side="left", padx=5)
        
        btn_todo = ctk.CTkButton(frame_filtros, text="🔄 Ver Todo", width=80, fg_color="#7f8c8d", command=self.ver_todo_historial)
        btn_todo.pack(side="left", padx=5)

        # ─── RESTRICCIÓN RADICAL PARA CAJEROS ───
        if self.usuario_activo.lower() != "admin":
            self.entry_desde.configure(state="disabled")
            self.entry_hasta.configure(state="disabled")
            btn_filtrar.configure(state="disabled")
            btn_todo.configure(state="disabled")

        self.frame_ventas = ctk.CTkScrollableFrame(self.cuerpo, width=850, height=400)
        self.frame_ventas.pack(padx=20, pady=10, fill="both", expand=True)

        ventas = database.obtener_historial_ventas(hoy, hoy)
        self.actualizar_tabla_ventas(ventas)

    def aplicar_filtro_ventas(self):
        desde = self.entry_desde.get().strip()
        hasta = self.entry_hasta.get().strip()
        ventas = database.obtener_historial_ventas(desde, hasta)
        self.actualizar_tabla_ventas(ventas)

    def ver_todo_historial(self):
        self.entry_desde.delete(0, "end")
        self.entry_hasta.delete(0, "end")
        ventas = database.obtener_historial_ventas()
        self.actualizar_tabla_ventas(ventas)

    def actualizar_tabla_ventas(self, ventas):
        for widget in self.frame_ventas.winfo_children():
            widget.destroy()

        frame_cabecera = ctk.CTkFrame(self.frame_ventas, fg_color="#1a1a1a", height=35)
        frame_cabecera.pack(fill="x", pady=(0, 5), padx=5)
        frame_cabecera.pack_propagate(False)

        ctk.CTkLabel(frame_cabecera, text="FECHA Y HORA", font=("Roboto", 12, "bold"), text_color="gray").pack(side="left", padx=20, expand=True)
        ctk.CTkLabel(frame_cabecera, text="PRODUCTO", font=("Roboto", 12, "bold"), text_color="gray").pack(side="left", padx=20, expand=True)
        ctk.CTkLabel(frame_cabecera, text="CANT.", font=("Roboto", 12, "bold"), text_color="gray").pack(side="left", padx=20, expand=True)
        ctk.CTkLabel(frame_cabecera, text="TOTAL", font=("Roboto", 12, "bold"), text_color="gray").pack(side="left", padx=20, expand=True)
        ctk.CTkLabel(frame_cabecera, text="USUARIO", font=("Roboto", 12, "bold"), text_color="gray").pack(side="left", padx=20, expand=True)

        if not ventas:
            ctk.CTkLabel(self.frame_ventas, text="No se registraron ventas en este período.", font=("Roboto", 14, "italic")).pack(pady=40)
            return

        for idx, fila in enumerate(ventas):
            fecha_hora = fila[0]
            producto = fila[1]
            cantidad = fila[2]
            total = f"${fila[3]:,.2f}"
            usuario = fila[5]

            color_fondo = "#242424" if idx % 2 == 0 else "#2c2c2c"
            
            frame_fila = ctk.CTkFrame(self.frame_ventas, fg_color=color_fondo, height=40, corner_radius=6)
            frame_fila.pack(fill="x", pady=2, padx=5)
            frame_fila.pack_propagate(False)

            ctk.CTkLabel(frame_fila, text=fecha_hora, font=("Roboto", 13)).pack(side="left", padx=20, expand=True)
            ctk.CTkLabel(frame_fila, text=producto, font=("Roboto", 13), anchor="w").pack(side="left", padx=20, expand=True)
            ctk.CTkLabel(frame_fila, text=str(cantidad), font=("Roboto", 13, "bold")).pack(side="left", padx=20, expand=True)
            ctk.CTkLabel(frame_fila, text=total, font=("Roboto", 13, "bold"), text_color="#2ecc71").pack(side="left", padx=20, expand=True)
            ctk.CTkLabel(frame_fila, text=usuario, font=("Roboto", 13), text_color="#3498db").pack(side="left", padx=20, expand=True)

    # --- CIERRE Y EXCEL ---
    def cierre_caja(self):
        DialogoConfirmacion(
            master=self,
            titulo="Confirmar Cierre de Caja",
            mensaje="¿Deseas cerrar la caja de hoy? Esto registrará de forma definitiva los montos actuales.",
            callback_confirmar=self.procesar_y_registrar_cierre
        )

    def procesar_y_registrar_cierre(self):
        ef_total, tj_total, tr_total = database.obtener_totales_metodos_hoy() 
        neto_total = ef_total + tj_total + tr_total
        database.registrar_cierre_caja(ef_total, tj_total, tr_total, neto_total, self.usuario_activo)
        self.mostrar_reporte_cierre_exitoso(ef_total, tj_total, tr_total, neto_total)

    def mostrar_reporte_cierre_exitoso(self, ef_total, tj_total, tr_total, neto_total):
        dialogo = ctk.CTkToplevel(self)
        dialogo.title("Cierre de Caja de Hoy")
        dialogo.configure(fg_color="#2c3e50")
        dialogo.wm_attributes("-topmost", True)
        dialogo.overrideredirect(True) 

        dialogo.withdraw()
        dialogo.update_idletasks()

        ctk.CTkLabel(dialogo, text="CIERRE DE CAJA GUARDADO", font=("Roboto", 15, "bold"), text_color="#2ecc71").pack(pady=(20, 15))
        
        frame_datos = ctk.CTkFrame(dialogo, fg_color="transparent")
        frame_datos.pack(pady=10, padx=30)

        ctk.CTkLabel(frame_datos, text=f"Efectivo en Caja:  ${ef_total:,.2f}", font=("Roboto", 13)).pack(anchor="w", pady=2)
        ctk.CTkLabel(frame_datos, text=f"Ventas con Tarjeta: ${tj_total:,.2f}", font=("Roboto", 13)).pack(anchor="w", pady=2)
        ctk.CTkLabel(frame_datos, text=f"Transferencias:    ${tr_total:,.2f}", font=("Roboto", 13)).pack(anchor="w", pady=2)
        ctk.CTkLabel(frame_datos, text="------------------------------------------", text_color="gray").pack(anchor="w")
        ctk.CTkLabel(frame_datos, text=f"TOTAL RECAUDADO:  ${neto_total:,.2f}", font=("Roboto", 14, "bold")).pack(anchor="w", pady=5)

        btn_salir = ctk.CTkButton(dialogo, text="Entendido", width=140, height=35,
                                  fg_color="#3b8ed0", hover_color="#216ba5", font=("Roboto", 12, "bold"),
                                  command=dialogo.destroy)
        btn_salir.pack(pady=(20, 20))

        self.after(100, lambda: self.desplegar_dialogo_seguro_con_alto(dialogo, 360, 330))

    def desplegar_dialogo_seguro_con_alto(self, dialogo, ancho, alto):
        try:
            x = self.winfo_x() + (self.winfo_width() // 2) - (ancho // 2)
            y = self.winfo_y() + (self.winfo_height() // 2) - (alto // 2)
            dialogo.geometry(f"{ancho}x{alto}+{x}+{y}")
            dialogo.deiconify()
        except:
            pass

    def accion_exportar(self):
        if database.exportar_a_excel():
            self.mostrar_alerta("Excel Exportado", "Archivo 'Reporte_Inventario.xlsx' creado.", "exito")

    # --- REABASTECIMIENTO ---
    def mostrar_reabastecimiento(self):
        self.limpiar_cuerpo()
        
        ctk.CTkLabel(self.cuerpo, text="Módulo de Reabastecimiento Inteligente", font=("Roboto", 24, "bold")).pack(pady=10)
        ctk.CTkLabel(self.cuerpo, text="Lista automatizada de productos con stock crítico (5 unidades o menos):", font=("Roboto", 13), text_color="gray").pack(pady=(0, 15))

        frame_lista = ctk.CTkScrollableFrame(self.cuerpo, width=850, height=420)
        frame_lista.pack(padx=20, pady=10, fill="both", expand=True)

        productos_criticos = database.obtener_productos_criticos()

        if not productos_criticos:
            ctk.CTkLabel(frame_lista, text="✅ ¡Excelente! No hay productos con stock crítico actualmente.", font=("Roboto", 16, "bold"), text_color="#2ecc71").pack(pady=50)
            return

        proveedor_actual = None
        
        for prov, cod, nom, stk, costo in productos_criticos:
            if prov != proveedor_actual:
                proveedor_actual = prov
                lbl_prov = ctk.CTkLabel(frame_lista, text=f"📦 PROVEEDOR: {proveedor_actual.upper()}", font=("Roboto", 14, "bold"), text_color="#e67e22")
                lbl_prov.pack(anchor="w", pady=(20, 5), padx=10)
                
                header = ctk.CTkFrame(frame_lista, fg_color="transparent")
                header.pack(fill="x", padx=10)
                ctk.CTkLabel(header, text="CÓDIGO", font=("Roboto", 10, "bold"), width=120, anchor="w").pack(side="left")
                ctk.CTkLabel(header, text="PRODUCTO", font=("Roboto", 10, "bold"), width=250, anchor="w").pack(side="left")
                ctk.CTkLabel(header, text="STOCK ACTUAL", font=("Roboto", 10, "bold"), width=100).pack(side="left")
                ctk.CTkLabel(header, text="ÚLTIMO COSTO", font=("Roboto", 10, "bold"), width=120).pack(side="left")

            fila = ctk.CTkFrame(frame_lista, fg_color="#2c3e50")
            fila.pack(fill="x", pady=2, padx=10)
            
            ctk.CTkLabel(fila, text=cod, width=120, anchor="w").pack(side="left", padx=5)
            ctk.CTkLabel(fila, text=nom, width=250, anchor="w").pack(side="left")
            
            color_stock = "#e74c3c" if stk == 0 else "#f39c12"
            ctk.CTkLabel(fila, text=f"{stk} unidades", width=100, text_color=color_stock, font=("Roboto", 12, "bold")).pack(side="left")
            ctk.CTkLabel(fila, text=f"${costo:,.2f}", width=120, text_color="#2ecc71").pack(side="left")

    def generar_ticket_pdf(self, nro_ticket=None, productos_ticket=None, total_ticket=0, metodo_pago="Efectivo", cae=None, cae_vto=None, tipo_factura="X", **kwargs):
        try:
            if not os.path.exists("tickets"):
                os.makedirs("tickets")
                
            nombre_archivo = f"tickets/ticket_{nro_ticket}_{datetime.datetime.now().strftime('%H%M%S')}.pdf"
            
            ancho_ticket = 80 * mm
            alto_estimado = (110 + (len(productos_ticket) * 15)) * mm
            
            if cae:
                alto_estimado += 40 * mm
            
            doc = SimpleDocTemplate(
                nombre_archivo, 
                pagesize=(ancho_ticket, alto_estimado),
                rightMargin=4*mm, leftMargin=4*mm, topMargin=5*mm, bottomMargin=5*mm
            )
            
            styles = getSampleStyleSheet()
            
            style_centro = ParagraphStyle('Centro', parent=styles['Normal'], alignment=1, fontSize=9, leading=11, textColor=colors.black)
            style_negrita = ParagraphStyle('Negrita', parent=style_centro, fontName='Helvetica-Bold', fontSize=10)
            style_izq = ParagraphStyle('Izq', parent=styles['Normal'], alignment=0, fontSize=8, leading=10, textColor=colors.black)
            style_der = ParagraphStyle('Der', parent=styles['Normal'], alignment=2, fontSize=8, leading=10, textColor=colors.black)
            
            style_fiscal = ParagraphStyle('Fiscal', parent=styles['Normal'], alignment=0, fontSize=7, leading=9, fontName='Helvetica', textColor=colors.black)
            style_fiscal_bold = ParagraphStyle('FiscalBold', parent=style_fiscal, fontName='Helvetica-Bold')

            historia = []
            
            historia.append(Paragraph("<b>*** STOCK MASTER APP ***</b>", style_negrita))
            historia.append(Paragraph("Rio Cuarto, Cordoba", style_centro))
            historia.append(Paragraph(f"Fecha: {datetime.datetime.now().strftime('%d/%m/%Y %H:%M')}", style_centro))
            
            if cae:
                historia.append(Spacer(1, 2*mm))
                letra = tipo_factura[-1] if tipo_factura else "C"
                historia.append(Paragraph(f"<b>COMPROBANTE CLASE '{letra}'</b>", style_negrita))
                historia.append(Paragraph(f"N° {nro_ticket}", style_centro))
            else:
                historia.append(Paragraph("DOCUMENTO NO VÁLIDO COMO FACTURA", style_centro))
                
            historia.append(Paragraph("--------------------------------------------------", style_centro))
            
            tabla_datos = [[Paragraph("<b>Cant - Detalle</b>", style_izq), Paragraph("<b>Total</b>", style_der)]]
            
            for item in productos_ticket:
                detalle = f"{str(item['cantidad'])}x {str(item['nombre'])}"
                subtotal = f"${(float(item['cantidad']) * float(item['precio'])):,.2f}"
                tabla_datos.append([Paragraph(detalle, style_izq), Paragraph(subtotal, style_der)])
                
            t = Table(tabla_datos, colWidths=[52*mm, 20*mm])
            t.setStyle(TableStyle([
                ('VALIGN', (0,0), (-1,-1), 'TOP'),
                ('BOTTOMPADDING', (0,0), (-1,-1), 2),
                ('TOPPADDING', (0,0), (-1,-1), 2),
            ]))
            historia.append(t)
            
            historia.append(Paragraph("--------------------------------------------------", style_centro))
            historia.append(Spacer(1, 2*mm))
            
            tabla_totales = [
                [Paragraph("<b>TOTAL:</b>", style_izq), Paragraph(f"<b>${float(total_ticket):,.2f}</b>", style_der)],
                [Paragraph("Pago con:", style_izq), Paragraph(str(metodo_pago), style_der)]
            ]
            t_tot = Table(tabla_totales, colWidths=[40*mm, 32*mm])
            historia.append(t_tot)
            
            if cae:
                historia.append(Spacer(1, 4*mm))
                historia.append(Paragraph("--------------------------------------------------", style_centro))
                
                f_vto = f"{cae_vto[6:8]}/{cae_vto[4:6]}/{cae_vto[0:4]}" if cae_vto and len(cae_vto) == 8 else str(cae_vto)
                
                tabla_fiscal = [
                    [Paragraph("<b>Comprobante Autorizado por ARCA</b>", style_fiscal_bold)],
                    [Paragraph(f"<b>CAE N°:</b> {cae}", style_fiscal)],
                    [Paragraph(f"<b>Vto. CAE:</b> {f_vto}", style_fiscal)]
                ]
                
                t_fisc = Table(tabla_fiscal, colWidths=[72*mm])
                t_fisc.setStyle(TableStyle([
                    ('BOX', (0,0), (-1,-1), 0.5, colors.black), 
                    ('TOPPADDING', (0,0), (-1,-1), 4),
                    ('BOTTOMPADDING', (0,0), (-1,-1), 4),
                    ('LEFTPADDING', (0,0), (-1,-1), 6),
                    ('RIGHTPADDING', (0,0), (-1,-1), 6),
                ]))
                historia.append(t_fisc)
            
            historia.append(Spacer(1, 5*mm))
            historia.append(Paragraph("Gracias por su compra!", style_centro))
            
            doc.build(historia)
            return nombre_archivo

        except Exception as e:
            print(f"Error crítico construyendo el PDF: {e}")
            return None

    def abrir_dialogo_reposicion(self, id_producto, nombre_producto):
        ventana_rep = ctk.CTkToplevel(self)
        ventana_rep.title("Reponer Stock con Lote")
        ventana_rep.geometry("420x280")
        ventana_rep.resizable(False, False)
        ventana_rep.configure(fg_color="#1a1a1a")
        
        ventana_rep.attributes("-topmost", True)
        ventana_rep.update_idletasks()
        
        x = self.winfo_x() + (self.winfo_width() // 2) - (ventana_rep.winfo_width() // 2)
        y = self.winfo_y() + (self.winfo_height() // 2) - (ventana_rep.winfo_height() // 2)
        ventana_rep.geometry(f"+{x}+{y}")

        ctk.CTkLabel(ventana_rep, text="📥 Ingreso de Mercadería", font=("Roboto", 16, "bold"), text_color="#3498db").pack(pady=(15, 5))
        ctk.CTkLabel(ventana_rep, text=f"Producto: {nombre_producto}", font=("Roboto", 12, "italic"), text_color="#ffffff", wraplength=380).pack(pady=(0, 15))

        ctk.CTkLabel(ventana_rep, text="Cantidad de unidades a sumar:", font=("Roboto", 12, "bold"), text_color="#2ecc71").pack(anchor="w", padx=40, pady=(5, 2))
        entry_cantidad = ctk.CTkEntry(ventana_rep, placeholder_text="Ej: 24", width=340)
        entry_cantidad.pack(padx=40, pady=(0, 10))

        ctk.CTkLabel(ventana_rep, text="Fecha de Vencimiento (Opcional - AAAA-MM-DD):", font=("Roboto", 12), text_color="#f1c40f").pack(anchor="w", padx=40, pady=(5, 2))
        entry_fecha = ctk.CTkEntry(ventana_rep, placeholder_text="Ej: 2026-10-15 (Dejar vacío si no vence)", width=340)
        entry_fecha.pack(padx=40, pady=(0, 15))

        def procesar_guardado():
            cant_texto = entry_cantidad.get().strip()
            fecha_texto = entry_fecha.get().strip()
            
            if not cant_texto:
                self.mostrar_alerta("Atención", "Debe ingresar una cantidad obligatoriamente.", "advertencia")
                return
                
            try:
                cantidad = int(cant_texto)
                if cantidad <= 0:
                    self.mostrar_alerta("Error", "La cantidad debe ser mayor a cero.", "error")
                    return
            except ValueError:
                self.mostrar_alerta("Error", "Por favor, ingresa un número entero válido en la cantidad.", "error")
                return

            if fecha_texto:
                partes = fecha_texto.split("-")
                if len(partes) != 3 or len(partes[0]) != 4 or len(partes[1]) != 2 or len(partes[2]) != 2:
                    self.mostrar_alerta("Error", "El formato de fecha es incorrecto. Use: AAAA-MM-DD (Ej: 2026-08-30)", "error")
                    return

            if database.reponer_stock_por_id(id_producto, cantidad):
                if fecha_texto:
                    database.registrar_vencimiento_lote(id_producto, cantidad, fecha_texto)
                
                ventana_rep.destroy()
                self.mostrar_alerta("Éxito", f"Se sumaron {cantidad} unidades correctamente.", "exito")
                self.mostrar_inventario()
            else:
                self.mostrar_alerta("Error", "No se pudo actualizar el stock en la base de datos.", "error")

        btn_confirmar = ctk.CTkButton(ventana_rep, text="💾 Confirmar Ingreso", fg_color="#2ecc71", hover_color="#27ae60", text_color="black", font=("Roboto", 13, "bold"), command=procesar_guardado)
        btn_confirmar.pack(pady=10)

    def on_key_release_buscador(self, event):
        if event.keysym in ("Up", "Down", "Return", "Escape", "Tab"):
            return

        texto = self.entry_cod_venta.get()
        
        if len(texto.strip()) < 1:
            self.cerrar_sugerencias()
            return

        self.productos_encontrados = database.buscar_productos_coincidencia(texto)

        if not self.productos_encontrados:
            self.cerrar_sugerencias()
            return

        if self.lista_sugerencias is None:
            self.lista_sugerencias = ctk.CTkToplevel(self)
            self.lista_sugerencias.overrideredirect(True) 
            self.lista_sugerencias.configure(fg_color="#2c3e50")
            self.lista_sugerencias.wm_attributes("-topmost", True) 

        x = self.entry_cod_venta.winfo_rootx()
        y = self.entry_cod_venta.winfo_rooty() + self.entry_cod_venta.winfo_height()
        ancho = self.entry_cod_venta.winfo_width()
        alto_menu = len(self.productos_encontrados) * 35
        self.lista_sugerencias.geometry(f"{ancho}x{alto_menu}+{x}+{y}")

        for widget in self.lista_sugerencias.winfo_children():
            widget.destroy()

        for p in self.productos_encontrados:
            id_p, cod_p, nom_p, stk_p, prc_p = p
            info_linea = f"[{cod_p}] {nom_p} - ${prc_p:,.2f} (Stock: {stk_p})"
            
            btn = ctk.CTkButton(
                self.lista_sugerencias, 
                text=info_linea, 
                anchor="w",
                fg_color="transparent",
                hover_color="#34495e",
                text_color="white",
                corner_radius=0,
                height=32,
                command=lambda prod=p: self.seleccionar_sugerencia(prod)
            )
            btn.pack(fill="x")

    def seleccionar_sugerencia(self, producto):
        id_p, cod_p, nom_p, stk_p, prc_p = producto
        self.entry_cod_venta.delete(0, "end")
        self.entry_cod_venta.insert(0, str(cod_p)) 
        self.cerrar_sugerencias()
        self.entry_cant_venta.focus()

    def cerrar_sugerencias(self):
        if self.lista_sugerencias is not None:
            try:
                self.lista_sugerencias.destroy()
            except:
                pass
            self.lista_sugerencias = None

    def mostrar_historial_cierres(self):
        self.limpiar_cuerpo()
        
        ctk.CTkLabel(self.cuerpo, text="Historial de Cierres de Caja", font=("Roboto", 28, "bold")).pack(pady=20)

        frame_filtros = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        frame_filtros.pack(pady=10)

        hoy_str = datetime.date.today().strftime("%Y-%m-%d")

        self.entry_cierre_desde = ctk.CTkEntry(frame_filtros, placeholder_text="AAAA-MM-DD", width=120)
        self.entry_cierre_desde.insert(0, hoy_str)
        self.entry_cierre_desde.pack(side="left", padx=5)

        self.entry_cierre_hasta = ctk.CTkEntry(frame_filtros, placeholder_text="AAAA-MM-DD", width=120)
        self.entry_cierre_hasta.insert(0, hoy_str)
        self.entry_cierre_hasta.pack(side="left", padx=5)

        ctk.CTkButton(frame_filtros, text="🔍 Filtrar", width=90, command=self.filtrar_cierres).pack(side="left", padx=5)
        ctk.CTkButton(frame_filtros, text="🔄 Ver Todo", fg_color="#7f8c8d", hover_color="#95a5a6", width=90, command=self.cargar_todos_cierres).pack(side="left", padx=5)

        self.frame_tabla_cierres = ctk.CTkScrollableFrame(self.cuerpo, width=700, height=350, fg_color="#1a1a1a")
        self.frame_tabla_cierres.pack(pady=10, fill="both", expand=True, padx=30)

        self.cargar_todos_cierres()

    def cargar_todos_cierres(self):
        cierres = database.obtener_historial_cierres()
        self.renderizar_tabla_cierres(cierres)

    def filtrar_cierres(self):
        desde = self.entry_cierre_desde.get().strip()
        hasta = self.entry_cierre_hasta.get().strip()
        cierres = database.obtener_historial_cierres(desde, hasta)
        self.renderizar_tabla_cierres(cierres)

    def renderizar_tabla_cierres(self, lista_cierres):
        for widget in self.frame_tabla_cierres.winfo_children():
            widget.destroy()

        header = ctk.CTkFrame(self.frame_tabla_cierres, fg_color="transparent")
        header.pack(fill="x", pady=5)
        ctk.CTkLabel(header, text="FECHA / HORA", font=("Roboto", 11, "bold"), width=130, anchor="w").pack(side="left", padx=5)
        ctk.CTkLabel(header, text="EFECTIVO", font=("Roboto", 11, "bold"), width=100).pack(side="left")
        ctk.CTkLabel(header, text="TARJETA", font=("Roboto", 11, "bold"), width=100).pack(side="left")
        ctk.CTkLabel(header, text="TRANSF.", font=("Roboto", 11, "bold"), width=100).pack(side="left")
        ctk.CTkLabel(header, text="TOTAL NETO", font=("Roboto", 11, "bold"), width=110).pack(side="left")
        ctk.CTkLabel(header, text="USUARIO", font=("Roboto", 11, "bold"), width=90).pack(side="left")

        if not lista_cierres:
            ctk.CTkLabel(self.frame_tabla_cierres, text="No se encontraron cierres de caja guardados.", text_color="gray", font=("Roboto", 13, "italic")).pack(pady=30)
            return

        for c in lista_cierres:
            id_c, dia, hora, ef, tj, tr, tot, usr = c
            fila = ctk.CTkFrame(self.frame_tabla_cierres, fg_color="#2c3e50")
            fila.pack(fill="x", pady=2, padx=2)

            ctk.CTkLabel(fila, text=f"{dia} {hora[:5]}", width=130, anchor="w", font=("Courier New", 11)).pack(side="left", padx=5)
            ctk.CTkLabel(fila, text=f"${ef:,.2f}", width=100).pack(side="left")
            ctk.CTkLabel(fila, text=f"${tj:,.2f}", width=100).pack(side="left")
            ctk.CTkLabel(fila, text=f"${tr:,.2f}", width=100).pack(side="left")
            ctk.CTkLabel(fila, text=f"${tot:,.2f}", width=110, text_color="#2ecc71", font=("Roboto", 12, "bold")).pack(side="left")
            ctk.CTkLabel(fila, text=str(usr), width=90, text_color="#3b8ed0").pack(side="left")

    def centrar_y_mostrar_principal(self):
        self.update_idletasks()
        x = (self.winfo_screenwidth() // 2) - (self.winfo_width() // 2)
        y = (self.winfo_screenheight() // 2) - (self.winfo_height() // 2)
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        self.mostrar_dashboard()

    # =========================================================
    # --- PANEL DE GESTIÓN DE EMPLEADOS ---
    # =========================================================
    def mostrar_gestion_empleados(self):
        self.limpiar_cuerpo()

        ctk.CTkLabel(self.cuerpo, text="Gestión de Empleados", font=("Roboto", 24, "bold")).pack(pady=15)

        frame_division = ctk.CTkFrame(self.cuerpo, fg_color="transparent")
        frame_division.pack(fill="both", expand=True, padx=20, pady=10)
        
        frame_division.grid_columnconfigure(0, weight=1) 
        frame_division.grid_columnconfigure(1, weight=1) 

        # ─── COLUMNA IZQUIERDA: FORMULARIO ───
        frame_form = ctk.CTkFrame(frame_division, corner_radius=10)
        frame_form.grid(row=0, column=0, padx=15, pady=10, sticky="nsew")

        ctk.CTkLabel(frame_form, text="Registrar Nuevo Empleado", font=("Roboto", 16, "bold"), text_color="#16a085").pack(pady=15)

        self.entry_new_user = ctk.CTkEntry(frame_form, placeholder_text="Nombre de Usuario (ej: lucas)", width=240, height=35)
        self.entry_new_user.pack(pady=10)

        self.entry_new_pass = ctk.CTkEntry(frame_form, placeholder_text="Contraseña Particular", show="*", width=240, height=35)
        self.entry_new_pass.pack(pady=10)

        ctk.CTkLabel(frame_form, text="Rol del Empleado:", font=("Roboto", 12)).pack(pady=(5,0))
        self.combo_rol = ctk.CTkComboBox(frame_form, values=["Cajero", "Administrador"], width=240, height=35)
        self.combo_rol.pack(pady=10)

        ctk.CTkButton(frame_form, text="💾 Guardar Empleado", fg_color="#16a085", hover_color="#117a65",
                      width=240, height=38, font=("Roboto", 13, "bold"),
                      command=self.procesar_registro_empleado).pack(pady=20)

        self.lbl_msg_empleado = ctk.CTkLabel(frame_form, text="", font=("Roboto", 12))
        self.lbl_msg_empleado.pack()

        # ─── COLUMNA DERECHA: LISTA ───
        frame_lista = ctk.CTkFrame(frame_division, corner_radius=10)
        frame_lista.grid(row=0, column=1, padx=15, pady=10, sticky="nsew")

        ctk.CTkLabel(frame_lista, text="Empleados con Acceso", font=("Roboto", 16, "bold")).pack(pady=15)
        
        frame_backup = ctk.CTkFrame(frame_lista, fg_color="#1a1a1a", corner_radius=6)
        frame_backup.pack(fill="x", padx=15, pady=(10, 5))
        
        ctk.CTkButton(frame_backup, text="💾 Generar Copia de Seguridad (Backup)", 
                      fg_color="#d35400", hover_color="#b34700",
                      font=("Roboto", 12, "bold"), height=35,
                      command=self.realizar_backup_datos).pack(fill="x", padx=10, pady=10)

        self.scroll_empleados = ctk.CTkScrollableFrame(frame_lista, width=380, height=280)
        self.scroll_empleados.pack(padx=15, pady=10, fill="both", expand=True)

        self.actualizar_lista_empleados()

    def procesar_registro_empleado(self):
        user = self.entry_new_user.get().strip()
        pas = self.entry_new_pass.get().strip()
        rol = self.combo_rol.get()

        if not user or not pas:
            self.lbl_msg_empleado.configure(text="Completá todos los campos.", text_color="#e74c3c")
            return

        exito = database.registrar_usuario(user, pas, rol)
        if exito:
            self.lbl_msg_empleado.configure(text=f"¡Usuario '{user}' creado con éxito!", text_color="#2ecc71")
            self.entry_new_user.delete(0, "end")
            self.entry_new_pass.delete(0, "end")
            self.actualizar_lista_empleados()
        else:
            self.lbl_msg_empleado.configure(text="El nombre de usuario ya existe.", text_color="#e74c3c")

    def actualizar_lista_empleados(self):
        for widget in self.scroll_empleados.winfo_children():
            widget.destroy()

        empleados = database.obtener_usuarios_empleados()

        if not empleados:
            ctk.CTkLabel(self.scroll_empleados, text="No hay empleados registrados todavía.", font=("Roboto", 13, "italic")).pack(pady=30)
            return

        for id_u, name, rol in empleados:
            item_frame = ctk.CTkFrame(self.scroll_empleados, fg_color="#2c3e50", corner_radius=8)
            item_frame.pack(fill="x", pady=6, padx=5)

            header_frame = ctk.CTkFrame(item_frame, fg_color="transparent", height=35)
            header_frame.pack(fill="x", padx=5, pady=5)
            
            info_text = f"👤 {name.upper()}  |  [ {rol} ]"
            ctk.CTkLabel(header_frame, text=info_text, font=("Roboto", 13, "bold"), text_color="#2ecc71").pack(side="left", padx=10)

            btn_del = ctk.CTkButton(header_frame, text="❌", width=30, height=24, fg_color="#c0392b", hover_color="#a93226",
                                    command=lambda id_target=id_u: self.confirmar_eliminacion_empleado(id_target))
            btn_del.pack(side="right", padx=5)

            permisos_user = database.obtener_permisos_usuario(name)
            frame_checks = ctk.CTkFrame(item_frame, fg_color="#1a252f", corner_radius=4)
            frame_checks.pack(fill="x", padx=10, pady=(0, 10))

            checks_variables = {}

            def guardar_cambio_permiso(usuario_target=name, variables_dict=checks_variables):
                nuevos_permisos = {clave: var.get() for clave, var in variables_dict.items()}
                database.actualizar_permisos_usuario(usuario_target, nuevos_permisos)

            mapa_opciones = [
                ("ver_inventario", "📦 Ver Inv."),
                ("aniadir_producto", "➕ Añadir Prod."),
                ("nueva_venta", "🛒 Ventas"),
                ("historial_ventas", "📜 Hist. Ventas"),
                ("reabastecer", "⚠️ Reabast."),
                ("cierre_caja", "💰 Cierre"),
                ("historial_cierres", "📊 Hist. Cierres")
            ]

            for i, (columna, etiqueta) in enumerate(mapa_opciones):
                row_idx = i // 3
                col_idx = i % 3
                
                var_check = ctk.BooleanVar(value=permisos_user.get(columna, False))
                checks_variables[columna] = var_check
                
                chk = ctk.CTkCheckBox(frame_checks, text=etiqueta, variable=var_check,
                                      font=("Roboto", 11), checkbox_width=18, checkbox_height=18,
                                      command=guardar_cambio_permiso)
                chk.grid(row=row_idx, column=col_idx, padx=8, pady=6, sticky="w")

    def confirmar_eliminacion_empleado(self, id_usuario):
        DialogoConfirmacion(
            master=self,
            titulo="Eliminar Empleado",
            mensaje="¿Estás seguro de que querés revocarle el acceso al sistema a este empleado?",
            callback_confirmar=lambda: self.ejecutar_baja_empleado(id_usuario)
        )

    def ejecutar_baja_empleado(self, id_usuario):
        database.eliminar_usuario_por_id(id_usuario)
        self.actualizar_lista_empleados()

    def realizar_backup_datos(self):
        try:
            fecha_hoy = datetime.date.today().strftime("%Y-%m-%d")
            nombre_sugerido = f"Backup_StockMaster_{fecha_hoy}.db"

            ruta_destino = filedialog.asksaveasfilename(
                title="Seleccionar dónde guardar el respaldo",
                initialfile=nombre_sugerido,
                defaultextension=".db",
                filetypes=[("Base de Datos SQLite", "*.db")]
            )

            if ruta_destino:
                ruta_origen = "inventario.db" 
                shutil.copy2(ruta_origen, ruta_destino)
                messagebox.showinfo("💾 Respaldo Exitoso", f"Copia de seguridad guardada correctamente en:\n\n{ruta_destino}")
        except Exception as e:
            messagebox.showerror("Error de Respaldo", f"No se pudo realizar la copia de seguridad:\n{e}")
    
    def abrir_asistente_desde_menu(self):
        import main
        from tkinter import messagebox

        def recargar_sistema_o_avisar():
            print("Facturación procesada desde el menú.")
            messagebox.showinfo("Configuración", "Se han guardado los cambios del asistente.")

        ventana_arca = main.VentanaConfiguracionArca(callback_terminado=recargar_sistema_o_avisar)
        ventana_arca.lift()
        ventana_arca.focus()

    def mostrar_ventana_ayuda(self):
        ventana_ayuda = ctk.CTkToplevel(self)
        ventana_ayuda.title("Centro de Ayuda y Términos Legales - SpotWeb")
        ventana_ayuda.geometry("680x580")
        ventana_ayuda.resizable(False, False)
        ventana_ayuda.configure(fg_color="#1a1a1a")
        
        ventana_ayuda.attributes("-topmost", True)
        
        ctk.CTkLabel(ventana_ayuda, text="ℹ️ Centro de Soporte, Uso y Legales", 
                     font=("Roboto", 18, "bold"), text_color="#3498db").pack(pady=10)

        pestanas = ctk.CTkTabview(ventana_ayuda, width=640, height=360, fg_color="#2c3e50", segmented_button_selected_color="#3498db")
        pestanas.pack(padx=20, pady=5, fill="both", expand=True)
        
        pestanas.add("Manual & FAQ")
        pestanas.add("Políticas de Uso")
        pestanas.add("Términos & Condiciones")

        # PESTAÑA 1: MANUAL & FAQ
        scroll_faq = ctk.CTkScrollableFrame(pestanas.tab("Manual & FAQ"), fg_color="transparent")
        scroll_faq.pack(fill="both", expand=True)

        faqs = [
            ("📌 ¿Cómo hago una copia de seguridad?", 
             "Andá a 'Gestionar Empleados' (solo Administrador) y hacé clic en el botón naranja 'Generar Copia de Seguridad'. Guardá el archivo 'inventario.db' en un pendrive."),
            ("📌 ¿El empleado puede ver las ventas de días anteriores?", 
             "No. Por seguridad de caja, los usuarios con rol de Cajero solo pueden ver el historial de las ventas realizadas en su día actual."),
            ("📌 ¿Qué pasa si me quedo sin stock de un producto?", 
             "El sistema te mostrará una alerta en la pantalla 'Reabastecer' destacando el producto en color naranja para que recuerdes reponerlo."),
            ("📌 ¿Cómo se calculan los cierres de caja?", 
             "Al presionar 'Cierre de Caja', el sistema suma todo lo vendido en el turno actual discriminando si fue en Efectivo, Tarjeta o Transferencia."),
            ("📌 ¿Cómo funciona el Control de Vencimientos por lotes?", 
             "Te permite registrar varias fechas de vencimiento con sus respectivas cantidades para un mismo producto. En la sección correspondiente podrás listar cuáles están a menos de 30 días de vencer para retirarlos de góndola a tiempo."),
            ("📌 ¿Qué representa el 'Dinero en Stock' en el resumen?", 
             "Es una valoración económica total y automatizada de tu negocio. El sistema calcula [Stock Actual × Precio de Costo] de cada producto y te muestra cuánta plata tenés invertida y 'parada' en mercadería.")
        ]

        for preg, resp in faqs:
            lbl_p = ctk.CTkLabel(scroll_faq, text=preg, font=("Roboto", 12, "bold"), text_color="#2ecc71", anchor="w", justify="left")
            lbl_p.pack(fill="x", padx=10, pady=(8, 2))
            lbl_r = ctk.CTkLabel(scroll_faq, text=resp, font=("Roboto", 11), text_color="#ffffff", wraplength=580, anchor="w", justify="left")
            lbl_r.pack(fill="x", padx=15, pady=(0, 5))

        # PESTAÑA 2: POLÍTICAS DE USO
        scroll_politicas = ctk.CTkScrollableFrame(pestanas.tab("Políticas de Uso"), fg_color="transparent")
        scroll_politicas.pack(fill="both", expand=True)

        politicas_texto = (
            "🔰 Pautas Generales de Uso del Sistema StockMaster:\n\n"
            "1. Security de Credenciales:\n"
            "El usuario Administrador es el único responsable de resguardar su contraseña de acceso y de asignar claves seguras a sus cajeros.\n\n"
            "2. Prohibición de Modificaciones Técnicas:\n"
            "Queda estrictamente prohibido cualquier intento de alteración del código fuente, descompilación o ingeniería inversa.\n\n"
            "3. Alcance del Soporte Técnico:\n"
            "El soporte provisto por SpotWeb cubre exclusivamente incidentes y errores operativos del software StockMaster."
        )
        lbl_pol = ctk.CTkLabel(scroll_politicas, text=politicas_texto, font=("Roboto", 11), text_color="#ffffff", wraplength=580, justify="left", anchor="nw")
        lbl_pol.pack(fill="both", expand=True, padx=10, pady=10)

        # PESTAÑA 3: TÉRMINOS & CONDICIONES
        scroll_tyc = ctk.CTkScrollableFrame(pestanas.tab("Términos & Condiciones"), fg_color="transparent")
        scroll_tyc.pack(fill="both", expand=True)

        tyc_texto = (
            "⚖️ Contrato de Licencia de Uso de Software (EULA):\n\n"
            "1. Propiedad Intelectual:\n"
            "StockMaster es un producto de software cuya propiedad intelectual y marcas pertenecen en su totalidad a SpotWeb.\n\n"
            "2. Restricción por Hardware (Licencia Única):\n"
            "Cada licencia adquirida está vinculada de forma exclusiva a una única computadora mediante su ID físico de Hardware.\n\n"
            "3. Exclusión de Responsabilidad por Datos Locales:\n"
            "StockMaster opera con una arquitectura de almacenamiento local protegida ('inventario.db'). SpotWeb NO posee copias de su inventario en la nube.\n\n"
            "4. Suspensión Remota por Incumplimiento:\n"
            "La continuidad del servicio está sujeta al cumplimiento del plan comercial acordado."
        )
        lbl_tyc = ctk.CTkLabel(scroll_tyc, text=tyc_texto, font=("Roboto", 11), text_color="#ffffff", wraplength=580, justify="left", anchor="nw")
        lbl_tyc.pack(fill="both", expand=True, padx=10, pady=10)

        frame_contacto = ctk.CTkFrame(ventana_ayuda, fg_color="#111111", height=90, corner_radius=8)
        frame_contacto.pack(fill="x", padx=20, pady=12)

        ctk.CTkLabel(frame_contacto, text="¿Necesitás soporte técnico o asistencia personalizada?", 
                     font=("Roboto", 12, "bold"), text_color="#e67e22").pack(pady=(6, 2))

        info_contacto = "📞 WhatsApp: +54 9 358 416-3655  |  ✉️ Correo: Puntowebcm@gmail.com"
        ctk.CTkLabel(frame_contacto, text=info_contacto, font=("Consolas", 11), text_color="#ffffff").pack(pady=(0, 6))        
    
    # =========================================================
    # --- PANTALLA: CONTROL DE VENCIMIENTOS POR LOTES ---
    # =========================================================
    def mostrar_vencimientos(self):
        self.limpiar_cuerpo()
        
        ctk.CTkLabel(self.cuerpo, text="📆 Alertas de Vencimiento (Próximos 30 días)", font=("Roboto", 24, "bold")).pack(pady=15)
        
        frame_tabla = ctk.CTkScrollableFrame(self.cuerpo, width=850, height=420)
        frame_tabla.pack(padx=20, pady=10, fill="both", expand=True)
        
        headers = ["Proveedor", "Código", "Producto", "Cantidad en Lote", "Fecha Vencimiento"]
        frame_header = ctk.CTkFrame(frame_tabla, fg_color="#2c3e50", height=35)
        frame_header.pack(fill="x", padx=5, pady=2)
        
        for idx, text in enumerate(headers):
            lbl = ctk.CTkLabel(frame_header, text=text, font=("Roboto", 12, "bold"), text_color="white", anchor="w")
            lbl.pack(side="left", expand=True, fill="x", padx=10)
            
        lotes_por_vencer = database.obtener_vencimientos_proximos(dias=30)
        
        if not lotes_por_vencer:
            lbl_vacio = ctk.CTkLabel(frame_tabla, text="✅ No hay productos próximos a vencer en los próximos 30 días.", 
                                     font=("Roboto", 13, "italic"), text_color="#2ecc71")
            lbl_vacio.pack(pady=40)
            return
            
        for lote in lotes_por_vencer:
            proveedor, codigo, nombre, cantidad, fecha_venc, id_lote = lote
            
            fila = ctk.CTkFrame(frame_tabla, fg_color="#1e272e", height=35)
            fila.pack(fill="x", padx=5, pady=2)
            
            color_texto = "#e74c3c" if cantidad > 0 else "#ffffff"
            
            ctk.CTkLabel(fila, text=str(proveedor), text_color="#ffffff", anchor="w").pack(side="left", expand=True, fill="x", padx=10)
            ctk.CTkLabel(fila, text=str(codigo), text_color="#ffffff", anchor="w").pack(side="left", expand=True, fill="x", padx=10)
            ctk.CTkLabel(fila, text=str(nombre), text_color="#ffffff", anchor="w").pack(side="left", expand=True, fill="x", padx=10)
            ctk.CTkLabel(fila, text=str(cantidad), text_color=color_texto, font=("Roboto", 12, "bold"), anchor="w").pack(side="left", expand=True, fill="x", padx=10)
            ctk.CTkLabel(fila, text=str(fecha_venc), text_color="#f1c40f", font=("Roboto", 12, "bold"), anchor="w").pack(side="left", expand=True, fill="x", padx=10)