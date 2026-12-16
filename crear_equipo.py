"""Da de alta al equipo de atención como administradores, desde la consola.

La app ya lo hace sola al abrir; esto sirve solo si quieres hacerlo sin abrirla.
Usuario: su nombre en minúsculas (ej. mauricio)
Contraseña: su nombre en minúsculas + 123 (ej. mauricio123)
Si el usuario ya existe, no lo toca. Cada uno puede cambiar la suya en la app.
Usa la misma conexión que la app (config.ini).

    python crear_equipo.py
"""
import sys

from borrados_mac import config
from borrados_mac.db import EQUIPO_ATENCION, Database


def main():
    cfg = config.leer()
    if cfg is None:
        sys.exit("No encontré config.ini. Abre primero la app y conéctate.")
    db = Database(cfg)
    db.migrar()
    creados = db.asegurar_equipo()
    print("Creados:", ", ".join(creados) or "ninguno")
    ya = [n.lower() for n in EQUIPO_ATENCION if n.lower() not in creados]
    if ya:
        print("Ya existían (no se tocaron):", ", ".join(ya))


if __name__ == "__main__":
    main()
