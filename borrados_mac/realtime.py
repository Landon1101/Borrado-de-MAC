"""Tiempo real: escucha los avisos de PostgreSQL (LISTEN/NOTIFY).

Corre en un hilo aparte con su propia conexión. Cuando otra PC agrega, cambia
o borra un registro, el trigger de la base manda un aviso y aquí se emite la
señal `cambio`. Si se cae la red, reintenta solo cada pocos segundos.
"""
from __future__ import annotations

import json
import time

import psycopg
from PySide6.QtCore import QThread, Signal

from .db import CANAL, conninfo


class Escucha(QThread):
    cambio = Signal(dict)
    estado = Signal(bool)  # True = conectado en tiempo real

    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self._parar = False

    def parar(self) -> None:
        self._parar = True
        self.wait(3000)

    def run(self) -> None:
        conectado = None
        while not self._parar:
            try:
                with psycopg.connect(**conninfo(self.cfg), autocommit=True) as conn:
                    conn.execute(f"LISTEN {CANAL}")
                    if conectado is not True:
                        conectado = True
                        self.estado.emit(True)
                    ultimo_ping = time.monotonic()
                    while not self._parar:
                        for n in conn.notifies(timeout=1.0):
                            try:
                                datos = json.loads(n.payload)
                            except ValueError:
                                datos = {}
                            self.cambio.emit(datos)
                        # Ping cada 30 s para detectar si se cayó la red
                        if time.monotonic() - ultimo_ping > 30:
                            conn.execute("SELECT 1")
                            ultimo_ping = time.monotonic()
            except Exception:
                if conectado is not False:
                    conectado = False
                    self.estado.emit(False)
                for _ in range(30):  # espera 3 s, pero responde rápido a parar()
                    if self._parar:
                        return
                    time.sleep(0.1)
