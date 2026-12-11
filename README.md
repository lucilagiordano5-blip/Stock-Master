# StockMaster — Sistema POS, Gestión de Stock & Facturación Electrónica (ARCA)

Aplicación de escritorio desarrollada en **Python** con interfaz gráfica moderna (`CustomTkinter`) diseñada para comercios locales. Combina operación **offline** sobre **SQLite** con **validación de licencias en la nube (Supabase)** y módulo opcional de **facturación electrónica (ARCA / AFIP)**.

---

## ✨ Características Principales

* **Punto de Venta (POS) Ágil:** Búsqueda por código interno, código de barras o nombre de producto, soporte de múltiples medios de pago (Efectivo, Tarjeta, Transferencia) y cálculo automático de rentabilidad.
* **Control de Stock & Vencimientos (FIFO):** Gestión de inventario con alertas de stock crítico, control de lotes por fecha de vencimiento con descuento automático FIFO y exportación de reportes a Excel.
* **Emisión de Tickets y Facturación ARCA:** Generación automática de comprobantes en PDF y asistente integrado de generación de certificados X.509 (`.crt` / `.key`) para homologación y producción con los webservices de ARCA/AFIP (`WSAA` / `WSFEv1`).
* **Gestión de Usuarios y Permisos:** Roles diferenciados (`Administrador` y `Cajero`) con permisos granulares por módulo y registro de cierres de caja diarios.
* **Licenciamiento Cloud:** Validación de identificador único de hardware (`UUID` / Serial de placa base) contra base de datos en **Supabase** al iniciar la aplicación.

---

## 🛠️ Stack Tecnológico

* **Lenguaje:** Python 3.12
* **Interfaz Gráfica:** CustomTkinter / Tkinter
* **Base de Datos Local:** SQLite3
* **Cloud & Licensing:** Supabase (`supabase-py`)
* **Facturación Electrónica & Criptografía:** `pyafipws`, `cryptography` (X.509 / RSA)
* **Reportes & Empaquetado:** Pandas, OpenPyXL, ReportLab / FPDF, PyInstaller (`.exe` portable)

---

## 🚀 Instalación y Ejecución Local

1. Clonar el repositorio:
   ```bash
   git clone https://github.com/lucilagiordano5-blip/StockMaster.git
   cd StockMaster
   ```

2. Crear y activar un entorno virtual:
   ```bash
   python -m venv venv
   venv\Scripts\activate
   ```

3. Instalar dependencias:
   ```bash
   pip install -r requirements.txt
   ```

4. *(Opcional)* Configurar variables de entorno para la validación de licencias con Supabase:
   ```bash
   set SUPABASE_URL=https://tu-proyecto.supabase.co
   set SUPABASE_KEY=tu-clave-publica-anon
   ```
   *(Si no se definen, el sistema inicia automáticamente en modo demostración local).*

5. Ejecutar la aplicación:
   ```bash
   python main.py
   ```

---

## 👩‍💻 Autora

**Lucila Pilar Giordano** — Técnica Superior en Desarrollo de Software  
[Portfolio Web](https://lucilagiordano5-blip.github.io/Portfolio-CV-Interactivo/) • [LinkedIn](https://www.linkedin.com/in/lucilagiordano27) • [GitHub](https://github.com/lucilagiordano5-blip)