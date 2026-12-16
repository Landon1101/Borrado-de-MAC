-- Solo para instalacion nativa de PostgreSQL (con Docker no hace falta).
-- Ejecutar como postgres:  psql -U postgres -f 00_usuario.sql
-- Cambia la contrasena antes de ejecutarlo.
CREATE ROLE borrados_app LOGIN PASSWORD 'CAMBIA_ESTA_CONTRASENA';
CREATE DATABASE borrados_mac OWNER borrados_app ENCODING 'UTF8' TEMPLATE template0;
