"""Pantalla de inicio: entrar como técnico (solo nombre) o como administrador (usuario y contraseña)."""
from __future__ import annotations

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QStackedWidget, QVBoxLayout, QWidget,
)

from . import APP_NOMBRE, __version__
from .db import Database
from .dialogs import combo_editable
from .theme import hoja_estilos


def _lbl(texto: str, nombre: str = "", wrap=False) -> QLabel:
    l = QLabel(texto)
    if nombre:
        l.setObjectName(nombre)
    l.setWordWrap(wrap)
    return l


class CajaError(QFrame):
    """Mensaje de error bien visible (rojo), oculto cuando no hay error."""

    def __init__(self):
        super().__init__()
        self.setObjectName("error")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 9, 12, 9)
        self.txt = QLabel("")
        self.txt.setWordWrap(True)
        lay.addWidget(self.txt)
        self.hide()

    def mostrar(self, texto: str):
        self.txt.setText(texto)
        self.setVisible(bool(texto))


class InicioDialog(QDialog):
    """Se muestra al abrir la app y al cambiar de usuario."""

    def __init__(self, db: Database, cfg: dict, parent=None):
        super().__init__(parent)
        self.db = db
        self.cfg = cfg
        self.ajustes = QSettings("BorradosMAC", "BorradosMAC")
        self.setWindowTitle(APP_NOMBRE)
        self.setMinimumSize(900, 600)

        # ---------- panel de marca (izquierda) ----------
        marca = QFrame()
        marca.setObjectName("marca")
        marca.setMinimumWidth(360)
        ml = QVBoxLayout(marca)
        ml.setContentsMargins(34, 34, 34, 28)
        ml.setSpacing(14)
        ml.addStretch(1)
        logo = _lbl("M", "marca_logo")
        logo.setFixedSize(84, 84)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ml.addWidget(logo, 0, Qt.AlignmentFlag.AlignHCenter)
        titulo = _lbl("Borrados de MAC", "marca_titulo")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ml.addWidget(titulo)
        ml.addStretch(1)
        version = _lbl(f"Versión {__version__}", "marca_punto")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        ml.addWidget(version)

        # ---------- panel de acceso (derecha) ----------
        der = QWidget()
        dl = QVBoxLayout(der)
        dl.setContentsMargins(36, 30, 36, 24)
        dl.setSpacing(10)
        arriba = QHBoxLayout()
        self.lbl_srv = _lbl(f"●  Conectado a {cfg['host']}", "pastilla_on")
        arriba.addWidget(self.lbl_srv)
        arriba.addStretch()
        self.btn_tema = QPushButton("")
        self.btn_tema.setObjectName("enlace")
        self.btn_tema.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_tema.clicked.connect(self._cambiar_tema)
        arriba.addWidget(self.btn_tema)
        dl.addLayout(arriba)
        dl.addSpacing(12)
        dl.addWidget(_lbl("¡Bienvenido!", "titulo"))
        dl.addWidget(_lbl("¿Cómo vas a entrar?", "subtitulo"))
        dl.addSpacing(10)

        # selector Técnico / Administrador
        seg = QFrame()
        seg.setObjectName("segmento")
        sl = QHBoxLayout(seg)
        sl.setContentsMargins(4, 4, 4, 4)
        sl.setSpacing(4)
        self.btn_tec = QPushButton("Técnico de línea")
        self.btn_adm = QPushButton("Administrador")
        self.grupo = QButtonGroup(self)
        for i, b in enumerate((self.btn_tec, self.btn_adm)):
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setAutoDefault(False)
            self.grupo.addButton(b, i)
            sl.addWidget(b)
        self.grupo.idClicked.connect(self._modo)
        dl.addWidget(seg)
        dl.addSpacing(8)

        self.pila = QStackedWidget()
        self.pila.addWidget(self._pagina_tecnico())
        self.pila.addWidget(self._pagina_admin())
        dl.addWidget(self.pila, 1)

        self.error = CajaError()
        dl.addWidget(self.error)

        self.btn_entrar = QPushButton("")
        self.btn_entrar.setObjectName("primario")
        self.btn_entrar.setProperty("grande", True)
        self.btn_entrar.setMinimumHeight(44)
        self.btn_entrar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_entrar.setDefault(True)
        self.btn_entrar.clicked.connect(self._entrar)
        dl.addWidget(self.btn_entrar)
        self.lbl_pie = _lbl("", "tenue", wrap=True)
        self.lbl_pie.setAlignment(Qt.AlignmentFlag.AlignCenter)
        dl.addWidget(self.lbl_pie)

        raiz = QHBoxLayout(self)
        raiz.setContentsMargins(14, 14, 14, 14)
        raiz.setSpacing(0)
        raiz.addWidget(marca, 5)
        raiz.addWidget(der, 6)

        QShortcut(QKeySequence("Ctrl+1"), self, activated=lambda: self._modo(0))
        QShortcut(QKeySequence("Ctrl+2"), self, activated=lambda: self._modo(1))
        self._texto_tema()
        self._modo(1 if self.ajustes.value("inicio/modo", "tecnico") == "admin" else 0)

    # ---------- páginas ----------
    def _pagina_tecnico(self) -> QWidget:
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(0, 6, 0, 0)
        l.setSpacing(6)
        l.addWidget(_lbl("TU NOMBRE", "seccion"))
        try:
            conocidos = self.db.valores("operador")
        except Exception:
            conocidos = []
        self.nombre = combo_editable(conocidos, self.db.tecnico or self.ajustes.value("tecnico/nombre", ""))
        self.nombre.setObjectName("grande")
        self.nombre.lineEdit().setPlaceholderText("Escribe tu nombre, ej. Pedro")
        self.nombre.lineEdit().returnPressed.connect(self._entrar)
        l.addWidget(self.nombre)
        l.addWidget(_lbl("No necesitas contraseña. Tu nombre queda en cada reporte que mandes.", "tenue", wrap=True))
        l.addStretch()
        return w

    def _pagina_admin(self) -> QWidget:
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(0, 6, 0, 0)
        l.setSpacing(6)
        l.addWidget(_lbl("USUARIO", "seccion"))
        usuarios = [u["usuario"] for u in self.db.usuarios_activos()]
        ultimo = (self.db.admin or {}).get("usuario") or self.ajustes.value("admin/ultimo_usuario", "")
        self.usuario = combo_editable(usuarios, ultimo)
        self.usuario.setObjectName("grande")
        self.usuario.lineEdit().setPlaceholderText("ej. landon")
        self.usuario.lineEdit().returnPressed.connect(lambda: self.contrasena.setFocus())
        l.addWidget(self.usuario)
        l.addSpacing(4)
        fila = QHBoxLayout()
        fila.addWidget(_lbl("CONTRASEÑA", "seccion"))
        fila.addStretch()
        self.btn_ver = QPushButton("Mostrar")
        self.btn_ver.setObjectName("enlace")
        self.btn_ver.setAutoDefault(False)
        self.btn_ver.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_ver.clicked.connect(self._ver_contrasena)
        fila.addWidget(self.btn_ver)
        l.addLayout(fila)
        self.contrasena = QLineEdit()
        self.contrasena.setObjectName("grande")
        self.contrasena.setEchoMode(QLineEdit.EchoMode.Password)
        self.contrasena.setPlaceholderText("Tu contraseña")
        self.contrasena.returnPressed.connect(self._entrar)
        l.addWidget(self.contrasena)
        l.addWidget(_lbl("Para atender casos, poner resultado, editar y exportar.", "tenue", wrap=True))
        l.addStretch()
        return w

    # ---------- acciones ----------
    def _modo(self, i: int):
        self.grupo.button(i).setChecked(True)
        self.pila.setCurrentIndex(i)
        self.error.mostrar("")
        if i == 0:
            self.btn_entrar.setText("Entrar a reportar  →")
            self.lbl_pie.setText("¿Atiendes casos? Elige Administrador.")
            QTimer.singleShot(0, self.nombre.setFocus)
        else:
            self.btn_entrar.setText("Iniciar sesión  →")
            self.lbl_pie.setText("¿Olvidaste tu contraseña? Pídele a otro administrador que te la restablezca.")
            QTimer.singleShot(0, lambda: (self.contrasena if self.usuario.currentText() else self.usuario).setFocus())

    def _ver_contrasena(self):
        oculto = self.contrasena.echoMode() == QLineEdit.EchoMode.Password
        self.contrasena.setEchoMode(QLineEdit.EchoMode.Normal if oculto else QLineEdit.EchoMode.Password)
        self.btn_ver.setText("Ocultar" if oculto else "Mostrar")

    def _entrar(self):
        if self.pila.currentIndex() == 0:
            nombre = " ".join(self.nombre.currentText().split())
            if not nombre:
                self.error.mostrar("Escribe tu nombre para saber quién reporta.")
                self.nombre.setFocus()
                return
            self.db.cerrar_sesion()
            self.db.tecnico = nombre
            self.ajustes.setValue("tecnico/nombre", nombre)
            self.ajustes.setValue("inicio/modo", "tecnico")
            self.accept()
            return

        usuario = self.usuario.currentText().strip()
        if not usuario or not self.contrasena.text():
            self.error.mostrar("Escribe tu usuario y tu contraseña.")
            (self.contrasena if usuario else self.usuario).setFocus()
            return
        anterior = self.db.admin
        try:
            u = self.db.iniciar_sesion(usuario, self.contrasena.text())
        except Exception as e:
            self.error.mostrar(f"Sin conexión con el servidor: {str(e).strip()[:160]}")
            return
        if u is None:
            self.db.admin = anterior
            self.error.mostrar("Usuario o contraseña incorrectos. Revisa mayúsculas en la contraseña.")
            self.contrasena.clear()
            self.contrasena.setFocus()
            return
        if u["cambiar_contrasena"]:
            from .usuarios import CambiarContrasenaDialog
            if not CambiarContrasenaDialog(self.db, obligatorio=True, parent=self).exec():
                self.db.admin = anterior
                self.error.mostrar("Necesitas poner una contraseña nueva para entrar.")
                return
        self.ajustes.setValue("admin/ultimo_usuario", u["usuario"])
        self.ajustes.setValue("inicio/modo", "admin")
        self.accept()

    def _texto_tema(self):
        tema = self.ajustes.value("tema", "oscuro")
        self.btn_tema.setText("☀  Tema claro" if tema == "oscuro" else "☾  Tema oscuro")

    def _cambiar_tema(self):
        tema = "claro" if self.ajustes.value("tema", "oscuro") == "oscuro" else "oscuro"
        self.ajustes.setValue("tema", tema)
        QApplication.instance().setStyleSheet(hoja_estilos(tema))
        self._texto_tema()
