import sqlite3
from typing import Optional, Dict, Any, List
from repositories.base_repository import BaseRepository
from config import settings

class UsuarioRepository(BaseRepository):
    def obtener_por_id(self, user_id: int) -> Optional[Dict[str, Any]]:
        with self.consulta_lectura() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM usuarios WHERE user_id = ?", (user_id,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def registrar_u_actualizar(self, user_id: int, username: str, first_name: str):
        with self.transaccion_critica() as (conn, cursor):
            cursor.execute("""
                INSERT INTO usuarios (user_id, username, first_name, fecha_registro, fecha_expiracion)
                VALUES (?, ?, ?, ?, 0)
                ON CONFLICT(user_id) DO UPDATE SET
                    username = excluded.username,
                    first_name = excluded.first_name;
            """, (user_id, username, first_name, int(datetime.now(timezone.utc).timestamp())))

    def intentar_reserva_estado(self, user_id: int, now: int, limite_cooldown: int, limite_vida_reserva: int) -> bool:
        """
        Transición de Estado Segura contra Caídas (Punto 4, 10).
        - Intenta reservar si el estado es 'LIBRE' o 'EXPIRADO' y ya expiró el cooldown.
        - De manera alternativa, rescata reservas huérfanas en estado 'RESERVADO' o 'GENERANDO' 
          que tengan más de 60 segundos colgadas debido a un crash del proceso.
        """
        with self.transaccion_critica() as (conn, cursor):
            cursor.execute("""
                UPDATE usuarios 
                SET estado_reserva = 'RESERVADO',
                    reserva_timestamp = ?,
                    ultimo_enlace_generado = ?
                WHERE user_id = ? 
                AND (
                    (estado_reserva IN ('LIBRE', 'EXPIRADO') AND ultimo_enlace_generado <= ?)
                    OR
                    (estado_reserva IN ('RESERVADO', 'GENERANDO') AND reserva_timestamp <= ?)
                )
            """, (now, now, user_id, limite_cooldown, limite_vida_reserva))
            return cursor.rowcount == 1

    def transicionar_estado(self, user_id: int, estado_origen: str, nuevo_estado: str) -> bool:
        """Asegura transiciones secuenciales estrictas de nuestra máquina de estados (Punto 10)."""
        with self.transaccion_critica() as (conn, cursor):
            cursor.execute("""
                UPDATE usuarios 
                SET estado_reserva = ?
                WHERE user_id = ? AND estado_reserva = ?
            """, (nuevo_estado, user_id, estado_origen))
            return cursor.rowcount == 1

    def liberar_reserva_con_rollback(self, user_id: int, restaurar_cooldown: bool = False):
        """Mecanismo de rollback en caso de excepciones de red de Telegram."""
        with self.transaccion_critica() as (conn, cursor):
            if restaurar_cooldown:
                cursor.execute("""
                    UPDATE usuarios 
                    SET estado_reserva = 'LIBRE',
                        ultimo_enlace_generado = 0,
                        reserva_timestamp = 0
                    WHERE user_id = ?
                """, (user_id,))
            else:
                cursor.execute("""
                    UPDATE usuarios 
                    SET estado_reserva = 'LIBRE',
                        reserva_timestamp = 0
                    WHERE user_id = ?
                """, (user_id,))

    def obtener_expirados(self, timestamp: int) -> List[int]:
        with self.consulta_lectura() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT user_id FROM usuarios 
                WHERE status = 'activo' AND fecha_expiracion <= ?
            """, (timestamp,))
            return [row["user_id"] for row in cursor.fetchall()]

    def obtener_usuarios_para_recordatorio(self, inicio: int, fin: int) -> List[int]:
        with self.consulta_lectura() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT user_id FROM usuarios 
                WHERE status = 'activo' AND recordatorio_24h_enviado = 0 
                AND fecha_expiracion >= ? AND fecha_expiracion < ?
            """, (inicio, fin))
            return [row["user_id"] for row in cursor.fetchall()]

    def marcar_recordatorio_enviado_lote(self, user_ids: List[int]):
        if not user_ids: return
        # Operación simple sin riesgo de carrera de concurrencia: Usamos transaccion_estandar (Punto 3)
        with self.transaccion_estandar() as (conn, cursor):
            cursor.execute(f"""
                UPDATE usuarios 
                SET recordatorio_24h_enviado = 1 
                WHERE user_id IN ({','.join(['?']*len(user_ids))})
            """, user_ids)

    def actualizar_status_lote(self, user_ids: List[int], nuevo_status: str):
        if not user_ids: return
        with self.transaccion_estandar() as (conn, cursor):
            cursor.execute(f"""
                UPDATE usuarios 
                SET status = ? 
                WHERE user_id IN ({','.join(['?']*len(user_ids))})
            """, [nuevo_status] + user_ids)

    def obtener_total_usuarios_activos(self) -> int:
        with self.consulta_lectura() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM usuarios WHERE status = 'activo'")
            return cursor.fetchone()[0]

    def obtener_total_usuarios(self) -> int:
        with self.consulta_lectura() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM usuarios")
            return cursor.fetchone()[0]

usuario_repo = UsuarioRepository()
