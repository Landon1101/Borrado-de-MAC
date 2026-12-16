"""Capa de datos: todo el SQL de la app vive aquí."""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import os
import socket
from dataclasses import dataclass, field

import psycopg
from psycopg.rows import dict_row

from .config import nombre_equipo
from .schema import SCHEMA_SQL, VERSION_ESQUEMA

CANAL = "registros_cambio"

# (columna, título en la tabla)
COLUMNAS = [
    ("serie", "Número de serie"),
    ("dato_extra", "Dato extra / llave"),
    ("linea", "Línea"),
    ("tarea", "Tarea"),
    ("fecha", "Fecha"),
    ("turno", "Turno"),
    ("operador", "Reportó"),
    ("resultado", "Resultado"),
    ("atendio", "Atendió"),
    ("comentario", "Comentario"),
]
CAMPOS = [c for c, _ in COLUMNAS]
RESULTADOS = ["OK", "NG", "WAIT", "STOP"]
PENDIENTE = "PENDIENTE"  # filtro especial: resultado vacío
HOST = socket.gethostname()

# Quienes atienden los casos (lista de "Atendió" y administradores iniciales)
EQUIPO_ATENCION = ["Landon", "Mauricio", "Jhosefer", "Martin", "Fabricio", "Diego", "Eduardo",
                   "Mario", "Angel", "Marco", "Pano", "Rodrigo"]


# Líneas de la planta, en este orden (lista fija del formulario y del filtro)
LINEAS = ["T01", "T02", "T03", "T05", "T06", "T07", "T08", "C01"]


class SinPermiso(Exception):
    """Acción que solo puede hacer un administrador."""


# ---------- contraseñas (PBKDF2-SHA256, solo biblioteca estándar) ----------
ITERACIONES = 240_000


def hash_contrasena(contrasena: str) -> str:
    sal = os.urandom(16)
    h = hashlib.pbkdf2_hmac("sha256", contrasena.encode("utf-8"), sal, ITERACIONES)
    return f"pbkdf2_sha256${ITERACIONES}${sal.hex()}${h.hex()}"


def verificar_contrasena(contrasena: str, guardado: str) -> bool:
    try:
        algo, it, sal, h = guardado.split("$")
        assert algo == "pbkdf2_sha256"
        calc = hashlib.pbkdf2_hmac("sha256", contrasena.encode("utf-8"), bytes.fromhex(sal), int(it))
        return hmac.compare_digest(calc.hex(), h)
    except Exception:
        return False


@dataclass
class Filtros:
    desde: dt.date | None = None
    hasta: dt.date | None = None
    turno: str = ""
    linea: str = ""
    operador: str = ""
    resultado: str = ""  # "", OK, NG, WAIT, STOP o PENDIENTE
    texto: str = ""
    limite: int = 5000
    extra: dict = field(default_factory=dict)

    def where(self) -> tuple[str, list]:
        cond, params = [], []
        if self.desde:
            cond.append("fecha >= %s")
            params.append(self.desde)
        if self.hasta:
            cond.append("fecha <= %s")
            params.append(self.hasta)
        for col in ("turno", "linea", "operador"):
            v = getattr(self, col)
            if v:
                cond.append(f"upper({col}) = upper(%s)")
                params.append(v)
        if self.resultado == PENDIENTE:
            cond.append("resultado = ''")
        elif self.resultado:
            cond.append("resultado = %s")
            params.append(self.resultado)
        if self.texto.strip():
            like = f"%{self.texto.strip()}%"
            cond.append("(serie ILIKE %s OR dato_extra ILIKE %s OR comentario ILIKE %s)")
            params += [like, like, like]
        sql = (" WHERE " + " AND ".join(cond)) if cond else ""
        return sql, params


def conninfo(cfg: dict) -> dict:
    info = dict(
        host=cfg["host"],
        port=int(cfg.get("puerto") or 5432),
        dbname=cfg["base"],
        user=cfg["usuario"],
        connect_timeout=5,
        application_name=f"BorradosMAC {nombre_equipo()}"[:63],
    )
    if cfg.get("contrasena"):
        info["password"] = cfg["contrasena"]
    return info


class Database:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.conn: psycopg.Connection | None = None
        self.equipo = nombre_equipo()
        self.admin: dict | None = None  # None = modo técnico (sin sesión)
        self.tecnico = ""  # nombre que escribió el técnico

    @property
    def es_admin(self) -> bool:
        return self.admin is not None

    @property
    def persona(self) -> str:
        if self.admin:
            return self.admin["nombre"]
        return self.tecnico or self.equipo.split("@")[0]

    # ---------- conexión ----------
    def conectar(self) -> None:
        self.cerrar()
        self.conn = psycopg.connect(**conninfo(self.cfg), autocommit=True, row_factory=dict_row)

    def cerrar(self) -> None:
        if self.conn is not None:
            try:
                self.conn.close()
            except Exception:
                pass
        self.conn = None

    def _c(self) -> psycopg.Connection:
        if self.conn is None or self.conn.closed or self.conn.broken:
            self.conectar()
        return self.conn

    def _ejecutar(self, sql, params=None, fetch="all"):
        """Ejecuta con un reintento si la conexión se cayó (red de planta)."""
        for intento in (1, 2):
            try:
                with self._c().cursor() as cur:
                    cur.execute(sql, params)
                    if fetch == "all":
                        return cur.fetchall()
                    if fetch == "one":
                        return cur.fetchone()
                    return None
            except psycopg.OperationalError:
                self.cerrar()
                if intento == 2:
                    raise

    # ---------- esquema ----------
    def version_esquema(self) -> int:
        r = self._ejecutar(
            "SELECT to_regclass('public.registros') IS NOT NULL AS reg, "
            "to_regclass('public.esquema_version') IS NOT NULL AS ver", fetch="one")
        if not r["reg"]:
            return 0
        if not r["ver"]:
            return 1
        r = self._ejecutar("SELECT coalesce(max(version), 1) AS v FROM esquema_version", fetch="one")
        return int(r["v"])

    def esquema_existe(self) -> bool:
        return self.version_esquema() > 0

    def migrar(self) -> bool:
        """Crea o actualiza las tablas sin borrar datos. Devuelve True si cambió algo."""
        if self.version_esquema() >= VERSION_ESQUEMA:
            return False
        with self._c().transaction():
            # Si dos PCs abren al mismo tiempo, solo una migra
            self._ejecutar("SELECT pg_advisory_xact_lock(424242)", fetch=None)
            if self.version_esquema() >= VERSION_ESQUEMA:
                return False
            self._ejecutar(SCHEMA_SQL, fetch=None)
        return True

    crear_esquema = migrar

    # ---------- administradores ----------
    def hay_admins(self) -> bool:
        r = self._ejecutar("SELECT count(*) AS n FROM usuarios WHERE activo AND rol = 'admin'", fetch="one")
        return r["n"] > 0

    def iniciar_sesion(self, usuario: str, contrasena: str) -> dict | None:
        u = self._ejecutar("SELECT * FROM usuarios WHERE lower(usuario) = lower(%s)", [usuario.strip()], fetch="one")
        if not u or not u["activo"] or not verificar_contrasena(contrasena, u["hash"]):
            return None
        self._ejecutar("UPDATE usuarios SET ultimo_acceso = now() WHERE id = %s", [u["id"]], fetch=None)
        self.admin = u
        return u

    def cerrar_sesion(self) -> None:
        self.admin = None

    def _solo_admin(self):
        if self.es_admin:
            return
        raise SinPermiso("Solo un administrador puede hacer esto")

    def crear_usuario(self, usuario: str, nombre: str, contrasena: str, cambiar=False) -> int:
        self._solo_admin()
        usuario, nombre = usuario.strip(), nombre.strip()
        if not usuario:
            raise ValueError("Escribe el usuario (ej. juan)")
        if not nombre:
            raise ValueError("Escribe el nombre como aparecerá en 'Atendió'")
        if len(contrasena) < 6:
            raise ValueError("La contraseña debe tener al menos 6 caracteres")
        try:
            r = self._ejecutar(
                "INSERT INTO usuarios (usuario, nombre, rol, hash, cambiar_contrasena) "
                "VALUES (%s, %s, 'admin', %s, %s) RETURNING id",
                [usuario, nombre, hash_contrasena(contrasena), cambiar], fetch="one")
        except psycopg.errors.UniqueViolation:
            raise ValueError(f"Ya existe el usuario '{usuario}'")
        return r["id"]

    def nombres_atienden(self) -> list[str]:
        """Administradores activos y la lista del equipo, sin repetir."""
        try:
            activos = [r["nombre"] for r in self._ejecutar(
                "SELECT nombre FROM usuarios WHERE activo ORDER BY nombre")]
        except Exception:
            activos = []
        vistos, res = set(), []
        for n in activos + EQUIPO_ATENCION:
            if n.lower() not in vistos:
                vistos.add(n.lower())
                res.append(n)
        return res

    def asegurar_equipo(self) -> list[str]:
        """Da de alta como administrador a quien falte de EQUIPO_ATENCION.
        Usuario = nombre en minúsculas, contraseña = usuario + 123 (ej. landon / landon123).
        No toca a nadie que ya exista (ni su contraseña ni si está dado de baja).
        Se llama cada vez que abre la app; si ya están todos, no hace nada."""
        existentes = {r["u"] for r in self._ejecutar(
            "SELECT lower(usuario) AS u FROM usuarios UNION SELECT lower(nombre) FROM usuarios")}
        creados = []
        for nombre in EQUIPO_ATENCION:
            usuario = nombre.lower()
            if usuario in existentes:
                continue
            r = self._ejecutar(
                "INSERT INTO usuarios (usuario, nombre, rol, hash, cambiar_contrasena) "
                "VALUES (%s, %s, 'admin', %s, false) ON CONFLICT (lower(usuario)) DO NOTHING RETURNING id",
                [usuario, nombre, hash_contrasena(usuario + "123")], fetch="one")
            if r:
                creados.append(usuario)
        return creados

    def usuarios_activos(self) -> list[dict]:
        """Usuario y nombre de los administradores activos (para la pantalla de inicio)."""
        try:
            return self._ejecutar("SELECT usuario, nombre FROM usuarios WHERE activo ORDER BY nombre")
        except Exception:
            return []

    def listar_usuarios(self) -> list[dict]:
        self._solo_admin()
        return self._ejecutar("SELECT id, usuario, nombre, rol, activo, cambiar_contrasena, creado_en, "
                              "ultimo_acceso FROM usuarios ORDER BY activo DESC, nombre")

    def actualizar_usuario(self, uid: int, nombre: str, activo: bool) -> None:
        self._solo_admin()
        if not activo:
            if uid == self.admin["id"]:
                raise ValueError("No te puedes dar de baja a ti mismo")
            r = self._ejecutar("SELECT count(*) AS n FROM usuarios WHERE activo AND rol='admin' AND id <> %s",
                               [uid], fetch="one")
            if r["n"] == 0:
                raise ValueError("Debe quedar al menos un administrador activo")
        self._ejecutar("UPDATE usuarios SET nombre = %s, activo = %s WHERE id = %s",
                       [nombre.strip(), activo, uid], fetch=None)

    def restablecer_contrasena(self, uid: int, temporal: str) -> None:
        """El admin pone una contraseña temporal; el usuario la cambia al entrar."""
        self._solo_admin()
        if len(temporal) < 6:
            raise ValueError("La contraseña debe tener al menos 6 caracteres")
        self._ejecutar("UPDATE usuarios SET hash = %s, cambiar_contrasena = true WHERE id = %s",
                       [hash_contrasena(temporal), uid], fetch=None)

    def cambiar_mi_contrasena(self, nueva: str) -> None:
        self._solo_admin()
        if len(nueva) < 6:
            raise ValueError("La contraseña debe tener al menos 6 caracteres")
        self._ejecutar("UPDATE usuarios SET hash = %s, cambiar_contrasena = false WHERE id = %s",
                       [hash_contrasena(nueva), self.admin["id"]], fetch=None)
        self.admin["cambiar_contrasena"] = False

    # ---------- consultas ----------
    def buscar(self, f: Filtros) -> list[dict]:
        where, params = f.where()
        sql = f"SELECT * FROM registros{where} ORDER BY fecha DESC, id DESC LIMIT %s"
        return self._ejecutar(sql, params + [f.limite])

    def resumen(self, f: Filtros) -> dict:
        """Conteo por resultado con los mismos filtros, sin el de resultado."""
        f2 = Filtros(**{**f.__dict__, "resultado": ""})
        where, params = f2.where()
        filas = self._ejecutar(
            f"SELECT resultado, count(*) AS n FROM registros{where} GROUP BY resultado", params
        )
        res = {k: 0 for k in RESULTADOS + [PENDIENTE]}
        total = 0
        for r in filas:
            clave = clave_resultado(r["resultado"]) or PENDIENTE
            res[clave] = res.get(clave, 0) + r["n"]
            total += r["n"]
        res["TOTAL"] = total
        return res

    def contar_pendientes(self) -> int:
        return self._ejecutar("SELECT count(*) AS n FROM registros WHERE resultado = ''", fetch="one")["n"]

    def firma(self) -> tuple:
        """Huella barata para detectar cambios (respaldo del tiempo real)."""
        r = self._ejecutar(
            "SELECT count(*) AS n, max(actualizado_en) AS m, max(id) AS i FROM registros", fetch="one"
        )
        return (r["n"], r["m"], r["i"])

    def valores(self, columna: str, limite: int = 200) -> list[str]:
        """Valores usados en una columna, los más frecuentes primero."""
        if columna not in CAMPOS:
            raise ValueError(columna)
        filas = self._ejecutar(
            f"SELECT {columna} AS v, count(*) AS n FROM registros WHERE {columna} <> '' "
            f"GROUP BY {columna} ORDER BY n DESC, {columna} LIMIT %s",
            [limite],
        )
        return [r["v"] for r in filas]

    def historial_serie(self, serie: str) -> list[dict]:
        return self._ejecutar(
            "SELECT * FROM registros WHERE upper(serie) = upper(%s) ORDER BY fecha DESC, id DESC",
            [serie.strip()],
        )

    def obtener(self, rid: int) -> dict | None:
        return self._ejecutar("SELECT * FROM registros WHERE id = %s", [rid], fetch="one")

    # ---------- escritura ----------
    def _limpiar(self, datos: dict) -> dict:
        d = {}
        for c in CAMPOS:
            if c not in datos:
                continue
            v = datos[c]
            if c == "fecha":
                d[c] = v or dt.date.today()
                if d[c] > dt.date.today() + dt.timedelta(days=1):
                    raise ValueError(f"La fecha {d[c]:%d/%m/%Y} está en el futuro. Revisa el año.")
            else:
                d[c] = (v or "").strip()
        if "serie" in d:
            d["serie"] = d["serie"].upper()
        if not d.get("serie", "x"):
            raise ValueError("El número de serie es obligatorio")
        d["actualizado_por"] = f"{self.persona}@{HOST}"
        return d

    def insertar(self, datos: dict, crudo: bool = False) -> int:
        d = self._limpiar(datos)
        if crudo:
            pass  # importación del Excel: se guarda tal cual
        elif not self.es_admin:
            # El técnico solo reporta: queda pendiente para que lo atienda un admin
            d["resultado"] = ""
            d["atendio"] = ""
            if not d.get("operador"):
                raise ValueError("Escribe tu nombre")
        elif d.get("resultado"):
            d["atendio"] = d.get("atendio") or self.admin["nombre"]
            d["atendido_en"] = dt.datetime.now(dt.timezone.utc)
        else:
            d["atendio"] = ""  # pendiente: todavía nadie lo atendió
        cols = list(d)
        sql = (
            f"INSERT INTO registros ({', '.join(cols)}) VALUES "
            f"({', '.join(['%s'] * len(cols))}) RETURNING id"
        )
        return self._ejecutar(sql, [d[c] for c in cols], fetch="one")["id"]

    def insertar_varios(self, lista: list[dict], desde_consola: bool = False) -> int:
        """Importación del Excel. En la app solo la hace un admin."""
        if not desde_consola:
            self._solo_admin()
        n = 0
        with self._c().transaction():
            for datos in lista:
                self.insertar(datos, crudo=True)
                n += 1
        return n

    def actualizar(self, rid: int, datos: dict) -> None:
        self._solo_admin()
        d = self._limpiar(datos)
        if "resultado" in d:
            antes = self.obtener(rid)
            if d["resultado"] and not d.get("atendio", antes["atendio"] if antes else ""):
                d["atendio"] = self.admin["nombre"]
            if d["resultado"] and antes and not antes["resultado"]:
                d["atendido_en"] = dt.datetime.now(dt.timezone.utc)
            elif not d["resultado"]:
                d["atendido_en"] = None
                d["atendio"] = ""  # pendiente: todavía nadie lo atendió
        sets = ", ".join(f"{c} = %s" for c in d)
        self._ejecutar(f"UPDATE registros SET {sets} WHERE id = %s", [*d.values(), rid], fetch=None)

    def borrar(self, rid: int) -> None:
        self._solo_admin()
        # Se marca quién borró antes de borrar, para que el aviso lo diga
        with self._c().transaction():
            self._ejecutar(
                "UPDATE registros SET actualizado_por = %s WHERE id = %s", [f"{self.persona}@{HOST}", rid],
                fetch=None)
            self._ejecutar("DELETE FROM registros WHERE id = %s", [rid], fetch=None)


def clave_resultado(texto: str) -> str:
    """'STOP!!!' -> 'STOP', ' ok ' -> 'OK'. Vacío -> ''."""
    t = (texto or "").strip().upper()
    for r in RESULTADOS:
        if t.startswith(r):
            return r
    return t
