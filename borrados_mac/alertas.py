"""Alertas de Windows para administradores: aviso en la esquina, sonido e ícono junto al reloj.

Usa el aviso de tiempo real que ya existe (LISTEN/NOTIFY). Solo avisa a quien entró como admin,
y solo de registros nuevos que subió otra persona u otra PC.
"""
from __future__ import annotations

import sys

from PySide6.QtCore import QObject, QPointF, QRectF, QSettings, Qt, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon


def icono_app(pendientes: int = 0) -> QIcon:
    """Ícono "M" con degradado; con un circulito rojo y el número de pendientes si hay."""
    icono = QIcon()
    for lado in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(lado, lado)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g = QLinearGradient(QPointF(0, 0), QPointF(lado, lado))
        g.setColorAt(0, QColor("#0ea5e9"))
        g.setColorAt(1, QColor("#6366f1"))
        p.setBrush(g)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(0, 0, lado, lado), lado * 0.22, lado * 0.22)
        f = QFont("Segoe UI")
        f.setBold(True)
        f.setPixelSize(int(lado * 0.62))
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(0, 0, lado, lado), Qt.AlignmentFlag.AlignCenter, "M")
        if pendientes:
            r = lado * 0.5
            caja = QRectF(lado - r, 0, r, r)
            p.setBrush(QColor("#dc2626"))
            p.setPen(QColor("#ffffff"))
            p.drawEllipse(caja)
            f.setPixelSize(int(r * (0.62 if pendientes < 10 else 0.48)))
            p.setFont(f)
            p.drawText(caja, Qt.AlignmentFlag.AlignCenter, str(pendientes) if pendientes < 100 else "99")
        p.end()
        icono.addPixmap(pm)
    return icono


def sonar() -> None:
    try:
        if sys.platform == "win32":
            import winsound
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
            return
    except Exception:
        pass
    QApplication.beep()


class Alertas(QObject):
    """Ícono en la bandeja (junto al reloj) y avisos de Windows."""

    abrir = Signal()
    abrir_registro = Signal(int)
    salir = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ajustes = QSettings("BorradosMAC", "BorradosMAC")
        self.disponible = QSystemTrayIcon.isSystemTrayAvailable()
        self.ultimo_id: int | None = None
        self.pendientes = 0
        self.avisos: list[tuple[str, str]] = []  # historial (sirve también para las pruebas)
        self.tray = QSystemTrayIcon(icono_app(), self)
        self.tray.setToolTip("Borrados de MAC")
        menu = QMenu()
        menu.addAction("Abrir", self.abrir.emit)
        menu.addSeparator()
        self.acc_alertas = QAction("Avisos de Windows", menu, checkable=True)
        self.acc_alertas.setChecked(self.activas)
        self.acc_alertas.toggled.connect(lambda v: self.ajustes.setValue("alertas/activas", v))
        self.acc_sonido = QAction("Sonido", menu, checkable=True)
        self.acc_sonido.setChecked(self.sonido)
        self.acc_sonido.toggled.connect(lambda v: self.ajustes.setValue("alertas/sonido", v))
        menu.addAction(self.acc_alertas)
        menu.addAction(self.acc_sonido)
        menu.addSeparator()
        menu.addAction("Salir", self.salir.emit)
        self._menu = menu
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._clic_icono)
        self.tray.messageClicked.connect(self._clic_aviso)

    # ---------- preferencias ----------
    @property
    def activas(self) -> bool:
        return str(self.ajustes.value("alertas/activas", True)).lower() not in ("false", "0")

    @property
    def sonido(self) -> bool:
        return str(self.ajustes.value("alertas/sonido", True)).lower() not in ("false", "0")

    def poner_activas(self, v: bool):
        self.acc_alertas.setChecked(v)

    def poner_sonido(self, v: bool):
        self.acc_sonido.setChecked(v)

    # ---------- ícono ----------
    def mostrar(self, si: bool):
        if self.disponible:
            self.tray.setVisible(si)

    @property
    def visible(self) -> bool:
        return self.disponible and self.tray.isVisible()

    def poner_pendientes(self, n: int):
        if n == self.pendientes:
            return
        self.pendientes = n
        self.tray.setIcon(icono_app(n))
        self.tray.setToolTip(f"Borrados de MAC · {n} pendiente{'s' if n != 1 else ''}" if n
                             else "Borrados de MAC · sin pendientes")

    # ---------- avisos ----------
    def avisar(self, titulo: str, texto: str, rid: int | None = None):
        self.avisos.append((titulo, texto))
        self.ultimo_id = rid
        if not self.activas:
            return
        if self.sonido:
            sonar()
        if self.visible:
            self.tray.showMessage(titulo, texto, icono_app(), 10000)

    def _clic_aviso(self):
        if self.ultimo_id is not None:
            self.abrir_registro.emit(self.ultimo_id)
        else:
            self.abrir.emit()

    def _clic_icono(self, razon):
        if razon in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.abrir.emit()
