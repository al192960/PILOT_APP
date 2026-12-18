import re
import socket
import urllib.request
from datetime import datetime
from pathlib import Path

import qrcode

from rutas import CARPETA_APP
from database import (
    conectar,
    obtener_configuracion,
    guardar_configuracion
)


# ==================================================
# CONFIGURACIÓN
# ==================================================

PUERTO_ZEBRA = 9100
TIMEOUT_SEGUNDOS = 5

# Carpeta donde se guardan las etiquetas en modo simulación
CARPETA_SIMULACION = (
    CARPETA_APP / "labels_simulated"
)

# Tamaños de etiqueta (ancho x alto, en pulgadas) y resolución
TAMANO_4X2 = "4x2"
TAMANO_4X6 = "4x6"
TAMANOS_ETIQUETA = (TAMANO_4X2, TAMANO_4X6)

DPMM = 8          # 8 = 203 dpi, 12 = 300 dpi

MODO_SIMULADO = "SIMULATED"
MODO_REAL = "REAL"


# ==================================================
# AJUSTES (se guardan en la tabla settings)
# ==================================================

def obtener_modo_zebra():

    # Hasta que se configure otra cosa, SIEMPRE simula.
    modo = obtener_configuracion("zebra_mode")

    return MODO_REAL if modo == MODO_REAL else MODO_SIMULADO


def guardar_modo_zebra(modo):

    if modo not in (MODO_SIMULADO, MODO_REAL):
        raise ValueError("Invalid printer mode.")

    guardar_configuracion("zebra_mode", modo)


def obtener_ip_zebra():

    return (obtener_configuracion("zebra_ip") or "").strip()


def guardar_ip_zebra(ip):

    guardar_configuracion("zebra_ip", ip.strip())


def obtener_tamano_etiqueta():

    # Hasta que se configure otra cosa, se usa 4x2.
    tamano = obtener_configuracion("zebra_label_size")

    return tamano if tamano in TAMANOS_ETIQUETA else TAMANO_4X2


def guardar_tamano_etiqueta(tamano):

    if tamano not in TAMANOS_ETIQUETA:
        raise ValueError("Invalid label size.")

    guardar_configuracion("zebra_label_size", tamano)


# ==================================================
# ENVÍO REAL POR RED
# ==================================================

def imprimir_zpl_red(zpl, ip=None, puerto=PUERTO_ZEBRA):

    ip = (ip or obtener_ip_zebra()).strip()

    if not ip:
        raise ValueError(
            "The printer IP address is not configured."
        )

    try:

        with socket.create_connection(
            (ip, puerto),
            timeout=TIMEOUT_SEGUNDOS
        ) as conexion:

            conexion.sendall(zpl.encode("utf-8"))

    except socket.timeout:

        raise ConnectionError(
            f"The printer at {ip} did not respond. "
            "Check that it is on and on the same network."
        )

    except OSError as error:

        raise ConnectionError(
            f"Could not connect to the printer at {ip}:{puerto} "
            f"({error})."
        )


# ==================================================
# SIMULACIÓN: guarda el ZPL en un archivo
# ==================================================

def guardar_zpl_simulado(zpl, nombre="label"):

    CARPETA_SIMULACION.mkdir(exist_ok=True)

    limpio = re.sub(r"[^A-Za-z0-9_-]", "_", str(nombre))
    sello = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    ruta = CARPETA_SIMULACION / f"{limpio}_{sello}.zpl"
    ruta.write_text(zpl, encoding="utf-8")

    return ruta


# ==================================================
# PUNTO ÚNICO DE IMPRESIÓN
# ==================================================

def imprimir_zpl(zpl, nombre="label"):

    """
    Simulado -> guarda el .zpl y devuelve la ruta.
    Real     -> lo envía a la Zebra y devuelve None.
    Si falla el modo real, lanza excepción (la tarima NO debe
    marcarse como PRINTED).
    """

    if obtener_modo_zebra() == MODO_REAL:

        imprimir_zpl_red(zpl)
        return None

    return guardar_zpl_simulado(zpl, nombre)


# ==================================================
# VISTA PREVIA (necesita internet; usa el servicio gratuito
# Labelary, que convierte ZPL a PNG). Usa solo datos de prueba:
# el contenido de la etiqueta se envía a ese servicio.
# ==================================================

def generar_vista_previa(zpl, ruta_png, tamano=TAMANO_4X2):

    url = (
        "http://api.labelary.com/v1/printers/"
        f"{DPMM}dpmm/labels/"
        f"{tamano}/0/"
    )

    solicitud = urllib.request.Request(
        url,
        data=zpl.encode("utf-8"),
        headers={"Accept": "image/png"},
        method="POST"
    )

    with urllib.request.urlopen(solicitud, timeout=15) as respuesta:
        Path(ruta_png).write_bytes(respuesta.read())

    return ruta_png


# ==================================================
# ETIQUETAS a 203 dpi
#   4x2 pulgadas: 812 x 406 puntos (zpl_tarima)
#   4x6 pulgadas: 812 x 1218 puntos (_zpl_tarima_4x6)
#
# 4x2:
# QR a la izquierda, datos a la derecha.
# Ajusta posiciones/tamaños para que coincida con tu
# etiqueta real (label_generator.py).
# ==================================================

def _escapar_zpl(texto):

    """Protege los caracteres especiales de ZPL (usa ^FH\\)."""

    return (
        str(texto)
        .replace("\\", "\\5C")
        .replace("^", "\\5E")
        .replace("~", "\\7E")
    )


def _magnificacion_qr(qr_data):

    # Más datos = QR más denso = módulos más pequeños para que
    # el QR siga cabiendo en los 406 puntos de alto.
    n = len(qr_data.encode("utf-8"))

    if n <= 300:
        return 5

    if n <= 450:
        return 4

    return 3


def _zpl_tarima_4x6(
    pid,
    destino,
    embalaje,
    peso,
    empleado,
    qr_data,
    wo,
    fecha
):

    """Destino arriba, datos en medio y el QR grande abajo, centrado."""

    # Cantidad de módulos del QR, para usar el mayor tamaño que
    # quepa en 640 puntos y centrarlo.
    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        border=0
    )
    qr.add_data(qr_data)
    qr.make(fit=True)

    mag = max(1, min(10, 640 // qr.modules_count))
    lado = qr.modules_count * mag
    qr_x = (812 - lado) // 2
    qr_y = 550 + (640 - lado) // 2

    # Textos largos usan una letra más angosta para caber.
    ancho_destino = min(150, 1290 // max(len(destino), 1))
    ancho_pid = min(50, 783 // max(len(pid), 1))

    datos = (
        ("PID:", pid),
        ("Embalaje:", embalaje),
        ("Peso:", f"{peso} lb"),
        ("Empleado:", empleado),
        ("WO:", wo),
        ("Fecha:", fecha),
    )

    lineas = "".join(
        f"^FO50,{y}^A0N,50,50^FH\\^FD{titulo}^FS\n"
        f"^FO320,{y}^A0N,50,{ancho_pid if titulo == 'PID:' else 50}"
        f"^FH\\^FD{_escapar_zpl(valor)}^FS\n"
        for y, (titulo, valor) in zip(
            range(215, 550, 55),
            datos
        )
    )

    return (
        "^XA\n"
        "^CI28\n"
        "^PW812\n"
        "^LL1218\n"
        "^LH0,0\n"
        f"^FO20,35^A0N,150,{ancho_destino}^FB772,1,0,C"
        f"^FH\\^FD{_escapar_zpl(destino)}^FS\n"
        "^FO40,195^GB732,4,4^FS\n"
        f"{lineas}"
        f"^FO{qr_x},{qr_y}^BQN,2,{mag}"
        f"^FH\\^FDMA,{_escapar_zpl(qr_data)}^FS\n"
        "^XZ"
    )


# Nombre del destino que se imprime en la etiqueta.
# Los códigos que no estén aquí se imprimen tal cual.
NOMBRES_DESTINO_ETIQUETA = {
    "LEED": "LEEDS",
    "CENT": "CENTRALIA",
}


def nombre_destino_etiqueta(codigo):

    codigo = str(codigo).strip()

    return NOMBRES_DESTINO_ETIQUETA.get(codigo.upper(), codigo)


def texto_wo(work_orders, max_caracteres):

    """
    Una sola WO se muestra; con más de una, "CONCENTRADO".
    Si la WO es más larga que max_caracteres, se recorta.
    """

    unicas = list(dict.fromkeys(
        str(wo).strip() for wo in work_orders if str(wo).strip()
    ))

    if not unicas:
        return ""

    if len(unicas) > 1:
        return "CONCENTRADO"

    return unicas[0][:max_caracteres]


def datos_wo_fecha(pid):

    """
    WO de la tarima y fecha/hora en que se generó su PID.
    Al reimprimir se conserva la fecha original. Si el PID no
    existe (etiqueta de prueba), usa la fecha y hora actuales.
    """

    conexion = conectar()

    try:

        fila = conexion.execute("""
            SELECT id, printed_at, created_at
            FROM pallets
            WHERE pallet_id = ?
        """, (
            pid,
        )).fetchone()

        if fila is None:
            return [], datetime.now()

        work_orders = [
            wo for (wo,) in conexion.execute("""
                SELECT work_order
                FROM pallet_items
                WHERE pallet_record_id = ?
                ORDER BY line_no
            """, (
                fila[0],
            ))
        ]

    finally:

        conexion.close()

    try:
        fecha = datetime.fromisoformat(fila[1] or fila[2])
    except (TypeError, ValueError):
        fecha = datetime.now()

    return work_orders, fecha


def texto_fecha(fecha):

    return fecha.strftime("%m/%d/%Y %H:%M")


def zpl_tarima(
    pid,
    destino,
    embalaje,
    peso_lb,
    empleado,
    qr_data,
    tamano=TAMANO_4X2,
    work_orders=(),
    fecha=None
):

    fecha = texto_fecha(fecha or datetime.now())
    destino = nombre_destino_etiqueta(destino)

    if tamano == TAMANO_4X6:

        return _zpl_tarima_4x6(
            pid,
            destino,
            embalaje,
            f"{float(peso_lb):g}",
            empleado,
            qr_data,
            texto_wo(work_orders, 21),
            fecha
        )

    mag = _magnificacion_qr(qr_data)
    peso = f"{float(peso_lb):g}"

    # Textos largos usan una letra más angosta para caber.
    ancho_destino = min(85, 730 // max(len(destino), 1))
    ancho_pid = min(36, 733 // max(len(pid), 1))

    return (
        "^XA\n"
        "^CI28\n"
        "^PW812\n"
        "^LL406\n"
        "^LH0,0\n"
        f"^FO20,20^BQN,2,{mag}^FH\\^FDMA,{_escapar_zpl(qr_data)}^FS\n"
        f"^FO350,15^A0N,85,{ancho_destino}"
        f"^FH\\^FD{_escapar_zpl(destino)}^FS\n"
        f"^FO350,110^A0N,36,{ancho_pid}^FH\\^FD{_escapar_zpl(pid)}^FS\n"
        f"^FO350,155^A0N,36,36^FH\\^FD{_escapar_zpl(embalaje)}^FS\n"
        f"^FO350,200^A0N,36,36^FH\\^FDPeso: {peso} lb^FS\n"
        f"^FO350,245^A0N,36,36^FH\\^FDEmp: {_escapar_zpl(empleado)}^FS\n"
        f"^FO350,290^A0N,36,36^FH\\^FDWO: "
        f"{_escapar_zpl(texto_wo(work_orders, 19))}^FS\n"
        f"^FO350,335^A0N,36,36^FH\\^FD{fecha}^FS\n"
        "^XZ"
    )


def imprimir_etiqueta_pid(
    pid,
    destino,
    embalaje,
    peso_lb,
    empleado,
    qr_data
):

    """
    Simulado -> guarda el .zpl.  Real -> imprime en la Zebra.
    Lanza excepción si falla el modo real.
    """

    work_orders, fecha = datos_wo_fecha(pid)

    zpl = zpl_tarima(
        pid,
        destino,
        embalaje,
        peso_lb,
        empleado,
        qr_data,
        obtener_tamano_etiqueta(),
        work_orders,
        fecha
    )

    return imprimir_zpl(zpl, nombre=pid)


def imprimir_etiqueta_prueba(modo, ip, tamano):

    """
    Prueba con los ajustes indicados, sin guardarlos.
    Simulado -> devuelve la ruta del .zpl.  Real -> devuelve None.
    """

    zpl = zpl_tarima(
        "PRUEBA-0001", "TEST", "Pallet", 1, "TEST", "PRUEBA-0001",
        tamano,
        ["TEST"]
    )

    if modo == MODO_REAL:

        imprimir_zpl_red(zpl, ip)
        return None

    return guardar_zpl_simulado(zpl, "PRUEBA-0001")


# ==================================================
# PRUEBAS
#   python zebra_printer.py sim            -> guarda ZPL de prueba
#   python zebra_printer.py preview        -> ZPL + PNG de vista previa
#   python zebra_printer.py 192.168.1.50   -> imprime en la Zebra real
# ==================================================

if __name__ == "__main__":

    import sys

    argumento = sys.argv[1] if len(sys.argv) > 1 else "sim"

    qr_prueba = (
        '{"version":1,"pid":"100726-HUS-0001","destination":"AIKN",'
        '"packaging":"Pallet","weight_lb":50.5,"employee_id":"1001",'
        '"items":[{"material":"1234567","quantity":10.0,'
        '"work_order":"WO123"}]}'
    )

    zpl = zpl_tarima(
        "100726-HUS-0001", "AIKN", "Pallet", 50.5, "1001", qr_prueba
    )

    if argumento in ("sim", "preview"):

        ruta = guardar_zpl_simulado(zpl, "100726-HUS-0001")
        print("ZPL saved:", ruta)

        if argumento == "preview":

            try:
                png = generar_vista_previa(zpl, ruta.with_suffix(".png"))
                print("Preview saved:", png)
            except Exception as error:
                print("Preview failed (needs internet):", error)

    else:

        try:
            imprimir_zpl_red(zpl, argumento)
            print(f"Label sent to {argumento}:{PUERTO_ZEBRA}")
        except Exception as error:
            print("ERROR:", error)
            raise SystemExit(1)

        guardar_ip_zebra(argumento)
        guardar_modo_zebra(MODO_REAL)
        print("IP saved and mode set to REAL.")
