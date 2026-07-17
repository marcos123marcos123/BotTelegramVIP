import logging
from logging.handlers import RotatingFileHandler
import sys
from config import settings

# Configuración del formato
formatter = logging.Formatter(
    fmt="%(asctime)s - [%(levelname)s] - %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

# Handler para Consola (stdout)
stdout_handler = logging.StreamHandler(sys.stdout)
stdout_handler.setFormatter(formatter)

# Handler Rotativo para Archivo
file_handler = RotatingFileHandler(
    filename=settings.LOG_FILE,
    maxBytes=settings.LOG_MAX_BYTES,
    backupCount=settings.LOG_BACKUP_COUNT,
    encoding="utf-8"
)
file_handler.setFormatter(formatter)

# Logger Raíz
logger = logging.getLogger("SoporteVIPBot")
logger.setLevel(logging.INFO)
logger.addHandler(stdout_handler)
logger.addHandler(file_handler)
