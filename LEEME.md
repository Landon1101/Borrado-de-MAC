# Registro de Borrados de MAC

App de escritorio (Python + PySide6) que reemplaza la tabla de Excel. Todas las PCs
se conectan a una base de datos PostgreSQL en una PC de la planta y ven los cambios
de las demás en menos de un segundo.

## Técnicos y administradores

Al abrir, la app muestra una **pantalla de inicio** con dos opciones:

- **Técnico de línea:** solo escribe **su nombre** (la PC lo recuerda) y entra, sin contraseña.
  Da clic en **+ Nuevo reporte**, escanea la serie y escribe **qué necesita**. El registro queda
  **PENDIENTE**. Ve la tabla y los filtros para revisar si ya lo atendieron, pero no puede poner
  resultado, editar, borrar, importar ni exportar.
- **Administrador:** entra con **usuario y contraseña**. Atiende (doble clic en un pendiente,
  elige OK / NG / WAIT / STOP y guarda; **Atendió** se llena solo con su nombre), edita, borra,
  importa y exporta.

Para cambiar de técnico a admin (o de una persona a otra) toca **tu nombre**, arriba a la
derecha, → **Cambiar de usuario**.

**Usuarios ya registrados.** La app da de alta sola, como administradores, al equipo de atención
la primera vez que abre (y a quien falte cada vez que abre, sin tocar a los que ya existen):

| Usuario | Contraseña |
|---|---|
| landon | landon123 |
| mauricio | mauricio123 |
| jhosefer | jhosefer123 |
| martin | martin123 |
| fabricio | fabricio123 |
| diego | diego123 |
| eduardo | eduardo123 |
| mario | mario123 |
| angel | angel123 |
| marco | marco123 |
| pano | pano123 |
| rodrigo | rodrigo123 |

Estas contraseñas son fáciles de adivinar: que cada uno cambie la suya al entrar (toca tu
nombre → **Cambiar mi contraseña**). La lista está en `EQUIPO_ATENCION` dentro de
`borrados_mac/db.py`.

**Avisos para administradores.** Cuando alguien sube un reporte desde otra PC (o con otro
nombre), a cada admin que tenga la app abierta le sale un aviso de Windows en la esquina con la
serie, la línea, la tarea y quién lo reportó, con sonido. Al darle clic, la app se abre en ese
registro. Junto al reloj queda el ícono "M" con un circulito rojo que dice cuántos pendientes hay.
Si un admin cierra la ventana con la X, la app sigue junto al reloj para seguir avisando; para
cerrarla del todo: clic derecho en el ícono → **Salir** (o **Más → Salir de la app**). En **Más**
se pueden apagar los avisos o el sonido y hay un **Probar aviso**. Los técnicos no reciben avisos.
Si no salen, revisa en Windows: Configuración → Sistema → Notificaciones, que estén activadas
(y que "No molestar" esté apagado).

**Más → Administradores**: dar de alta a otro admin (con contraseña temporal que se cambia al
entrar), cambiar nombre, restablecer contraseña y dar de baja. Si un admin olvida su contraseña,
otro admin se la restablece. Si nadie puede entrar: `python crear_admin.py landon "Landon"`
(usa el mismo config.ini).

Las contraseñas se guardan cifradas (hash PBKDF2), nunca en texto. El control de permisos lo
hace la app; quien tenga la contraseña de la base de datos (config.ini) podría entrar directo
con otras herramientas, así que no la compartas fuera de las PCs de la app.

## Actualizaciones automáticas (desde la versión 1.5)

Las PCs con el .exe se actualizan solas. La versión nueva se guarda en la misma base de datos
de PostgreSQL que ya usan todas, así que no hace falta internet ni carpetas compartidas.

**Para publicar una versión nueva (en tu PC):**
1. Haz tus cambios y sube el número en `borrados_mac/__init__.py` (ej. `1.5.0` → `1.5.1`).
   La app solo se actualiza si el número es mayor que el publicado.
2. Corre `compilar_exe.bat`. Al final pregunta si quieres publicar: contesta **S**, pon tu
   usuario y contraseña de admin y, si quieres, qué cambió. (También puedes publicar después
   con `python publicar_actualizacion.py`).
3. Listo. Cada PC, al abrir la app, ve el aviso "Hay una versión nueva" → **Actualizar ahora**:
   descarga, se cierra unos segundos, copia los archivos y se vuelve a abrir. Si la app ya estaba
   abierta, en menos de 15 minutos aparece el botón verde **Actualizar a …** arriba (o en
   **Más → Buscar actualización**).
4. Guarda el cambio en git: `git add -A`, `git commit -m "mensaje"`, `git push`.

No se publica `config.ini` (lleva la contraseña de la base); cada PC conserva el suyo. La
descarga se revisa con una firma SHA-256 antes de instalarse. La carpeta de la app en cada PC
(ej. `C:\BorradosMAC`) debe poder escribirse sin permisos de administrador; no la pongas en
`Archivos de programa`. Si corres la app con `python run.py`, no se actualiza sola: usa `git pull`.

**La primera vez (de 1.4 a 1.5) es a mano**, porque la 1.4 todavía no sabe actualizarse:
compila, copia la carpeta `dist\BorradosMAC` a cada PC de línea (encima de la vieja) y publica.
De ahí en adelante ya no hace falta pasar PC por PC.

## Actualizar a mano (si algo falla)

1. Cierra la app en esa PC.
2. Reemplaza la carpeta `borrados_mac/` completa con la de este zip (o reemplaza todo: tu `.env`,
   tu `config.ini` y los datos de Docker no vienen en el zip, así que no se tocan).
3. Abre la app (`python run.py`). Al abrir actualiza las tablas si hace falta. No se borra
   ningún registro y no hay que recrear el contenedor.

## Qué hace

- Tabla con colores por resultado: **OK** verde, **NG** rojo, **WAIT** amarillo, **STOP** vino, **PENDIENTE** gris.
- Tarjetas arriba con el conteo de cada resultado (clic para filtrar).
- Filtros por fecha (Hoy, Ayer, 7 días, 30 días, mes, todo), turno, línea, quién reportó, resultado y búsqueda por serie, llave o comentario.
- Captura rápida pensada para lector de código de barras: escanear la serie y Enter pasa al siguiente campo; recuerda la última línea, turno y operador de esa PC.
- **Línea y turno con un clic** (o con el teclado: `7` → T07, `C` → C01, `2` → Turno 2, flechas). Si falta algo, sale en rojo abajo y se marca el campo. La llave HDCP / MAC queda escondida para el técnico tras **＋ Agregar llave** porque casi nunca se usa.
- Avisa si la serie ya tiene registros antes (cuántos y cuál fue el último resultado).
- **Línea**: lista fija T01, T02, T03, T05, T06, T07, T08 y C01 (en el formulario y en el filtro). Está en `LINEAS` dentro de `borrados_mac/db.py`.
- La fecha no se cambia sin querer: Enter pasa al siguiente campo, la rueda del mouse no la mueve y si queda en el futuro la app pregunta antes de guardar.
- Las demás listas desplegables muestran lo que ya se ha usado, pero se puede escribir un valor nuevo.
- Admin: atender y editar (doble clic), borrar (tecla Supr, pide confirmación). Todos: historial de una serie (clic derecho).
- **Detalles** (doble clic para técnicos, clic derecho → Ver detalles para todos): la serie en grande con botón **Copiar**, el resultado en su color y los datos ordenados. Esc cierra. A los admins les sale **Atender** o **Editar** ahí mismo.
- **Atendió** se queda vacío mientras el registro está PENDIENTE; se llena solo con el admin al poner el resultado.
- Tiempo real: cuando otra PC agrega, edita o borra, la tabla se actualiza sola y abajo dice desde qué PC fue.
- Exportar a Excel con colores (Ctrl+E) e importar el Excel viejo sin duplicar.
- Tema oscuro y claro (menú **Más** o en la pantalla de inicio).
- Guarda quién hizo cada cambio (técnico o admin, y el nombre de la PC).

Atajos: **Ctrl+N** nuevo, **Ctrl+F** buscar, **F5** recargar, **Ctrl+Enter** guardar en el formulario.

---

## 1. PC servidor (la que guarda los datos)

Debe quedarse prendida y tener IP fija en la red de la planta (pídela a TI). Todas las
opciones de aquí son **gratis**.

### Opción A (recomendada): Docker Engine dentro de WSL2, sin Docker Desktop

Docker Engine es gratuito y de código abierto. Lo que cobra en empresas grandes es
**Docker Desktop**, y aquí no se usa.

**1. Activar WSL2 con Ubuntu.** PowerShell como administrador:
```
wsl --install -d Ubuntu
```
Reinicia la PC. Al abrir "Ubuntu" por primera vez te pide crear un usuario y contraseña de Linux.

**2. Activar systemd** (para que Docker arranque solo). Dentro de Ubuntu:
```
sudo tee /etc/wsl.conf > /dev/null <<'CONF'
[boot]
systemd=true
CONF
```
Luego en PowerShell: `wsl --shutdown` y vuelve a abrir Ubuntu.

**3. Instalar Docker Engine** con el repositorio oficial de Docker para Ubuntu. Dentro de Ubuntu:
```
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo usermod -aG docker $USER
```
Cierra y abre Ubuntu, y prueba con `docker run --rm hello-world`.

**4. Levantar la base de datos.** Copia esta carpeta a `C:\BorradosMAC\servidor` y dentro de Ubuntu:
```
cp -r /mnt/c/BorradosMAC/servidor ~/borrados_mac
cd ~/borrados_mac
cp .env.ejemplo .env
nano .env                 # pon tu contraseña en DB_PASSWORD
docker compose up -d
docker compose ps         # debe decir "healthy"
```
La primera vez crea la base `borrados_mac`, el usuario `borrados_app` y las tablas.
Los datos quedan en un volumen de Docker y sobreviven reinicios (`restart: unless-stopped`).

**5. Que arranque solo al prender la PC.** Windows no inicia WSL por sí solo, así que se
crea una tarea que lo deja corriendo. En cmd como administrador (te pide la contraseña de
Windows de ese usuario, que debe ser el mismo con el que instalaste Ubuntu):
```
schtasks /create /tn "WSL Borrados MAC" /sc onstart /rl highest /ru %USERNAME% /rp * /tr "wsl.exe -d Ubuntu -u root -e sleep infinity"
```
Al iniciar WSL, systemd arranca Docker y Docker arranca la base.

**6. Abrir el puerto 5432 a la red local.** Depende de tu Windows:

- **Windows 11 (22H2 o más nuevo): modo de red espejo.** Crea el archivo
  `C:\Users\TU_USUARIO\.wslconfig` con:
  ```
  [wsl2]
  networkingMode=mirrored
  ```
  En PowerShell como administrador:
  ```
  wsl --shutdown
  New-NetFirewallHyperVRule -Name BorradosMAC -DisplayName "PostgreSQL Borrados MAC" -Direction Inbound -VMCreatorId '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' -Protocol TCP -LocalPorts 5432
  ```
  Con esto la base responde en la IP de la PC servidor, igual que si estuviera en Windows.

- **Windows 10: reenvío de puerto (portproxy).** WSL2 tiene su propia IP interna, que
  cambia al reiniciar. El archivo `portproxy_wsl.bat` la busca y crea el reenvío. Ejecútalo
  como administrador, y para que se haga solo en cada arranque:
  ```
  schtasks /create /tn "Puerto Borrados MAC" /sc onstart /delay 0001:00 /rl highest /ru SYSTEM /tr "C:\BorradosMAC\servidor\portproxy_wsl.bat"
  ```
  Si la tarea no encuentra la IP (WSL es por usuario), cámbiala para que corra con tu usuario
  como en el paso 5, con `/ru %USERNAME% /rp *` en lugar de `/ru SYSTEM`.

En los dos casos falta la regla normal del firewall de Windows (ver **Abrir el puerto** abajo).

### Opción B: una PC con Linux y Docker Engine

Si TI tiene una PC o servidor con Linux (Ubuntu, Debian), es lo más sencillo: los pasos 3 y 4
de la opción A y listo. Docker arranca solo con el sistema y no hace falta reenviar puertos.

### Opción C: PostgreSQL instalado directo en Windows (sin Docker)

1. Descargar el instalador de PostgreSQL 16 para Windows (EDB, gratuito) e instalar con las opciones por defecto (puerto 5432). Anota la contraseña de `postgres`.
2. Editar la contraseña en `sql\00_usuario.sql` y ejecutar (en "SQL Shell (psql)" o en cmd):
   ```
   psql -U postgres -f sql\00_usuario.sql
   psql -U borrados_app -d borrados_mac -f sql\crear_tablas.sql
   ```
3. Permitir conexiones de la red: en `C:\Program Files\PostgreSQL\16\data\`
   - `postgresql.conf`: `listen_addresses = '*'`
   - `pg_hba.conf`, agregar al final (ajusta a la red de la planta):
     ```
     host  borrados_mac  borrados_app  192.168.1.0/24  scram-sha-256
     ```
   - Reiniciar el servicio `postgresql-x64-16`. Ya arranca solo con Windows.

### Abrir el puerto (todas las opciones en Windows)

En la PC servidor, cmd como administrador:
```
netsh advfirewall firewall add rule name="PostgreSQL Borrados MAC" dir=in action=allow protocol=TCP localport=5432 remoteip=localsubnet
```
Para probar desde una PC cliente, en PowerShell: `Test-NetConnection IP_DEL_SERVIDOR -Port 5432` (debe decir `TcpTestSucceeded : True`).

### Respaldos

Con Docker en WSL, `respaldo_db.bat` (desde Windows) guarda un respaldo con la fecha en
`\\wsl$\Ubuntu\home\TU_USUARIO_LINUX\borrados_mac\respaldos`. Prográmalo diario en el
Programador de tareas y copia esa carpeta a otro lado de vez en cuando. Para restaurar,
dentro de Ubuntu:
```
docker exec borrados_mac_db pg_restore -U borrados_app -d borrados_mac --clean /respaldos/ARCHIVO.dump
```
Con PostgreSQL directo en Windows: `pg_dump -U borrados_app -d borrados_mac -F c -f respaldo.dump`.

---

## 2. Generar el .exe (una sola vez, en cualquier PC con Windows)

1. Instalar Python 3.12 o 3.13 de python.org (marcar "Add python.exe to PATH").
2. En esta carpeta, doble clic a `compilar_exe.bat`.
3. Resultado: carpeta `dist\BorradosMAC\` con `BorradosMAC.exe`. Se reparte **toda la carpeta**, no solo el .exe.

Para probar sin compilar: `pip install -r requirements.txt` y luego `python run.py`.

## 3. PCs cliente

1. Copiar la carpeta `BorradosMAC` (por ejemplo a `C:\BorradosMAC`) y crear un acceso directo al .exe en el escritorio.
2. Conexión, cualquiera de las dos:
   - Poner un `config.ini` junto al .exe (copia de `config.ini.ejemplo` con la IP del servidor y la contraseña). Si lo pones en la carpeta antes de compilar, `compilar_exe.bat` lo copia solo.
   - O abrir la app: si no encuentra `config.ini`, pide servidor, usuario y contraseña, los prueba y los guarda en `%APPDATA%\BorradosMAC\config.ini`.
3. Si no conecta: revisar que la PC cliente haga `ping` a la IP del servidor y que el puerto 5432 esté abierto.

## 4. Pasar los datos del Excel viejo

Desde la app: **Más → Importar Excel viejo…** (primero muestra cuántos va a agregar), o en consola:
```
python importar_excel.py "C:\ruta\tabla.xlsx" --probar
python importar_excel.py "C:\ruta\tabla.xlsx"
```
- Lee las columnas como están en tu Excel: B serie, C dato extra, E línea, F tarea, G fecha, H turno, I quién reportó, J resultado, K quién atendió, L a N comentario.
- Se salta filas sin serie o sin fecha (como los encabezados) y las que ya existen (misma serie, fecha y tarea), así que se puede correr varias veces.
- Unifica cómo se escribió: `TURNO3` → `TURNO 3`, `STOP!!!` → `STOP`, `BORAR` → `BORRAR`, `HCDP` → `HDCP`, nombres con mayúscula inicial. Para dejarlo tal cual: `--sin-normalizar`.
- Las fechas escritas como texto se leen como mes/día/año (como en tu Excel). Si alguna hoja las tiene como día/mes/año, usa `--dia-primero`.

---

## Archivos

| Archivo | Para qué |
|---|---|
| `run.py` | Abre la app con Python |
| `borrados_mac/` | Código de la app (ventana, formulario, base de datos, tiempo real) |
| `docker-compose.yml`, `.env.ejemplo` | Servidor con Docker Engine |
| `portproxy_wsl.bat` | Reenvío del puerto 5432 a WSL2 (Windows 10) |
| `sql/crear_tablas.sql` | Tablas, índices y avisos de tiempo real (la app los crea o actualiza sola al abrir) |
| `sql/00_usuario.sql` | Usuario y base para PostgreSQL directo en Windows |
| `config.ini.ejemplo` | Conexión de cada PC |
| `BorradosMAC.spec`, `compilar_exe.bat` | Generar el .exe con PyInstaller |
| `importar_excel.py` | Pasar el Excel viejo a la base |
| `crear_admin.py` | Crear un admin o recuperar una contraseña desde la consola |
| `crear_equipo.py` | Dar de alta al equipo desde la consola (la app ya lo hace sola al abrir) |
| `publicar_actualizacion.py` | Publica el .exe compilado para que las PCs se actualicen solas (compilar_exe.bat lo ofrece al final) |
| `respaldo_db.bat` | Respaldo de la base (Docker en WSL) |
| `pruebas/` | Prueba automática y capturas de pantalla |

## Cómo funciona el tiempo real

Cada cambio en la tabla dispara un trigger en PostgreSQL que manda un aviso (`NOTIFY`).
Cada app tiene un hilo escuchando (`LISTEN`) y recarga la tabla al instante. Si la red se
cae, la app lo marca en rojo, reintenta sola, y cada 15 segundos revisa por si se perdió
algún aviso.

## Seguridad

- La contraseña vive en `config.ini` / `.env`, no en el código. Usa una contraseña propia, no la de ejemplo.
- El puerto 5432 solo se abre a la red local (`remoteip=localsubnet`); no lo expongas a internet.
