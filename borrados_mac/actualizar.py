"""Actualización automática de las PCs.

Cómo funciona:
  1. En tu PC compilas el .exe nuevo (compilar_exe.bat) y lo publicas con
     publicar_actualizacion.py. El programa se guarda comprimido en la misma base de datos
     de PostgreSQL que ya usan todas las PCs (tablas app_versiones y app_versiones_partes).
     No hace falta internet ni carpetas compartidas.
  2. Cada PC con el .exe, al abrir (y cada 15 minutos si se queda abierta), revisa si hay una
     versión más nueva que la suya. Si la hay, la descarga, revisa que llegó completa (SHA-256),
     cierra la app, reemplaza sus archivos y la vuelve a abrir. config.ini no se toca.
"""
from __future__ import annotations

import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from . import __version__

NOMBRE_EXE = "BorradosMAC.exe"
TAMANO_PARTE = 8 * 1024 * 1024  # 8 MB por fila, para no mandar un solo bloque gigante
NO_EMPAQUETAR = {"config.ini", ".env"}
GUARDAR_VERSIONES = 3


def version_tupla(v: str) -> tuple:
    partes = []
    for p in str(v).strip().lstrip("vV").split("."):
        num = "".join(c for c in p if c.isdigit())
        partes.append(int(num) if num else 0)
    while len(partes) < 3:
        partes.append(0)
    return tuple(partes)


def es_mas_nueva(v: str, actual: str = __version__) -> bool:
    return version_tupla(v) > version_tupla(actual)


def es_exe() -> bool:
    """Solo la app compilada se actualiza sola. Corriendo con python se actualiza con git pull."""
    return bool(getattr(sys, "frozen", False)) or os.environ.get("BORRADOS_MAC_FORZAR_ACTUALIZADOR") == "1"


# ---------------------------------------------------------------- publicar (en tu PC)
def empaquetar(carpeta: Path) -> bytes:
    """Comprime la carpeta dist/BorradosMAC sin config.ini (lleva la contraseña de la base)."""
    carpeta = Path(carpeta)
    if not (carpeta / NOMBRE_EXE).is_file():
        raise FileNotFoundError(f"No encuentro {NOMBRE_EXE} en {carpeta}. ¿Ya corriste compilar_exe.bat?")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for ruta in sorted(carpeta.rglob("*")):
            if ruta.is_dir() or ruta.name.lower() in NO_EMPAQUETAR or ruta.suffix.lower() == ".log":
                continue
            z.write(ruta, ruta.relative_to(carpeta).as_posix())
    return buf.getvalue()


def _la_mayor(db) -> dict | None:
    filas = db._ejecutar(
        "SELECT version, notas, tamano, sha256, partes, publicado_por, publicado_en "
        "FROM app_versiones WHERE lista", fetch="all")
    if not filas:
        return None
    return max(filas, key=lambda f: version_tupla(f["version"]))


def publicar(db, version: str, paquete: bytes, notas: str = "", progreso=None) -> None:
    """Guarda el paquete en la base. Solo queda visible para las PCs al final (lista = true)."""
    db._solo_admin()
    ultima = _la_mayor(db)
    if ultima and not es_mas_nueva(version, ultima["version"]):
        raise ValueError(
            f"Ya está publicada la versión {ultima['version']}. Sube el número en "
            f"borrados_mac/__init__.py (por ejemplo a una mayor que {ultima['version']}), "
            f"vuelve a compilar y publica otra vez.")
    sha = hashlib.sha256(paquete).hexdigest()
    partes = [paquete[i:i + TAMANO_PARTE] for i in range(0, len(paquete), TAMANO_PARTE)] or [b""]
    with db._c().transaction():
        db._ejecutar("DELETE FROM app_versiones WHERE version = %s", [version], fetch=None)
        db._ejecutar(
            "INSERT INTO app_versiones (version, notas, tamano, sha256, partes, publicado_por) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            [version, notas, len(paquete), sha, len(partes), db.persona], fetch=None)
        for n, datos in enumerate(partes):
            db._ejecutar("INSERT INTO app_versiones_partes (version, n, datos) VALUES (%s, %s, %s)",
                         [version, n, datos], fetch=None)
            if progreso:
                progreso(n + 1, len(partes))
        db._ejecutar("UPDATE app_versiones SET lista = true WHERE version = %s", [version], fetch=None)
        # Se guardan solo las últimas versiones para no llenar la base
        viejas = db._ejecutar("SELECT version FROM app_versiones", fetch="all")
        orden = sorted((f["version"] for f in viejas), key=version_tupla, reverse=True)
        for v in orden[GUARDAR_VERSIONES:]:
            db._ejecutar("DELETE FROM app_versiones WHERE version = %s", [v], fetch=None)


# ---------------------------------------------------------------- revisar y descargar (cada PC)
def hay_nueva(db, actual: str = __version__) -> dict | None:
    try:
        ultima = _la_mayor(db)
    except Exception:
        return None  # base sin la tabla todavía o sin red: no estorba
    if ultima and es_mas_nueva(ultima["version"], actual):
        return ultima
    return None


def descargar(db, info: dict, progreso=None) -> bytes:
    trozos = []
    for n in range(info["partes"]):
        f = db._ejecutar("SELECT datos FROM app_versiones_partes WHERE version = %s AND n = %s",
                         [info["version"], n], fetch="one")
        if f is None:
            raise RuntimeError("La actualización está incompleta en el servidor. Pide que la publiquen otra vez.")
        trozos.append(bytes(f["datos"]))
        if progreso:
            progreso(n + 1, info["partes"])
    paquete = b"".join(trozos)
    if hashlib.sha256(paquete).hexdigest() != info["sha256"]:
        raise RuntimeError("La descarga llegó dañada (no coincide la firma). Intenta otra vez.")
    return paquete


def carpeta_temporal() -> Path:
    return Path(tempfile.gettempdir()) / "BorradosMAC_actualizacion"


def preparar(paquete: bytes, destino_tmp: Path | None = None) -> Path:
    """Descomprime en una carpeta temporal y revisa que trae el .exe."""
    base = destino_tmp or carpeta_temporal()
    nuevo = base / "nuevo"
    if nuevo.exists():
        shutil.rmtree(nuevo)
    nuevo.mkdir(parents=True)
    with zipfile.ZipFile(io.BytesIO(paquete)) as z:
        for nombre in z.namelist():
            # Nada fuera de la carpeta (rutas con .. o absolutas)
            p = Path(nombre)
            if p.is_absolute() or ".." in p.parts:
                raise RuntimeError(f"El paquete trae una ruta no válida: {nombre}")
        z.extractall(nuevo)
    if not (nuevo / NOMBRE_EXE).is_file():
        raise RuntimeError(f"El paquete no trae {NOMBRE_EXE}.")
    return nuevo


def script_reemplazo(pid: int, nuevo: Path, carpeta_app: Path, log: Path) -> str:
    """Archivo .bat que espera a que la app se cierre, copia los archivos nuevos y la vuelve a abrir.
    robocopy /E copia encima sin borrar nada más (config.ini se queda)."""
    exe = carpeta_app / NOMBRE_EXE
    return f"""@echo off
chcp 65001 >nul
title Actualizando Borrados de MAC
echo Actualizando Borrados de MAC... no cierres esta ventana.
:esperar
tasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul
if not errorlevel 1 (
    timeout /t 1 /nobreak >nul
    goto esperar
)
robocopy "{nuevo}" "{carpeta_app}" /E /R:5 /W:1 /NP /LOG:"{log}" >nul
if %ERRORLEVEL% GEQ 8 (
    echo.
    echo No se pudieron copiar los archivos. Revisa que la carpeta no sea de solo lectura.
    echo Detalle en: {log}
    pause
)
start "" "{exe}"
exit
"""


def lanzar_reemplazo(nuevo: Path, carpeta_app: Path) -> Path:
    base = nuevo.parent
    bat = base / "actualizar.bat"
    log = base / "actualizar.log"
    with open(bat, "w", encoding="utf-8", newline="\r\n") as f:  # .bat con saltos de Windows
        f.write(script_reemplazo(os.getpid(), nuevo, carpeta_app, log))
    if sys.platform == "win32":
        subprocess.Popen(["cmd", "/c", str(bat)], cwd=str(base),
                         creationflags=subprocess.CREATE_NEW_CONSOLE, close_fds=True)
    return bat


# ---------------------------------------------------------------- ventana para el usuario
def ofrecer(db, info: dict, parent=None, carpeta_app: Path | None = None) -> bool:
    """Pregunta, descarga e instala. Devuelve True si la app debe cerrarse para terminar."""
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QMessageBox, QProgressDialog

    from . import config

    msg = QMessageBox(parent)
    msg.setWindowTitle("Actualización disponible")
    msg.setIcon(QMessageBox.Icon.Information)
    texto = f"Hay una versión nueva: {info['version']} (esta PC tiene {__version__})."
    if info.get("notas"):
        texto += f"\n\nQué cambió: {info['notas']}"
    texto += "\n\nLa app se cierra unos segundos, se actualiza y se vuelve a abrir sola."
    msg.setText(texto)
    si = msg.addButton("Actualizar ahora", QMessageBox.ButtonRole.AcceptRole)
    si.setObjectName("primario")
    msg.addButton("Después", QMessageBox.ButtonRole.RejectRole)
    msg.setDefaultButton(si)
    msg.exec()
    if msg.clickedButton() is not si:
        return False

    barra = QProgressDialog("Descargando la actualización…", None, 0, max(1, info["partes"]), parent)
    barra.setWindowTitle("Actualizando")
    barra.setWindowModality(Qt.WindowModality.ApplicationModal)
    barra.setMinimumDuration(0)
    barra.setValue(0)

    def avance(n, total):
        barra.setValue(n)
        QApplication.processEvents()

    try:
        paquete = descargar(db, info, progreso=avance)
        barra.setLabelText("Preparando archivos…")
        QApplication.processEvents()
        nuevo = preparar(paquete)
        lanzar_reemplazo(nuevo, carpeta_app or config.carpeta_app())
    except Exception as e:
        barra.close()
        QMessageBox.warning(parent, "No se pudo actualizar",
                            f"La app sigue funcionando con la versión {__version__}.\n\n{e}")
        return False
    barra.close()
    return True
