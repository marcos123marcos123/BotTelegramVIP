import sqlite3
from repositories.base_repository import BaseRepository

class BlacklistRepository(BaseRepository):
    def es_baneado(self, user_id: int) -> bool:
        with self.consulta_lectura() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM lista_negra WHERE user_id = ?", (user_id,))
            return cursor.fetchone() is not None

blacklist_repo = BlacklistRepository()
