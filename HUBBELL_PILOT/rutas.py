import sys
from pathlib import Path


# Carpeta donde viven la base de datos, assets, etiquetas, etc.
#   Con Python -> la carpeta del proyecto
#   Como .exe  -> la carpeta donde está el .exe (NO la temporal
#                 de PyInstaller, que se borra al cerrar)
if getattr(sys, "frozen", False):

    CARPETA_APP = Path(sys.executable).resolve().parent

else:

    CARPETA_APP = Path(__file__).resolve().parent
