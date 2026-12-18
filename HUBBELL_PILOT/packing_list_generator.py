import json
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime
from pathlib import Path

from database import conectar
from excel_exporter import (
    generar_excel_final,
    SlocNoConfigurado,
    filas_packing,
    PLANTILLA_PACKING,
    TABLA,
    FILA_MAXIMA,
)
from translations import tr
from ui_branding import mostrar_logo

TEXTOS = {
    "en": {
        "scan_qr": "Scan QR",
        "scan_here": "Scan here:",
        "ready": "Ready. Scan the first QR code.",
        "scanned_pallets": "Scanned pallets",
        "pallet_id": "Pallet ID",
        "destination": "Destination",
        "packaging": "Packaging",
        "weight": "Weight (lb)",
        "status": "Status",
        "scanned_at": "Scanned at",
        "packing_preview": "Packing list preview",
        "material": "Material",
        "description": "Description",
        "line": "Line",
        "quantity": "Quantity",
        "work_order": "WO",
        "employee_id": "Employee ID",
        "employee_name": "Employee",
        "created_at": "Created at",
        "printed_at": "Printed at",
        "remove_selected": "Remove selected",
        "clear_all": "Clear all",
        "generate_excel": "Generate Excel file",
        "pallets_scanned": "Pallets scanned: {n}",
        "preview_totals": (
            "Pallets: {pallets}  |  Rows: {rows}  |  "
            "Total quantity: {qty}  |  Total weight: {weight} lb"
        ),
        "preview_overflow": (
            "  |  WARNING: {rows} rows, the template allows only {max}"
        ),
        "qr_not_recognized": "QR not recognized: {code}",
        "already_scanned": "Already scanned: {pid}",
        "wrong_destination": "{pid} is going to {dest}. This list only accepts {expected}.",
        "added": "Added: {pid}",
        "removed": "Removed: {pid}",
        "list_cleared": "List cleared.",
        "select_pallet_title": "Select pallet",
        "select_pallet": "Select a pallet from the list first.",
        "clear_confirm": "Remove all scanned pallets from the list?",
        "nothing_title": "Nothing scanned",
        "nothing_message": "Scan at least one QR code first.",
        "select_template": "Select the packing list template",
        "select_folder": "Select destination folder",
        "export_error_title": "Export error",
        "cannot_write": "Cannot write the file. Close it in Excel and try again.",
        "num_tlal": "NUM. TLAL:",
        "num_tlal_required": "Enter the NUM. TLAL first.",
        "uom": "UoM",
        "pallet_count": "Pallets",
        "pallet_weight": "Weight (lb)",
        "no_sloc": (
            "No SLoc is configured for: {destinations}.\n"
            "An administrator can add it in "
            "Administration > Transfers."
        ),
        "export_done_title": "Export completed",
        "leave_title": "Leave",
        "leave_message": (
            "There are scanned pallets that have not been exported.\n"
            "If you leave, the list will be lost. Continue?"
        ),
    },
    "es": {
        "scan_qr": "Escanear QR",
        "scan_here": "Escanea aquí:",
        "ready": "Listo. Escanea el primer código QR.",
        "scanned_pallets": "Pallets escaneados",
        "pallet_id": "Pallet ID",
        "destination": "Destino",
        "packaging": "Embalaje",
        "weight": "Peso (lb)",
        "status": "Estado",
        "scanned_at": "Escaneado a las",
        "packing_preview": "Vista previa del packing list",
        "material": "Material",
        "description": "Descripción",
        "line": "Línea",
        "quantity": "Cantidad",
        "work_order": "WO",
        "employee_id": "ID empleado",
        "employee_name": "Empleado",
        "created_at": "Creado",
        "printed_at": "Impreso",
        "remove_selected": "Quitar seleccionado",
        "clear_all": "Limpiar todo",
        "generate_excel": "Generar archivo Excel",
        "pallets_scanned": "Pallets escaneados: {n}",
        "preview_totals": (
            "Pallets: {pallets}  |  Filas: {rows}  |  "
            "Cantidad total: {qty}  |  Peso total: {weight} lb"
        ),
        "preview_overflow": (
            "  |  AVISO: {rows} filas, la plantilla solo permite {max}"
        ),
        "qr_not_recognized": "QR no reconocido: {code}",
        "already_scanned": "Ya fue escaneado: {pid}",
        "wrong_destination": "{pid} va a {dest}. Esta lista solo acepta {expected}.",
        "added": "Agregado: {pid}",
        "removed": "Quitado: {pid}",
        "list_cleared": "Lista limpiada.",
        "select_pallet_title": "Selecciona un pallet",
        "select_pallet": "Primero selecciona un pallet de la lista.",
        "clear_confirm": "¿Quitar todos los pallets escaneados de la lista?",
        "nothing_title": "Nada escaneado",
        "nothing_message": "Escanea al menos un código QR primero.",
        "select_template": "Selecciona la plantilla del packing list",
        "select_folder": "Selecciona la carpeta de destino",
        "export_error_title": "Error al exportar",
        "cannot_write": "No se puede escribir el archivo. Ciérralo en Excel e inténtalo de nuevo.",
        "num_tlal": "NUM. TLAL:",
        "num_tlal_required": "Primero escribe el NUM. TLAL.",
        "uom": "Unidad",
        "pallet_count": "Pallets",
        "pallet_weight": "Peso (lb)",
        "no_sloc": (
            "No hay SLoc configurado para: {destinations}.\n"
            "Un administrador puede agregarlo en "
            "Administración > Transferencias."
        ),
        "export_done_title": "Exportación completada",
        "leave_title": "Salir",
        "leave_message": (
            "Hay pallets escaneados que no se han exportado.\n"
            "Si sales, la lista se perderá. ¿Continuar?"
        ),
    },
}


def a_numero(valor):

    """Convierte a número; si no se puede, devuelve 0."""

    try:
        return float(valor)
    except (ValueError, TypeError):
        return 0.0


def formatear_numero(valor):

    """Muestra enteros sin decimales (120.0 -> 120)."""

    if float(valor).is_integer():
        return str(int(valor))

    return f"{valor:,.2f}"


def _indice_columna(letras):

    """'A' -> 1, 'B' -> 2, 'AA' -> 27 (para ordenar como en el Excel)."""

    numero = 0

    for letra in letras.upper():
        numero = numero * 26 + (ord(letra) - 64)

    return numero


class PackingListGenerator:

    """
    Ventana para escanear muchos QR de pallets (con lector USB que
    escribe como teclado + Enter), mostrarlos en pantalla, guardarlos
    temporalmente en memoria, ver una vista previa del packing list
    y al final generar un solo archivo Excel de dos hojas.
    """

    def __init__(
        self,
        ventana,
        usuario_actual,
        volver_menu,
        idioma="en"
    ):

        self.ventana = ventana
        self.usuario_actual = usuario_actual
        self.volver_menu = volver_menu
        self.idioma = idioma

        # Lista temporal en memoria (se pierde al salir)
        self.escaneados = []

        # Columnas de la vista previa: las mismas de TABLA,
        # ordenadas igual que en el Excel (por letra de columna)
        self.campos_preview = [
            campo for campo, _ in sorted(
                TABLA["columnas"].items(),
                key=lambda x: _indice_columna(x[1])
            )
        ]

        self.crear_interfaz()


    def t(self, clave, **datos):

        textos = TEXTOS.get(self.idioma, TEXTOS["en"])
        texto = textos.get(clave, TEXTOS["en"].get(clave, clave))

        return texto.format(**datos) if datos else texto

    # ==================================================
    # UTILIDADES
    # ==================================================

    def limpiar_ventana(self):

        for widget in self.ventana.winfo_children():
            widget.destroy()


    def hora_actual(self):

        return datetime.now().strftime("%H:%M:%S")


    def ids_escaneados(self):

        return [p["pallet_id"] for p in self.escaneados]


    # ==================================================
    # INTERFAZ
    # ==================================================

    def crear_interfaz(self):

        self.limpiar_ventana()

        self.ventana.geometry("1100x780")

        mostrar_logo(
            self.ventana,
            ancho=130,
            pady=(4, 2)
        )

        tk.Label(
            self.ventana,
            text=tr(self.idioma, "packing_list_generator"),
            font=("Arial", 20, "bold")
        ).pack(pady=2)

        tk.Label(
            self.ventana,
            text=(
                f"{self.usuario_actual['name']} "
                f"({self.usuario_actual['employee_id']})"
            ),
            font=("Arial", 10)
        ).pack()

        # -----------------------------------
        # CAMPO DE ESCANEO
        # -----------------------------------

        frame_scan = tk.LabelFrame(
            self.ventana,
            text=self.t("scan_qr"),
            padx=15,
            pady=10
        )

        frame_scan.pack(fill="x", padx=20, pady=6)

        # Obligatorio antes de escanear; va en la celda K5
        tk.Label(
            frame_scan,
            text=self.t("num_tlal"),
            font=("Arial", 12, "bold")
        ).pack(side="left", padx=8)

        self.entrada_tlal = tk.Entry(
            frame_scan,
            font=("Arial", 16),
            width=14,
            justify="center"
        )

        self.entrada_tlal.pack(side="left", padx=8)

        self.entrada_tlal.bind(
            "<Return>",
            lambda event: self.entrada_scan.focus_set()
        )

        tk.Label(
            frame_scan,
            text=self.t("scan_here"),
            font=("Arial", 12)
        ).pack(side="left", padx=8)

        self.entrada_scan = tk.Entry(
            frame_scan,
            font=("Arial", 16),
            width=40
        )

        self.entrada_scan.pack(side="left", padx=8)

        self.entrada_scan.bind("<Return>", self.procesar_escaneo)

        self.etiqueta_estado = tk.Label(
            self.ventana,
            text=self.t("ready"),
            font=("Arial", 12, "bold"),
            fg="gray"
        )

        self.etiqueta_estado.pack(pady=2)

        # -----------------------------------
        # TABLA DE PALLETS ESCANEADOS
        # -----------------------------------

        frame_tabla = tk.LabelFrame(
            self.ventana,
            text=self.t("scanned_pallets"),
            padx=8,
            pady=8
        )

        frame_tabla.pack(fill="both", expand=True, padx=20, pady=4)

        columnas = (
            "n",
            "pallet_id",
            "destination",
            "packaging",
            "weight",
            "status",
            "time"
        )

        self.tabla = ttk.Treeview(
            frame_tabla,
            columns=columnas,
            show="headings",
            height=6,
            selectmode="browse"
        )

        encabezados = {
            "n": ("#", 40),
            "pallet_id": (self.t("pallet_id"), 200),
            "destination": (self.t("destination"), 100),
            "packaging": (self.t("packaging"), 130),
            "weight": (self.t("weight"), 100),
            "status": (self.t("status"), 100),
            "time": (self.t("scanned_at"), 100),
        }

        for clave, (texto, ancho) in encabezados.items():

            self.tabla.heading(clave, text=texto)
            self.tabla.column(clave, width=ancho, anchor="center")

        barra = ttk.Scrollbar(
            frame_tabla,
            orient="vertical",
            command=self.tabla.yview
        )

        self.tabla.configure(yscrollcommand=barra.set)

        self.tabla.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")

        # -----------------------------------
        # VISTA PREVIA DEL PACKING LIST
        # (mismas columnas y filas que irán al Excel)
        # -----------------------------------

        frame_preview = tk.LabelFrame(
            self.ventana,
            text=self.t("packing_preview"),
            padx=8,
            pady=8
        )

        frame_preview.pack(fill="both", expand=True, padx=20, pady=4)

        self.tabla_preview = ttk.Treeview(
            frame_preview,
            columns=self.campos_preview,
            show="headings",
            height=8
        )

        for campo in self.campos_preview:

            self.tabla_preview.heading(campo, text=self.t(campo))
            self.tabla_preview.column(campo, width=130, anchor="center")

        barra_prev = ttk.Scrollbar(
            frame_preview,
            orient="vertical",
            command=self.tabla_preview.yview
        )

        self.tabla_preview.configure(yscrollcommand=barra_prev.set)

        self.tabla_preview.pack(side="left", fill="both", expand=True)
        barra_prev.pack(side="right", fill="y")

        # -----------------------------------
        # TOTALES Y BOTONES
        # -----------------------------------

        self.etiqueta_total = tk.Label(
            self.ventana,
            font=("Arial", 11, "bold")
        )

        self.etiqueta_total.pack(pady=2)

        frame_botones = tk.Frame(self.ventana)
        frame_botones.pack(pady=4)

        tk.Button(
            frame_botones,
            text=self.t("remove_selected"),
            width=18,
            command=self.quitar_seleccionado
        ).grid(row=0, column=0, padx=6)

        tk.Button(
            frame_botones,
            text=self.t("clear_all"),
            width=14,
            command=self.limpiar_todo
        ).grid(row=0, column=1, padx=6)

        tk.Button(
            frame_botones,
            text=self.t("generate_excel"),
            width=22,
            font=("Arial", 10, "bold"),
            command=self.generar_excels
        ).grid(row=0, column=2, padx=6)

        tk.Button(
            self.ventana,
            text=tr(self.idioma, "back_to_menu"),
            width=22,
            command=self.salir
        ).pack(pady=6)

        self.actualizar_total()
        self.entrada_tlal.focus_set()


    def num_tlal(self):

        return self.entrada_tlal.get().strip().upper()


    def pedir_num_tlal(self):

        """Si falta el NUM. TLAL, avisa y lo enfoca. Devuelve True si falta."""

        if self.num_tlal():
            return False

        self.mensaje(self.t("num_tlal_required"), "red")
        self.ventana.bell()
        self.entrada_tlal.focus_set()

        return True


    # ==================================================
    # BÚSQUEDA DEL PALLET ESCANEADO
    # ==================================================

    def buscar_pallet(self, texto):

        """
        Intenta identificar el pallet a partir del texto del QR:
        1) coincide exactamente con pallets.pallet_id
        2) coincide exactamente con pallets.qr_data
        3) el texto contiene algún pallet_id existente
        Devuelve un dict o None.
        """

        # El QR de pallets es un JSON con la clave "pid".
        try:

            datos_qr = json.loads(texto)

            if isinstance(datos_qr, dict) and datos_qr.get("pid"):
                texto = str(datos_qr["pid"]).strip()

        except (ValueError, TypeError):
            pass

        conexion = conectar()

        try:

            cursor = conexion.cursor()

            consulta = """
                SELECT
                    p.pallet_id,
                    d.code,
                    p.packaging_type,
                    p.weight_lb,
                    p.status
                FROM pallets p
                JOIN destinations d
                    ON d.id = p.destination_id
            """

            cursor.execute(
                consulta
                + " WHERE p.pallet_id = ? OR p.qr_data = ?",
                (texto, texto)
            )

            fila = cursor.fetchone()

            if fila is None:

                cursor.execute(
                    "SELECT pallet_id FROM pallets "
                    "WHERE pallet_id IS NOT NULL"
                )

                for (pid,) in cursor.fetchall():

                    if pid and pid in texto:

                        cursor.execute(
                            consulta + " WHERE p.pallet_id = ?",
                            (pid,)
                        )

                        fila = cursor.fetchone()
                        break

        finally:
            conexion.close()

        if fila is None:
            return None

        return {
            "pallet_id": fila[0],
            "destination": fila[1],
            "packaging": fila[2],
            "weight": fila[3],
            "status": fila[4],
            "time": self.hora_actual(),
        }


    # ==================================================
    # ESCANEO
    # ==================================================

    def mensaje(self, texto, color):

        self.etiqueta_estado.config(text=texto, fg=color)


    def procesar_escaneo(self, event=None):

        if self.pedir_num_tlal():
            return

        texto = self.entrada_scan.get().strip()

        self.entrada_scan.delete(0, tk.END)

        if not texto:
            return

        pallet = self.buscar_pallet(texto)

        if pallet is None:

            self.mensaje(
                self.t("qr_not_recognized", code=texto[:60]),
                "red"
            )
            self.ventana.bell()
            self.entrada_scan.focus_set()
            return

        # --- PID repetido ---
        pid_nuevo = str(pallet["pallet_id"]).strip().upper()

        if pid_nuevo in [
            str(p).strip().upper() for p in self.ids_escaneados()
        ]:

            self.mensaje(
                self.t("already_scanned", pid=pallet["pallet_id"]),
                "orange"
            )
            self.ventana.bell()
            self.entrada_scan.focus_set()
            return

        # --- Solo el destino del primer pallet escaneado ---
        if self.escaneados:

            destino_esperado = self.escaneados[0]["destination"]

            if pallet["destination"] != destino_esperado:

                self.mensaje(
                    self.t(
                        "wrong_destination",
                        pid=pallet["pallet_id"],
                        dest=pallet["destination"],
                        expected=destino_esperado
                    ),
                    "red"
                )
                self.ventana.bell()
                self.entrada_scan.focus_set()
                return

        self.escaneados.append(pallet)

        self.refrescar_tabla(seleccionar=pallet["pallet_id"])

        self.mensaje(
            self.t("added", pid=pallet["pallet_id"]),
            "green"
        )

        self.entrada_scan.focus_set()


    # ==================================================
    # TABLAS
    # ==================================================

    def refrescar_tabla(self, seleccionar=None):

        for item in self.tabla.get_children():
            self.tabla.delete(item)

        for n, p in enumerate(self.escaneados, start=1):

            self.tabla.insert(
                "",
                tk.END,
                iid=p["pallet_id"],
                values=(
                    n,
                    p["pallet_id"],
                    p["destination"],
                    p["packaging"],
                    p["weight"],
                    p["status"],
                    p["time"]
                )
            )

        if seleccionar and self.tabla.exists(seleccionar):

            self.tabla.selection_set(seleccionar)
            self.tabla.see(seleccionar)

        self.actualizar_total()


    def actualizar_total(self):

        """Refresca la vista previa del packing y la línea de totales."""

        for item in self.tabla_preview.get_children():
            self.tabla_preview.delete(item)

        if not self.escaneados:

            self.etiqueta_total.config(
                text=self.t("pallets_scanned", n=0),
                fg="black"
            )
            return

        # Mismas filas que se escribirán en el Excel
        filas = filas_packing(self.ids_escaneados())

        for fila in filas:

            self.tabla_preview.insert(
                "",
                tk.END,
                values=[
                    "" if fila[c] is None else fila[c]
                    for c in self.campos_preview
                ]
            )

        total_qty = sum(a_numero(f["quantity"]) for f in filas)

        peso_total = sum(
            a_numero(p["weight"]) for p in self.escaneados
        )

        texto = self.t(
            "preview_totals",
            pallets=len(self.escaneados),
            rows=len(filas),
            qty=formatear_numero(total_qty),
            weight=formatear_numero(peso_total)
        )

        color = "black"

        if FILA_MAXIMA is not None:

            capacidad = FILA_MAXIMA - TABLA["fila_inicial"] + 1

            if len(filas) > capacidad:

                texto += self.t(
                    "preview_overflow",
                    rows=len(filas),
                    max=capacidad
                )
                color = "red"

        self.etiqueta_total.config(text=texto, fg=color)


    # ==================================================
    # QUITAR / LIMPIAR
    # ==================================================

    def quitar_seleccionado(self):

        seleccion = self.tabla.selection()

        if not seleccion:

            messagebox.showwarning(
                self.t("select_pallet_title"),
                self.t("select_pallet")
            )
            return

        pid = seleccion[0]

        self.escaneados = [
            p for p in self.escaneados
            if p["pallet_id"] != pid
        ]

        self.refrescar_tabla()
        self.mensaje(self.t("removed", pid=pid), "gray")
        self.entrada_scan.focus_set()


    def limpiar_todo(self):

        if not self.escaneados:
            return

        if not messagebox.askyesno(
            self.t("clear_all"),
            self.t("clear_confirm")
        ):
            return

        self.escaneados = []
        self.refrescar_tabla()
        self.mensaje(self.t("list_cleared"), "gray")
        self.entrada_scan.focus_set()


    # ==================================================
    # EXCEL
    # ==================================================

    def generar_excels(self):

        if self.pedir_num_tlal():

            messagebox.showwarning(
                self.t("export_error_title"),
                self.t("num_tlal_required")
            )
            return

        if not self.escaneados:

            messagebox.showwarning(
                self.t("nothing_title"),
                self.t("nothing_message")
            )
            return

        # Plantilla: la del proyecto, o pedirla si no existe
        ruta_plantilla = PLANTILLA_PACKING

        if not Path(ruta_plantilla).exists():

            ruta_plantilla = filedialog.askopenfilename(
                title=self.t("select_template"),
                filetypes=[("Excel files", "*.xlsx")]
            )

            if not ruta_plantilla:
                return

        carpeta = filedialog.askdirectory(
            title=self.t("select_folder")
        )

        if not carpeta:
            return

        try:

            archivo = generar_excel_final(
                carpeta,
                self.ids_escaneados(),
                ruta_plantilla,
                self.usuario_actual,
                self.num_tlal()
            )

        except PermissionError:

            messagebox.showerror(
                self.t("export_error_title"),
                self.t("cannot_write")
            )
            return

        except SlocNoConfigurado as error:

            messagebox.showerror(
                self.t("export_error_title"),
                self.t(
                    "no_sloc",
                    destinations=", ".join(error.destinos)
                )
            )
            return

        except Exception as error:

            messagebox.showerror(self.t("export_error_title"), str(error))
            return

        messagebox.showinfo(
            self.t("export_done_title"),
            str(archivo)
        )

        self.entrada_scan.focus_set()


    # ==================================================
    # SALIR
    # ==================================================

    def salir(self):

        if self.escaneados:

            if not messagebox.askyesno(
                self.t("leave_title"),
                self.t("leave_message")
            ):
                return

        self.volver_menu()
