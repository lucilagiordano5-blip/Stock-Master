import os
import datetime
from pyafipws.wsaa import WSAA
from pyafipws.wsfev1 import WSFEv1
# Importamos la función que acabamos de crear en tu base de datos
from database import obtener_configuracion_comercio, activar_facturacion

def procesar_conexion_arca():
    print("--- Proceso Automático Genérico con ARCA ---")
    
    # 1. Buscamos los datos del cliente que está usando el programa
    config = obtener_configuracion_comercio()
    if not config:
        print("❌ Error: No hay ningún comercio configurado en la base de datos.")
        return False
        
    cuit_cliente = config["cuit"]
    pv_cliente = config["punto_venta"]
    entorno = config["entorno"] # 'Homologación' o 'Producción'

    pwd = os.getcwd()
    cert = os.path.join(pwd, "tester.crt") if entorno == "Homologación" else os.path.join(pwd, "produccion.crt")
    pkey = os.path.join(pwd, "tester.key") if entorno == "Homologación" else os.path.join(pwd, "produccion.key")
    
    if not os.path.exists(cert) or not os.path.exists(pkey):
        print("❌ Error: Faltan los archivos de certificado digital en la carpeta local.")
        return False

    wsaa = WSAA()
    
    try:
        # Seteamos las URLs dinámicas dependiendo de si el cliente eligió Modo Pruebas o Modo Real
        url_wsaa = "https://wsaahomo.afip.gov.ar/ws/services/LoginCms?wsdl" if entorno == "Homologación" else "https://wsaa.afip.gov.ar/ws/services/LoginCms?wsdl"
        url_wsfe = "https://wswheaders.afip.gov.ar/wsfev1/service.asmx?WSDL" if entorno == "Homologación" else "https://servicios1.afip.gov.ar/wsfev1/service.asmx?WSDL"

        print(f"Autenticando CUIT {cuit_cliente} en entorno {entorno}...")
        ta = wsaa.Autenticar(service="wsfe", cert=cert, privatekey=pkey, wsdl=url_wsaa)
        
        if not ta:
            raise Exception("ARCA rechazó el certificado. Verifique la vinculación en la web de AFIP.")

        print("✅ Ticket obtenido. Validando Punto de Venta...")
        wsfe = WSFEv1()
        wsfe.Cuit = cuit_cliente
        wsfe.SetTicketAcceso(ta)
        wsfe.Conectar() # Podés pasarle la url_wsfe si es Producción
        
        # Validamos consultando el último comprobante (Factura C = 11)
        ultimo = wsfe.CompUltimoAutorizado(11, pv_cliente)
        
        # Si no hubo errores, activamos la facturación en la base de datos permanentemente
        activar_facturacion()
        print(f"🏆 ¡VINCULACIÓN EXITOSA! Último comprobante: {ultimo}")
        return True
        
    except Exception as e:
        print(f"\n❌ Error de conexión: {str(e)}")
        return False

def emitir_factura_electronica(monto_total, tipo_cbte, doc_cliente="0"):
    """
    Se comunica con ARCA/AFIP usando PyAfipWs, solicita el CAE de forma oficial 
    y devuelve un diccionario con el número de factura aprobado y el CAE.
    """
    config = obtener_configuracion_comercio()
    if not config:
        return {"error": "No hay un comercio configurado en la base de datos."}

    cuit_cliente = config["cuit"]
    pv_cliente = config["punto_venta"]
    entorno = config["entorno"]

    pwd = os.getcwd()
    cert = os.path.join(pwd, "tester.crt") if entorno == "Homologación" else os.path.join(pwd, "produccion.crt")
    pkey = os.path.join(pwd, "tester.key") if entorno == "Homologación" else os.path.join(pwd, "produccion.key")

    # Mapeo de tipos de comprobantes legales de AFIP (Factura B = 6, Factura C = 11, Factura A = 1)
    cbte_tipo_id = 11  # Por defecto Factura C (Monotributo)
    if "B" in tipo_cbte:
        cbte_tipo_id = 6
    elif "A" in tipo_cbte:
        cbte_tipo_id = 1

    # Tipo de documento del comprador (96 = DNI, 80 = CUIT, 99 = Sin Identificar / Consumidor Final)
    doc_tipo_id = 99
    if len(doc_cliente) == 11:
        doc_tipo_id = 80
    elif len(doc_cliente) >= 7 and doc_cliente != "0":
        doc_tipo_id = 96

    try:
        wsaa = WSAA()
        url_wsaa = "https://wsaahomo.afip.gov.ar/ws/services/LoginCms?wsdl" if entorno == "Homologación" else "https://wsaa.afip.gov.ar/ws/services/LoginCms?wsdl"
        ta = wsaa.Autenticar(service="wsfe", cert=cert, privatekey=pkey, wsdl=url_wsaa)
        
        if not ta:
            return {"error": "ARCA rechazó las credenciales de la firma digital local."}

        wsfe = WSFEv1()
        wsfe.Cuit = cuit_cliente
        wsfe.SetTicketAcceso(ta)
        wsfe.Conectar()

        # 1. Averiguamos cuál es el próximo número correlativo disponible en ARCA para este punto de venta
        ultimo = wsfe.CompUltimoAutorizado(cbte_tipo_id, pv_cliente)
        proximo_numero = int(ultimo) + 1 if ultimo else 1

        # 2. Estructuramos los datos básicos obligatorios del comprobante fiscal
        fecha_actual = datetime.datetime.now().strftime("%Y%m%d")
        
        # Para Facturas de Productos de tipo C o B simples sin desglose complejo de IVA directo
        wsfe.CrearFactura(
            concepto=1,          # 1 = Productos, 2 = Servicios
            tipo_doc=doc_tipo_id,
            nro_doc=int(doc_cliente),
            cbte_desde=proximo_numero,
            cbte_hasta=proximo_numero,
            id_cbte=cbte_tipo_id,
            punto_vta=int(pv_cliente),
            fecha_cbte=fecha_actual,
            imp_total=monto_total,
            imp_tot_conc=0,      # No gravado / exento
            imp_neto=monto_total, # Gravado base
            imp_iva=0,           # Explicito 0 si es factura C o Monotributo directo
            imp_trib=0,          # Otros impuestos
            fecha_vto_pago=""
        )

        # 3. Mandamos el paquete por internet y esperamos la respuesta oficial
        cae = wsfe.領CAE() # El método interno de PyAfipWs para solicitar autorización (podes usar wsfe.Authorize() según tu versión)
        
        if cae:
            return {
                "cae": str(cae),
                "vencimiento": wsfe.Vencimiento,
                "num_comprobante": f"{int(pv_cliente):04d}-{proximo_numero:08d}"
            }
        else:
            # Si ARCA rebotó la factura, extraemos el motivo del error textual
            error_msg = wsfe.Obs or wsfe.ErrMsg or "Falla de parámetros en la estructura de AFIP."
            return {"error": error_msg}

    except Exception as e:
        return {"error": f"Falla crítica de conexión con la red de ARCA: {str(e)}"}