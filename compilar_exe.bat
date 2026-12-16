@echo off
REM Genera dist\BorradosMAC\BorradosMAC.exe  (ejecutar en Windows, en esta carpeta)
python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
pyinstaller BorradosMAC.spec --noconfirm
if exist config.ini copy /Y config.ini dist\BorradosMAC\config.ini
echo.
echo Listo: dist\BorradosMAC\BorradosMAC.exe
pause
