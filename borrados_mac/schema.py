"""Esquema de la base de datos (PostgreSQL).

El mismo SQL está en sql/crear_tablas.sql. La app lo aplica sola al abrir cuando
la base tiene una versión anterior (ver VERSION_ESQUEMA), sin borrar datos.
"""

# Súbelo cada vez que cambie SCHEMA_SQL; la app migra sola las bases viejas.
VERSION_ESQUEMA = 3

SCHEMA_SQL = """\
-- Registro de borrados de MAC / HDCP
-- Se puede ejecutar varias veces sin perder datos.

CREATE TABLE IF NOT EXISTS registros (
    id              BIGSERIAL   PRIMARY KEY,
    serie           TEXT        NOT NULL,
    dato_extra      TEXT        NOT NULL DEFAULT '',
    linea           TEXT        NOT NULL DEFAULT '',
    tarea           TEXT        NOT NULL DEFAULT '',
    fecha           DATE        NOT NULL DEFAULT CURRENT_DATE,
    turno           TEXT        NOT NULL DEFAULT '',
    operador        TEXT        NOT NULL DEFAULT '',
    resultado       TEXT        NOT NULL DEFAULT '',
    atendio         TEXT        NOT NULL DEFAULT '',
    comentario      TEXT        NOT NULL DEFAULT '',
    creado_en       TIMESTAMPTZ NOT NULL DEFAULT now(),
    actualizado_en  TIMESTAMPTZ NOT NULL DEFAULT now(),
    actualizado_por TEXT        NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS registros_fecha_idx ON registros (fecha DESC, id DESC);
CREATE INDEX IF NOT EXISTS registros_serie_idx ON registros (upper(serie));

-- Guarda la hora de la ultima modificacion
CREATE OR REPLACE FUNCTION registros_tocar() RETURNS trigger AS $$
BEGIN
    NEW.actualizado_en := now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Avisa a todas las PCs conectadas (tiempo real con LISTEN/NOTIFY)
CREATE OR REPLACE FUNCTION registros_avisar() RETURNS trigger AS $$
DECLARE
    r registros;
BEGIN
    IF TG_OP = 'DELETE' THEN r := OLD; ELSE r := NEW; END IF;
    PERFORM pg_notify(
        'registros_cambio',
        json_build_object('op', TG_OP, 'id', r.id, 'serie', r.serie,
                          'por', r.actualizado_por)::text
    );
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS registros_tocar_trg ON registros;
CREATE TRIGGER registros_tocar_trg
    BEFORE UPDATE ON registros
    FOR EACH ROW EXECUTE FUNCTION registros_tocar();

DROP TRIGGER IF EXISTS registros_avisar_trg ON registros;
CREATE TRIGGER registros_avisar_trg
    AFTER INSERT OR UPDATE OR DELETE ON registros
    FOR EACH ROW EXECUTE FUNCTION registros_avisar();

-- ---------- Version 2: administradores y quien atiende ----------
ALTER TABLE registros ADD COLUMN IF NOT EXISTS atendido_en TIMESTAMPTZ;

-- Solo los administradores tienen usuario. Los tecnicos no inician sesion.
CREATE TABLE IF NOT EXISTS usuarios (
    id                 SERIAL      PRIMARY KEY,
    usuario            TEXT        NOT NULL,
    nombre             TEXT        NOT NULL,
    rol                TEXT        NOT NULL DEFAULT 'admin',
    hash               TEXT        NOT NULL,
    activo             BOOLEAN     NOT NULL DEFAULT true,
    cambiar_contrasena BOOLEAN     NOT NULL DEFAULT false,
    creado_en          TIMESTAMPTZ NOT NULL DEFAULT now(),
    ultimo_acceso      TIMESTAMPTZ
);
CREATE UNIQUE INDEX IF NOT EXISTS usuarios_usuario_idx ON usuarios (lower(usuario));

-- ---------- Version 3: actualizaciones automaticas de la app ----------
-- El admin publica el .exe nuevo (zip) y las PCs lo descargan de aqui al abrir.
CREATE TABLE IF NOT EXISTS app_versiones (
    version        TEXT        PRIMARY KEY,
    notas          TEXT        NOT NULL DEFAULT '',
    tamano         BIGINT      NOT NULL,
    sha256         TEXT        NOT NULL,
    partes         INTEGER     NOT NULL,
    lista          BOOLEAN     NOT NULL DEFAULT false,
    publicado_por  TEXT        NOT NULL DEFAULT '',
    publicado_en   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS app_versiones_partes (
    version  TEXT    NOT NULL REFERENCES app_versiones(version) ON DELETE CASCADE,
    n        INTEGER NOT NULL,
    datos    BYTEA   NOT NULL,
    PRIMARY KEY (version, n)
);

-- Version del esquema (la app la revisa al abrir)
CREATE TABLE IF NOT EXISTS esquema_version (version INTEGER NOT NULL);
DELETE FROM esquema_version;
INSERT INTO esquema_version VALUES (3);
"""

if __name__ == "__main__":
    print(SCHEMA_SQL)
