"""Prueba automática: abre la app sin pantalla, simula otra PC y revisa el tiempo real.

Uso (con una base de prueba ya creada y BORRADOS_MAC_CONFIG apuntando a su config.ini):
    QT_QPA_PLATFORM=offscreen python pruebas/prueba_app.py
"""
import datetime as dt
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QLocale
from PySide6.QtWidgets import QApplication

from borrados_mac import config
from borrados_mac.db import Database, Filtros, SinPermiso
from borrados_mac.detalles import DetallesDialog
from borrados_mac.dialogs import RegistroDialog
from borrados_mac.excel import exportar
from borrados_mac.theme import hoja_estilos
from borrados_mac.inicio import InicioDialog
from borrados_mac.usuarios import NuevoAdminDialog, UsuariosDialog
from borrados_mac.window import VentanaPrincipal

SALIDA = Path(__file__).resolve().parent


def esperar(app, cond, seg=8.0):
    fin = time.time() + seg
    while time.time() < fin:
        app.processEvents()
        if cond():
            return True
        time.sleep(0.02)
    return False


def main():
    QLocale.setDefault(QLocale(QLocale.Language.Spanish, QLocale.Country.Mexico))
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(hoja_estilos("oscuro"))
    cfg = config.leer()
    db = Database(cfg)
    db.conectar()
    db.migrar()
    assert db.version_esquema() == 3
    # Empieza sin usuarios para probar que el equipo se crea solo
    db._ejecutar("DELETE FROM usuarios", fetch=None)

    # --- Técnico (sin sesión): no puede editar, borrar ni administrar ---
    tec = Database(cfg)
    tec.tecnico = "Pedro"
    rid_tec = tec.insertar(dict(serie="ltch22ac4611111", linea="T07", tarea="BORRAR MAC", turno="TURNO 2",
                                operador="Pedro", resultado="OK", atendio="Yo mero",
                                comentario="No deja grabar MAC, ayuda"))
    r = tec.obtener(rid_tec)
    assert r["resultado"] == "" and r["atendio"] == "", r
    for fn in (lambda: tec.actualizar(rid_tec, dict(resultado="OK")), lambda: tec.borrar(rid_tec),
               lambda: tec.listar_usuarios()):
        try:
            fn()
            raise AssertionError("el técnico pudo hacer algo de admin")
        except SinPermiso:
            pass
    try:
        tec.insertar(dict(serie="X1", operador=""))
        raise AssertionError("aceptó reporte sin nombre")
    except ValueError:
        pass
    print("OK  técnico: reporta y queda PENDIENTE; no puede atender, editar, borrar ni ver usuarios")

    # --- El equipo de atención se crea solo: usuario = nombre, contraseña = nombre123 ---
    t0 = time.time()
    creados = db.asegurar_equipo()
    assert len(creados) == 12 and "landon" in creados and "pano" in creados, creados
    print(f"OK  equipo creado solo: {len(creados)} usuarios en {time.time() - t0:.1f} s")
    t0 = time.time()
    assert db.asegurar_equipo() == []
    assert time.time() - t0 < 0.5, "la segunda vez debe ser instantánea"
    assert not db.es_admin
    u = Database(cfg).iniciar_sesion("Rodrigo", "rodrigo123")
    assert u and not u["cambiar_contrasena"] and u["nombre"] == "Rodrigo"
    try:
        tec.crear_usuario("colado", "Colado", "123456")
        raise AssertionError("se pudo crear admin sin sesión")
    except SinPermiso:
        pass
    print("OK  segunda vez no crea nada y no toca a nadie; sin sesión no se pueden crear usuarios")

    # --- Pantalla de inicio: técnico con su nombre ---
    ini = InicioDialog(db, cfg)
    ini.resize(900, 600)
    ini._modo(0)
    ini.nombre.setCurrentText("")
    ini._entrar()
    assert ini.error.isVisibleTo(ini) and "nombre" in ini.error.txt.text()
    ini.nombre.setCurrentText("  Pedro   López ")
    ini.error.mostrar("")
    ini.grab().save(str(SALIDA / "captura_inicio_tecnico.png"))
    ini._entrar()
    assert ini.result() == 1 and db.tecnico == "Pedro López" and not db.es_admin
    # --- Pantalla de inicio: admin con contraseña mala y luego buena ---
    ini = InicioDialog(db, cfg)
    ini.resize(900, 600)
    ini._modo(1)
    ini.usuario.setCurrentText("LANDON")
    ini.contrasena.setText("mala")
    ini._entrar()
    assert ini.result() == 0 and not db.es_admin and "incorrectos" in ini.error.txt.text()
    ini.grab().save(str(SALIDA / "captura_inicio_error.png"))
    ini.contrasena.setText("landon123")
    ini._entrar()
    assert ini.result() == 1 and db.es_admin and db.admin["nombre"] == "Landon"
    ini = InicioDialog(db, cfg)
    ini.resize(900, 600)
    ini._modo(1)
    ini.contrasena.setText("landon123")
    ini.grab().save(str(SALIDA / "captura_inicio_admin.png"))
    print("OK  pantalla de inicio: técnico sin contraseña, admin con landon123, error visible si falla")

    # --- Admin atiende el reporte del técnico: 'Atendió' se pone solo ---
    db.actualizar(rid_tec, dict(resultado="OK", comentario="Se borro MAC"))
    r = db.obtener(rid_tec)
    assert r["resultado"] == "OK" and r["atendio"] == "Landon" and r["atendido_en"], r
    print("OK  admin atiende: Atendió = Landon y hora de atención guardada")

    # --- Usuarios: alta con contraseña temporal, restablecer, baja ---
    try:
        db.crear_usuario("fabricio", "Fabricio", "temp123", cambiar=True)
        raise AssertionError("dejó repetir usuario")
    except ValueError:
        pass
    uid = next(u["id"] for u in db.listar_usuarios() if u["usuario"] == "fabricio")
    db.restablecer_contrasena(uid, "temp123")
    otro = Database(cfg)
    u = otro.iniciar_sesion("fabricio", "temp123")
    assert u and u["cambiar_contrasena"]
    otro.cambiar_mi_contrasena("nueva456")
    assert Database(cfg).iniciar_sesion("fabricio", "nueva456")
    db.restablecer_contrasena(uid, "reset789")
    assert Database(cfg).iniciar_sesion("fabricio", "reset789")["cambiar_contrasena"]
    db.actualizar_usuario(uid, "Fabricio", False)
    assert Database(cfg).iniciar_sesion("fabricio", "reset789") is None
    try:
        db.actualizar_usuario(db.admin["id"], "Landon", False)
        raise AssertionError("se pudo dar de baja a sí mismo")
    except ValueError:
        pass
    assert "Diego" in db.nombres_atienden()
    nd = NuevoAdminDialog(db)
    nd._crear()
    assert nd.error.isVisibleTo(nd) and "usuario" in nd.error.txt.text().lower(), nd.error.txt.text()
    nd.usuario.setText("juan"); nd.nombre.setText("Juan"); nd.c1.setText("temp123"); nd.c2.setText("temp123")
    nd._crear()
    assert nd.result() == 1
    print("OK  nuevo administrador: error visible si falta algo, se crea bien con datos")
    ud = UsuariosDialog(db)
    assert ud.tabla.rowCount() == 13, ud.tabla.rowCount()
    ud.grab().save(str(SALIDA / "captura_usuarios.png"))
    print("OK  administradores: alta, contraseña temporal, restablecer, baja, no te puedes dar de baja")

    # --- Ventana en modo técnico ---
    db.cerrar_sesion()
    db.tecnico = "Pedro López"

    w = VentanaPrincipal(db, cfg)
    assert w.chip.nombre.text() == "Pedro López" and w.chip.rol.text() == "Técnico de línea"
    assert not w.btn_exportar.isVisible()
    w.rango.setCurrentText("Todo")
    w.resize(1500, 760)
    w.show()
    assert esperar(app, lambda: "En línea" in w.lbl_estado.text()), "no conectó el tiempo real"
    antes = w.modelo.rowCount()
    print(f"OK  ventana abierta, {antes} registros, tiempo real conectado")

    # --- Otra PC agrega un registro ---
    otra = Database(cfg)
    otra.tecnico = "Pedro"
    import borrados_mac.db as dbmod
    dbmod.HOST = "PC-LINEA-T07"  # simula otra PC
    t0 = time.time()
    nuevo_id = otra.insertar(dict(serie="ltch22ac4699999", linea="T07", tarea="BORRAR MAC",
                                 fecha=dt.date.today(), turno="TURNO 1", operador="Pedro",
                                 resultado="", atendio="", comentario=""))
    ok = esperar(app, lambda: any(r["id"] == nuevo_id for r in w.modelo.filas))
    assert ok, "el registro de la otra PC no apareció"
    print(f"OK  registro de otra PC apareció en {time.time() - t0:.2f} s  ({w.statusBar().currentMessage()})")

    assert "Pedro (PC-LINEA-T07)" in w.statusBar().currentMessage()
    # --- Un admin en otra PC lo atiende (lo marca OK) ---
    assert otra.iniciar_sesion("landon", "landon123")
    otra.actualizar(nuevo_id, dict(resultado="OK", comentario="Se borro MAC"))
    assert esperar(app, lambda: any(r["id"] == nuevo_id and r["resultado"] == "OK" for r in w.modelo.filas))
    print("OK  edición de otra PC se reflejó")
    assert w.kpis["OK"].num.text() != "0"

    dbmod.HOST = __import__("socket").gethostname()
    # --- Reporte de técnico con el formulario (sin resultado ni atendió) ---
    dlg = RegistroDialog(db, parent=w)
    dlg.show()
    assert not dlg.atendio.isVisible() and not dlg.botones["OK"].isVisible() and dlg.btn_guardar.text() == "Enviar reporte"
    assert dlg.operador.currentText() == "Pedro López", dlg.operador.currentText()
    # Llave escondida tras un enlace; línea y turno con un clic
    assert not dlg.extra.isVisible() and dlg.btn_extra.isVisible()
    assert [dlg.turno.itemText(i) for i in range(dlg.turno.count())] == ["TURNO 1", "TURNO 2", "TURNO 3"]
    dlg.serie.setText("LTCW45AC4612345")
    dlg.turno.setCurrentText("")
    dlg.linea._botones[-1].click()
    assert dlg.linea.currentText() == "C01"
    from PySide6.QtCore import Qt as _Q
    from PySide6.QtTest import QTest as _T
    _T.keyClick(dlg.linea, _Q.Key.Key_7)
    assert dlg.linea.currentText() == "T07", dlg.linea.currentText()
    _T.keyClick(dlg.linea, _Q.Key.Key_Right)
    assert dlg.linea.currentText() == "T08"
    dlg._guardar(otro=False)
    assert dlg.guardado_id is None and dlg.error.isVisible() and "turno" in dlg.error.txt.text()
    assert dlg.turno.property("invalido")
    _T.keyClick(dlg.turno, _Q.Key.Key_2)
    assert dlg.turno.currentText() == "TURNO 2" and not dlg.error.isVisible()
    dlg.btn_extra.click()
    assert dlg.extra.isVisible() and not dlg.btn_extra.isVisible()
    dlg.extra.setText("")
    dlg.comentario.setCurrentText("Necesito borrar MAC, marca NG en estacion")
    dlg.grab().save(str(SALIDA / "captura_reporte_tecnico.png"))
    dlg._guardar(otro=False)
    assert dlg.guardado_id and db.obtener(dlg.guardado_id)["resultado"] == ""
    assert db.obtener(dlg.guardado_id)["turno"] == "TURNO 2" and db.obtener(dlg.guardado_id)["linea"] == "T08"
    dlg.close()
    dlg = RegistroDialog(db, parent=w)
    assert dlg.turno.currentText() == "TURNO 2" and dlg.linea.currentText() == "T08"  # recuerda los de esta PC
    dlg.show()
    dlg.grab().save(str(SALIDA / "captura_reporte_tecnico_nuevo.png"))
    dlg.close()
    print("OK  formulario de técnico: línea y turno con un clic o tecla, llave opcional escondida,"
          " error en rojo si falta algo, queda PENDIENTE")

    # --- La fecha no se cambia sin querer (registro que se guardó con año 2027) ---
    from PySide6.QtCore import QDate, QPoint, QPointF, Qt as _Qt
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QMessageBox
    import borrados_mac.dialogs as dmod
    dlg = RegistroDialog(db, parent=w)
    dlg.show()
    QTest.qWaitForWindowExposed(dlg)
    hoy = dt.date.today()
    assert dlg.datos()["fecha"] == hoy
    QTest.keyClicks(dlg.serie, "24EE5DC6DA1A")
    for _ in range(2):  # Enter como con el lector: serie, línea -> fecha
        QTest.keyClick(app.focusWidget(), _Qt.Key.Key_Return)
    assert app.focusWidget() is dlg.fecha
    QTest.keyClick(dlg.fecha, _Qt.Key.Key_Return)
    assert app.focusWidget() is not dlg.fecha, "Enter se quedó en la fecha"
    rueda = QWheelEvent(QPointF(5, 5), QPointF(5, 5), QPoint(0, 0), QPoint(0, 120), _Qt.MouseButton.NoButton,
                        _Qt.KeyboardModifier.NoModifier, _Qt.ScrollPhase.NoScrollPhase, False)
    app.sendEvent(dlg.fecha, rueda)
    assert dlg.datos()["fecha"] == hoy, "la rueda cambió la fecha"
    # Si aun así queda en el futuro, pregunta y la pone en hoy
    dlg.fecha.setDate(QDate(hoy.year + 1, hoy.month, hoy.day))
    preguntas = []
    orig_q = QMessageBox.question
    QMessageBox.question = staticmethod(lambda *a, **k: preguntas.append(a[2]) or QMessageBox.StandardButton.Yes)
    w.f_resultado.setCurrentText("OK")  # filtro que escondería un reporte pendiente
    dlg.close()
    QMessageBox.question = staticmethod(lambda *a, **k: preguntas.append(a[2]) or QMessageBox.StandardButton.Yes)
    orig_exec = dmod.RegistroDialog.exec

    def llenar_y_guardar(self):
        self.serie.setText("24EE5DC6DA1A")
        self.linea.setCurrentText("T02")
        self.fecha.setDate(QDate(hoy.year + 1, hoy.month, hoy.day))
        self._guardar(otro=False)
        return self.result()
    dmod.RegistroDialog.exec = llenar_y_guardar
    w.nuevo()
    dmod.RegistroDialog.exec = orig_exec
    QMessageBox.question = orig_q
    assert preguntas and "todavía no llega" in preguntas[0], preguntas
    guardado = [r for r in w.modelo.filas if r["serie"] == "24EE5DC6DA1A"]
    assert guardado and guardado[0]["fecha"] == hoy, guardado
    assert w.f_resultado.currentText() == "Todos" and "Quité los filtros" in w.statusBar().currentMessage()
    try:
        db.insertar(dict(serie="FUTURO1", operador="Pedro", fecha=dt.date(hoy.year + 1, 1, 1)))
        raise AssertionError("aceptó fecha futura")
    except ValueError:
        pass
    # Rango "Últimos 30 días" se recalcula aunque la app quede abierta después de medianoche
    w.rango.setCurrentText("Últimos 30 días")
    w.hasta.blockSignals(True); w.hasta.setDate(QDate.currentDate().addDays(-1)); w.hasta.blockSignals(False)
    assert w.filtros().hasta == hoy
    w.rango.setCurrentText("Todo")
    # --- Línea como lista fija ---
    from borrados_mac.db import LINEAS
    assert LINEAS == ["T01", "T02", "T03", "T05", "T06", "T07", "T08", "C01"]
    dlg = RegistroDialog(db, parent=w)
    assert [dlg.linea.itemText(i) for i in range(dlg.linea.count())] == LINEAS and not dlg.linea.isEditable()
    dlg.close()
    viejo = db._ejecutar("INSERT INTO registros (serie, linea) VALUES ('VIEJO1', 'X99') RETURNING id", fetch="one")["id"]
    w._refrescar_listas()
    lf = [w.f_linea.itemText(i) for i in range(w.f_linea.count())]
    assert lf[1:9] == LINEAS and "X99" in lf, lf
    db_adm = Database(cfg); db_adm.iniciar_sesion("landon", "landon123")
    dlg = RegistroDialog(db_adm, db_adm.obtener(viejo), parent=w)
    assert dlg.linea.currentText() == "X99"
    dlg.close()
    db_adm.borrar(viejo)
    print("OK  línea: lista fija T01…C01 en formulario y filtro; registros viejos con otra línea se conservan")
    print("OK  fecha: Enter pasa al siguiente campo, la rueda no la cambia, avisa si es futura;"
          " el registro guardado siempre se ve")

    # --- Entra como admin en esta ventana ---
    db.iniciar_sesion("landon", "landon123")
    w._aplicar_modo()
    assert w.chip.nombre.text() == "Landon" and w.chip.rol.text() == "Administrador" and w.btn_exportar.isVisibleTo(w)
    # --- Captura desde esta PC con el formulario de admin ---
    dlg = RegistroDialog(db, parent=w)
    dlg.serie.setText("S017013743BN")
    dlg._revisar_serie()
    assert "ya tiene" in dlg.aviso_serie.text(), dlg.aviso_serie.text()
    print(f"OK  aviso de serie repetida: {dlg.aviso_serie.text()}")
    dlg.serie.setText("S0170199999X")
    dlg.linea.setCurrentText("T06")
    dlg._elegir_resultado("NG")
    dlg.comentario.setCurrentText("LA SERIE NO TIENE INFORMACION")
    dlg.grab().save(str(SALIDA / "captura_formulario.png"))
    dlg._guardar(otro=False)
    assert dlg.guardado_id
    print("OK  formulario guardó el registro", dlg.guardado_id)

    # --- Filtros ---
    w.f_resultado.setCurrentText("NG")
    esperar(app, lambda: False, 0.3)
    assert all(r["resultado"] == "NG" for r in w.modelo.filas) and w.modelo.rowCount() > 0
    w.f_resultado.setCurrentText("PENDIENTE")
    assert all(r["resultado"] == "" for r in w.modelo.filas)
    w.f_resultado.setCurrentText("Todos")
    w.buscar.setText("route end")
    esperar(app, lambda: w.modelo.rowCount() == 2, 2)
    assert w.modelo.rowCount() == 2, w.modelo.rowCount()
    w.buscar.clear()
    esperar(app, lambda: w.modelo.rowCount() > 2, 2)
    print("OK  filtros por resultado, pendientes y búsqueda")

    # --- Avisos de Windows para admins cuando otra PC sube un reporte ---
    w.alertas.avisos.clear()
    dbmod.HOST = "PC-LINEA-T02"
    otra2 = Database(cfg)
    otra2.tecnico = "Alejandro"
    rid_av = otra2.insertar(dict(serie="AVISO000111", linea="T02", tarea="BORRAR MAC", operador="Alejandro",
                                 comentario="Borrar MAC Vizio"))
    dbmod.HOST = __import__("socket").gethostname()
    assert esperar(app, lambda: w.alertas.avisos, 5), "no llegó el aviso"
    titulo, texto = w.alertas.avisos[-1]
    assert "Alejandro" in titulo and "AVISO000111" in texto and "T02" in texto, (titulo, texto)
    assert w.alertas.ultimo_id == rid_av and w.alertas.pendientes > 0 and w.windowTitle().startswith("(")
    n = len(w.alertas.avisos)
    db.insertar(dict(serie="MIO000222", operador="Landon"))  # lo subo yo: sin aviso
    esperar(app, lambda: any(r["serie"] == "MIO000222" for r in w.modelo.filas), 3)
    esperar(app, lambda: False, 0.5)
    assert len(w.alertas.avisos) == n, w.alertas.avisos
    w.alertas._clic_aviso()
    assert w._id_seleccionado() == rid_av
    print(f"OK  aviso para admins: '{titulo}' / '{texto.splitlines()[0]}', clic lleva al registro;"
          f" {w.alertas.pendientes} pendientes en el ícono")

    # --- Atendió vacío mientras está PENDIENTE ---
    ed = RegistroDialog(db, db.obtener(rid_av), parent=w)
    assert ed.atendio.currentText() == "", ed.atendio.currentText()
    ed._elegir_resultado("OK")
    assert ed.atendio.currentText() == "Landon"
    ed._elegir_resultado("PENDIENTE")
    assert ed.atendio.currentText() == "" and ed.datos()["atendio"] == ""
    ed.close()
    db.actualizar(rid_av, dict(resultado="", atendio="Landon"))  # como el registro de la captura
    assert db.obtener(rid_av)["atendio"] == ""
    rid_p = db.insertar(dict(serie="PEND000333", linea="T01", operador="Landon", atendio="Landon"))
    assert db.obtener(rid_p)["atendio"] == ""
    db.borrar(rid_p)
    print("OK  Atendió se queda vacío mientras el registro está PENDIENTE (formulario y base)")

    # --- Ventana de detalles ---
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtTest import QTest
    det = DetallesDialog(db.obtener(rid_tec), es_admin=True, parent=w)
    det.show()
    assert det.lbl_serie.text() == db.obtener(rid_tec)["serie"]
    assert det.pastilla.text() == "OK" and det.valores["Atendió"].text() == "Landon"
    assert det.valores["Línea"].text() == db.obtener(rid_tec)["linea"]
    assert det.btn_atender is not None and det.btn_atender.text() == "Editar"
    det.copiar()
    assert QGuiApplication.clipboard().text() == det.lbl_serie.text() and det.btn_copiar.text() == "✓ Copiado"
    det.grab().save(str(SALIDA / "captura_detalles.png"))
    QTest.keyClick(det, Qt.Key.Key_Escape)
    assert not det.isVisible() and det.result() == 0 and not det.quiere_atender
    det = DetallesDialog(db.obtener(rid_av), es_admin=True, parent=w)
    assert det.pastilla.text() == "PENDIENTE" and det.valores["Atendió"].text() == "Sin atender todavía"
    assert det.btn_atender.text() == "Atender"
    det.grab().save(str(SALIDA / "captura_detalles_pendiente.png"))
    det.btn_atender.click()
    assert det.quiere_atender and det.result() == 1
    det = DetallesDialog(db.obtener(rid_av), es_admin=False, parent=w)
    assert det.btn_atender is None
    det.close()
    # Desde la ventana: Atender abre el formulario
    abiertos = []
    _exec_det, _exec_reg = DetallesDialog.exec, RegistroDialog.exec
    DetallesDialog.exec = lambda self: (setattr(self, "quiere_atender", True), 1)[1]
    RegistroDialog.exec = lambda self: (abiertos.append(self.registro["id"]), 0)[1]
    try:
        w._seleccionar(rid_av)
        w.ver_detalles()
    finally:
        DetallesDialog.exec, RegistroDialog.exec = _exec_det, _exec_reg
    assert abiertos == [rid_av], abiertos
    print("OK  detalles: serie con Copiar, resultado en pastilla, datos en cuadrícula, Esc cierra,"
          " Atender/Editar para admins")

    # --- Actualizaciones automáticas ---
    import subprocess as _sp
    from borrados_mac import actualizar as act
    assert act.es_mas_nueva("1.10.0", "1.9.3") and not act.es_mas_nueva("1.5.0", "1.5.0")
    db._ejecutar("DELETE FROM app_versiones", fetch=None)
    with tempfile.TemporaryDirectory() as d:
        dist = Path(d) / "dist" / "BorradosMAC"
        (dist / "_internal").mkdir(parents=True)
        (dist / "BorradosMAC.exe").write_bytes(b"MZ" + os.urandom(1_000_000))
        (dist / "_internal" / "lib.dll").write_bytes(b"dll" * 1000)
        (dist / "config.ini").write_text("[postgres]\ncontrasena = secreta\n")
        paquete = act.empaquetar(dist)
        import zipfile, io
        nombres = zipfile.ZipFile(io.BytesIO(paquete)).namelist()
        assert "BorradosMAC.exe" in nombres and "_internal/lib.dll" in nombres and "config.ini" not in nombres, nombres
        tec2 = Database(cfg); tec2.tecnico = "Pedro"
        try:
            act.publicar(tec2, "9.0.0", paquete)
            raise AssertionError("un técnico pudo publicar")
        except SinPermiso:
            pass
        assert act.hay_nueva(tec2, "1.5.0") is None
        act_tamano = act.TAMANO_PARTE
        act.TAMANO_PARTE = 300_000  # varias partes en la prueba
        try:
            act.publicar(db, "9.0.0", paquete, "Prueba")
            try:
                act.publicar(db, "8.0.0", paquete)
                raise AssertionError("aceptó una versión más vieja")
            except ValueError as e:
                assert "Sube el número" in str(e)
            for v in ("9.0.1", "9.0.2", "9.1.0"):
                act.publicar(db, v, paquete)
        finally:
            act.TAMANO_PARTE = act_tamano
        quedan = sorted(f["version"] for f in db._ejecutar("SELECT version FROM app_versiones", fetch="all"))
        assert quedan == ["9.0.1", "9.0.2", "9.1.0"], quedan
        info = act.hay_nueva(tec2, "1.5.0")
        assert info and info["version"] == "9.1.0" and info["partes"] > 1, info
        assert act.hay_nueva(tec2, "9.1.0") is None
        avances = []
        bajado = act.descargar(tec2, info, progreso=lambda n, t: avances.append(n))
        assert bajado == paquete and avances[-1] == info["partes"]
        try:
            act.descargar(tec2, dict(info, sha256="0" * 64))
            raise AssertionError("no detectó descarga dañada")
        except RuntimeError:
            pass
        nuevo = act.preparar(bajado, Path(d) / "tmp")
        assert (nuevo / "BorradosMAC.exe").read_bytes() == (dist / "BorradosMAC.exe").read_bytes()
        assert not (nuevo / "config.ini").exists()
        bat = act.lanzar_reemplazo(nuevo, Path(r"C:\BorradosMAC"))
        txt = bat.read_bytes().decode("utf-8")
        assert "\r\n" in txt and "robocopy" in txt and "/PURGE" not in txt and "/MIR" not in txt
        assert str(os.getpid()) in txt and "BorradosMAC.exe" in txt
        # La ventana muestra el botón de actualizar
        w.revisar_actualizacion()
        assert w.btn_actualizar.isVisibleTo(w) and "9.1.0" in w.btn_actualizar.text()
        w.grab().save(str(SALIDA / "captura_boton_actualizar.png"))
        # Publicar desde la consola, como lo hace compilar_exe.bat
        db._ejecutar("DELETE FROM app_versiones", fetch=None)
        r = _sp.run([sys.executable, "publicar_actualizacion.py", "--carpeta", str(dist), "--usuario", "landon",
                     "--contrasena", "landon123", "--notas", "Formulario más rápido"],
                    cwd=str(Path(__file__).resolve().parent.parent), capture_output=True, text=True, timeout=60)
        assert r.returncode == 0, r.stdout + r.stderr
        from borrados_mac import __version__ as _v
        assert act.hay_nueva(tec2, "1.0.0")["version"] == _v and act.hay_nueva(tec2, "1.0.0")["notas"]
        r = _sp.run([sys.executable, "publicar_actualizacion.py", "--carpeta", str(dist), "--usuario", "landon",
                     "--contrasena", "mala", "--notas", ""],
                    cwd=str(Path(__file__).resolve().parent.parent), capture_output=True, text=True, timeout=60)
        assert r.returncode == 1 and "incorrectos" in r.stdout
        tec2.cerrar()
    db._ejecutar("DELETE FROM app_versiones", fetch=None)
    w.revisar_actualizacion()
    assert not w.btn_actualizar.isVisibleTo(w)
    print("OK  actualizaciones: publicar (sin config.ini, solo admins, siempre versión mayor), las PCs la detectan,"
          " descarga por partes con firma, instalador .bat y botón Actualizar")

    # --- Mensaje cuando no hay registros ---
    w.buscar.setText("NO-EXISTE-ZZZ")
    esperar(app, lambda: w.modelo.rowCount() == 0, 2)
    assert w.vacio.isVisible() and "filtros" in w.vacio.titulo.text()
    w.grab().save(str(SALIDA / "captura_vacio.png"))
    w.buscar.clear()
    esperar(app, lambda: w.modelo.rowCount() > 0, 2)
    assert not w.vacio.isVisible()
    print("OK  mensaje de 'no hay registros' aparece y se quita")

    # --- Borrado desde otra PC ---
    otra.borrar(nuevo_id)
    assert esperar(app, lambda: all(r["id"] != nuevo_id for r in w.modelo.filas))
    print("OK  borrado de otra PC se reflejó")

    # --- Exportar ---
    with tempfile.TemporaryDirectory() as d:
        ruta = exportar(w.modelo.filas, Path(d) / "x.xlsx")
        assert ruta.stat().st_size > 3000
    print("OK  exportar a Excel")

    # --- Capturas de pantalla ---
    w.modelo.resaltar.add(w.modelo.filas[0]["id"])
    esperar(app, lambda: False, 0.3)
    w.grab().save(str(SALIDA / "captura_oscuro.png"))
    w.cambiar_tema()
    esperar(app, lambda: False, 0.3)
    w.grab().save(str(SALIDA / "captura_claro.png"))
    dlg = RegistroDialog(db, db.obtener(w.modelo.filas[0]["id"]), parent=w)
    dlg.grab().save(str(SALIDA / "captura_formulario_claro.png"))
    dlg.close()
    det = DetallesDialog(db.obtener(rid_tec), es_admin=True, parent=w)
    det.grab().save(str(SALIDA / "captura_detalles_claro.png"))
    det.close()
    ini = InicioDialog(db, cfg)
    ini.resize(900, 600)
    ini._modo(0)
    ini.grab().save(str(SALIDA / "captura_inicio_claro.png"))
    w.cambiar_tema()
    db.cerrar_sesion()
    w._aplicar_modo()
    esperar(app, lambda: False, 0.3)
    w.grab().save(str(SALIDA / "captura_modo_tecnico.png"))
    w.close()
    otra.cerrar()
    print("TODO BIEN")


if __name__ == "__main__":
    main()
