"""Importa el Excel viejo a la base de datos (sin duplicar).

Uso:
    python importar_excel.py "C:\\ruta\\tabla.xlsx"            # importa
    python importar_excel.py tabla.xlsx --probar               # solo revisa, no guarda
    python importar_excel.py tabla.xlsx --hoja "Diciembre"     # otra hoja
    python importar_excel.py tabla.xlsx --dia-primero          # fechas escritas como D/M/AAAA

Por defecto las fechas en texto se leen como M/D/AAAA, igual que en el Excel actual.
Usa la misma conexión que la app (config.ini).
"""
import argparse
import sys

from borrados_mac import config
from borrados_mac.db import Database
from borrados_mac.excel import importar


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("archivo")
    p.add_argument("--hoja")
    p.add_argument("--probar", action="store_true", help="No guarda nada, solo muestra qué haría")
    p.add_argument("--dia-primero", action="store_true")
    p.add_argument("--sin-normalizar", action="store_true", help="No unificar mayúsculas, turnos, etc.")
    a = p.parse_args()

    cfg = config.leer()
    if cfg is None:
        sys.exit("No encontré config.ini. Abre la app una vez o copia config.ini.ejemplo como config.ini.")
    db = Database(cfg)
    db.migrar()
    db.tecnico = "Importacion"
    r = importar(db, a.archivo, a.hoja, a.dia_primero, not a.sin_normalizar, a.probar, desde_consola=True)
    print(f"Leídos: {r['leidos']}   Nuevos: {r['nuevos']}   Ya existían: {r['repetidos']}")
    if r["saltadas"]:
        print(f"Filas saltadas (sin serie o sin fecha válida): {len(r['saltadas'])}")
        for n, serie, fecha in r["saltadas"][:20]:
            print(f"   fila {n}: serie='{serie}' fecha='{fecha}'")
    print("Modo prueba: no se guardó nada." if a.probar else "Listo.")


if __name__ == "__main__":
    main()
