"""Ventanas de captura de registro y de conexión."""
from __future__ import annotations

import datetime as dt

import psycopg
from PySide6.QtCore import QDate, QEvent, QObject, QSettings, Qt, QTimer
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
        self.serie.textEdited.connect(lambda _: self.aviso_serie.setText(""))
        self.serie.editingFinished.connect(self._revisar_serie)
        self.aviso_serie = QLabel("")
        self.aviso_serie.setObjectName("aviso")
        self.aviso_serie.setWordWrap(True)

        self.extra = QLineEdit(r.get("dato_extra", ""))
        self.extra.setPlaceholderText("Llave HDCP, MAC u otro dato (opcional)")
        # Línea: lista fija. Si un registro viejo trae otra línea, se agrega para no perderla.
        self.linea = QComboBox()
        self.linea.addItems(LINEAS)
        actual = (r.get("linea") if registro else self.ajustes.value("ultimo/linea", "")) or ""
        actual = actual.strip().upper()
        if actual and actual not in LINEAS:
            if registro:
                self.linea.addItem(actual)
            else:
                actual = ""
        self.linea.setPlaceholderText("Elige la línea")
        self.linea.setCurrentIndex(self.linea.findText(actual) if actual else -1)
        from PySide6.QtWidgets import QStyledItemDelegate
        self.linea.setItemDelegate(QStyledItemDelegate(self.linea))
        self.tarea = combo_editable(vals("tarea", TAREAS_BASE), ult("tarea", "BORRAR MAC"), mayusculas=True)
        self.fecha = QDateEdit()
        self.fecha.setCalendarPopup(True)
        self.fecha.setDisplayFormat("dd/MM/yyyy")
        preparar_calendario(self.fecha)
        f = r.get("fecha") or dt.date.today()
        self.fecha.setDate(QDate(f.year, f.month, f.day))
        self.turno = combo_editable(TURNOS + vals("turno"), ult("turno"), mayusculas=True)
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

        form.addWidget(etiqueta("Número de serie *"), 0, 0, 1, 2)
        form.addWidget(self.serie, 1, 0, 1, 2)
        form.addWidget(self.aviso_serie, 2, 0, 1, 2)
        form.addWidget(etiqueta("Dato extra / llave"), 3, 0, 1, 2)
        form.addWidget(self.extra, 4, 0, 1, 2)
        pares = [(etiqueta("Línea / estación"), self.linea), (etiqueta("Tarea"), self.tarea),
                 (etiqueta("Fecha"), self.fecha), (etiqueta("Turno"), self.turno),
                 (self.lbl_operador, self.operador), (self.lbl_atendio, self.atendio)]
        for i, (l, w) in enumerate(pares):
            fila, col = 5 + (i // 2) * 2, i % 2
            form.addWidget(l, fila, col)
            form.addWidget(w, fila + 1, col)
        form.addWidget(self.lbl_resultado, 11, 0, 1, 2)
        caja_res = QWidget()
        caja_res.setLayout(fila_res)
        fila_res.setContentsMargins(0, 0, 0, 0)
        form.addWidget(caja_res, 12, 0, 1, 2)
        form.addWidget(etiqueta("Comentario" if self.admin else "¿Qué necesitas? / detalles"), 13, 0, 1, 2)
        form.addWidget(self.comentario, 14, 0, 1, 2)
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
        lay.addLayout(pie)

        QShortcut(QKeySequence("Ctrl+Return"), self, activated=lambda: self._guardar(otro=False))
        QShortcut(QKeySequence("Ctrl+Enter"), self, activated=lambda: self._guardar(otro=False))
        self._orden = [self.serie, self.extra, self.linea, self.tarea, self.fecha, self.turno,
                       self.operador, self.atendio, self.comentario]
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
            self.aviso_serie.setText("")
            return
        try:
            hist = [h for h in self.db.historial_serie(s) if not self.registro or h["id"] != self.registro["id"]]
        except Exception:
            return
        if hist:
            u = hist[0]
            self.aviso_serie.setText(
                f"Esta serie ya tiene {len(hist)} registro(s). Último: {fecha_txt(u['fecha'])}, "
                f"{u['tarea'] or 'sin tarea'}, {u['resultado'] or 'pendiente'}"
                + (f" ({u['comentario']})" if u["comentario"] else "")
            )
        else:
            self.aviso_serie.setText("")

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
            self.serie.setFocus()
            QMessageBox.warning(self, "Falta la serie", "Escribe o escanea el número de serie.")
            return
        if not d["linea"].strip():
            self.linea.setFocus()
            self.linea.showPopup()
            QMessageBox.warning(self, "Falta la línea", "Elige la línea en la lista.")
            return
        if not self.admin and not d["operador"].strip():
            self.operador.setFocus()
            QMessageBox.warning(self, "Falta tu nombre", "Escribe tu nombre para saber quién reportó.")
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
            QMessageBox.critical(self, "No se pudo guardar", f"Revisa la conexión con el servidor.\n\n{e}")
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
