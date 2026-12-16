"""Prueba automática: abre la app sin pantalla, simula otra PC y revisa el tiempo real.

Uso (con una base de prueba ya creada y BORRADOS_MAC_CONFIG apuntando a su config.ini):
    QT_QPA_PLATFORM=offscreen python pruebas/prueba_app.py
"""
import datetime as dt
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QLocale
from PySide6.QtWidgets import QApplication

from borrados_mac import config
from borrados_mac.db import Database, Filtros, SinPermiso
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
    assert db.version_esquema() == 2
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
    dlg.serie.setText("LTCW45AC4612345")
    dlg.linea.setCurrentText("T08")
    dlg.comentario.setCurrentText("Necesito borrar MAC, marca NG en estacion")
    dlg.grab().save(str(SALIDA / "captura_reporte_tecnico.png"))
    dlg._guardar(otro=False)
    assert dlg.guardado_id and db.obtener(dlg.guardado_id)["resultado"] == ""
    dlg.close()
    print("OK  formulario de técnico: pide nombre y detalles, queda PENDIENTE")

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
    for _ in range(4):  # Enter como con el lector: serie, extra, línea, tarea -> fecha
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
