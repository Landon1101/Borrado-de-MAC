"""Colores y hoja de estilos (tema oscuro y claro)."""
from __future__ import annotations

COLOR_RESULTADO = {
    "OK": "#16a34a",
    "NG": "#dc2626",
    "WAIT": "#ca8a04",
    "STOP": "#7f1d1d",
    "PENDIENTE": "#64748b",
}

TEMAS = {
    "oscuro": dict(
        fondo="#0b1220", panel="#111a2e", panel2="#18233b", borde="#24314d",
        texto="#e6edf7", tenue="#8a9bb8", acento="#38bdf8", acento2="#818cf8", acento_texto="#0b1220",
        fila_alt="#0e1729", seleccion="#1e40af", hover="#1a2742",
    ),
    "claro": dict(
        fondo="#eef2f7", panel="#ffffff", panel2="#f5f7fb", borde="#d8e0ec",
        texto="#0f172a", tenue="#64748b", acento="#0284c7", acento2="#6366f1", acento_texto="#ffffff",
        fila_alt="#f8fafc", seleccion="#dbeafe", hover="#eef4ff",
    ),
}


def qcolor(clave: str):
    from PySide6.QtGui import QColor

    return QColor(COLOR_RESULTADO.get(clave, COLOR_RESULTADO["PENDIENTE"]))


def degradado(t: dict, claro: bool = False) -> str:
    a, b = t["acento"], t["acento2"]
    return f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {a}, stop:1 {b})"


def hoja_estilos(nombre: str) -> str:
    t = TEMAS[nombre]
    oscuro = nombre == "oscuro"
    sel_texto = "#ffffff" if oscuro else t["texto"]
    grad = degradado(t)
    grad_hover = f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {t['acento2']}, stop:1 {t['acento']})"
    num_pendiente = "#94a3b8" if oscuro else "#475569"
    num_stop = "#f87171" if oscuro else "#7f1d1d"
    res = "\n".join(
        f"""
QPushButton#res_{k} {{ border: 2px solid {c}; color: {t['texto']}; background: {t['panel2']}; }}
QPushButton#res_{k}:hover {{ background: {t['hover']}; }}
QPushButton#res_{k}:checked {{ background: {c}; color: #ffffff; }}
QFrame#kpi_{k} {{ border-left: 5px solid {c}; }}
QFrame#kpi_{k} QLabel#kpi_num {{ color: {num_pendiente if k == 'PENDIENTE' else num_stop if k == 'STOP' else c}; }}
"""
        for k, c in COLOR_RESULTADO.items()
    )
    return f"""
* {{ font-family: "Segoe UI", "Inter", "Helvetica Neue", Arial; font-size: 10pt; }}
QMainWindow, QDialog, QWidget#central {{ background: {t['fondo']}; color: {t['texto']}; }}
QLabel {{ color: {t['texto']}; background: transparent; }}
QLabel#titulo {{ font-size: 16pt; font-weight: 800; }}
QLabel#subtitulo, QLabel.tenue, QLabel#tenue {{ color: {t['tenue']}; }}
QLabel#seccion {{ color: {t['tenue']}; font-size: 8.5pt; font-weight: 700; letter-spacing: 1px; }}
QLabel#aviso {{ color: {COLOR_RESULTADO['WAIT']}; font-weight: 600; }}
QLabel#estado_on {{ color: {COLOR_RESULTADO['OK']}; font-weight: 600; }}
QLabel#estado_off {{ color: {COLOR_RESULTADO['NG']}; font-weight: 600; }}
QLabel#pastilla_on {{ color: {COLOR_RESULTADO['OK']}; background: {'#0f2a1d' if oscuro else '#dcfce7'};
    border-radius: 11px; padding: 3px 10px; font-weight: 700; font-size: 9pt; }}
QLabel#pastilla_off {{ color: {COLOR_RESULTADO['NG']}; background: {'#2a1215' if oscuro else '#fee2e2'};
    border-radius: 11px; padding: 3px 10px; font-weight: 700; font-size: 9pt; }}
QLabel#logo {{ background: {grad}; color: #ffffff; border-radius: 12px; font-size: 17pt; font-weight: 800; }}
QLabel#avatar {{ background: {grad}; color: #ffffff; border-radius: 15px; font-weight: 800; font-size: 10.5pt; }}
QLabel#avatar_tec {{ background: {'#334155' if oscuro else '#cbd5e1'}; color: {t['texto']}; border-radius: 15px;
    font-weight: 800; font-size: 10.5pt; }}
QLabel#dlg_titulo {{ font-size: 14pt; font-weight: 800; }}
QLabel#det_serie {{ font-family: "Cascadia Mono", "Consolas", "DejaVu Sans Mono", monospace; font-size: 19pt;
    font-weight: 800; letter-spacing: 1px; color: {t['texto']}; }}
QLabel#det_valor {{ font-size: 11pt; font-weight: 600; color: {t['texto']}; }}
QLabel#det_vacio {{ font-size: 11pt; color: {t['tenue']}; }}
QLabel#vacio_icono {{ font-size: 30pt; color: {t['tenue']}; }}
QLabel#vacio_titulo {{ font-size: 12.5pt; font-weight: 700; color: {t['texto']}; }}
QLabel#vacio_texto {{ color: {t['tenue']}; }}

QFrame#barra, QFrame#tarjeta {{ background: {t['panel']}; border: 1px solid {t['borde']}; border-radius: 14px; }}
QFrame#error {{ background: {'#2a1215' if oscuro else '#fef2f2'}; border: 1px solid {'#7f1d1d' if oscuro else '#fecaca'};
    border-radius: 10px; }}
QFrame#error QLabel {{ color: {'#fca5a5' if oscuro else '#b91c1c'}; font-weight: 600; }}
QFrame[kpi="true"] {{ background: {t['panel']}; border: 1px solid {t['borde']}; border-radius: 14px; }}
QFrame[kpi="true"]:hover {{ background: {t['hover']}; }}
QFrame[kpi="true"][activo="true"] {{ border: 2px solid {t['acento']}; background: {t['hover']}; }}
QLabel#kpi_num {{ font-size: 21pt; font-weight: 800; }}
QLabel#kpi_txt {{ color: {t['tenue']}; font-size: 8.5pt; font-weight: 700; letter-spacing: 1px; }}

/* Pantalla de inicio */
QFrame#marca {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #0ea5e9, stop:0.55 #6366f1, stop:1 #7c3aed);
    border-radius: 18px; }}
QFrame#marca QLabel {{ color: #ffffff; }}
QLabel#marca_logo {{ background: rgba(255,255,255,0.18); border-radius: 24px; font-size: 34pt; font-weight: 800; }}
QLabel#marca_titulo {{ font-size: 22pt; font-weight: 800; }}
QLabel#marca_texto {{ font-size: 10.5pt; color: rgba(255,255,255,0.88); }}
QLabel#marca_punto {{ font-size: 10pt; color: rgba(255,255,255,0.92); }}
QPushButton#actualizar {{ background: {COLOR_RESULTADO['OK']}; color: #ffffff; border: none; font-weight: 700;
    border-radius: 10px; padding: 8px 14px; }}
QPushButton#actualizar:hover {{ background: #15803d; }}
QFrame#selector {{ background: {t['panel2']}; border: 1px solid {t['borde']}; border-radius: 11px; }}
QFrame#selector:focus {{ border: 1px solid {t['acento']}; }}
QPushButton#opcion {{ background: transparent; border: 1px solid transparent; border-radius: 8px;
    padding: 8px 6px; font-weight: 700; color: {t['tenue']}; min-width: 34px; }}
QPushButton#opcion:hover {{ background: {t['hover']}; color: {t['texto']}; }}
QPushButton#opcion:checked {{ background: {grad}; color: #ffffff; border: 1px solid transparent; }}
QFrame#selector[invalido="true"], QLineEdit[invalido="true"], QComboBox[invalido="true"] {{
    border: 2px solid {COLOR_RESULTADO['NG']}; }}
QFrame#segmento {{ background: {t['panel2']}; border: 1px solid {t['borde']}; border-radius: 12px; }}
QPushButton#seg {{ background: transparent; border: none; border-radius: 9px; padding: 9px 14px;
    color: {t['tenue']}; font-weight: 700; }}
QPushButton#seg:hover {{ color: {t['texto']}; }}
QPushButton#seg:checked {{ background: {t['panel']}; color: {t['texto']}; border: 1px solid {t['borde']}; }}
QLineEdit#grande, QComboBox#grande {{ padding: 9px 12px; font-size: 11pt; border-radius: 10px; }}
QPushButton#grande {{ padding: 11px 16px; font-size: 11pt; border-radius: 10px; }}
QPushButton#enlace {{ background: transparent; border: none; color: {t['tenue']}; padding: 4px 6px; font-weight: 600; }}
QPushButton#enlace:hover {{ color: {t['acento']}; }}

QLineEdit, QComboBox, QDateEdit, QSpinBox, QPlainTextEdit {{
    background: {t['panel2']}; color: {t['texto']}; border: 1px solid {t['borde']};
    border-radius: 9px; padding: 6px 9px; min-height: 20px;
    selection-background-color: {t['acento']}; selection-color: {t['acento_texto']};
}}
QLineEdit:hover, QComboBox:hover, QDateEdit:hover {{ border-color: {t['tenue']}; }}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QPlainTextEdit:focus {{ border: 1px solid {t['acento']}; background: {t['panel']}; }}
QLineEdit:disabled, QComboBox:disabled, QDateEdit:disabled {{ color: {t['tenue']}; }}
QLineEdit#serie {{ font-size: 15pt; font-weight: 700; letter-spacing: 1px; padding: 9px 12px; }}
QComboBox::drop-down, QDateEdit::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {t['panel']}; color: {t['texto']}; border: 1px solid {t['borde']};
    selection-background-color: {t['acento']}; selection-color: {t['acento_texto']}; padding: 4px; outline: 0; }}
QComboBox QAbstractItemView::item {{ padding: 6px 10px; min-height: 26px; border-radius: 6px; }}
QComboBox QAbstractItemView::item:hover {{ background: {t['hover']}; }}
QComboBox QAbstractItemView::item:selected {{ background: {t['acento']}; color: {t['acento_texto']}; }}
QListView#completer {{ background: {t['panel']}; color: {t['texto']}; border: 1px solid {t['borde']}; padding: 4px; }}
QListView#completer::item {{ padding: 6px 10px; min-height: 24px; }}
QListView#completer::item:selected {{ background: {t['acento']}; color: {t['acento_texto']}; }}
QCheckBox {{ color: {t['texto']}; }}

QPushButton {{ background: {t['panel2']}; color: {t['texto']}; border: 1px solid {t['borde']};
    border-radius: 9px; padding: 7px 14px; font-weight: 600; }}
QPushButton:hover {{ border-color: {t['acento']}; background: {t['hover']}; }}
QPushButton:disabled {{ color: {t['tenue']}; }}
QPushButton#primario {{ background: {grad}; color: #ffffff; border: none; padding: 8px 16px; font-weight: 700; }}
QPushButton#primario:hover {{ background: {grad_hover}; }}
QPushButton#primario:pressed {{ background: {t['acento2']}; }}
QPushButton#primario[grande="true"] {{ padding: 11px 16px; font-size: 11pt; border-radius: 11px; }}
QPushButton#peligro {{ color: {COLOR_RESULTADO['NG']}; }}
QPushButton[res="true"] {{ min-width: 70px; padding: 10px 10px; font-size: 11pt; font-weight: 800; }}
QToolButton#mas {{ background: transparent; color: {t['texto']}; border: 1px solid {t['borde']}; border-radius: 9px;
    padding: 7px 12px; font-weight: 600; }}
QToolButton#mas:hover {{ background: {t['hover']}; border-color: {t['acento']}; }}
QToolButton#mas::menu-indicator {{ image: none; }}
QPushButton#chip {{ background: {t['panel']}; border: 1px solid {t['borde']}; border-radius: 21px;
    padding: 4px 14px 4px 5px; text-align: left; }}
QPushButton#chip:hover {{ border-color: {t['acento']}; background: {t['hover']}; }}
QPushButton#chip::menu-indicator {{ image: none; width: 0; }}
QLabel#chip_nombre {{ font-weight: 700; }}
QLabel#chip_rol {{ color: {t['tenue']}; font-size: 8.5pt; font-weight: 600; }}
QMenu {{ background: {t['panel']}; color: {t['texto']}; border: 1px solid {t['borde']}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 7px 20px; border-radius: 6px; }}
QMenu::item:selected {{ background: {t['acento']}; color: {t['acento_texto']}; }}
QMenu::separator {{ height: 1px; background: {t['borde']}; margin: 5px 8px; }}

QTableView#tablaApp {{ background: {t['panel']}; alternate-background-color: {t['fila_alt']}; color: {t['texto']};
    border: 1px solid {t['borde']}; border-radius: 14px; gridline-color: transparent; padding: 2px;
    selection-background-color: {t['seleccion']}; selection-color: {sel_texto}; }}
QTableView#tablaApp::item {{ padding: 4px 10px; border: none; }}
QTableView#tablaApp::item:hover {{ background: {t['hover']}; }}
QTableView#tablaApp::item:selected {{ background: {t['seleccion']}; color: {sel_texto}; }}
QTableView#tablaApp QHeaderView::section {{ background: {t['panel']}; color: {t['tenue']}; border: none;
    border-bottom: 1px solid {t['borde']}; padding: 10px 10px; font-weight: 700; font-size: 9pt; }}
QTableView#tablaApp QHeaderView::section:hover {{ color: {t['texto']}; }}
QTableView#tablaApp QTableCornerButton::section {{ background: {t['panel']}; border: none; }}

/* Calendario de los campos de fecha */
QCalendarWidget {{ background: {t['panel']}; }}
QCalendarWidget QWidget#qt_calendar_navigationbar {{ background: {t['panel2']}; border-bottom: 1px solid {t['borde']}; }}
QCalendarWidget QToolButton {{ color: {t['texto']}; background: transparent; border: none;
    padding: 4px 10px; margin: 2px; font-weight: 700; font-size: 10pt; min-width: 24px; }}
QCalendarWidget QToolButton:hover {{ background: {t['panel']}; border-radius: 6px; }}
QCalendarWidget QToolButton::menu-indicator {{ image: none; width: 0; }}
QCalendarWidget QSpinBox {{ min-width: 70px; padding: 2px 4px; }}
QCalendarWidget QAbstractItemView {{ background: {t['panel']}; color: {t['texto']}; outline: 0; border: none;
    selection-background-color: {t['acento']}; selection-color: {t['acento_texto']}; font-size: 10pt; }}
QCalendarWidget QAbstractItemView:disabled {{ color: {t['tenue']}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 4px; }}
QScrollBar::handle:vertical {{ background: {t['borde']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {t['tenue']}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 4px; }}
QScrollBar::handle:horizontal {{ background: {t['borde']}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QStatusBar {{ background: {t['fondo']}; color: {t['tenue']}; }}
QStatusBar::item {{ border: none; }}
QToolTip {{ background: {t['panel']}; color: {t['texto']}; border: 1px solid {t['borde']}; padding: 6px; border-radius: 6px; }}
QMessageBox {{ background: {t['fondo']}; }}
{res}
"""


def preparar_calendario(fecha_edit, tema: str | None = None) -> None:
    """Calendario desplegable con tamaño suficiente para que se lean todos los días."""
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtGui import QBrush, QColor, QTextCharFormat
    from PySide6.QtWidgets import QCalendarWidget

    tema = tema or QSettings("BorradosMAC", "BorradosMAC").value("tema", "oscuro")
    t = TEMAS.get(tema, TEMAS["oscuro"])
    cal = fecha_edit.calendarWidget()
    cal.setMinimumSize(340, 270)
    cal.setGridVisible(False)
    cal.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
    # Fila con los nombres de los días (lun, mar...): Qt no la toma del estilo, se pinta aquí
    cab = QTextCharFormat()
    cab.setBackground(QBrush(QColor(t["panel2"])))
    cab.setForeground(QBrush(QColor(t["tenue"])))
    cab.setFontWeight(700)
    cal.setHeaderTextFormat(cab)
    fin = QTextCharFormat()
    fin.setForeground(QBrush(QColor("#f87171" if tema == "oscuro" else "#dc2626")))
    for dia in (Qt.DayOfWeek.Saturday, Qt.DayOfWeek.Sunday):
        cal.setWeekdayTextFormat(dia, fin)
    # Flechas de mes como texto, para que se vean en tema claro y oscuro
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QToolButton
    for nombre, txt in (("qt_calendar_prevmonth", "‹"), ("qt_calendar_nextmonth", "›")):
        b = cal.findChild(QToolButton, nombre)
        if b is not None:
            b.setIcon(QIcon())
            b.setText(txt)
            b.setStyleSheet("font-size: 16pt; padding: 0 12px;")
