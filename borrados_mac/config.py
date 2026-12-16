"""Lectura y escritura de config.ini (datos de conexión a PostgreSQL).

Orden de búsqueda:
  1. Variable de entorno BORRADOS_MAC_CONFIG (ruta a un .ini)
  2. %APPDATA%\\BorradosMAC\\config.ini   (Linux: ~/.config/BorradosMAC)
  3. config.ini junto al .exe (o junto a run.py)

Así TI puede dejar un solo config.ini junto al .exe en todas las PCs. Si alguien
cambia la conexión desde la app, se guarda en su carpeta de usuario y esa manda.
"""
from __future__ import annotations

import configparser
import getpass
import os
import socket
import sys
from pathlib import Path

DEFAULTS = {
    "host": "localhost",
    "puerto": "5432",
    "base": "borrados_mac",
    "usuario": "borrados_app",
    "contrasena": "",
}


def carpeta_app() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def carpeta_usuario() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / ".config")
    return Path(base) / "BorradosMAC"


def candidatos() -> list[Path]:
    rutas = []
    if os.environ.get("BORRADOS_MAC_CONFIG"):
        rutas.append(Path(os.environ["BORRADOS_MAC_CONFIG"]))
    rutas.append(carpeta_usuario() / "config.ini")
    rutas.append(carpeta_app() / "config.ini")
    return rutas


def ruta_config() -> Path | None:
    for r in candidatos():
        if r.is_file():
            return r
    return None


def leer(ruta: Path | None = None) -> dict | None:
    ruta = ruta or ruta_config()
    if ruta is None or not ruta.is_file():
        return None
    cp = configparser.ConfigParser()
    cp.read(ruta, encoding="utf-8")
    sec = cp["postgres"] if cp.has_section("postgres") else {}
    datos = {k: sec.get(k, v) for k, v in DEFAULTS.items()}
    # La contraseña también puede venir de la variable PGPASSWORD
    if not datos["contrasena"] and os.environ.get("PGPASSWORD"):
        datos["contrasena"] = os.environ["PGPASSWORD"]
    return datos


def guardar(datos: dict, ruta: Path | None = None) -> Path:
    if ruta is None:
        env = os.environ.get("BORRADOS_MAC_CONFIG")
        ruta = Path(env) if env else carpeta_usuario() / "config.ini"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    cp = configparser.ConfigParser()
    cp["postgres"] = {k: str(datos.get(k, v)) for k, v in DEFAULTS.items()}
    with open(ruta, "w", encoding="utf-8") as f:
        f.write("; Conexion a la base de datos central del Registro de Borrados de MAC\n")
        cp.write(f)
    return ruta


def nombre_equipo() -> str:
    """Quién hizo el cambio: usuario de Windows @ nombre de la PC."""
    try:
        usuario = getpass.getuser()
    except Exception:
        usuario = "?"
    return f"{usuario}@{socket.gethostname()}"
