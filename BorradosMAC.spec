# -*- mode: python ; coding: utf-8 -*-
# Generar el .exe en Windows:   pyinstaller BorradosMAC.spec --noconfirm
# Resultado: dist\BorradosMAC\BorradosMAC.exe  (copia toda la carpeta dist\BorradosMAC)

a = Analysis(
    ["run.py"],
    pathex=["."],
    binaries=[],
    datas=[("config.ini.ejemplo", ".")],
    hiddenimports=["psycopg_binary", "psycopg.pq", "psycopg_binary.pq"],
    excludes=["PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore",
              "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtMultimedia", "PySide6.QtPdf",
              "tkinter"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="BorradosMAC",
    console=False,          # sin ventana negra de consola
    icon=None,              # pon aqui "icono.ico" si tienes uno
)
coll = COLLECT(exe, a.binaries, a.datas, name="BorradosMAC")
