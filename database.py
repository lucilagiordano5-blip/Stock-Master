import sqlite3
import pandas as pd
import datetime

def conectar():
    return sqlite3.connect("inventario.db")

# =========================================================
# --- INICIALIZACIÓN AUTOMÁTICA DE TABLAS ---
# =========================================================
def crear_tablas():
    """Crea todas las tablas necesarias si no existen al iniciar la app."""
    conexion = conectar()
    cursor = conexion.cursor()
    
    # 1. Tabla de configuración para ARCA / AFIP
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS configuracion_comercio (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cuit TEXT,
            punto_venta INTEGER,
            entorno TEXT,
            facturacion_activa INTEGER
        )
    """)
    
    # 2. Tabla de productos (ACTUALIZADA: Ahora separa Código Interno y Código de Barras)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE,               -- Tu código interno corto (ej: 0185)
            codigo_barras TEXT UNIQUE,        -- Nuevo campo para lector de barras (ej: 779...)
            nombre TEXT NOT NULL,
            stock INTEGER DEFAULT 0,
            precio REAL DEFAULT 0.0,
            precio_costo REAL DEFAULT 0.0,
            proveedor TEXT DEFAULT 'General'
        )
    ''')
    
    # 3. Tabla de vencimientos por lotes
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS vencimientos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id INTEGER,
            cantidad INTEGER DEFAULT 0,
            fecha_vencimiento TEXT NOT NULL, 
            FOREIGN KEY (producto_id) REFERENCES productos (id) ON DELETE CASCADE
        )
    ''')
    
    # 4. Tabla de usuarios
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            rol TEXT NOT NULL
        )
    """)
    
    # 5. Tabla de ventas (Soporta facturación ARCA y auditorías de costos)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producto_id INTEGER,
            cantidad INTEGER,
            total REAL,
            precio_costo_total REAL DEFAULT 0.0,
            fecha TIMESTAMP DEFAULT (datetime('now', 'localtime')),
            metodo_pago TEXT DEFAULT 'Efectivo',
            usuario TEXT DEFAULT 'admin',
            cae TEXT,                 -- Almacena el número de CAE otorgado por AFIP
            cae_vto TEXT,             -- Almacena el vencimiento del CAE
            tipo_factura TEXT,        -- Guarda si fue "Factura C", "Factura B", "X", etc.
            FOREIGN KEY (producto_id) REFERENCES productos (id)
        )
    ''')

    # 6. Tabla de permisos dinámicos
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS permisos_usuarios (
            username TEXT PRIMARY KEY,
            ver_inventario INTEGER DEFAULT 0,
            aniadir_producto INTEGER DEFAULT 0,
            nueva_venta INTEGER DEFAULT 1,      
            historial_ventas INTEGER DEFAULT 1,  
            reabastecer INTEGER DEFAULT 0,
            cierre_caja INTEGER DEFAULT 1,       
            historial_cierres INTEGER DEFAULT 0
        )
    ''')
    
    # Crear usuarios por defecto si la tabla está vacía
    cursor.execute("SELECT COUNT(*) FROM usuarios")
    if cursor.fetchone()[0] == 0:
        cursor.execute("INSERT INTO usuarios (username, password, rol) VALUES (?, ?, ?)", ("admin", "admin123", "Administrador"))
        cursor.execute("INSERT INTO usuarios (username, password, rol) VALUES (?, ?, ?)", ("cajero", "cajero123", "Cajero"))
        
    conexion.commit()
    conexion.close()

def inicializar_tabla_cierres():
    """Crea la tabla de cierres de caja si no existe."""
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cierres_caja (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT DEFAULT (datetime('now', 'localtime')),
            efectivo REAL,
            tarjeta REAL,
            transferencia REAL,
            total REAL,
            usuario TEXT
        )
    """)
    conexion.commit()
    conexion.close()

# =========================================================
# --- GESTIÓN DE USUARIOS Y LOGIN ---
# =========================================================
def verificar_usuario(username, password):
    """Verifica las credenciales y devuelve el rol si es correcto, o None si no."""
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("SELECT rol FROM usuarios WHERE username = ? AND password = ?", (username, password))
    resultado = cursor.fetchone()
    conexion.close()
    return resultado[0] if resultado else None

def registrar_usuario(username, password, rol="Cajero"):
    try:
        conexion = conectar()
        cursor = conexion.cursor()
        cursor.execute("""
            INSERT INTO usuarios (username, password, rol) 
            VALUES (?, ?, ?)
        """, (username.strip().lower(), password, rol))
        conexion.commit()
        conexion.close()
        asegurar_permisos_defecto(username, rol == "Administrador")
        return True
    except Exception as e:
        print(f"Error al registrar usuario: {e}")
        return False

def obtener_usuarios_empleados():
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("SELECT id, username, rol FROM usuarios WHERE username != 'admin' ORDER BY username ASC")
    datos = cursor.fetchall()
    conexion.close()
    return datos

def eliminar_usuario_por_id(id_usuario):
    try:
        conexion = conectar()
        cursor = conexion.cursor()
        cursor.execute("DELETE FROM usuarios WHERE id = ?", (id_usuario,))
        conexion.commit()
        conexion.close()
        return True
    except Exception as e:
        print(f"Error al eliminar usuario: {e}")
        return False

def asegurar_permisos_defecto(username, es_admin=False):
    val = 1 if es_admin else 0
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("""
        INSERT OR IGNORE INTO permisos_usuarios 
        (username, ver_inventario, aniadir_producto, nueva_venta, historial_ventas, reabastecer, cierre_caja, historial_cierres)
        VALUES (?, ?, ?, 1, 1, ?, 1, ?)
    """, (username.lower(), val, val, val, val))
    conexion.commit()
    conexion.close()

def obtener_permisos_usuario(username):
    asegurar_permisos_defecto(username, username.lower() == 'admin')
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("SELECT * FROM permisos_usuarios WHERE username = ?", (username.lower(),))
    row = cursor.fetchone()
    conexion.close()
    
    if row:
        return {
            "ver_inventario": bool(row[1]),
            "aniadir_producto": bool(row[2]),
            "nueva_venta": bool(row[3]),
            "historial_ventas": bool(row[4]),
            "reabastecer": bool(row[5]),
            "cierre_caja": bool(row[6]),
            "historial_cierres": bool(row[7])
        }
    return {}

def actualizar_permisos_usuario(username, permisos_dict):
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("""
        UPDATE permisos_usuarios SET 
        ver_inventario = ?, aniadir_producto = ?, nueva_venta = ?, 
        historial_ventas = ?, reabastecer = ?, cierre_caja = ?, historial_cierres = ?
        WHERE username = ?
    """, (
        permisos_dict["ver_inventario"], permisos_dict["aniadir_producto"], permisos_dict["nueva_venta"],
        permisos_dict["historial_ventas"], permisos_dict["reabastecer"], permisos_dict["cierre_caja"],
        permisos_dict["historial_cierres"], username.lower()
    ))
    conexion.commit()
    conexion.close()

# =========================================================
# --- GESTIÓN DE PRODUCTOS ---
# =========================================================
def agregar_producto(codigo, codigo_barras, nombre, stock, precio, precio_costo, proveedor, fecha_vencimiento=None):
    """ACTUALIZADA: Permite guardar de manera separada el código interno y el de barras."""
    try:
        conexion = conectar()
        cursor = conexion.cursor()
        
        cursor.execute("""
            INSERT INTO productos (codigo, codigo_barras, nombre, stock, precio, precio_costo, proveedor) 
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (codigo, codigo_barras, nombre, stock, precio, precio_costo, proveedor))
        
        if stock > 0 and fecha_vencimiento:
            id_producto = cursor.lastrowid
            cursor.execute("""
                INSERT INTO vencimientos (producto_id, cantidad, fecha_vencimiento)
                VALUES (?, ?, ?)
            """, (id_producto, stock, fecha_vencimiento))
            
        conexion.commit()
        conexion.close()
        return True
    except Exception as e:
        print(f"Error al agregar producto con lote: {e}")
        return False

def obtener_productos():
    conexion = conectar()
    cursor = conexion.cursor()
    # 🚀 CORREGIDO: Cambiamos 'costo' por 'precio_costo' para que SQLite no tire error
    cursor.execute("SELECT id, codigo, codigo_barras, nombre, stock, precio_costo, precio FROM productos WHERE stock >= 0")
    datos = cursor.fetchall()
    conexion.close()
    return datos

def buscar_productos(termino):
    conexion = conectar()
    cursor = conexion.cursor()
    # 🚀 CORREGIDO: Mismo cambio exacto para las búsquedas
    query = """
        SELECT id, codigo, codigo_barras, nombre, stock, precio_costo, precio 
        FROM productos 
        WHERE (codigo LIKE ? OR codigo_barras LIKE ? OR nombre LIKE ?) AND stock >= 0
    """
    parametro = f"%{termino}%"
    cursor.execute(query, (parametro, parametro, parametro))
    datos = cursor.fetchall()
    conexion.close()
    return datos

def obtener_producto_por_codigo(codigo):
    """🛠️ CORREGIDA: Busca coincidencias exactas para el Enter de ventas usando 

    código interno, de barras o ID de sistema."""
    conexion = conectar()
    conexion.row_factory = sqlite3.Row  
    cursor = conexion.cursor()
    
    cursor.execute("""
        SELECT id, codigo, codigo_barras, nombre, precio AS precio_venta, stock, precio_costo 
        FROM productos 
        WHERE codigo = ? OR codigo_barras = ? OR id = ?
    """, (codigo, codigo, codigo))
    producto = cursor.fetchone()
    conexion.close()
    
    if producto:
        return dict(producto)
    return None

def eliminar_producto(id_producto):
    try:
        conexion = conectar()
        cursor = conexion.cursor()
        cursor.execute("UPDATE productos SET stock = -1 WHERE id = ?", (id_producto,))
        conexion.commit()
        conexion.close()
        return True
    except Exception as e:
        print(f"Error al ocultar producto: {e}")
        return False
    
def obtener_productos_criticos():
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT proveedor, codigo, nombre, stock, precio_costo 
        FROM productos 
        WHERE stock <= 5 AND stock >= 0 
        ORDER BY proveedor ASC, nombre ASC
    """)
    datos = cursor.fetchall()
    conexion.close()
    return datos

def reponer_stock_por_id(id_producto, cantidad_a_sumar):
    try:
        conexion = conectar()
        cursor = conexion.cursor()
        cursor.execute("""
            UPDATE productos 
            SET stock = stock + ? 
            WHERE id = ?
        """, (cantidad_a_sumar, id_producto))
        conexion.commit()
        conexion.close()
        return True
    except Exception as e:
        print(f"Error al reponer stock: {e}")
        return False
    
def buscar_productos_coincidencia(termino):
    if not termino.strip():
        return []
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT id, codigo, nombre, stock, precio 
        FROM productos 
        WHERE (codigo LIKE ? OR codigo_barras LIKE ? OR nombre LIKE ?) AND stock > 0
        LIMIT 5
    """, (f"%{termino}%", f"%{termino}%", f"%{termino}%"))
    resultados = cursor.fetchall()
    conexion.close()
    return resultados

# =========================================================
# --- GESTIÓN DE VENTAS Y CAJA ---
# =========================================================
def registrar_venta(id_p, cantidad, precio_unitario, metodo_pago="Efectivo", usuario="admin", cae=None, cae_vto=None, tipo_factura=None):
    conexion = conectar()
    cursor = conexion.cursor()
    try:
        cursor.execute("SELECT precio_costo FROM productos WHERE id = ?", (id_p,))
        resultado_costo = cursor.fetchone()
        costo_unitario = resultado_costo[0] if (resultado_costo and resultado_costo[0]) else 0.0
        precio_costo_total = costo_unitario * cantidad

        cursor.execute("UPDATE productos SET stock = stock - ? WHERE id = ?", (cantidad, id_p))
        total = cantidad * precio_unitario
        
        cursor.execute("""
            INSERT INTO ventas (producto_id, cantidad, total, precio_costo_total, metodo_pago, usuario, fecha, cae, cae_vto, tipo_factura) 
            VALUES (?, ?, ?, ?, ?, ?, datetime('now', 'localtime'), ?, ?, ?)
        """, (id_p, cantidad, total, precio_costo_total, metodo_pago, usuario, cae, cae_vto, tipo_factura))
        
        conexion.commit()
        return True
    except Exception as e:
        print(f"Error en base de datos al registrar venta: {e}")
        return False
    finally:
        conexion.close()

def calcular_dinero_en_stock():
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("SELECT SUM(stock * precio_costo) FROM productos WHERE stock >= 0")
    total = cursor.fetchone()[0]
    conexion.close()
    return total if total else 0.0

def obtener_resumen():
    conexion = conectar()
    cursor = conexion.cursor()
    
    cursor.execute("SELECT COUNT(*) FROM productos WHERE stock >= 0")
    total_productos = cursor.fetchone()[0] or 0
    
    cursor.execute("SELECT COUNT(*) FROM productos WHERE stock <= 5 AND stock >= 0")
    stock_bajo = cursor.fetchone()[0] or 0
    
    cursor.execute("SELECT SUM(total) FROM ventas WHERE date(fecha, 'localtime') = date('now', 'localtime')")
    ventas_hoy = cursor.fetchone()[0] or 0.0
    
    conexion.close()
    
    dinero_stock = calcular_dinero_en_stock()
    return total_productos, stock_bajo, ventas_hoy, dinero_stock

def obtener_cierre_detallado():
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT metodo_pago, SUM(total) 
        FROM ventas 
        WHERE date(fecha, 'localtime') = date('now', 'localtime')
        GROUP BY metodo_pago
    """)
    resultados = cursor.fetchall()
    conexion.close()
    
    cierre = {"Efectivo": 0.0, "Tarjeta": 0.0, "Transferencia": 0.0}
    for metodo, total in resultados:
        if metodo in cierre:
            cierre[metodo] = total
    return cierre

def registrar_cierre_caja(efectivo, tarjeta, transferencia, total, usuario):
    try:
        conexion = conectar()
        cursor = conexion.cursor()
        cursor.execute("""
            INSERT INTO cierres_caja (fecha, efectivo, tarjeta, transferencia, total, usuario)
            VALUES (datetime('now', 'localtime'), ?, ?, ?, ?, ?)
        """, (efectivo, tarjeta, transferencia, total, usuario))
        conexion.commit()
        conexion.close()
        return True
    except Exception as e:
        print(f"Error al registrar cierre: {e}")
        return False

def obtener_historial_cierres(fecha_inicio=None, fecha_fin=None):
    conexion = conectar()
    cursor = conexion.cursor()
    if fecha_inicio and fecha_fin:
        cursor.execute("""
            SELECT id, date(fecha, 'localtime') as dia, time(fecha, 'localtime') as hora, efectivo, tarjeta, transferencia, total, usuario
            FROM cierres_caja
            WHERE date(fecha, 'localtime') BETWEEN ? AND ?
            ORDER BY id DESC
        """, (fecha_inicio, fecha_fin))
    else:
        cursor.execute("""
            SELECT id, date(fecha, 'localtime') as dia, time(fecha, 'localtime') as hora, efectivo, tarjeta, transferencia, total, usuario
            FROM cierres_caja
            ORDER BY id DESC
        """)
    resultados = cursor.fetchall()
    conexion.close()
    return resultados

def obtener_totales_metodos_hoy():
    cierre = obtener_cierre_detallado()
    efectivo = cierre.get("Efectivo", 0.0)
    tarjeta = cierre.get("Tarjeta", 0.0)
    transferencia = cierre.get("Transferencia", 0.0)
    return efectivo, tarjeta, transferencia

def obtener_historial_ventas(fecha_inicio=None, fecha_fin=None):
    conexion = conectar()
    cursor = conexion.cursor()
    query = """
        SELECT v.fecha, p.nombre, v.cantidad, v.total, v.metodo_pago, v.usuario 
        FROM ventas v
        JOIN productos p ON v.producto_id = p.id
    """
    if fecha_inicio and fecha_fin:
        query += " WHERE date(v.fecha, 'localtime') BETWEEN ? AND ?"
        query += " ORDER BY v.fecha DESC"
        cursor.execute(query, (fecha_inicio, fecha_fin))
    else:
        query += " ORDER BY v.fecha DESC"
        cursor.execute(query)
    datos = cursor.fetchall()
    conexion.close()
    return datos

def obtener_ventas_ultimos_7_dias():
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT date(fecha, 'localtime') as dia, SUM(total) as total_dia
        FROM ventas
        WHERE date(fecha, 'localtime') >= date('now', 'localtime', '-6 days')
        GROUP BY dia
        ORDER BY dia ASC
    """)
    datos = cursor.fetchall()
    conexion.close()
    if not datos:
        hoy = datetime.date.today()
        datos = [( (hoy - datetime.timedelta(days=i)).strftime("%Y-%m-%d"), 0.0 ) for i in range(6, -1, -1)]
    return datos

def exportar_a_excel():
    try:
        conexion = conectar()
        df = pd.read_sql_query("SELECT codigo AS 'CÓDIGO', nombre AS 'PRODUCTO', stock AS 'STOCK', precio AS 'PRECIO' FROM productos WHERE stock >= 0", conexion)
        df.to_excel("Reporte_Inventario.xlsx", index=False)
        conexion.close()
        return True
    except Exception as e:
        print(f"Error al exportar: {e}")
        return False

# =========================================================
# --- GESTIÓN DE VENCIMIENTOS POR LOTES ---
# =========================================================
def registrar_vencimiento_lote(id_producto, cantidad, fecha_vencimiento):
    try:
        conexion = conectar()
        cursor = conexion.cursor()
        cursor.execute("""
            INSERT INTO vencimientos (producto_id, cantidad, fecha_vencimiento) 
            VALUES (?, ?, ?)
        """, (id_producto, cantidad, fecha_vencimiento.strip()))
        conexion.commit()
        conexion.close()
        return True
    except Exception as e:
        print(f"Error al registrar vencimiento: {e}")
        return False

def obtener_vencimientos_producto(id_producto):
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT id, cantidad, fecha_vencimiento 
        FROM vencimientos 
        WHERE producto_id = ? 
        ORDER BY fecha_vencimiento ASC
    """, (id_producto,))
    datos = cursor.fetchall()
    conexion.close()
    return datos

def obtener_vencimientos_proximos(dias=30):
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT p.proveedor, p.codigo, p.nombre, v.cantidad, v.fecha_vencimiento, v.id
        FROM vencimientos v
        JOIN productos p ON v.producto_id = p.id
        WHERE date(v.fecha_vencimiento) <= date('now', '+' || ? || ' days')
          AND v.cantidad > 0
          AND p.stock >= 0
        ORDER BY v.fecha_vencimiento ASC
    """, (dias,))
    datos = cursor.fetchall()
    conexion.close()
    return datos

def descontar_stock_vencimiento(id_vencimiento, cantidad_a_restar):
    try:
        conexion = conectar()
        cursor = conexion.cursor()
        cursor.execute("""
            UPDATE vencimientos 
            SET cantidad = MAX(0, cantidad - ?) 
            WHERE id = ?
        """, (cantidad_a_restar, id_vencimiento))
        conexion.commit()
        conexion.close()
        return True
    except Exception as e:
        print(f"Error al descontar lote: {e}")
        return False
    
def descontar_stock_vencimientos_fifo(id_producto, cantidad_a_descontar):
    conexion = conectar() 
    if not conexion:
        return False
    try:
        cursor = conexion.cursor()
        cursor.execute('''
            SELECT id, cantidad FROM vencimientos 
            WHERE producto_id = ? AND cantidad > 0
            ORDER BY fecha_vencimiento ASC
        ''', (id_producto,))
        lotes = cursor.fetchall()
        cant_pendiente = cantidad_a_descontar
        
        for lote_id, lote_cantidad in lotes:
            if cant_pendiente <= 0:
                break
            if lote_cantidad >= cant_pendiente:
                cursor.execute('UPDATE vencimientos SET cantidad = ? WHERE id = ?', (lote_cantidad - cant_pendiente, lote_id))
                cant_pendiente = 0
            else:
                cursor.execute('UPDATE vencimientos SET cantidad = 0 WHERE id = ?', (lote_id,))
                cant_pendiente -= lote_cantidad
                
        conexion.commit()
        return True
    except Exception as e:
        print(f"Error al descontar lotes FIFO: {e}")
        return False
    finally:
        conexion.close()

# =========================================================
# --- CONFIGURACIÓN FISCAL / SECCIÓN COMERCIAL (ARCA) ---
# =========================================================
def obtener_configuracion_comercio():
    """Devuelve los datos de configuración del comercio actual o None si no se configuró."""
    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("SELECT cuit, punto_venta, entorno, facturacion_activa FROM configuracion_comercio LIMIT 1")
    resultado = cursor.fetchone()
    conexion.close()
    if resultado:
        return {
            "cuit": resultado[0],
            "punto_venta": resultado[1],
            "entorno": resultado[2],
            "facturacion_activa": bool(resultado[3])
        }
    return None

def guardar_configuracion_comercio(cuit, punto_venta, entorno, facturacion_activa=0):
    """Inserta o actualiza la configuración del comercio actual."""
    try:
        conexion = conectar()
        cursor = conexion.cursor()
        cursor.execute("DELETE FROM configuracion_comercio")
        cursor.execute("""
            INSERT INTO configuracion_comercio (cuit, punto_venta, entorno, facturacion_activa)
            VALUES (?, ?, ?, ?)
        """, (cuit.strip(), int(punto_venta), entorno, int(facturacion_activa)))
        conexion.commit()
        conexion.close()
        return True
    except Exception as e:
        print(f"Error al guardar configuración de comercio: {e}")
        return False

def activar_facturacion():
    """Pinta en verde la bandera de facturación cuando la conexión con ARCA fue validada."""
    try:
        conexion = conectar()
        cursor = conexion.cursor()
        cursor.execute("UPDATE configuracion_comercio SET facturacion_activa = 1")
        conexion.commit()
        conexion.close()
        return True
    except Exception as e:
        print(f"Error al activar facturación: {e}")
        return False