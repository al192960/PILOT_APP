@echo off
setlocal
cd /d "%~dp0"

set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
set "SALIDA=HUBBELL_PILOT_EXE"

echo Instalando componentes...
"%PY%" -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto error

echo Creando el ejecutable...
"%PY%" -m PyInstaller --noconfirm --onefile --windowed --name HUBBELL_PILOT --icon assets\pilot_icon.ico --distpath "%SALIDA%" main.py
if errorlevel 1 goto error

xcopy /E /I /Y assets "%SALIDA%\assets" >nul
if errorlevel 1 goto error

rem La base y la plantilla solo se copian si aun no existen,
rem para no reemplazar datos al volver a generar el .exe.
if not exist "%SALIDA%\pallets.db" copy pallets.db "%SALIDA%\pallets.db" >nul
if not exist "%SALIDA%\pallets.db" goto error
if exist packing_template.xlsx if not exist "%SALIDA%\packing_template.xlsx" copy packing_template.xlsx "%SALIDA%\packing_template.xlsx" >nul

echo.
echo LISTO: %~dp0%SALIDA%\HUBBELL_PILOT.exe
pause
exit /b 0

:error
echo.
echo ERROR: no se pudo completar. Revise el mensaje de arriba.
pause
exit /b 1
