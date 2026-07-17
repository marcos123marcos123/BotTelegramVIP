import os
from typing import Optional

class Settings:
    # 1. Intentar cargar desde variables de entorno (usualmente inyectadas por Docker o .env)
    TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    CANAL_ID: str = os.getenv("TELEGRAM_CANAL_ID", "-1002434522927")
    DB_NAME: str = os.getenv("DATABASE_NAME", "bot_gestion.db")

    # Tiempos y Ventanas (En segundos)
    LINK_EXPIRATION_TIME: int = int(os.getenv("LINK_EXPIRATION_TIME", 15 * 60))
    LINK_COOLDOWN_TIME: int = int(os.getenv("LINK_COOLDOWN_TIME", 5 * 60))
    CHECK_INTERVAL: int = int(os.getenv("CHECK_INTERVAL", 3600))
    PRUEBA_GRATUITA_DIAS: int = int(os.getenv("PRUEBA_GRATUITA_DIAS", 7))
    VENTANA_ALERTA_RECORDATORIO: int = int(os.getenv("VENTANA_ALERTA_RECORDATORIO", 3600))
    
    # Límite de vida para reservas colgadas en tránsito (Punto 4)
    RESERVA_TIMEOUT_SEGUNDOS: int = 60

    # Reintentos de API
    MAX_API_RETRIES: int = int(os.getenv("MAX_API_RETRIES", 3))

    # Jerarquía de Staff
    PERM_USER: int = 0
    PERM_MOD: int = 1
    PERM_ADMIN: int = 2
    PERM_SUPERADMIN: int = 3
    SUPERADMIN_ID: int = int(os.getenv("SUPERADMIN_ID", 123456789))

    # Logs
    LOG_FILE: str = "bot_sistema.log"
    LOG_MAX_BYTES: int = 10 * 1024 * 1024  # 10 MB
    LOG_BACKUP_COUNT: int = 5

    # Versión de Software y Base de Datos (Punto 6)
    VERSION: str = "3.0.0-enterprise"
    SCHEMA_VERSION: int = 2  # Incrementado para forzar migraciones con nuevas restricciones

    def __init__(self):
        # Validación defensiva en tiempo de carga (Punto 8)
        if not self.TOKEN:
            raise ValueError(
                "❌ ERROR CRÍTICO: La variable de entorno TELEGRAM_BOT_TOKEN no está configurada.\n"
                "Por favor, cree un archivo .env o declare la variable antes de ejecutar."
            )

settings = Settings()
