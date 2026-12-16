"""Modelo de la tabla y el dibujo de la columna Resultado."""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import QAbstractTableModel, QLocale, QModelIndex, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import QStyle, QStyledItemDelegate, QStyleOptionViewItem

from .db import COLUMNAS, PENDIENTE, clave_resultado
from .theme import qcolor

LOCALE = QLocale(QLocale.Language.Spanish, QLocale.Country.Mexico)


def fecha_txt(f) -> str:
    if isinstance(f, dt.date):
        return f"{f.day:02d} {LOCALE.monthName(f.month, QLocale.FormatType.ShortFormat).strip('.')} {f.year}"
    return str(f or "")


class RegistrosModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.filas: list[dict] = []
        self.resaltar: set[int] = set()  # ids recién llegados de otra PC

    def cargar(self, filas: list[dict]) -> None:
        self.beginResetModel()
        self.filas = filas
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.filas)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(COLUMNAS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return COLUMNAS[section][1]
        if role == Qt.ItemDataRole.TextAlignmentRole and orientation == Qt.Orientation.Horizontal \
                and COLUMNAS[section][0] == "resultado":
            return int(Qt.AlignmentFlag.AlignCenter)
        return None

    def fila(self, row: int) -> dict:
        return self.filas[row]

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        r = self.filas[index.row()]
        col = COLUMNAS[index.column()][0]
        v = r.get(col)
        if role == Qt.ItemDataRole.DisplayRole:
            return fecha_txt(v) if col == "fecha" else (v or "")
        if role == Qt.ItemDataRole.UserRole:  # valor crudo para ordenar
            if isinstance(v, dt.date):
                return f"{v.isoformat()}-{r['id']:012d}"  # misma fecha: el más nuevo arriba
            return v or ""
        if role == Qt.ItemDataRole.ToolTipRole:
            if col in ("comentario", "dato_extra") and v:
                return v
            if col == "resultado":
                return f"Modificado por {r.get('actualizado_por') or '?'}"
        if role == Qt.ItemDataRole.FontRole and col == "serie":
            f = QFont()
            f.setBold(True)
            return f
        if role == Qt.ItemDataRole.BackgroundRole and r["id"] in self.resaltar:
            c = QColor("#38bdf8")
            c.setAlpha(55)
            return c
        return None


class ResultadoDelegate(QStyledItemDelegate):
    """Dibuja el resultado como una etiqueta de color (OK verde, NG rojo...)."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        texto = opt.text
        opt.text = ""
        widget = opt.widget
        style = widget.style() if widget else None
        if style:
            style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)

        clave = clave_resultado(texto) or PENDIENTE
        etiqueta = texto.strip().upper() if texto.strip() else "PENDIENTE"
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        f = QFont(opt.font)
        f.setBold(True)
        f.setPointSizeF(max(7.5, f.pointSizeF() - 1))
        painter.setFont(f)
        ancho = painter.fontMetrics().horizontalAdvance(etiqueta) + 22
        alto = min(opt.rect.height() - 8, 22)
        x = opt.rect.x() + (opt.rect.width() - ancho) / 2
        y = opt.rect.y() + (opt.rect.height() - alto) / 2
        rect = QRectF(x, y, ancho, alto)
        color = qcolor(clave)
        if clave == PENDIENTE:
            painter.setPen(color)
            painter.setBrush(Qt.BrushStyle.NoBrush)
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
        painter.drawRoundedRect(rect, alto / 2, alto / 2)
        painter.setPen(QColor("#ffffff") if clave != PENDIENTE else color)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, etiqueta)
        painter.restore()
