from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from rutas import CARPETA_APP
from zebra_printer import (
    TAMANO_4X6,
    obtener_tamano_etiqueta,
    datos_wo_fecha,
    nombre_destino_etiqueta,
    texto_wo,
    texto_fecha
)


CARPETA_PROYECTO = CARPETA_APP

CARPETA_QR = CARPETA_PROYECTO / "qr"

CARPETA_LABELS = CARPETA_PROYECTO / "labels"


# -----------------------------------
# CONFIGURACIÓN DE VISTA PREVIA
# -----------------------------------

# Vista previa de la etiqueta de 4 x 2 pulgadas.
# La de 4 x 6 se dibuja en _generar_etiqueta_4x6.
ANCHO = 1200
ALTO = 600


# -----------------------------------
# FUENTES
# -----------------------------------

def cargar_fuente(nombre, tamaño):

    ruta = Path("C:/Windows/Fonts") / nombre

    if ruta.exists():

        return ImageFont.truetype(
            str(ruta),
            tamaño
        )

    return ImageFont.load_default()


FUENTE_PID = cargar_fuente(
    "arialbd.ttf",
    72
)

FUENTE_CAMPO = cargar_fuente(
    "arialbd.ttf",
    34
)

FUENTE_VALOR = cargar_fuente(
    "arial.ttf",
    34
)


# -----------------------------------
# ETIQUETA 4 x 6
# -----------------------------------

def _generar_etiqueta_4x6(
    pid,
    destination,
    packaging,
    weight_lb,
    employee_id,
    ruta_qr,
    wo,
    fecha
):

    ancho, alto = 1200, 1800

    imagen = Image.new(
        "RGB",
        (ancho, alto),
        "white"
    )

    dibujo = ImageDraw.Draw(
        imagen
    )

    dibujo.rectangle(
        (10, 10, ancho - 10, alto - 10),
        outline="black",
        width=4
    )

    # Destino arriba, grande. Se reduce la letra si no cabe.
    tamano_pid = 190

    while True:

        fuente_pid = cargar_fuente(
            "arialbd.ttf",
            tamano_pid
        )

        ancho_pid = dibujo.textlength(
            destination,
            font=fuente_pid
        )

        if ancho_pid <= ancho - 100 or tamano_pid <= 40:
            break

        tamano_pid -= 5

    dibujo.text(
        ((ancho - ancho_pid) // 2, 20),
        destination,
        font=fuente_pid,
        fill="black"
    )

    dibujo.line(
        (50, 230, ancho - 50, 230),
        fill="black",
        width=5
    )

    fuente_campo = cargar_fuente("arialbd.ttf", 64)
    fuente_valor = cargar_fuente("arial.ttf", 64)

    datos = (
        ("PID:", pid),
        ("PKG:", packaging),
        ("WT:", f"{weight_lb} LB"),
        ("USER:", employee_id),
        ("WO:", wo),
        ("DATE:", fecha)
    )

    for numero, (campo, valor) in enumerate(datos):

        y = 265 + numero * 80

        dibujo.text(
            (75, y),
            campo,
            font=fuente_campo,
            fill="black"
        )

        dibujo.text(
            (360, y),
            str(valor),
            font=fuente_valor,
            fill="black"
        )

    qr_size = 980

    qr = Image.open(
        ruta_qr
    ).convert(
        "RGB"
    ).resize(
        (qr_size, qr_size),
        Image.NEAREST
    )

    imagen.paste(
        qr,
        ((ancho - qr_size) // 2, 770)
    )

    ruta_salida = CARPETA_LABELS / f"{pid}.png"

    imagen.save(
        ruta_salida
    )

    return ruta_salida


# -----------------------------------
# GENERAR ETIQUETA
# -----------------------------------

def generar_etiqueta(
    pid,
    destination,
    packaging,
    weight_lb,
    employee_id
):

    CARPETA_LABELS.mkdir(
        parents=True,
        exist_ok=True
    )

    ruta_qr = (
        CARPETA_QR
        / f"{pid}.png"
    )

    if not ruta_qr.exists():

        raise FileNotFoundError(
            f"QR not found: {ruta_qr}"
        )

    work_orders, fecha = datos_wo_fecha(pid)
    fecha = texto_fecha(fecha)
    destination = nombre_destino_etiqueta(destination)

    if obtener_tamano_etiqueta() == TAMANO_4X6:

        return _generar_etiqueta_4x6(
            pid,
            destination,
            packaging,
            weight_lb,
            employee_id,
            ruta_qr,
            texto_wo(work_orders, 21),
            fecha
        )

    imagen = Image.new(
        "RGB",
        (ANCHO, ALTO),
        "white"
    )

    dibujo = ImageDraw.Draw(
        imagen
    )

    # -----------------------------------
    # BORDE
    # -----------------------------------

    dibujo.rectangle(
        (
            10,
            10,
            ANCHO - 10,
            ALTO - 10
        ),
        outline="black",
        width=4
    )

    # -----------------------------------
    # PID
    # -----------------------------------

    # Arriba va el destino, para identificarlo a primera vista
    bbox = dibujo.textbbox(
        (0, 0),
        destination,
        font=FUENTE_PID
    )

    ancho_pid = (
        bbox[2] - bbox[0]
    )

    x_pid = (
        ANCHO - ancho_pid
    ) // 2

    dibujo.text(
        (x_pid, 30),
        destination,
        font=FUENTE_PID,
        fill="black"
    )

    # Línea separadora

    dibujo.line(
        (
            40,
            125,
            ANCHO - 40,
            125
        ),
        fill="black",
        width=3
    )

    # -----------------------------------
    # DATOS
    # -----------------------------------

    dibujo.text(
        (50, 165),
        "PID:",
        font=FUENTE_CAMPO,
        fill="black"
    )

    dibujo.text(
        (185, 165),
        str(pid),
        font=FUENTE_VALOR,
        fill="black"
    )

    dibujo.text(
        (50, 230),
        "PKG:",
        font=FUENTE_CAMPO,
        fill="black"
    )

    dibujo.text(
        (185, 230),
        str(packaging),
        font=FUENTE_VALOR,
        fill="black"
    )

    dibujo.text(
        (50, 295),
        "WT:",
        font=FUENTE_CAMPO,
        fill="black"
    )

    dibujo.text(
        (185, 295),
        f"{weight_lb} LB",
        font=FUENTE_VALOR,
        fill="black"
    )

    dibujo.text(
        (50, 360),
        "USER:",
        font=FUENTE_CAMPO,
        fill="black"
    )

    dibujo.text(
        (185, 360),
        str(employee_id),
        font=FUENTE_VALOR,
        fill="black"
    )

    dibujo.text(
        (50, 425),
        "WO:",
        font=FUENTE_CAMPO,
        fill="black"
    )

    dibujo.text(
        (185, 425),
        texto_wo(work_orders, 19),
        font=FUENTE_VALOR,
        fill="black"
    )

    dibujo.text(
        (50, 490),
        "DATE:",
        font=FUENTE_CAMPO,
        fill="black"
    )

    dibujo.text(
        (185, 490),
        fecha,
        font=FUENTE_VALOR,
        fill="black"
    )

    # -----------------------------------
    # QR
    # -----------------------------------

    qr = Image.open(
        ruta_qr
    ).convert(
        "RGB"
    )

    qr_size = 390

    qr = qr.resize(
        (
            qr_size,
            qr_size
        )
    )

    qr_x = (
        ANCHO
        - qr_size
        - 60
    )

    qr_y = 155

    imagen.paste(
        qr,
        (
            qr_x,
            qr_y
        )
    )

    # -----------------------------------
    # GUARDAR
    # -----------------------------------

    ruta_salida = (
        CARPETA_LABELS
        / f"{pid}.png"
    )

    imagen.save(
        ruta_salida
    )

    return ruta_salida