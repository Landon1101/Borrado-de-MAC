"""Ventana de detalles de un registro (solo lectura, con atajo a Atender para admins)."""
from __future__ import annotations

import datetime as dt

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout,
)

from .db import clave_resultado
from .models import fecha_txt
from .theme import COLOR_RESULTADO


def _hora(v) -> str:
    if not isinstance(v, dt.datetime):
        return ""
    if v.tzinfo is not None:
        v = v.astimezone()
    return f"{fecha_txt(v.date())}, {v:%H:%M}"


class Pastilla(QLabel):
    """Resultado como pastilla de color. PENDIENTE va en contorno gris."""

    def __init__(self, resultado: str, parent=None):
        clave = clave_resultado(resultado) or "PENDIENTE"
        super().__init__(resultado.strip().upper() if resultado else "PENDIENTE", parent)
        self.setObjectName("det_pastilla")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        c = COLOR_RESULTADO.get(clave, COLOR_RESULTADO["PENDIENTE"])
        if clave == "PENDIENTE":
            estilo = f"color: {c}; background: transparent; border: 2px solid {c};"
        else:
            estilo = f"color: #ffffff; background: {c}; border: 2px solid {c};"
        self.setStyleSheet(
            f"QLabel#det_pastilla {{ {estilo} border-radius: 14px; padding: 5px 16px;"
            f" font-weight: 800; font-size: 10.5pt; letter-spacing: 1px; }}")


class DetallesDialog(QDialog):
    """Muestra un registro. Si es admin, `quiere_atender` queda True al pulsar Atender."""

    def __init__(self, registro: dict, es_admin: bool = False, parent=None):
        super().__init__(parent)
        r = registro
        self.registro = r
        self.quiere_atender = False
        self.setWindowTitle(f"Detalles · {r['serie']}")
        self.setMinimumWidth(560)

        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(22, 20, 22, 18)
        raiz.setSpacing(14)

        # ---------- cabecera: serie grande + copiar + resultado ----------
        cab = QFrame()
        cab.setObjectName("tarjeta")
        lc = QGridLayout(cab)
        lc.setContentsMargins(18, 14, 18, 16)
        lc.setHorizontalSpacing(12)
        lc.setVerticalSpacing(4)
        lbl = QLabel("NÚMERO DE SERIE")
        lbl.setObjectName("seccion")
        lc.addWidget(lbl, 0, 0)
        self.lbl_serie = QLabel(r["serie"])
        self.lbl_serie.setObjectName("det_serie")
        self.lbl_serie.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.lbl_serie.setCursor(Qt.CursorShape.IBeamCursor)
        lc.addWidget(self.lbl_serie, 1, 0)
        self.btn_copiar = QPushButton("Copiar")
        self.btn_copiar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_copiar.setMinimumWidth(104)
        self.btn_copiar.setToolTip("Copia el número de serie (Ctrl+C)")
        self.btn_copiar.clicked.connect(self.copiar)
        lc.addWidget(self.btn_copiar, 1, 1, Qt.AlignmentFlag.AlignVCenter)
        lc.setColumnStretch(0, 1)
        self.pastilla = Pastilla(r.get("resultado") or "")
        lc.addWidget(self.pastilla, 0, 2, 2, 1, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)
        raiz.addWidget(cab)

        # ---------- datos en cuadrícula ----------
        caja = QFrame()
        caja.setObjectName("tarjeta")
        g = QGridLayout(caja)
        g.setContentsMargins(18, 16, 18, 16)
        g.setHorizontalSpacing(22)
        g.setVerticalSpacing(12)
        pendiente = not (r.get("resultado") or "").strip()
        atendio = "" if pendiente else (r.get("atendio") or "")
        fecha = r.get("fecha")
        campos = [
            ("Dato extra / llave", r.get("dato_extra") or ""),
            ("Línea", r.get("linea") or ""),
            ("Tarea", r.get("tarea") or ""),
            ("Turno", r.get("turno") or ""),
            ("Fecha", fecha_txt(fecha) if isinstance(fecha, dt.date) else str(fecha or "")),
            ("Reportó", r.get("operador") or ""),
            ("Atendió", atendio or ("Sin atender todavía" if pendiente else "")),
        ]
        if not pendiente:
            campos.append(("Atendido el", _hora(r.get("atendido_en"))))
        self.valores: dict[str, QLabel] = {}
        for i, (et, val) in enumerate(campos):
            fila, col = divmod(i, 2)
            g.addWidget(self._celda(et, val), fila, col)
        g.setColumnStretch(0, 1)
        g.setColumnStretch(1, 1)
        fila = (len(campos) + 1) // 2
        g.addWidget(self._celda("Comentario", r.get("comentario") or "", ancho=True), fila, 0, 1, 2)
        raiz.addWidget(caja)

        # ---------- pie: cuándo se registró ----------
        pie = []
        if r.get("creado_en"):
            pie.append(f"Registrado {_hora(r['creado_en'])}")
        quien = (r.get("actualizado_por") or "").split("@")[0]
        if quien and r.get("actualizado_en") and _hora(r["actualizado_en"]) != _hora(r.get("creado_en")):
            pie.append(f"último cambio de {quien}, {_hora(r['actualizado_en'])}")
        if pie:
            lp = QLabel(" · ".join(pie))
            lp.setObjectName("tenue")
            lp.setWordWrap(True)
            raiz.addWidget(lp)

        # ---------- botones ----------
        fila_b = QHBoxLayout()
        fila_b.addStretch(1)
        self.btn_cerrar = QPushButton("Cerrar")
        self.btn_cerrar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cerrar.clicked.connect(self.reject)
        fila_b.addWidget(self.btn_cerrar)
        self.btn_atender = None
        if es_admin:
            self.btn_atender = QPushButton("Atender" if pendiente else "Editar")
            self.btn_atender.setObjectName("primario")
            self.btn_atender.setCursor(Qt.CursorShape.PointingHandCursor)
            self.btn_atender.clicked.connect(self._atender)
            fila_b.addWidget(self.btn_atender)
            self.btn_atender.setDefault(True)
        else:
            self.btn_cerrar.setDefault(True)
        raiz.addLayout(fila_b)

        QShortcut(QKeySequence.StandardKey.Copy, self, activated=self._copiar_atajo)

    def _celda(self, etiqueta: str, valor: str, ancho: bool = False) -> QFrame:
        f = QFrame()
        lay = QVBoxLayout(f)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(2)
        e = QLabel(etiqueta.upper())
        e.setObjectName("seccion")
        v = QLabel(valor or "—")
        v.setObjectName("det_valor" if valor else "det_vacio")
        v.setWordWrap(True)
        v.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(e)
        lay.addWidget(v)
        self.valores[etiqueta] = v
        return f

    def _copiar_atajo(self):
        # Si hay texto seleccionado en otra etiqueta, Ctrl+C copia eso; si no, la serie
        for lbl in [self.lbl_serie, *self.valores.values()]:
            if lbl.hasSelectedText():
                QGuiApplication.clipboard().setText(lbl.selectedText())
                return
        self.copiar()

    def copiar(self):
        QGuiApplication.clipboard().setText(self.registro["serie"])
        self.btn_copiar.setText("✓ Copiado")
        QTimer.singleShot(1500, lambda: self.btn_copiar.setText("Copiar"))

    def _atender(self):
        self.quiere_atender = True
        self.accept()
