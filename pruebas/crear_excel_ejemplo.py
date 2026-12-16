"""Crea pruebas/ejemplo.xlsx con filas como las de la tabla original (para probar el importador)."""
import datetime as dt
from pathlib import Path
from openpyxl import Workbook

filas = [
    ("MF261562K70002390", None, "T02", "BORRADO DE MAC", "12/3/2026", "TURNO 2", "LUIS", "OK", "JHOSEFER", "SE BORRO LLAVE AFECTADA AL MISMO NUMERO DE SERIE"),
    ("MF261562K70002126", None, "T02", "BORRADO DE MAC", "12/3/2026", "TURNO 2", "LUIS", None, None, "NO/SN"),
    ("S017014718EL", "C471E1A59E000000", "T06", "BORRADO DE MAC Y HDCP KEY", dt.datetime(2026, 12, 6), "TURNO 3", "JONATHAN", "OK", "Fabricio", "SE BORRO LLAVE AFECTADA AL MISMO NUMERO DE SERIE"),
    ("S0170146239", None, "T06", "BORRADO DE MAC Y HDCP KEY", "12/7/2026", "TURNO 3", "JONATHAN", "NG", "LANDON", "La tele ya esta en PACKING-4"),
    ("LTCW45AC4607471", None, "T08", "BORAR MAC", "12/9/2026", "TURNO1", "DONOVAN", "OK", "EDUARDO", "SE BORRO LLAVE AFECTADA AL MISMO NUMERO DE SERIE"),
    ("LTCH22AC4608708", None, "T07", "BORRAR MAC", "12/9/2026", "TURNO 2", "PEDRO", "STOP!!!!", "JHOSEFER", "Route END"),
    ("24EE5D215E63", None, "T08", "BORRAR VALUE", "12/10/2026", "TURNO 2", "GEOVANNI", "WAIT", "MARTIN DIAZ", "NO CUENTA CON GRABADOS"),
    ("MF261572K85002204", None, "c01", "BORRAR MAC", "12/11/2026", "TURNO 2", "OSCAR", "OK", "LANDON", "SE BORRO TENIA DOBLE WIFI MAC"),
    ("KF61502K55002134", None, "T02", "BORRAR MAC", "12/11/2026", "TURNO 3", "LUIS", None, None, None),
    ("S224F6C01049", None, "T03", "BLOQUEADA", "12/12/2026", "TURNO 3", "DANIEL", None, None, "No esta bloqueada"),
    ("S017013256AN", "50000000SFIS HDCP1.4KSV", "T06", "BORRAR MAC Y HCDP KEY", "12/13/2026", "TURNO3", "SERGIO", "NG", "FABRICIO", "MARCA ROUTE END"),
    ("S017013743BN", None, "T06", "BORRAR MAC Y HCDP KEY", "12/14/2026", "TURNO3", "SERGIO", "OK", "Landon", "Se borro MAC"),
]
wb = Workbook()
ws = wb.active
ws.append([None, "NUMERO DE SERIE", "DATO", None, "LINEA", "TAREA", "FECHA", "TURNO", "REPORTA", "RESULTADO", "ATENDIO", "COMENTARIO"])
for f in filas:
    ws.append([None, f[0], f[1], None, f[2], *f[3:9], f[9]])
    if f[9]:
        r = ws.max_row
        ws.merge_cells(f"L{r}:N{r}")
ws.append([None, "MF261562K70002390", None, None, "T02", "BORRADO DE MAC", "12/3/2026", "TURNO 2", "LUIS", "OK", "JHOSEFER", "repetida"])
ruta = Path(__file__).with_name("ejemplo.xlsx")
wb.save(ruta)
print(ruta)
