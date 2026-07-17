import sqlite3
import os
import threading
from typing import Dict, Any
from config import settings
from logger import logger

class DatabaseConnectionManager:
    """Administra conexiones persistentes por hilo, inicialización de WAL única y migraciones secuenciales."""
    def __init__(self, db_path: str = settings.DB_NAME):
        self.db_path = db_path
        self._local = threading.local()
        self._inicializar_motor()

    def obtener_conexion(self) -> sqlite3.Connection:
        """Retorna (o crea) una conexión persistente asignada al hilo actual para mitigar el overhead (Punto 1)."""
        if not hasattr(self._local, "conexion"):
            conn = sqlite3.connect(self.db_path, timeout=10.0)
            conn.row_factory = sqlite3.Row
            
            # Pragmas ligeros de conexión regular (Punto 2)
            cursor = conn.cursor()
            cursor.execute("PRAGMA foreign_keys = ON;")
            cursor.execute("PRAGMA busy_timeout = 10000;")
            
            self._local.conexion = conn
        return self._local.conexion

    def cerrar_conexion_hilo(self):
        """Libera la conexión del hilo si este finaliza."""
        if hasattr(self._local, "conexion"):
            try:
                self._local.conexion.close()
            except Exception:
                pass
            delattr(self._local, "conexion")

    def _inicializar_motor(self):
        """Ejecuta optimizaciones pesadas y esquemas una única vez al levantar el proceso (Punto 2)."""
        try:
            # Abrimos una conexión temporal solo para la inicialización
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # WAL se ejecuta ÚNICAMENTE una vez aquí (Punto 2)
            cursor.execute("PRAGMA journal_mode=WAL;")
            
            # Leer versión de esquema para migraciones secuenciales (Punto 9)
            cursor.execute("PRAGMA user_version;")
            version_actual = cursor.fetchone()[0]

            self._ejecutar_migraciones_secuenciales(cursor, version_actual)
            
            conn.commit()
            conn.close()
        except sqlite3.Error as e:
            logger.critical(f"Fallo catastrófico al inicializar SQLite: {e}")
            raise

    def _ejecutar_migraciones_secuenciales(self, cursor: sqlite3.Cursor, version_actual: int):
        """
        Sistema de migraciones escalable paso a paso (Punto 9).
        Cada versión intermedia se ejecuta secuencialmente sobre la anterior de forma limpia.
        """
        # Definición estructurada de scripts de migración (DDL)
        migraciones = {
            1: [
                # v1: Estructura básica de producción
                """
                CREATE TABLE IF NOT EXISTS usuarios (
                    user_id INTEGER PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    status TEXT DEFAULT 'inactivo' CHECK (status IN ('activo', 'inactivo')),
                    permiso_level INTEGER DEFAULT 0 CHECK (permiso_level BETWEEN 0 AND 3),
                    fecha_registro INTEGER,
                    fecha_expiracion INTEGER,
                    prueba_usada INTEGER DEFAULT 0 CHECK (prueba_usada IN (0, 1)),
                    ultimo_enlace_generado INTEGER DEFAULT 0,
                    estado_reserva TEXT DEFAULT 'LIBRE' CHECK (estado_reserva IN ('LIBRE', 'RESERVADO', 'GENERANDO', 'GENERADO', 'EXPIRADO')),
                    recordatorio_24h_enviado INTEGER DEFAULT 0 CHECK (recordatorio_24h_enviado IN (0, 1)),
                    baneado INTEGER DEFAULT 0 CHECK (baneado IN (0, 1))
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS historial (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER,
                    accion TEXT,
                    resultado TEXT CHECK (resultado IN ('OK', 'ERROR', 'PENDIENTE')),
                    duracion_ms INTEGER DEFAULT 0,
                    bot_version TEXT,
                    detalles TEXT,
                    timestamp INTEGER,
                    FOREIGN KEY(user_id) REFERENCES usuarios(user_id)
                );
                """,
                """
                CREATE TABLE IF NOT EXISTS lista_negra (
                    user_id INTEGER PRIMARY KEY,
                    razon TEXT,
                    timestamp INTEGER
                );
                """,
                # Índices iniciales optimizados
                "CREATE INDEX IF NOT EXISTS idx_usuarios_status_exp ON usuarios(status, fecha_expiracion);",
                "CREATE INDEX IF NOT EXISTS idx_usuarios_reserva ON usuarios(user_id, estado_reserva);"
            ],
            2: [
                # v2: Nuevas restricciones UNIQUE, marcas de tiempo para recuperación de bloqueos e índices especializados (Puntos 4, 5 y 7)
                "ALTER TABLE usuarios ADD COLUMN reserva_timestamp INTEGER DEFAULT 0;",
                "CREATE UNIQUE INDEX IF NOT EXISTS idx_usuarios_username ON usuarios(username) WHERE username IS NOT NULL;",
                "CREATE INDEX IF NOT EXISTS idx_recordatorio ON usuarios(recordatorio_24h_enviado, fecha_expiracion);",
                "CREATE INDEX IF NOT EXISTS idx_baneado ON usuarios(baneado);"
            ]
        }

        pasos_ejecutados = False
        for version, sentencias in sorted(migraciones.items()):
            if version_actual < version:
                logger.info(f"Aplicando migración del esquema hacia la v{version}...")
                for sentencia in sentencias:
                    try:
                        cursor.execute(sentencia)
                    except sqlite3.OperationalError as oe:
                        # Controlar errores si alguna columna ya existe por configuraciones manuales previas
                        if "duplicate column name" not in str(oe).lower():
                            raise oe
                version_actual = version
                cursor.execute(f"PRAGMA user_version = {version_actual};")
                pasos_ejecutados = True

        if pasos_ejecutados:
            logger.info(f"Base de datos actualizada con éxito a la versión de esquema v{version_actual}.")

    def obtener_estado_wal(self) -> dict:
        db_size = os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0
        wal_path = f"{self.db_path}-wal"
        wal_size = os.path.getsize(wal_path) if os.path.exists(wal_path) else 0
        return {
            "db_size_kb": round(db_size / 1024, 2),
            "wal_size_kb": round(wal_size / 1024, 2)
        }

    def obtener_espacio_disco(self) -> str:
        import shutil
        total, used, free = shutil.disk_usage("/")
        return f"{free // (2**20)} MB libres de {total // (2**20)} MB"

db_manager = DatabaseConnectionManager()
