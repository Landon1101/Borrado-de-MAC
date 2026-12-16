"""Exportar a Excel e importar el Excel viejo."""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import column_index_from_string, get_column_letter

from .db import COLUMNAS, clave_resultado
from .theme import COLOR_RESULTADO

# ---------------------------------------------------------------- exportar


def exportar(filas: list[dict], ruta: str | Path) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Borrados MAC"
    titulos = [t for _, t in COLUMNAS] + ["Modificado por"]
    ws.append(titulos)
    for c in range(1, len(titulos) + 1):
        celda = ws.cell(row=1, column=c)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="1E293B")
        celda.alignment = Alignment(horizontal="center", vertical="center")
    col_res = [c for c, _ in COLUMNAS].index("resultado") + 1
    col_fecha = [c for c, _ in COLUMNAS].index("fecha") + 1
    for r in filas:
        ws.append([r.get(c) for c, _ in COLUMNAS] + [r.get("actualizado_por", "")])
        fila = ws.max_row
        ws.cell(row=fila, column=col_fecha).number_format = "DD/MM/YYYY"
        clave = clave_resultado(r.get("resultado", ""))
        if clave in COLOR_RESULTADO:
            c = ws.cell(row=fila, column=col_res)
            c.fill = PatternFill("solid", fgColor=COLOR_RESULTADO[clave].lstrip("#"))
            c.font = Font(bold=True, color="FFFFFF")
            c.alignment = Alignment(horizontal="center")
    anchos = [20, 22, 9, 30, 12, 11, 14, 11, 16, 50, 22]
    for i, a in enumerate(anchos, start=1):
        ws.column_dimensions[get_column_letter(i)].width = a
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    ruta = Path(ruta)
    wb.save(ruta)
    return ruta


# ---------------------------------------------------------------- importar
# Columnas del Excel original (ver captura): B serie, C dato extra, E línea,
# F tarea, G fecha, H turno, I operador, J resultado, K atendió, L-N comentario.
MAPA_EXCEL = dict(serie="B", dato_extra="C", linea="E", tarea="F", fecha="G", turno="H",
                  operador="I", resultado="J", atendio="K", comentario=("L", "M", "N"))


def _txt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return re.sub(r"\s+", " ", str(v)).strip()


def leer_fecha(v, dia_primero=False) -> dt.date | None:
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, (int, float)) and 20000 < v < 80000:  # número de serie de Excel
        return dt.date(1899, 12, 30) + dt.timedelta(days=int(v))
    t = _txt(v)
    m = re.fullmatch(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})", t)
    if m:
        a, b, y = (int(x) for x in m.groups())
        if y < 100:
            y += 2000
        mes, dia = (b, a) if dia_primero else (a, b)
        try:
            return dt.date(y, mes, dia)
        except ValueError:
            try:
                return dt.date(y, dia, mes)  # por si venía al revés
            except ValueError:
                return None
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2}).*", t)
    if m:
        try:
            return dt.date(*(int(x) for x in m.groups()))
        except ValueError:
            return None
    return None


def normalizar(d: dict) -> dict:
    """Unifica cómo se escribieron las cosas en el Excel."""
    d = dict(d)
    d["serie"] = d["serie"].upper().replace(" ", "")
    d["linea"] = d["linea"].upper()
    t = d["tarea"].upper()
    t = re.sub(r"\bBORAR\b", "BORRAR", t)
    t = re.sub(r"\bHCDP\b", "HDCP", t)
    d["tarea"] = t
    m = re.search(r"TURNO\s*(\d)", d["turno"].upper())
    d["turno"] = f"TURNO {m.group(1)}" if m else d["turno"].upper()
    d["resultado"] = clave_resultado(d["resultado"])
    d["operador"] = d["operador"].title()
    d["atendio"] = d["atendio"].title()
    return d


def leer_excel(ruta: str | Path, hoja: str | None = None, dia_primero=False, normalizar_texto=True):
    """Devuelve (registros, filas_saltadas). Toma las filas que tienen serie y una fecha válida."""
    wb = load_workbook(ruta, data_only=True, read_only=True)
    ws = wb[hoja] if hoja else wb.active
    idx = {}
    for campo, letras in MAPA_EXCEL.items():
        letras = letras if isinstance(letras, tuple) else (letras,)
        idx[campo] = [column_index_from_string(l) - 1 for l in letras]
    registros, saltadas = [], []
    for n, fila in enumerate(ws.iter_rows(values_only=True), start=1):
        def val(campo):
            return [fila[i] if i < len(fila) else None for i in idx[campo]]
        serie = _txt(val("serie")[0])
        crudo_fecha = val("fecha")[0]
        if not serie and crudo_fecha is None:
            continue  # fila vacía
        fecha = leer_fecha(crudo_fecha, dia_primero)
        if not serie or fecha is None:
            saltadas.append((n, serie, _txt(crudo_fecha)))
            continue
        coment = []
        for c in val("comentario"):
            c = _txt(c)
            if c and c not in coment:
                coment.append(c)
        d = dict(serie=serie, dato_extra=_txt(val("dato_extra")[0]), linea=_txt(val("linea")[0]),
                 tarea=_txt(val("tarea")[0]), fecha=fecha, turno=_txt(val("turno")[0]),
                 operador=_txt(val("operador")[0]), resultado=_txt(val("resultado")[0]),
                 atendio=_txt(val("atendio")[0]), comentario=" ".join(coment))
        registros.append(normalizar(d) if normalizar_texto else d)
    wb.close()
    return registros, saltadas


def importar(db, ruta, hoja=None, dia_primero=False, normalizar_texto=True, probar=False, desde_consola=False):
    """Importa sin duplicar: se salta lo que ya existe (misma serie, fecha y tarea)."""
    registros, saltadas = leer_excel(ruta, hoja, dia_primero, normalizar_texto)
    existentes = {
        (r["serie"].upper(), r["fecha"], r["tarea"].upper())
        for r in db._ejecutar("SELECT serie, fecha, tarea FROM registros")
    }
    nuevos, repetidos = [], 0
    for r in registros:
        k = (r["serie"].upper(), r["fecha"], r["tarea"].upper())
        if k in existentes:
            repetidos += 1
            continue
        existentes.add(k)
        nuevos.append(r)
    if not probar and nuevos:
        db.insertar_varios(nuevos, desde_consola=desde_consola)
    return dict(leidos=len(registros), nuevos=len(nuevos), repetidos=repetidos, saltadas=saltadas)
