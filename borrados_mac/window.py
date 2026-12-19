"""Ventana principal."""
from __future__ import annotations

import datetime as dt
import traceback

from PySide6.QtCore import QDate, QEvent, QObject, QSettings, QSortFilterProxyModel, Qt, QTimer
from PySide6.QtGui import QAction, QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDateEdit, QFileDialog, QFrame, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QPushButton, QTableView,
    QToolButton, QVBoxLayout, QWidget,
)

from . import APP_NOMBRE, __version__, config
from .db import COLUMNAS, HOST, LINEAS, PENDIENTE, RESULTADOS, Database, Filtros
from . import actualizar
from .alertas import Alertas, icono_app
from .detalles import DetallesDialog
from .dialogs import ConexionDialog, RegistroDialog
from .excel import exportar, importar
from .models import RegistrosModel, ResultadoDelegate
from .realtime import Escucha
from .theme import hoja_estilos, preparar_calendario
from .usuarios import CambiarContrasenaDialog, UsuariosDialog

TODOS = "Todos"
RANGOS = ["Hoy", "Ayer", "Últimos 7 días", "Últimos 30 días", "Este mes", "Todo", "Personalizado"]


class Kpi(QFrame):
    def __init__(self, clave: str, texto: str, al_click):
        super().__init__()
        self.clave = clave
        self.setObjectName(f"kpi_{clave}")
        self.setProperty("kpi", True)
        self.setProperty("activo", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Clic para filtrar" if clave != "TOTAL" else "Clic para quitar el filtro de resultado")
        self.num = QLabel("0")
        self.num.setObjectName("kpi_num")
        txt = QLabel(texto.upper())
        txt.setObjectName("kpi_txt")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 10, 16, 10)
        lay.setSpacing(0)
        lay.addWidget(self.num)
        lay.addWidget(txt)
        self._al_click = al_click

    def mousePressEvent(self, e):
        self._al_click(self.clave)

    def activo(self, si: bool):
        self.setProperty("activo", si)
        self.style().unpolish(self)
        self.style().polish(self)


class Vacio(QWidget):
    """Mensaje al centro de la tabla cuando no hay registros."""

    def __init__(self, tabla: QTableView):
        super().__init__(tabla.viewport())
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.setSpacing(6)
        self.icono = QLabel("∅")
        self.icono.setObjectName("vacio_icono")
        self.titulo = QLabel("")
        self.titulo.setObjectName("vacio_titulo")
        self.texto = QLabel("")
        self.texto.setObjectName("vacio_texto")
        for l in (self.icono, self.titulo, self.texto):
            l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(l)
        tabla.viewport().installEventFilter(self)
        self.hide()

    def eventFilter(self, obj: QObject, ev: QEvent):
        if ev.type() == QEvent.Type.Resize:
            self.setGeometry(obj.rect())
        return False

    def mostrar(self, titulo: str, texto: str):
        self.titulo.setText(titulo)
        self.texto.setText(texto)
        self.setGeometry(self.parentWidget().rect())
        self.show()
        self.raise_()


class ChipUsuario(QPushButton):
    """Botón con la inicial, el nombre y el rol de quien está usando la app."""

    def __init__(self):
        super().__init__()
        self.setObjectName("chip")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(44)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(5, 4, 14, 4)
        lay.setSpacing(9)
        self.avatar = QLabel("")
        self.avatar.setFixedSize(30, 30)
        self.avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        textos = QVBoxLayout()
        textos.setSpacing(0)
        self.nombre = QLabel("")
        self.nombre.setObjectName("chip_nombre")
        self.rol = QLabel("")
        self.rol.setObjectName("chip_rol")
        textos.addWidget(self.nombre)
        textos.addWidget(self.rol)
        lay.addWidget(self.avatar)
        lay.addLayout(textos)
        lay.addSpacing(2)
        flecha = QLabel("▾")
        flecha.setObjectName("chip_rol")
        lay.addWidget(flecha)
        for w in (self.avatar, self.nombre, self.rol, flecha):
            w.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def poner(self, nombre: str, admin: bool):
        self.avatar.setText((nombre[:1] or "?").upper())
        self.avatar.setObjectName("avatar" if admin else "avatar_tec")
        self.avatar.style().unpolish(self.avatar)
        self.avatar.style().polish(self.avatar)
        self.nombre.setText(nombre)
        self.rol.setText("Administrador" if admin else "Técnico de línea")
        self.setMinimumWidth(self.layout().sizeHint().width())


class VentanaPrincipal(QMainWindow):
    def __init__(self, db: Database, cfg: dict):
        super().__init__()
        self.db = db
        self.cfg = cfg
        self.ajustes = QSettings("BorradosMAC", "BorradosMAC")
        self.tema = self.ajustes.value("tema", "oscuro")
        self._firma = None
        self._cargando = False
        self.setWindowTitle(f"{APP_NOMBRE}  ·  {cfg['host']}")
        self.setWindowIcon(icono_app())
        self._saliendo = False
        self._avise_bandeja = False
        self.alertas = Alertas(self)
        self.alertas.abrir.connect(self._traer_al_frente)
        self.alertas.abrir_registro.connect(self._ir_a_registro)
        self.alertas.salir.connect(self.salir)
        self.resize(1400, 820)

        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        raiz = QVBoxLayout(central)
        raiz.setContentsMargins(20, 16, 20, 10)
        raiz.setSpacing(12)

        # ---------- encabezado ----------
        enc = QHBoxLayout()
        enc.setSpacing(10)
        logo = QLabel("M")
        logo.setObjectName("logo")
        logo.setFixedSize(46, 46)
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        enc.addWidget(logo)
        enc.addSpacing(4)
        titulos = QVBoxLayout()
        titulos.setSpacing(0)
        t = QLabel("Registro de Borrados de MAC")
        t.setObjectName("titulo")
        self.sub = QLabel(f"Servidor {cfg['host']}  ·  {db.equipo}")
        self.sub.setObjectName("subtitulo")
        titulos.addWidget(t)
        titulos.addWidget(self.sub)
        enc.addLayout(titulos)
        enc.addSpacing(10)
        self.lbl_estado = QLabel("●  Conectando…")
        self.lbl_estado.setObjectName("pastilla_off")
        enc.addWidget(self.lbl_estado, 0, Qt.AlignmentFlag.AlignVCenter)
        enc.addStretch()

        # Aparece solo cuando hay una versión nueva publicada
        self.btn_actualizar = QPushButton("")
        self.btn_actualizar.setObjectName("actualizar")
        self.btn_actualizar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_actualizar.clicked.connect(self.instalar_actualizacion)
        self.btn_actualizar.hide()
        self._version_nueva: dict | None = None
        enc.addWidget(self.btn_actualizar)

        self.btn_exportar = QPushButton("Exportar a Excel")
        self.btn_exportar.setToolTip("Ctrl+E")
        self.btn_exportar.clicked.connect(self.exportar_excel)
        enc.addWidget(self.btn_exportar)
        self.btn_mas = QToolButton()
        self.btn_mas.setObjectName("mas")
        self.btn_mas.setText("Más  ▾")
        self.btn_mas.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        enc.addWidget(self.btn_mas)
        self.btn_nuevo = QPushButton("")
        self.btn_nuevo.setObjectName("primario")
        self.btn_nuevo.setToolTip("Ctrl+N")
        self.btn_nuevo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_nuevo.clicked.connect(self.nuevo)
        enc.addWidget(self.btn_nuevo)
        enc.addSpacing(6)
        self.chip = ChipUsuario()
        enc.addWidget(self.chip)
        raiz.addLayout(enc)

        # ---------- tarjetas de conteo ----------
        kpis = QHBoxLayout()
        kpis.setSpacing(10)
        self.kpis = {}
        for clave, texto in [("TOTAL", "Total"), ("OK", "OK"), ("NG", "NG"), ("WAIT", "Wait"),
                             ("STOP", "Stop"), (PENDIENTE, "Pendientes")]:
            k = Kpi(clave if clave != "TOTAL" else "TOTAL", texto, self._click_kpi)
            if clave == PENDIENTE:
                k.setObjectName("kpi_PENDIENTE")
            self.kpis[clave] = k
            kpis.addWidget(k)
        raiz.addLayout(kpis)

        # ---------- filtros ----------
        barra = QFrame()
        barra.setObjectName("barra")
        fl = QHBoxLayout(barra)
        fl.setContentsMargins(12, 10, 12, 10)
        fl.setSpacing(8)
        self.rango = QComboBox()
        self.rango.addItems(RANGOS)
        self.desde = QDateEdit()
        self.hasta = QDateEdit()
        for d in (self.desde, self.hasta):
            d.setCalendarPopup(True)
            d.setDisplayFormat("dd/MM/yyyy")
            d.setDate(QDate.currentDate())
            preparar_calendario(d)
        self.f_turno = QComboBox()
        self.f_linea = QComboBox()
        self.f_operador = QComboBox()
        self.f_resultado = QComboBox()
        self.f_resultado.addItems([TODOS] + RESULTADOS + ["PENDIENTE"])
        for cb, ancho in ((self.f_turno, 110), (self.f_linea, 90), (self.f_operador, 130), (self.f_resultado, 115)):
            cb.setMinimumWidth(ancho)
            if cb.count() == 0:
                cb.addItem(TODOS)
        self.buscar = QLineEdit()
        self.buscar.setPlaceholderText("Buscar serie, llave o comentario…   (Ctrl+F)")
        self.buscar.setClearButtonEnabled(True)
        self.buscar.setMinimumWidth(240)
        limpiar = QPushButton("Limpiar")
        limpiar.clicked.connect(self.limpiar_filtros)

        def lbl(x):
            l = QLabel(x)
            l.setObjectName("tenue")
            return l

        for w in (lbl("Fecha"), self.rango, self.desde, lbl("a"), self.hasta, lbl("Turno"), self.f_turno,
                  lbl("Línea"), self.f_linea, lbl("Reportó"), self.f_operador, lbl("Resultado"),
                  self.f_resultado):
            fl.addWidget(w)
        fl.addWidget(self.buscar, 1)
        fl.addWidget(limpiar)
        raiz.addWidget(barra)

        # ---------- tabla ----------
        self.modelo = RegistrosModel(self)
        self.proxy = QSortFilterProxyModel(self)
        self.proxy.setSourceModel(self.modelo)
        self.proxy.setSortRole(Qt.ItemDataRole.UserRole)
        self.tabla = QTableView()
        self.tabla.setObjectName("tablaApp")
        self.tabla.setModel(self.proxy)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tabla.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tabla.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tabla.setSortingEnabled(True)
        self.tabla.setShowGrid(False)
        self.tabla.setWordWrap(False)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.verticalHeader().setDefaultSectionSize(38)
        self.tabla.setItemDelegateForColumn([c for c, _ in COLUMNAS].index("resultado"), ResultadoDelegate(self.tabla))
        h = self.tabla.horizontalHeader()
        h.setHighlightSections(False)
        h.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        h.setStretchLastSection(True)
        for i, ancho in enumerate([175, 170, 70, 230, 105, 90, 110, 110, 120, 300]):
            h.resizeSection(i, ancho)
        self.tabla.sortByColumn([c for c, _ in COLUMNAS].index("fecha"), Qt.SortOrder.DescendingOrder)
        self.tabla.doubleClicked.connect(lambda _: self.editar())
        self.tabla.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabla.customContextMenuRequested.connect(self._menu_tabla)
        raiz.addWidget(self.tabla, 1)
        self.vacio = Vacio(self.tabla)

        self.lbl_conteo = QLabel("")
        self.statusBar().addPermanentWidget(self.lbl_conteo)

        # ---------- atajos ----------
        QShortcut(QKeySequence("Ctrl+N"), self, activated=self.nuevo)
        QShortcut(QKeySequence("F5"), self, activated=self.recargar)
        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: (self.buscar.setFocus(), self.buscar.selectAll()))
        QShortcut(QKeySequence("Ctrl+E"), self, activated=self.exportar_excel)
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self.tabla, activated=self.borrar)
        QShortcut(QKeySequence(Qt.Key.Key_Return), self.tabla, activated=self.editar)

        # ---------- eventos de filtros ----------
        self._debounce_buscar = QTimer(self, singleShot=True, interval=300, timeout=self.recargar)
        self.buscar.textChanged.connect(lambda _: self._debounce_buscar.start())
        self.rango.currentTextChanged.connect(self._cambio_rango)
        for d in (self.desde, self.hasta):
            d.dateChanged.connect(self._cambio_fecha_manual)
        for cb in (self.f_turno, self.f_linea, self.f_operador, self.f_resultado):
            cb.currentTextChanged.connect(lambda _: self.recargar())

        # ---------- tiempo real ----------
        self._debounce_cambio = QTimer(self, singleShot=True, interval=250, timeout=self.recargar)
        self.escucha = Escucha(cfg, self)
        self.escucha.cambio.connect(self._llego_cambio)
        self.escucha.estado.connect(self._estado_tiempo_real)
        self.escucha.start()
        # Respaldo: revisa cada 15 s por si se perdió algún aviso
        self._respaldo = QTimer(self, interval=15000, timeout=self._revisar_firma)
        self._respaldo.start()
        # Revisa cada 15 minutos si hay una versión nueva (solo el .exe)
        self._buscar_version = QTimer(self, interval=15 * 60 * 1000, timeout=self.revisar_actualizacion)
        if actualizar.es_exe():
            self._buscar_version.start()
            QTimer.singleShot(4000, self.revisar_actualizacion)

        self.aplicar_tema()
        self._aplicar_modo()
        self.rango.blockSignals(True)
        self.rango.setCurrentText(self.ajustes.value("rango", "Últimos 30 días"))
        self.rango.blockSignals(False)
        self._cambio_rango(self.rango.currentText(), recargar=False)
        self._refrescar_listas()
        self.recargar()

    # ================================================================ modo técnico / admin
    def _aplicar_modo(self):
        admin = self.db.es_admin
        self.chip.poner(self.db.persona, admin)
        self.btn_nuevo.setText("+  Nuevo registro" if admin else "+  Nuevo reporte")
        self.btn_exportar.setVisible(admin)

        cuenta = QMenu(self.chip)
        cuenta.addAction("Cambiar de usuario…", self.cambiar_usuario)
        if admin:
            cuenta.addAction("Cambiar mi contraseña…", lambda: CambiarContrasenaDialog(self.db, parent=self).exec())
        self.chip.setMenu(cuenta)

        self.alertas.mostrar(admin)
        menu = QMenu(self.btn_mas)
        if admin:
            a = menu.addAction("Avisos de Windows cuando llega un reporte")
            a.setCheckable(True)
            a.setChecked(self.alertas.activas)
            a.toggled.connect(self.alertas.poner_activas)
            a = menu.addAction("Sonido de los avisos")
            a.setCheckable(True)
            a.setChecked(self.alertas.sonido)
            a.toggled.connect(self.alertas.poner_sonido)
            menu.addAction("Probar aviso", self._probar_aviso)
            menu.addSeparator()
            menu.addAction("Administradores…", self.administrar_usuarios)
            menu.addAction("Importar Excel viejo…", self.importar_excel)
            menu.addAction("Configurar conexión…", self.configurar_conexion)
            menu.addSeparator()
        menu.addAction("Recargar  (F5)", self.recargar)
        menu.addAction("Cambiar tema claro / oscuro", self.cambiar_tema)
        menu.addSeparator()
        if actualizar.es_exe():
            menu.addAction("Buscar actualización", lambda: self.revisar_actualizacion(avisar=True))
        menu.addAction(f"Acerca de (versión {__version__})", self.acerca_de)
        if admin and self.alertas.disponible:
            menu.addSeparator()
            menu.addAction("Salir de la app", self.salir)
        self.btn_mas.setMenu(menu)
        self._actualizar_pendientes()

    def cambiar_usuario(self):
        from .inicio import InicioDialog
        if InicioDialog(self.db, self.cfg, parent=self).exec():
            nombre = self.db.persona
            self.statusBar().showMessage(
                f"Entraste como admin: {nombre}" if self.db.es_admin else f"Entraste como técnico: {nombre}", 4000)
            self._aplicar_modo()
        # La pantalla de inicio puede cambiar el tema
        self.tema = self.ajustes.value("tema", "oscuro")
        self.aplicar_tema()

    def administrar_usuarios(self):
        UsuariosDialog(self.db, parent=self).exec()

    def _solo_admin(self) -> bool:
        if self.db.es_admin:
            return True
        QMessageBox.information(self, "Solo administradores",
                                "Para atender, editar o borrar un registro entra como administrador:\n"
                                "toca tu nombre (arriba a la derecha) → Cambiar de usuario.")
        return False

    # ================================================================ filtros
    @staticmethod
    def _rangos() -> dict:
        hoy = QDate.currentDate()
        return {
            "Hoy": (hoy, hoy),
            "Ayer": (hoy.addDays(-1), hoy.addDays(-1)),
            "Últimos 7 días": (hoy.addDays(-6), hoy),
            "Últimos 30 días": (hoy.addDays(-29), hoy),
            "Este mes": (QDate(hoy.year(), hoy.month(), 1), hoy),
        }

    def _poner_fechas(self, texto: str):
        rangos = self._rangos()
        if texto in rangos:
            for d, v in zip((self.desde, self.hasta), rangos[texto]):
                if d.date() != v:
                    d.blockSignals(True)
                    d.setDate(v)
                    d.blockSignals(False)

    def _cambio_rango(self, texto: str, recargar=True):
        todo = texto == "Todo"
        self.desde.setEnabled(not todo)
        self.hasta.setEnabled(not todo)
        self._poner_fechas(texto)
        if texto != "Personalizado":
            self.ajustes.setValue("rango", texto)
        if recargar:
            self.recargar()

    def _cambio_fecha_manual(self, _):
        if self.rango.currentText() != "Personalizado":
            self.rango.blockSignals(True)
            self.rango.setCurrentText("Personalizado")
            self.rango.blockSignals(False)
        self.recargar()

    def filtros(self) -> Filtros:
        def py(q: QDate):
            return dt.date(q.year(), q.month(), q.day())

        def val(cb):
            t = cb.currentText()
            return "" if t == TODOS else t

        # "Hoy", "Últimos 30 días"... se recalculan siempre (la app puede quedar abierta días)
        self._poner_fechas(self.rango.currentText())
        todo = self.rango.currentText() == "Todo"
        return Filtros(
            desde=None if todo else py(self.desde.date()),
            hasta=None if todo else py(self.hasta.date()),
            turno=val(self.f_turno), linea=val(self.f_linea), operador=val(self.f_operador),
            resultado=val(self.f_resultado), texto=self.buscar.text(),
        )

    def limpiar_filtros(self):
        for cb in (self.f_turno, self.f_linea, self.f_operador, self.f_resultado):
            cb.blockSignals(True)
            cb.setCurrentIndex(0)
            cb.blockSignals(False)
        self.buscar.blockSignals(True)
        self.buscar.clear()
        self.buscar.blockSignals(False)
        self.rango.setCurrentText("Últimos 30 días")
        self.recargar()

    def _click_kpi(self, clave: str):
        self.f_resultado.setCurrentText(TODOS if clave == "TOTAL" else clave)

    def _refrescar_listas(self):
        for cb, col in ((self.f_turno, "turno"), (self.f_linea, "linea"), (self.f_operador, "operador")):
            try:
                valores = sorted(self.db.valores(col))
            except Exception:
                return
            if col == "linea":
                # Las líneas fijas primero, en su orden; las viejas que existan, después
                valores = LINEAS + [v for v in valores if v.upper() not in LINEAS]
            actual = cb.currentText()
            cb.blockSignals(True)
            cb.clear()
            cb.addItems([TODOS] + valores)
            cb.setCurrentText(actual if actual in valores else TODOS)
            cb.blockSignals(False)

    # ================================================================ datos
    def recargar(self):
        if self._cargando:
            return
        self._cargando = True
        try:
            sel = self._id_seleccionado()
            barra = self.tabla.verticalScrollBar().value()
            f = self.filtros()
            filas = self.db.buscar(f)
            res = self.db.resumen(f)
            self._firma = self.db.firma()
            self.modelo.cargar(filas)
            for clave, k in self.kpis.items():
                k.num.setText(f"{res.get(clave, 0):,}")
                k.activo((f.resultado or "TOTAL") == clave)
            extra = "  (se muestran los primeros 5,000; usa los filtros)" if len(filas) >= f.limite else ""
            self.lbl_conteo.setText(f"{len(filas):,} registros{extra}")
            self._actualizar_vacio(f, len(filas))
            self._actualizar_pendientes()
            if sel is not None:
                self._seleccionar(sel, centrar=False)
            self.tabla.verticalScrollBar().setValue(barra)
        except Exception as e:
            self._estado_tiempo_real(False)
            self.statusBar().showMessage(f"Sin conexión con el servidor: {str(e).strip()[:150]}", 8000)
        finally:
            self._cargando = False

    def _actualizar_vacio(self, f: Filtros, n: int):
        if n:
            self.vacio.hide()
            return
        con_filtros = any([f.turno, f.linea, f.operador, f.resultado, f.texto.strip()]) or f.desde is not None
        if con_filtros:
            self.vacio.mostrar("No hay registros con estos filtros",
                               "Prueba con otro rango de fechas o presiona Limpiar.")
        else:
            self.vacio.mostrar("Todavía no hay registros",
                               "Presiona  + Nuevo  para agregar el primero.")

    def _revisar_firma(self):
        try:
            if self.db.firma() != self._firma:
                self._refrescar_listas()
                self.recargar()
        except Exception:
            self._estado_tiempo_real(False)

    def _actualizar_pendientes(self):
        if not self.db.es_admin:
            self.setWindowTitle(f"{APP_NOMBRE}  ·  {self.cfg['host']}")
            return
        try:
            n = self.db.contar_pendientes()
        except Exception:
            return
        self.alertas.poner_pendientes(n)
        pre = f"({n}) " if n else ""
        self.setWindowTitle(f"{pre}{APP_NOMBRE}  ·  {self.cfg['host']}")

    def _avisar_admin(self, datos: dict, persona: str, host: str):
        """Aviso de Windows a los admins cuando otra persona u otra PC sube un registro."""
        if not self.db.es_admin or datos.get("op") != "INSERT" or not datos.get("id"):
            return
        if host == HOST and persona == self.db.persona:
            return  # lo subí yo mismo
        try:
            r = self.db.obtener(datos["id"])
        except Exception:
            r = None
        if r is None:
            return
        quien = r["operador"] or persona or host
        titulo = f"Nuevo reporte de {quien}" if not r["resultado"] else f"Nuevo registro de {quien}"
        partes = [r["serie"], r["linea"], r["tarea"]]
        texto = "  ·  ".join(x for x in partes if x)
        if r["comentario"]:
            texto += f"\n{r['comentario']}"
        self.alertas.avisar(titulo, texto, r["id"])
        QApplication.alert(self)  # parpadea en la barra de tareas

    def _probar_aviso(self):
        self.alertas.avisar("Así se ve un aviso", "LTCH22AC4611111  ·  T07  ·  BORRAR MAC\nNo deja grabar MAC", None)
        if not self.alertas.visible:
            QMessageBox.information(self, "Avisos", "Esta PC no tiene área de notificaciones disponible.")

    def _traer_al_frente(self):
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def _ir_a_registro(self, rid: int):
        self._traer_al_frente()
        self.recargar()
        if not any(r["id"] == rid for r in self.modelo.filas):
            self.limpiar_filtros()
            if not any(r["id"] == rid for r in self.modelo.filas):
                self.rango.setCurrentText("Todo")
        self._seleccionar(rid)

    # ================================================================ actualizaciones
    def revisar_actualizacion(self, avisar: bool = False):
        info = actualizar.hay_nueva(self.db)
        self._version_nueva = info
        if info:
            self.btn_actualizar.setText(f"⬆  Actualizar a {info['version']}")
            self.btn_actualizar.setToolTip(info.get("notas") or "Hay una versión nueva de la app")
            self.btn_actualizar.show()
            self.statusBar().showMessage(f"Hay una versión nueva ({info['version']}). Toca Actualizar.", 10000)
            if avisar:
                self.instalar_actualizacion()
        else:
            self.btn_actualizar.hide()
            if avisar:
                QMessageBox.information(self, "Actualización", f"Ya tienes la versión más nueva ({__version__}).")

    def instalar_actualizacion(self):
        if not self._version_nueva:
            return
        if actualizar.ofrecer(self.db, self._version_nueva, parent=self):
            self.salir_del_todo()

    def salir_del_todo(self):
        """Cierra la app aunque sea admin con ícono junto al reloj."""
        self._saliendo = True
        self.alertas.mostrar(False)
        self.close()
        QApplication.quit()

    def salir(self):
        self._saliendo = True
        self.close()

    def _llego_cambio(self, datos: dict):
        por = datos.get("por", "")
        persona, _, host = por.rpartition("@")
        self._avisar_admin(datos, persona, host)
        if por and host != HOST:
            accion = {"INSERT": "Nuevo registro", "UPDATE": "Registro editado", "DELETE": "Registro borrado"}.get(
                datos.get("op"), "Cambio")
            quien = f"{persona} ({host})" if persona else host
            self.statusBar().showMessage(f"{accion} desde {quien}: {datos.get('serie', '')}", 6000)
            if datos.get("op") != "DELETE" and datos.get("id"):
                rid = datos["id"]
                self.modelo.resaltar.add(rid)
                QTimer.singleShot(5000, lambda: (self.modelo.resaltar.discard(rid), self.tabla.viewport().update()))
        self._debounce_cambio.start()

    def _estado_tiempo_real(self, ok: bool):
        if ok:
            self.lbl_estado.setText("●  En línea · tiempo real")
            self.lbl_estado.setObjectName("pastilla_on")
            self._revisar_firma()
        else:
            self.lbl_estado.setText("●  Sin conexión · reintentando")
            self.lbl_estado.setObjectName("pastilla_off")
        self.lbl_estado.style().unpolish(self.lbl_estado)
        self.lbl_estado.style().polish(self.lbl_estado)

    # ================================================================ selección
    def _id_seleccionado(self) -> int | None:
        idx = self.tabla.selectionModel().selectedRows() if self.tabla.selectionModel() else []
        if not idx:
            return None
        return self.modelo.fila(self.proxy.mapToSource(idx[0]).row())["id"]

    def _registro_seleccionado(self) -> dict | None:
        rid = self._id_seleccionado()
        if rid is None:
            return None
        return next((r for r in self.modelo.filas if r["id"] == rid), None)

    def _seleccionar(self, rid: int, centrar=True):
        for i, r in enumerate(self.modelo.filas):
            if r["id"] == rid:
                idx = self.proxy.mapFromSource(self.modelo.index(i, 0))
                self.tabla.selectRow(idx.row())
                if centrar:
                    self.tabla.scrollTo(idx, QAbstractItemView.ScrollHint.PositionAtCenter)
                return

    def _menu_tabla(self, pos):
        if self._registro_seleccionado() is None:
            return
        r = self._registro_seleccionado()
        m = QMenu(self)
        if self.db.es_admin:
            m.addAction("Atender / editar", self.editar)
        m.addAction("Ver detalles", self.ver_detalles)
        m.addAction("Ver historial de esta serie", lambda: self.ver_historial(r["serie"]))
        m.addAction("Copiar número de serie", lambda: QGuiApplication.clipboard().setText(r["serie"]))
        if self.db.es_admin:
            m.addSeparator()
            m.addAction("Borrar", self.borrar)
        m.exec(self.tabla.viewport().mapToGlobal(pos))

    def ver_historial(self, serie: str):
        self.rango.setCurrentText("Todo")
        self.buscar.setText(serie)

    # ================================================================ acciones
    def nuevo(self):
        while True:
            dlg = RegistroDialog(self.db, parent=self)
            if dlg.exec() and dlg.guardado_id:
                self._refrescar_listas()
                self.recargar()
                self._mostrar_guardado(dlg.guardado_id)
                if dlg.otro:
                    continue
            break

    def _mostrar_guardado(self, rid: int):
        """Después de guardar el registro siempre se ve: si un filtro lo esconde, se quitan."""
        if not any(r["id"] == rid for r in self.modelo.filas):
            self.limpiar_filtros()
            if not any(r["id"] == rid for r in self.modelo.filas):
                self.rango.setCurrentText("Todo")
            self.statusBar().showMessage("Registro guardado. Quité los filtros para que lo veas.", 6000)
        else:
            self.statusBar().showMessage("Registro guardado", 4000)
        self._seleccionar(rid)
        self.modelo.resaltar.add(rid)
        self.tabla.viewport().update()
        QTimer.singleShot(4000, lambda: (self.modelo.resaltar.discard(rid), self.tabla.viewport().update()))

    def editar(self):
        r = self._registro_seleccionado()
        if r is None:
            return
        if not self.db.es_admin:
            self.ver_detalles()
            return
        self._abrir_editor(r)

    def _abrir_editor(self, r: dict):
        actual = self.db.obtener(r["id"])
        if actual is None:
            QMessageBox.information(self, "Registro borrado", "Alguien más borró este registro.")
            self.recargar()
            return
        dlg = RegistroDialog(self.db, actual, parent=self)
        if dlg.exec():
            self._refrescar_listas()
            self.recargar()
            self._mostrar_guardado(r["id"])

    def ver_detalles(self):
        r = self._registro_seleccionado()
        if r is None:
            return
        actual = self.db.obtener(r["id"])
        if actual is None:
            QMessageBox.information(self, "Registro borrado", "Alguien más borró este registro.")
            self.recargar()
            return
        dlg = DetallesDialog(actual, es_admin=self.db.es_admin, parent=self)
        dlg.exec()
        if dlg.quiere_atender and self.db.es_admin:
            self._abrir_editor(actual)

    def borrar(self):
        r = self._registro_seleccionado()
        if r is None or not self._solo_admin():
            return
        resp = QMessageBox.question(
            self, "Borrar registro",
            f"¿Borrar el registro de la serie {r['serie']} del {r['fecha']:%d/%m/%Y}?\n\n"
            "Se borra para todas las PCs y no se puede deshacer.",
        )
        if resp == QMessageBox.StandardButton.Yes:
            try:
                self.db.borrar(r["id"])
            except Exception as e:
                QMessageBox.critical(self, "No se pudo borrar", str(e))
            self.recargar()

    def exportar_excel(self):
        if not self._solo_admin():
            return
        nombre = f"borrados_mac_{dt.date.today():%Y%m%d}.xlsx"
        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar a Excel", nombre, "Excel (*.xlsx)")
        if not ruta:
            return
        try:
            exportar(self.modelo.filas, ruta)
            self.statusBar().showMessage(f"Exportado: {ruta}", 6000)
        except Exception as e:
            QMessageBox.critical(self, "No se pudo exportar", f"¿Está abierto en Excel?\n\n{e}")

    def importar_excel(self):
        if not self._solo_admin():
            return
        ruta, _ = QFileDialog.getOpenFileName(self, "Importar Excel", "", "Excel (*.xlsx *.xlsm)")
        if not ruta:
            return
        try:
            prueba = importar(self.db, ruta, probar=True)
        except Exception as e:
            QMessageBox.critical(self, "No se pudo leer el Excel", f"{e}\n\n{traceback.format_exc(limit=1)}")
            return
        texto = (f"Registros encontrados: {prueba['leidos']}\n"
                 f"Nuevos para agregar: {prueba['nuevos']}\n"
                 f"Ya existían (se saltan): {prueba['repetidos']}\n"
                 f"Filas sin serie o sin fecha válida: {len(prueba['saltadas'])}\n\n"
                 "¿Agregar los nuevos a la base?")
        if QMessageBox.question(self, "Importar Excel", texto) != QMessageBox.StandardButton.Yes:
            return
        try:
            r = importar(self.db, ruta)
            QMessageBox.information(self, "Importación lista", f"Se agregaron {r['nuevos']} registros.")
        except Exception as e:
            QMessageBox.critical(self, "Error al importar", str(e))
        self._refrescar_listas()
        self.recargar()

    def configurar_conexion(self):
        dlg = ConexionDialog(self.cfg, parent=self)
        if dlg.exec():
            QMessageBox.information(self, "Conexión guardada", "Cierra y vuelve a abrir la app para usar la nueva conexión.")

    def cambiar_tema(self):
        self.tema = "claro" if self.tema == "oscuro" else "oscuro"
        self.ajustes.setValue("tema", self.tema)
        self.aplicar_tema()

    def aplicar_tema(self):
        QApplication.instance().setStyleSheet(hoja_estilos(self.tema))
        for d in (self.desde, self.hasta):
            preparar_calendario(d, self.tema)

    def acerca_de(self):
        QMessageBox.about(self, APP_NOMBRE,
                          f"{APP_NOMBRE}\nVersión {__version__}\n\nServidor: {self.cfg['host']}:{self.cfg['puerto']}\n"
                          f"Base: {self.cfg['base']}\nEsta PC: {self.db.equipo}\n"
                          f"Modo: {'admin ' + self.db.admin['usuario'] if self.db.es_admin else 'técnico'}\n"
                          f"Configuración: {config.ruta_config()}")

    def closeEvent(self, e):
        # Admin: la X deja la app junto al reloj para seguir recibiendo avisos
        if not self._saliendo and self.db.es_admin and self.alertas.visible:
            e.ignore()
            self.hide()
            if not self._avise_bandeja:
                self._avise_bandeja = True
                self.alertas.tray.showMessage(
                    "Sigo aquí junto al reloj",
                    "Te aviso cuando llegue un reporte. Para cerrar del todo: clic derecho en el ícono → Salir.",
                    icono_app(), 6000)
            return
        self.escucha.parar()
        self.alertas.mostrar(False)
        self.db.cerrar()
        super().closeEvent(e)
        QApplication.quit()
