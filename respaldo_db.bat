@echo off
REM Respaldo de la base (Docker Engine dentro de WSL2). Programalo diario en el Programador de tareas.
REM El archivo queda en \\wsl$\Ubuntu\home\TU_USUARIO_LINUX\borrados_mac\respaldos
wsl.exe -d Ubuntu -u root -- sh -c "docker exec borrados_mac_db pg_dump -U borrados_app -d borrados_mac -F c -f /respaldos/borrados_$(date +%%Y%%m%%d).dump"
if errorlevel 1 (echo No se pudo hacer el respaldo & exit /b 1)
echo Respaldo guardado.
