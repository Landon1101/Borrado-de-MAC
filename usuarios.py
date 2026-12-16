"""Administración de usuarios (administradores) y cambio de contraseña.

El inicio de sesión está en inicio.py. Los técnicos no tienen usuario: entran con su nombre.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QFormLayout, QFrame, QHBoxLayout, QHeaderView, QInputDialog,
    QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
)

from .db import Database
from .inicio import CajaError


def _tarjeta(titulo: str, texto: str = ""):
    t = QFrame()
    t.setObjectName("tarjeta")
    form = QFormLayout(t)
    form.setContentsMargins(18, 18, 18, 18)
    form.setVerticalSpacing(10)
    cab = QLabel(titulo)
    cab.setStyleSheet("font-size: 13pt; font-weight: 700;")
    form.addRow(cab)
    if texto:
        l = QLabel(texto)
        l.setObjectName("tenue")
        l.setWordWrap(True)
        form.addRow(l)
    return t, form


def _pass():
    le = QLineEdit()
    le.setEchoMode(QLineEdit.EchoMode.Password)
    return le


class NuevoAdminDialog(QDialog):
    """Alta de un administrador nuevo (además del equipo que se crea solo)."""

    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Nuevo administrador")
        self.setMinimumWidth(440)
        tarjeta, form = _tarjeta("Nuevo administrador",
                                 "Al entrar por primera vez se le pedirá cambiar la contraseña.")
        self.usuario = QLineEdit()
        self.usuario.setPlaceholderText("ej. juan")
        self.nombre = QLineEdit()
        self.nombre.setPlaceholderText("Como aparece en 'Atendió', ej. Juan")
        self.c1, self.c2 = _pass(), _pass()
        self.c1.setPlaceholderText("Mínimo 6 caracteres")
        form.addRow("Usuario", self.usuario)
        form.addRow("Nombre", self.nombre)
        form.addRow("Contraseña temporal", self.c1)
        form.addRow("Repetir contraseña", self.c2)
        self.error = CajaError()
        form.addRow(self.error)
        ok = QPushButton("Crear")
        ok.setObjectName("primario")
        ok.setDefault(True)
        ok.clicked.connect(self._crear)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        pie = QHBoxLayout()
        pie.addStretch()
        pie.addWidget(cancelar)
        pie.addWidget(ok)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.addWidget(tarjeta)
        lay.addLayout(pie)

    def _crear(self):
        if self.c1.text() != self.c2.text():
            self.error.mostrar("Las contraseñas no coinciden.")
            return
        try:
            self.db.crear_usuario(self.usuario.text(), self.nombre.text(), self.c1.text(), cambiar=True)
        except Exception as e:
            self.error.mostrar(str(e))
            self.adjustSize()
            return
        self.accept()


class CambiarContrasenaDialog(QDialog):
    def __init__(self, db: Database, obligatorio=False, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Cambiar contraseña")
        self.setMinimumWidth(400)
        tarjeta, form = _tarjeta(
            "Cambiar contraseña",
            "Tu contraseña es temporal. Pon una nueva para continuar." if obligatorio else "")
        self.c1, self.c2 = _pass(), _pass()
        form.addRow("Nueva contraseña", self.c1)
        form.addRow("Repetir", self.c2)
        self.msg = CajaError()
        form.addRow(self.msg)
        ok = QPushButton("Guardar")
        ok.setObjectName("primario")
        ok.clicked.connect(self._guardar)
        cancelar = QPushButton("Cancelar")
        cancelar.clicked.connect(self.reject)
        pie = QHBoxLayout()
        pie.addStretch()
        pie.addWidget(cancelar)
        pie.addWidget(ok)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.addWidget(tarjeta)
        lay.addLayout(pie)

    def _guardar(self):
        if self.c1.text() != self.c2.text():
            self.msg.mostrar("Las contraseñas no coinciden.")
            return
        try:
            self.db.cambiar_mi_contrasena(self.c1.text())
        except Exception as e:
            self.msg.mostrar(str(e))
            return
        self.accept()


class UsuariosDialog(QDialog):
    """Lista de administradores: alta, cambiar nombre, restablecer contraseña, baja."""

    def __init__(self, db: Database, parent=None):
        super().__init__(parent)
        self.db = db
        self.setWindowTitle("Administradores")
        self.resize(720, 420)
        self.tabla = QTableWidget(0, 5)
        self.tabla.setObjectName("tablaApp")
        self.tabla.setHorizontalHeaderLabels(["Usuario", "Nombre", "Estado", "Último acceso", "Contraseña"])
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabla.verticalHeader().setDefaultSectionSize(34)

        botones = QHBoxLayout()
        for texto, fn, nombre in (("Nuevo administrador", self._nuevo, "primario"),
                                  ("Cambiar nombre", self._renombrar, ""),
                                  ("Restablecer contraseña", self._restablecer, ""),
                                  ("Dar de baja / reactivar", self._baja, "peligro")):
            b = QPushButton(texto)
            if nombre:
                b.setObjectName(nombre)
            b.clicked.connect(fn)
            botones.addWidget(b)
        botones.addStretch()
        cerrar = QPushButton("Cerrar")
        cerrar.clicked.connect(self.accept)
        botones.addWidget(cerrar)
        nota = QLabel("El equipo de atención ya viene dado de alta (usuario = nombre, contraseña = nombre123). "
                      "Los técnicos no necesitan usuario: entran con su nombre.")
        nota.setWordWrap(True)
        nota.setObjectName("tenue")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.addWidget(nota)
        lay.addWidget(self.tabla, 1)
        lay.addLayout(botones)
        self.cargar()

    def cargar(self):
        self.usuarios = self.db.listar_usuarios()
        self.tabla.setRowCount(len(self.usuarios))
        for i, u in enumerate(self.usuarios):
            acceso = u["ultimo_acceso"].astimezone().strftime("%d/%m/%Y %H:%M") if u["ultimo_acceso"] else "Nunca"
            valores = [u["usuario"], u["nombre"], "Activo" if u["activo"] else "Dado de baja", acceso,
                       "Temporal" if u["cambiar_contrasena"] else "Propia"]
            for j, v in enumerate(valores):
                it = QTableWidgetItem(v)
                if not u["activo"]:
                    it.setForeground(Qt.GlobalColor.gray)
                self.tabla.setItem(i, j, it)

    def _sel(self):
        filas = self.tabla.selectionModel().selectedRows()
        if not filas:
            QMessageBox.information(self, "Administradores", "Selecciona un usuario de la lista.")
            return None
        return self.usuarios[filas[0].row()]

    def _hacer(self, fn):
        try:
            fn()
        except Exception as e:
            QMessageBox.warning(self, "Administradores", str(e))
        self.cargar()

    def _nuevo(self):
        if NuevoAdminDialog(self.db, parent=self).exec():
            self.cargar()

    def _renombrar(self):
        u = self._sel()
        if not u:
            return
        nombre, ok = QInputDialog.getText(self, "Cambiar nombre", "Nombre:", text=u["nombre"])
        if ok and nombre.strip():
            self._hacer(lambda: self.db.actualizar_usuario(u["id"], nombre, u["activo"]))

    def _restablecer(self):
        u = self._sel()
        if not u:
            return
        temp, ok = QInputDialog.getText(
            self, "Restablecer contraseña",
            f"Contraseña temporal para {u['usuario']}\n(se le pedirá cambiarla al entrar):",
            QLineEdit.EchoMode.Password)
        if ok:
            self._hacer(lambda: self.db.restablecer_contrasena(u["id"], temp))

    def _baja(self):
        u = self._sel()
        if not u:
            return
        accion = "dar de baja" if u["activo"] else "reactivar"
        if QMessageBox.question(self, "Administradores", f"¿{accion.capitalize()} a {u['usuario']}?") \
                == QMessageBox.StandardButton.Yes:
            self._hacer(lambda: self.db.actualizar_usuario(u["id"], u["nombre"], not u["activo"]))
