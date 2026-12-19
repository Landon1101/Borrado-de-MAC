@echo off
chcp 65001 >nul
REM Genera dist\BorradosMAC\BorradosMAC.exe  (ejecutar en Windows, en esta carpeta)
REM Antes de compilar una versión nueva, sube el número en borrados_mac\__init__.py
python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
pyinstaller BorradosMAC.spec --noconfirm
if errorlevel 1 (
    echo.
    echo No se pudo compilar. Revisa los mensajes de arriba.
    pause
    exit /b 1
)
if exist config.ini copy /Y config.ini dist\BorradosMAC\config.ini >nul
echo.
echo Listo: dist\BorradosMAC\BorradosMAC.exe
echo.
set PUBLICAR=
set /p PUBLICAR=¿Publicar esta versión para que las PCs se actualicen solas? (S/N): 
if /i "%PUBLICAR%"=="S" python publicar_actualizacion.py
pause
