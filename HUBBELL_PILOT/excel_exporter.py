import re
from copy import copy
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from rutas import CARPETA_APP
from database import (
    conectar,
    obtener_valor_transferencia,
    obtener_transferencias,
    CLAVES_TRANSFERENCIA
)


# ==================================================
# CONFIGURACIÓN DE TU PLANTILLA  (EDITA ESTA SECCIÓN)
# ==================================================

PLANTILLA_PACKING = (
    CARPETA_APP / "packing_template.xlsx"
)

# Nombre de la hoja donde se escribe. None = la hoja activa.
HOJA_PLANTILLA = None

# --------------------------------------------------
# CELDAS FIJAS: "campo": "CELDA"
#   "date", "user_name", "user_id", "total_pallets",
#   "total_lines", "total_qty", "destination", "num_tlal"
# --------------------------------------------------
CELDAS_FIJAS = {
    "date": "K8",
    "user_name": "K2",
    "num_tlal": "K5",
    "total_pallets": "G37",
    "destination": "E7",
}

# --------------------------------------------------
# TABLA: una fila por cada línea de cada pallet escaneado.
# "campo": "COLUMNA"
#   "pallet_id", "destination", "packaging", "weight",
#   "line", "material", "description", "quantity",
#   "work_order", "employee_id", "employee_name",
#   "created_at", "printed_at", "status",
#   "uom"           unidad de medida (UNIDAD_MEDIDA) en todas
#   "pallet_count"  un 1 en la primera fila de cada pallet
#   "pallet_weight" el peso, en la misma fila que el 1
# --------------------------------------------------
TABLA = {
    "fila_inicial": 11,
    "columnas": {
        "pallet_id": "B",
        "material": "C",
        "quantity": "E",
        "uom": "F",
        "packaging": "G",
        "pallet_count": "H",
        "pallet_weight": "I",
        "work_order": "L",
    },
}

UNIDAD_MEDIDA = "EA"

CAMPOS_CALCULADOS = ("uom", "pallet_count", "pallet_weight")

# Última fila disponible en la plantilla. None = sin límite.
FILA_MAXIMA = 36

COPIAR_ESTILO_FILAS = True


# ==================================================
# CONSULTA DE DATOS
# ==================================================

# El orden de estas columnas debe coincidir con CAMPOS.
CONSULTA_ESCANEOS = """
    SELECT
        p.pallet_id,
        d.code,
        u.employee_id,
        u.name,
        p.packaging_type,
        p.weight_lb,
        i.material,
        i.quantity,
        i.work_order,
        p.qr_data,
        i.batch
    FROM pallets p
    JOIN users u
        ON u.id = p.user_id
    JOIN destinations d
        ON d.id = p.destination_id
    LEFT JOIN pallet_items i
        ON i.pallet_record_id = p.id
"""

ORDEN_ESCANEOS = "ORDER BY p.id"

CAMPOS = [
    "pallet_id",
    "destination",
    "employee_id",
    "employee_name",
    "packaging",
    "weight",
    "material",
    "quantity",
    "work_order",
    "qr_data",
    "batch",
]


def obtener_escaneos(pallet_ids=None):

    """
    Si pallet_ids es None devuelve todos los pallets.
    Si recibe una lista, devuelve solo esos, en el mismo orden
    en que fueron escaneados.
    """

    consulta = CONSULTA_ESCANEOS
    parametros = ()

    if pallet_ids is not None:

        if not pallet_ids:
            return []

        marcas = ",".join("?" * len(pallet_ids))
        consulta += f" WHERE p.pallet_id IN ({marcas}) "
        parametros = tuple(pallet_ids)

    consulta += " " + ORDEN_ESCANEOS

    conexion = conectar()

    try:
        cursor = conexion.cursor()
        cursor.execute(consulta, parametros)
        filas = cursor.fetchall()
    finally:
        conexion.close()

    if pallet_ids is not None:

        posicion = {pid: i for i, pid in enumerate(pallet_ids)}
        filas.sort(key=lambda f: posicion.get(f[0], 10**9))

    return filas


def _a_diccionarios(registros):

    return [dict(zip(CAMPOS, fila)) for fila in registros]


def filas_packing(pallet_ids):

    """
    Devuelve las filas tal como se escribirán en la tabla del
    packing list: lista de dicts con todos los campos.
    Se usa también para la vista previa.
    """

    return _calcular_campos(
        _a_diccionarios(obtener_escaneos(pallet_ids))
    )


def _calcular_campos(filas):

    """
    Agrega "uom", y en la primera fila de cada pallet
    "pallet_count" (1) y "pallet_weight" (peso).
    """

    vistos = set()

    for fila in filas:

        fila["uom"] = UNIDAD_MEDIDA

        if fila["pallet_id"] in vistos:
            fila["pallet_count"] = None
            fila["pallet_weight"] = None
        else:
            fila["pallet_count"] = 1
            fila["pallet_weight"] = fila["weight"]
            vistos.add(fila["pallet_id"])

    return filas


# ==================================================
# 1) HOJA DEL PACKING LIST (plantilla)
# ==================================================

def _escribir(hoja, celda, valor):

    try:
        hoja[celda] = valor
    except AttributeError:
        raise ValueError(
            f"Cell {celda} is part of a merged range. "
            "Use the top-left cell of the merged range."
        )


def _llenar_packing(wb, filas, usuario, num_tlal=""):

    if HOJA_PLANTILLA is None:
        hoja = wb.active
    else:
        if HOJA_PLANTILLA not in wb.sheetnames:
            raise ValueError(
                f"Sheet '{HOJA_PLANTILLA}' not found in the template."
            )
        hoja = wb[HOJA_PLANTILLA]

    usuario = usuario or {}

    # ---------- celdas fijas ----------

    total_cantidad = sum((f["quantity"] or 0) for f in filas)

    valores_fijos = {
        "date": datetime.now().strftime("%m/%d/%Y %H:%M"),
        "user_name": usuario.get("name", ""),
        "user_id": usuario.get("employee_id", ""),
        "total_pallets": len({f["pallet_id"] for f in filas}),
        "total_lines": sum(
            1 for f in filas if f["material"] is not None
        ),
        "total_qty": total_cantidad,
        "destination": filas[0]["destination"] if filas else "",
        "num_tlal": num_tlal,
    }

    for campo, celda in CELDAS_FIJAS.items():

        if campo not in valores_fijos:
            raise ValueError(
                f"Unknown fixed field '{campo}' in CELDAS_FIJAS."
            )

        _escribir(hoja, celda, valores_fijos[campo])

    # ---------- tabla ----------

    fila_inicial = TABLA["fila_inicial"]
    columnas = TABLA["columnas"]

    for campo in columnas:
        if campo not in (*CAMPOS, *CAMPOS_CALCULADOS):
            raise ValueError(
                f"Unknown table field '{campo}' in TABLA."
            )

    if FILA_MAXIMA is not None:

        ultima = fila_inicial + len(filas) - 1

        if ultima > FILA_MAXIMA:
            raise ValueError(
                f"The data needs rows up to {ultima}, but the "
                f"template only allows up to row {FILA_MAXIMA}."
            )

    for i, fila in enumerate(filas):

        numero_fila = fila_inicial + i

        for campo, columna in columnas.items():

            celda = hoja[f"{columna}{numero_fila}"]

            if COPIAR_ESTILO_FILAS and numero_fila != fila_inicial:
                origen = hoja[f"{columna}{fila_inicial}"]
                if origen.has_style:
                    celda._style = copy(origen._style)

            valor = fila[campo]
            celda.value = "" if valor is None else valor


# ==================================================
# 2) HOJA TRANSFER (dentro del mismo Excel)
# ==================================================

NOMBRE_HOJA_TRANSFER = "TRANSFER"

FUENTE = "Arial"
COLOR_ENCABEZADO = "1F4E78"

BORDE = Border(
    left=Side(style="thin", color="BFBFBF"),
    right=Side(style="thin", color="BFBFBF"),
    top=Side(style="thin", color="BFBFBF"),
    bottom=Side(style="thin", color="BFBFBF"),
)

# "Ma." y "OK" se dejan vacíos para llenarse a mano.
# SLoc depende del destino; Plnt y SLoc Transfer son fijos.
# Los dos Batch llevan el batch del material (opcional).
COLUMNAS_TRANSFER = [
    ("Line", 8),
    ("Material", 22),
    ("Ma.", 10),
    ("OK", 8),
    ("Qty", 12),
    ("SLoc", 12),
    ("Plnt", 12),
    ("SLoc Transfer", 16),
    ("Batch", 14),
    ("Batch", 14),
]


class SlocNoConfigurado(ValueError):

    """Hay tarimas con destinos que no tienen SLoc asignado."""

    def __init__(self, destinos):

        self.destinos = sorted(destinos)

        super().__init__(
            "No SLoc configured for: " + ", ".join(self.destinos)
        )


def agregar_hoja_transfer(wb, registros):

    """Una fila por material; el SLoc depende del destino."""

    filas = [
        f for f in _a_diccionarios(registros)
        if f["material"] is not None
    ]

    slocs = {
        codigo: sloc
        for codigo, sloc, _ in obtener_transferencias()
    }

    sin_sloc = {
        f["destination"] for f in filas
        if not slocs.get(f["destination"])
    }

    if sin_sloc:
        raise SlocNoConfigurado(sin_sloc)

    plnt, sloc_transfer = (
        obtener_valor_transferencia(clave)
        for clave in CLAVES_TRANSFERENCIA
    )

    hoja = wb.create_sheet(NOMBRE_HOJA_TRANSFER)

    hoja.append([titulo for titulo, _ in COLUMNAS_TRANSFER])

    for fila in filas:

        batch = fila["batch"] or ""

        # La columna Line siempre va vacía
        hoja.append([
            None,
            fila["material"],
            "",
            "",
            fila["quantity"],
            slocs[fila["destination"]],
            plnt,
            sloc_transfer,
            batch,
            batch,
        ])

    for fila_hoja in hoja.iter_rows():

        for celda in fila_hoja:

            celda.font = Font(name=FUENTE, size=10)
            celda.border = BORDE

            # Texto: conserva ceros a la izquierda (ej. 0001)
            if isinstance(celda.value, str):
                celda.number_format = "@"

    for col, (_, ancho) in enumerate(COLUMNAS_TRANSFER, start=1):

        celda = hoja.cell(row=1, column=col)
        celda.font = Font(name=FUENTE, bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor=COLOR_ENCABEZADO)
        celda.alignment = Alignment(
            horizontal="center", vertical="center"
        )

        hoja.column_dimensions[get_column_letter(col)].width = ancho

    hoja.freeze_panes = "A2"

    return hoja


# ==================================================
# 3) NOMBRE DEL ARCHIVO: fecha_consecutivo_destino_usuario
# ==================================================

def _limpiar_nombre(texto):

    """Deja solo letras, números y guion (sin '_' para no romper el formato)."""

    texto = re.sub(r"[^A-Za-z0-9-]+", "-", str(texto or "")).strip("-")

    return texto or "NA"


def _nombre_archivo(carpeta, destino, usuario):

    fecha = datetime.now().strftime("%Y%m%d")

    patron = re.compile(rf"^{fecha}_(\d+)_")

    mayor = 0

    for archivo in Path(carpeta).glob(f"{fecha}_*.xlsx"):

        coincidencia = patron.match(archivo.name)

        if coincidencia:
            mayor = max(mayor, int(coincidencia.group(1)))

    consecutivo = mayor + 1

    usuario = usuario or {}

    return Path(carpeta) / (
        f"{fecha}_{consecutivo:03d}_"
        f"{_limpiar_nombre(destino)}_"
        f"{_limpiar_nombre(usuario.get('employee_id'))}.xlsx"
    )


# ==================================================
# 4) GENERAR EL ARCHIVO ÚNICO (2 hojas)
# ==================================================

def generar_excel_final(
    carpeta,
    pallet_ids=None,
    ruta_plantilla=None,
    usuario=None,
    num_tlal=""
):

    ruta_plantilla = Path(ruta_plantilla or PLANTILLA_PACKING)

    if not ruta_plantilla.exists():
        raise FileNotFoundError(
            f"Template not found: {ruta_plantilla}"
        )

    registros = obtener_escaneos(pallet_ids)

    filas = _calcular_campos(_a_diccionarios(registros))

    destino = filas[0]["destination"] if filas else ""

    ruta_salida = _nombre_archivo(carpeta, destino, usuario)

    wb = load_workbook(ruta_plantilla)

    try:

        _llenar_packing(wb, filas, usuario, num_tlal)
        agregar_hoja_transfer(wb, registros)

        wb.save(ruta_salida)

    finally:
        wb.close()

    return ruta_salida
