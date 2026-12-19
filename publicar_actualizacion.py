"""Publica la versión compilada para que todas las PCs se actualicen solas.

Uso (después de compilar_exe.bat, en la misma carpeta):
    python publicar_actualizacion.py
    python publicar_actualizacion.py --notas "Formulario más rápido"
    python publicar_actualizacion.py --carpeta dist\\BorradosMAC --usuario landon

Pide tu usuario y contraseña de administrador. Usa la misma conexión (config.ini) que la app.
"""
from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

from borrados_mac import __version__, config
from borrados_mac.actualizar import empaquetar, publicar, _la_mayor
from borrados_mac.db import Database


def main() -> int:
    ap = argparse.ArgumentParser(description="Publica una versión nueva de Borrados de MAC")
    ap.add_argument("--carpeta", default=str(Path(__file__).resolve().parent / "dist" / "BorradosMAC"))
    ap.add_argument("--usuario", default="")
    ap.add_argument("--notas", default=None)
    ap.add_argument("--contrasena", default=None, help=argparse.SUPPRESS)  # solo para pruebas
    a = ap.parse_args()

    cfg = config.leer()
    if cfg is None:
        print("No encuentro config.ini. Copia config.ini.ejemplo a config.ini y pon los datos del servidor.")
        return 1
    db = Database(cfg)
    db.conectar()
    db.migrar()  # crea las tablas de actualizaciones si la base es de una versión anterior

    ultima = _la_mayor(db)
    print(f"Versión que vas a publicar: {__version__}")
    print(f"Última publicada:          {ultima['version'] if ultima else '(ninguna)'}")

    usuario = a.usuario or input("Tu usuario de administrador: ").strip()
    contrasena = a.contrasena if a.contrasena is not None else getpass.getpass("Contraseña (no se ve al escribir): ")
    if not db.iniciar_sesion(usuario, contrasena):
        print("Usuario o contraseña incorrectos.")
        return 1
    notas = a.notas if a.notas is not None else input("Qué cambió (opcional, Enter para saltar): ").strip()

    print("Comprimiendo", a.carpeta, "...")
    try:
        paquete = empaquetar(Path(a.carpeta))
    except FileNotFoundError as e:
        print(e)
        return 1
    print(f"Tamaño: {len(paquete) / 1024 / 1024:.1f} MB. Subiendo al servidor...")

    def avance(n, total):
        print(f"\r  parte {n} de {total}", end="", flush=True)

    try:
        publicar(db, __version__, paquete, notas, progreso=avance)
    except ValueError as e:
        print("\n" + str(e))
        return 1
    print(f"\nListo. La versión {__version__} quedó publicada.")
    print("Cada PC con el .exe se actualiza sola la próxima vez que abra la app (o en menos de 15 minutos).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
