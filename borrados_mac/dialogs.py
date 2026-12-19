"""Ventanas de captura de registro y de conexión."""
from __future__ import annotations

import datetime as dt

import psycopg
from PySide6.QtCore import QDate, QEvent, QObject, QSettings, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup, QComboBox, QDateEdit, QDialog, QFormLayout, QFrame, QGridLayout,
    QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from . import config
from .db import LINEAS, RESULTADOS, Database, conninfo, clave_resultado
from .models import fecha_txt
from .theme import preparar_calendario

TURNOS = ["TURNO 1", "TURNO 2", "TURNO 3"]
TAREAS_BASE = ["BORRAR MAC", "BORRADO DE MAC Y HDCP KEY", "BORRAR MAC Y HDCP KEY", "BORRAR VALUE", "BLOQUEADA"]


def combo_editable(valores: list[str], actual: str = "", mayusculas=False) -> QComboBox:
    cb = QComboBox()
    cb.setEditable(True)
    cb.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
    vistos = []
    for v in valores:
        if v and v not in vistos:
            vistos.append(v)
    cb.addItems(vistos)
    cb.setCurrentText(actual or "")
    cb.completer().setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
    cb.completer().setFilterMode(Qt.MatchFlag.MatchContains)
    from PySide6.QtWidgets import QListView, QStyledItemDelegate
    lista = QListView()
    lista.setObjectName("completer")
    cb.completer().setPopup(lista)
    cb.setItemDelegate(QStyledItemDelegate(cb))  # permite el padding del estilo en la lista
    if mayusculas:
        le = cb.lineEdit()
        le.textEdited.connect(lambda t, le=le: _a_mayusculas(le, t))
    return cb


def _a_mayusculas(le: QLineEdit, t: str) -> None:
    if t != t.upper():
        pos = le.cursorPosition()
        le.setText(t.upper())
        le.setCursorPosition(pos)


class _CuidarCampos(QObject):
    """Evita cambios sin querer: la rueda del mouse no cambia fechas ni listas,
    y Enter en la fecha pasa al siguiente campo en vez de quedarse ahí."""

    def __init__(self, dialogo):
        super().__init__(dialogo)
        self.dlg = dialogo

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Type.Wheel and isinstance(obj, (QDateEdit, QComboBox)):
            ev.ignore()
            return True
        if ev.type() == QEvent.Type.KeyPress and obj in (self.dlg.fecha, self.dlg.linea) \
                and ev.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) \
                and not ev.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.dlg._siguiente(obj)
            return True
        return False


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


class Selector(QFrame):
    """Fila de botones para elegir una opción con un solo clic (línea, turno).

    Se comporta como un QComboBox de solo lectura (currentText, setCurrentText, count, itemText)
    para que el resto del código no cambie. Con el teclado: flechas o el número de la opción,
    y Enter pasa al siguiente campo."""

    cambio = Signal(str)
    enter = Signal()

    def __init__(self, opciones: list[str], etiquetas: dict | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("selector")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._lay = QHBoxLayout(self)
        self._lay.setContentsMargins(4, 4, 4, 4)
        self._lay.setSpacing(4)
        self._etiquetas = etiquetas or {}
        self._valores: list[str] = []
        self._botones: list[QPushButton] = []
        self._actual = ""
        for o in opciones:
            self.addItem(o)

    # --- API tipo QComboBox ---
    def addItem(self, valor: str):
        b = QPushButton(self._etiquetas.get(valor, valor))
        b.setObjectName("opcion")
        b.setCheckable(True)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(lambda _=False, v=valor: (self.setCurrentText(v), self.setFocus()))
        self._valores.append(valor)
        self._botones.append(b)
        self._lay.addWidget(b, 1)

    def count(self) -> int:
        return len(self._valores)

    def itemText(self, i: int) -> str:
        return self._valores[i]

    def findText(self, t: str) -> int:
        return self._valores.index(t) if t in self._valores else -1

    def isEditable(self) -> bool:
        return False

    def currentText(self) -> str:
        return self._actual

    def currentIndex(self) -> int:
        return self.findText(self._actual)

    def setCurrentIndex(self, i: int):
        self.setCurrentText(self._valores[i] if 0 <= i < len(self._valores) else "")

    def setCurrentText(self, t: str):
        t = (t or "").strip().upper()
        if t and t not in self._valores:
            return
        cambio = t != self._actual
        self._actual = t
        for v, b in zip(self._valores, self._botones):
            b.setChecked(v == t)
        if cambio:
            self.cambio.emit(t)

    def showPopup(self):  # compatibilidad: solo marca el campo
        self.setFocus()

    def keyPressEvent(self, ev):
        k = ev.key()
        i = self.currentIndex()
        if k in (Qt.Key.Key_Right, Qt.Key.Key_Down):
            self.setCurrentIndex(min(i + 1, self.count() - 1) if i >= 0 else 0)
        elif k in (Qt.Key.Key_Left, Qt.Key.Key_Up):
            self.setCurrentIndex(max(i - 1, 0) if i >= 0 else 0)
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.enter.emit()
        else:
            # Teclear la opción: "7" -> T07, "c" -> C01, "2" -> TURNO 2
            t = ev.text().upper()
            if t.isalnum():
                for v in self._valores:
                    if v.endswith("0" + t) or v.endswith(" " + t) or (t.isalpha() and v.startswith(t)):
                        self.setCurrentText(v)
                        return
            super().keyPressEvent(ev)


def fecha_futura(f: dt.date) -> bool:
    return f > dt.date.today()


class RegistroDialog(QDialog):
    """Captura o edición de un registro. Pensado para usarse con lector de código de barras:
    escanear la serie y Enter brinca al siguiente campo."""

    def __init__(self, db: Database, registro: dict | None = None, parent=None):
        super().__init__(parent)
        self.db = db
        self.registro = registro
        self.guardado_id: int | None = None
        self.otro = False
        self.ajustes = QSettings("BorradosMAC", "BorradosMAC")
        self.admin = db.es_admin
        if self.admin:
            self.setWindowTitle("Atender / editar registro" if registro else "Nuevo registro")
        else:
            self.setWindowTitle("Nuevo reporte")
        self.setMinimumWidth(620)

        r = registro or {}
        ult = lambda k, d="": r.get(k) if registro else self.ajustes.value(f"ultimo/{k}", d)

        def vals(col, base=()):
            try:
                return list(base) + db.valores(col)
            except Exception:
                return list(base)

        self.serie = QLineEdit(r.get("serie", ""))
        self.serie.setObjectName("serie")
        self.serie.setPlaceholderText("Escanea o escribe el número de serie")
        self.serie.textEdited.connect(lambda t: _a_mayusculas(self.serie, t))
        self.serie.textEdited.connect(lambda _: self._poner_aviso(""))
        self.serie.editingFinished.connect(self._revisar_serie)
        self.aviso_serie = QLabel("")
        self.aviso_serie.setObjectName("aviso")
        self.aviso_serie.setWordWrap(True)
        self.aviso_serie.hide()

        self.extra = QLineEdit(r.get("dato_extra", ""))
        self.extra.setPlaceholderText("Llave HDCP, MAC u otro dato (opcional)")
        self.extra.textEdited.connect(lambda t: _a_mayusculas(self.extra, t))
        # El técnico casi nunca la usa: queda escondida tras un enlace
        self.btn_extra = QPushButton("＋  Agregar llave HDCP / MAC (opcional)")
        self.btn_extra.setObjectName("enlace")
        self.btn_extra.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_extra.setAutoDefault(False)
        self.btn_extra.clicked.connect(self._mostrar_extra)
        # Línea: un clic. Si un registro viejo trae otra línea, se agrega para no perderla.
        self.linea = Selector(LINEAS)
        actual = (r.get("linea") if registro else self.ajustes.value("ultimo/linea", "")) or ""
        actual = actual.strip().upper()
        if actual and actual not in LINEAS:
            if registro:
                self.linea.addItem(actual)
            else:
                actual = ""
        self.linea.setCurrentText(actual)
        self.tarea = combo_editable(vals("tarea", TAREAS_BASE), ult("tarea", "BORRAR MAC"), mayusculas=True)
        self.fecha = QDateEdit()
        self.fecha.setCalendarPopup(True)
        self.fecha.setDisplayFormat("dd/MM/yyyy")
        preparar_calendario(self.fecha)
        f = r.get("fecha") or dt.date.today()
        self.fecha.setDate(QDate(f.year, f.month, f.day))
        # Turno: solo hay 3, un clic. Se recuerda el último de esta PC.
        self.turno = Selector(TURNOS, {t: t.capitalize() for t in TURNOS})
        turno = (ult("turno") or "").strip().upper()
        if turno and turno not in TURNOS and registro:
            self.turno.addItem(turno)
        self.turno.setCurrentText(turno)
        if self.admin:
            self.operador = combo_editable(vals("operador"), ult("operador"))
        else:
            # Técnico: su nombre, recordado en esta PC
            self.operador = combo_editable(vals("operador"), db.tecnico or self.ajustes.value("tecnico/nombre", ""))
            self.operador.lineEdit().setPlaceholderText("Escribe tu nombre")
        # Atendió solo se llena cuando hay resultado; un pendiente no lo ha atendido nadie
        atiende = r.get("atendio", "") if r.get("resultado") else ""
        self.atendio = combo_editable(db.nombres_atienden() + vals("atendio"), atiende)
        self.atendio.lineEdit().setPlaceholderText("Se llena al elegir un resultado")
        self.comentario = combo_editable(vals("comentario"), r.get("comentario", ""))
        self.comentario.lineEdit().setPlaceholderText("Comentario (elige uno frecuente o escribe)")

        # Resultado como botones grandes
        self.grupo = QButtonGroup(self)
        self.grupo.setExclusive(False)
        fila_res = QHBoxLayout()
        self.botones = {}
        for k in RESULTADOS + ["PENDIENTE"]:
            b = QPushButton("PENDIENTE" if k == "PENDIENTE" else k)
            b.setObjectName(f"res_{k}")
            b.setProperty("res", True)
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=k: self._elegir_resultado(k))
            self.grupo.addButton(b)
            self.botones[k] = b
            fila_res.addWidget(b)
        self._elegir_resultado(clave_resultado(r.get("resultado", "")) or "PENDIENTE")

        # Layout
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        form = QGridLayout(tarjeta)
        form.setContentsMargins(18, 18, 18, 18)
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)

        def etiqueta(t):
            l = QLabel(t)
            l.setObjectName("tenue")
            return l

        self.lbl_operador = etiqueta("Reportó (operador)" if self.admin else "Tu nombre *")
        self.lbl_atendio = etiqueta("Atendió")
        self.lbl_resultado = etiqueta("Resultado")

        self.lbl_extra = etiqueta("Llave HDCP / MAC / dato extra")
        form.addWidget(etiqueta("Número de serie *"), 0, 0, 1, 2)
        form.addWidget(self.serie, 1, 0, 1, 2)
        form.addWidget(self.aviso_serie, 2, 0, 1, 2)
        form.addWidget(self.btn_extra, 3, 0, 1, 2, Qt.AlignmentFlag.AlignLeft)
        form.addWidget(self.lbl_extra, 3, 0, 1, 2)
        form.addWidget(self.extra, 4, 0, 1, 2)
        form.addWidget(etiqueta("Línea *"), 5, 0, 1, 2)
        form.addWidget(self.linea, 6, 0, 1, 2)
        pares = [(etiqueta("Fecha"), self.fecha), (etiqueta("Turno *" if not self.admin else "Turno"), self.turno),
                 (etiqueta("Tarea"), self.tarea), (self.lbl_operador, self.operador),
                 (self.lbl_atendio, self.atendio), (None, None)]
        for i, (l, w) in enumerate(pares):
            if w is None:
                continue
            fila, col = 7 + (i // 2) * 2, i % 2
            form.addWidget(l, fila, col)
            form.addWidget(w, fila + 1, col)
        extra_visible = self.admin or bool(r.get("dato_extra"))
        self.btn_extra.setVisible(not extra_visible)
        self.lbl_extra.setVisible(extra_visible)
        self.extra.setVisible(extra_visible)
        form.addWidget(self.lbl_resultado, 13, 0, 1, 2)
        caja_res = QWidget()
        caja_res.setLayout(fila_res)
        fila_res.setContentsMargins(0, 0, 0, 0)
        form.addWidget(caja_res, 14, 0, 1, 2)
        form.addWidget(etiqueta("Comentario" if self.admin else "¿Qué necesitas? / detalles"), 15, 0, 1, 2)
        form.addWidget(self.comentario, 16, 0, 1, 2)
        if not self.admin:
            # El técnico solo reporta; el resultado y quién atendió los pone un admin
            for w in (self.lbl_atendio, self.atendio, self.lbl_resultado, caja_res):
                w.setVisible(False)
            self.comentario.lineEdit().setPlaceholderText("Ej. borrar MAC, la tele marca route end…")

        self.btn_guardar = QPushButton("Guardar" if self.admin else "Enviar reporte")
        self.btn_guardar.setObjectName("primario")
        self.btn_guardar.setDefault(False)
        self.btn_guardar.setAutoDefault(False)
        self.btn_guardar.clicked.connect(lambda: self._guardar(otro=False))
        self.btn_otro = QPushButton("Guardar y capturar otro" if self.admin else "Enviar y reportar otro")
        self.btn_otro.setAutoDefault(False)
        self.btn_otro.clicked.connect(lambda: self._guardar(otro=True))
        self.btn_otro.setVisible(registro is None)
        cancelar = QPushButton("Cancelar")
        cancelar.setAutoDefault(False)
        cancelar.clicked.connect(self.reject)

        self.error = CajaError()
        pie = QHBoxLayout()
        info = QLabel("Ctrl+Enter guarda")
        info.setObjectName("tenue")
        pie.addWidget(info)
        pie.addStretch()
        pie.addWidget(cancelar)
        pie.addWidget(self.btn_otro)
        pie.addWidget(self.btn_guardar)

        # Encabezado
        if self.admin:
            titulo = "Atender registro" if registro else "Nuevo registro"
            sub = (f"Registrado por {registro.get('operador') or '?'}. Pon el resultado y un comentario."
                   if registro else "Captura un borrado de MAC ya atendido o pendiente.")
        else:
            titulo = "Nuevo reporte"
            sub = "Llena los datos y envía. Un administrador lo atiende y lo ves en la lista."
        cab = QVBoxLayout()
        cab.setSpacing(2)
        lt = QLabel(titulo)
        lt.setObjectName("dlg_titulo")
        ls = QLabel(sub)
        ls.setObjectName("tenue")
        ls.setWordWrap(True)
        cab.addWidget(lt)
        cab.addWidget(ls)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)
        lay.addLayout(cab)
        lay.addWidget(tarjeta)
        lay.addWidget(self.error)
        lay.addLayout(pie)

        QShortcut(QKeySequence("Ctrl+Return"), self, activated=lambda: self._guardar(otro=False))
        QShortcut(QKeySequence("Ctrl+Enter"), self, activated=lambda: self._guardar(otro=False))
        self._orden = [self.serie, self.extra, self.linea, self.fecha, self.turno, self.tarea,
                       self.operador, self.atendio, self.comentario]
        for a, b in zip(self._orden, self._orden[1:]):
            QWidget.setTabOrder(a, b)
        for sel in (self.linea, self.turno):
            sel.enter.connect(lambda sel=sel: self._siguiente(sel))
            sel.cambio.connect(lambda _=None, sel=sel: self._quitar_error(sel))
        self.serie.textEdited.connect(lambda _: self._quitar_error(self.serie))
        self.operador.lineEdit().textEdited.connect(lambda _: self._quitar_error(self.operador))
        for w in self._orden:
            le = w.lineEdit() if isinstance(w, QComboBox) else w
            if isinstance(le, QLineEdit):
                le.returnPressed.connect(lambda w=w: self._siguiente(w))
        self._cuidar = _CuidarCampos(self)
        for w in (self.fecha, self.linea, self.tarea, self.turno, self.operador, self.atendio, self.comentario):
            w.installEventFilter(self._cuidar)
        QTimer.singleShot(0, self.serie.setFocus)
        if registro:
            QTimer.singleShot(0, self._revisar_serie)

    def _mostrar_extra(self):
        self.btn_extra.hide()
        self.lbl_extra.show()
        self.extra.show()
        self.extra.setFocus()

    def _poner_aviso(self, texto: str):
        self.aviso_serie.setText(texto)
        self.aviso_serie.setVisible(bool(texto))

    def _marcar(self, w, mensaje: str):
        w.setProperty("invalido", True)
        w.style().unpolish(w)
        w.style().polish(w)
        w.setFocus()
        self.error.mostrar(mensaje)

    def _quitar_error(self, w):
        if w.property("invalido"):
            w.setProperty("invalido", False)
            w.style().unpolish(w)
            w.style().polish(w)
            self.error.mostrar("")

    def _siguiente(self, w):
        i = self._orden.index(w)
        for sig in self._orden[i + 1:]:
            if sig.isVisibleTo(self):
                sig.setFocus()
                return
        self.btn_guardar.setFocus()

    def _elegir_resultado(self, k: str):
        self.resultado = k
        for clave, b in self.botones.items():
            b.setChecked(clave == k)
        if self.admin and hasattr(self, "atendio"):
            if k == "PENDIENTE":
                self.atendio.setCurrentText("")
            elif not self.atendio.currentText().strip():
                self.atendio.setCurrentText(self.db.admin["nombre"])

    def _revisar_serie(self):
        s = self.serie.text().strip()
        if not s:
            self._poner_aviso("")
            return
        try:
            hist = [h for h in self.db.historial_serie(s) if not self.registro or h["id"] != self.registro["id"]]
        except Exception:
            return
        if hist:
            u = hist[0]
            self._poner_aviso(
                f"Esta serie ya tiene {len(hist)} registro(s). Último: {fecha_txt(u['fecha'])}, "
                f"{u['tarea'] or 'sin tarea'}, {u['resultado'] or 'pendiente'}"
                + (f" ({u['comentario']})" if u["comentario"] else "")
            )
        else:
            self._poner_aviso("")

    def datos(self) -> dict:
        q = self.fecha.date()
        return dict(
            serie=self.serie.text(), dato_extra=self.extra.text(), linea=self.linea.currentText(),
            tarea=self.tarea.currentText(), fecha=dt.date(q.year(), q.month(), q.day()),
            turno=self.turno.currentText(), operador=self.operador.currentText(),
            resultado="" if self.resultado == "PENDIENTE" else self.resultado,
            atendio="" if self.resultado == "PENDIENTE" else self.atendio.currentText(),
            comentario=self.comentario.currentText(),
        )

    def _guardar(self, otro: bool):
        d = self.datos()
        if not d["serie"].strip():
            self._marcar(self.serie, "Falta el número de serie: escanéalo o escríbelo.")
            return
        if not d["linea"].strip():
            self._marcar(self.linea, "Falta la línea: toca una de las opciones.")
            return
        if not self.admin and not d["turno"].strip():
            self._marcar(self.turno, "Falta el turno: toca Turno 1, 2 o 3.")
            return
        if not self.admin and not d["operador"].strip():
            self._marcar(self.operador, "Falta tu nombre, para saber quién reportó.")
            return
        if fecha_futura(d["fecha"]):
            hoy = dt.date.today()
            r = QMessageBox.question(
                self, "Fecha en el futuro",
                f"La fecha quedó en {d['fecha']:%d/%m/%Y}, que todavía no llega.\n\n"
                f"¿La cambio a hoy ({hoy:%d/%m/%Y}) y guardo?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if r != QMessageBox.StandardButton.Yes:
                self.fecha.setFocus()
                return
            self.fecha.setDate(QDate(hoy.year, hoy.month, hoy.day))
            d["fecha"] = hoy
        try:
            if self.registro:
                self.db.actualizar(self.registro["id"], d)
                self.guardado_id = self.registro["id"]
            else:
                self.guardado_id = self.db.insertar(d)
        except Exception as e:
            self.error.mostrar(f"No se pudo guardar. Revisa la conexión con el servidor.\n{e}")
            return
        if not self.registro:
            for k in ("linea", "tarea", "turno", "operador", "atendio"):
                self.ajustes.setValue(f"ultimo/{k}", d[k])
            if not self.admin:
                self.ajustes.setValue("tecnico/nombre", d["operador"].strip())
        self.otro = otro
        self.accept()


class ConexionDialog(QDialog):
    """Pide host, puerto, base, usuario y contraseña, y los guarda en config.ini."""

    def __init__(self, cfg: dict | None = None, error: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Conexión al servidor")
        self.setMinimumWidth(460)
        cfg = cfg or dict(config.DEFAULTS)
        self.campos = {}
        tarjeta = QFrame()
        tarjeta.setObjectName("tarjeta")
        form = QFormLayout(tarjeta)
        form.setContentsMargins(18, 18, 18, 18)
        etiquetas = dict(host="Servidor (IP o nombre de la PC)", puerto="Puerto", base="Base de datos",
                         usuario="Usuario", contrasena="Contraseña")
        for k, t in etiquetas.items():
            le = QLineEdit(str(cfg.get(k, "")))
            if k == "contrasena":
                le.setEchoMode(QLineEdit.EchoMode.Password)
            self.campos[k] = le
            form.addRow(t, le)

        titulo = QLabel("Conexión a la base de datos central")
        titulo.setStyleSheet("font-size: 13pt; font-weight: 700;")
        self.msg = QLabel(error)
        self.msg.setWordWrap(True)
        self.msg.setObjectName("estado_off" if error else "tenue")

        probar = QPushButton("Probar conexión")
        probar.clicked.connect(self._probar)
        guardar = QPushButton("Guardar y entrar")
        guardar.setObjectName("primario")
        guardar.clicked.connect(self._guardar)
        salir = QPushButton("Salir")
        salir.clicked.connect(self.reject)
        self.error = CajaError()
        pie = QHBoxLayout()
        pie.addWidget(probar)
        pie.addStretch()
        pie.addWidget(salir)
        pie.addWidget(guardar)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.addWidget(titulo)
        lay.addWidget(tarjeta)
        lay.addWidget(self.msg)
        lay.addLayout(pie)

    def cfg(self) -> dict:
        return {k: le.text().strip() for k, le in self.campos.items()}

    def _probar(self) -> bool:
        try:
            with psycopg.connect(**conninfo(self.cfg())) as c:
                v = c.execute("SHOW server_version").fetchone()[0]
            self.msg.setObjectName("estado_on")
            self.msg.setText(f"Conectado a PostgreSQL {v}")
            ok = True
        except Exception as e:
            self.msg.setObjectName("estado_off")
            self.msg.setText(f"No se pudo conectar: {str(e).strip()}")
            ok = False
        self.msg.style().unpolish(self.msg)
        self.msg.style().polish(self.msg)
        return ok

    def _guardar(self):
        if self._probar():
            config.guardar(self.cfg())
            self.accept()
