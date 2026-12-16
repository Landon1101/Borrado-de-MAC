@echo off
REM Windows 10: reenvia el puerto 5432 de la PC servidor a PostgreSQL dentro de WSL2.
REM Ejecutar como administrador. La IP de WSL cambia al reiniciar, por eso se corre en cada arranque.
REM En Windows 11 con networkingMode=mirrored no hace falta.
wsl.exe -d Ubuntu -u root -e true
for /f "tokens=1" %%i in ('wsl.exe -d Ubuntu -u root -e hostname -I') do set WSLIP=%%i
if "%WSLIP%"=="" (echo No encontre la IP de WSL & exit /b 1)
netsh interface portproxy delete v4tov4 listenport=5432 listenaddress=0.0.0.0 >nul 2>&1
netsh interface portproxy add v4tov4 listenport=5432 listenaddress=0.0.0.0 connectport=5432 connectaddress=%WSLIP%
echo Puerto 5432 reenviado a WSL (%WSLIP%)
