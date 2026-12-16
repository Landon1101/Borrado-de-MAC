"""Crea un administrador o le pone contraseña nueva, desde la consola.

Sirve para el primer admin o si nadie recuerda su contraseña.
Usa la misma conexión que la app (config.ini).

    python crear_admin.py landon "Landon"
"""
import argparse
import getpass
import sys

from borrados_mac import config
from borrados_mac.db import Database, hash_contrasena


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("usuario")
    p.add_argument("nombre", help="Nombre que aparece en 'Atendió'")
    a = p.parse_args()
    cfg = config.leer()
    if cfg is None:
        sys.exit("No encontré config.ini.")
    db = Database(cfg)
    db.migrar()
    c1 = getpass.getpass("Contraseña nueva: ")
    if len(c1) < 6 or c1 != getpass.getpass("Repítela: "):
        sys.exit("Las contraseñas no coinciden o tienen menos de 6 caracteres.")
    db._ejecutar(
        "INSERT INTO usuarios (usuario, nombre, rol, hash) VALUES (%s, %s, 'admin', %s) "
        "ON CONFLICT (lower(usuario)) DO UPDATE SET hash = EXCLUDED.hash, nombre = EXCLUDED.nombre, "
        "activo = true, cambiar_contrasena = false",
        [a.usuario.strip(), a.nombre.strip(), hash_contrasena(c1)], fetch=None)
    print(f"Listo: '{a.usuario}' es administrador.")


if __name__ == "__main__":
    main()
