"""Punto de entrada: conexión, revisión de tablas y ventana principal."""
from __future__ import annotations

import sys

from PySide6.QtCore import QLocale, QSettings
from PySide6.QtWidgets import QApplication, QMessageBox

from . import APP_NOMBRE, config
from .db import Database
from .dialogs import ConexionDialog
from .theme import hoja_estilos


def main() -> int:
    QLocale.setDefault(QLocale(QLocale.Language.Spanish, QLocale.Country.Mexico))
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NOMBRE)
    app.setStyle("Fusion")
    # La app puede quedar junto al reloj (admins) aunque no haya ventanas abiertas
    app.setQuitOnLastWindowClosed(False)
    app.setStyleSheet(hoja_estilos(QSettings("BorradosMAC", "BorradosMAC").value("tema", "oscuro")))

    cfg = config.leer()
    error = ""
    while True:
        if cfg is None or error:
            dlg = ConexionDialog(cfg, error)
            if not dlg.exec():
                return 0
            cfg = dlg.cfg()
        db = Database(cfg)
        try:
            db.conectar()
            break
        except Exception as e:
            error = f"No se pudo conectar al servidor {cfg['host']}:\n{str(e).strip()}"

    try:
        # Crea las tablas o actualiza una base de una versión anterior, sin borrar datos
        db.migrar()
    except Exception as e:
        QMessageBox.critical(None, "Error", f"No se pudo crear o actualizar las tablas:\n{e}")
        return 1
    try:
        # Da de alta al equipo de atención si falta alguien (usuario = nombre, contraseña = nombre123)
        db.asegurar_equipo()
    except Exception as e:
        QMessageBox.warning(None, "Usuarios", f"No se pudieron crear los usuarios del equipo:\n{e}")

    # ¿Hay una versión nueva publicada? Solo el .exe se actualiza solo.
    from . import actualizar
    if actualizar.es_exe():
        info = actualizar.hay_nueva(db)
        if info and actualizar.ofrecer(db, info):
            db.cerrar()
            return 0

    from .inicio import InicioDialog
    if not InicioDialog(db, cfg).exec():
        db.cerrar()
        return 0

    from .window import VentanaPrincipal
    w = VentanaPrincipal(db, cfg)
    w.show()
    return app.exec()
