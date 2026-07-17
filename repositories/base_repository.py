import sqlite3
from contextlib import contextmanager
from database import db_manager

class BaseRepository:
    def __init__(self, manager: DatabaseConnectionManager = db_manager):
        self.manager = manager

    @contextmanager
    def transaccion_critica(self):
        """Abre un contexto transaccional con BEGIN IMMEDIATE para mitigar race conditions (Punto 3)."""
        conn = self.manager.obtener_conexion()
        cursor = conn.cursor()
        try:
            cursor.execute("BEGIN IMMEDIATE;")
            yield conn, cursor
            conn.commit()
        except sqlite3.Error as e:
            conn.rollback()
            raise e

    @contextmanager
    def transaccion_estandar(self):
        """Abre una transacción diferida (por defecto de SQLite) adecuada para actualizaciones masivas sin riesgo (Punto 3)."""
        conn = self.manager.obtener_conexion()
        cursor = conn.cursor()
        try:
            cursor.execute("BEGIN DEFERRED;")
            yield conn, cursor
            conn.commit()
        except sqlite3.Error as e:
            conn.rollback()
            raise e

    @contextmanager
    def consulta_lectura(self):
        """Contexto optimizado y limpio para consultas SELECT."""
        conn = self.manager.obtener_conexion()
        try:
            yield conn
        except sqlite3.Error as e:
            raise e
