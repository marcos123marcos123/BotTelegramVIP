from datetime import time, timezone
from telegram.ext import Application
from jobs import verificar_expiraciones_job, recordatorios_vencimiento_job
from config import settings
from logger import logger

def registrar_jobs(application: Application) -> None:
    """Registra las tareas recurrentes del sistema en el JobQueue (Punto 7)."""
    job_queue = application.job_queue
    if not job_queue:
        logger.error("La instancia de JobQueue no se encuentra disponible.")
        return

    # Job masivo de expiración automática
    job_queue.run_repeating(
        callback=verificar_expiraciones_job,
        interval=settings.CHECK_INTERVAL,
        first=15,
        name="verificar_expiraciones"
    )

    # Job diario de recordatorios para renovación
    job_queue.run_daily(
        callback=recordatorios_vencimiento_job,
        time=time(hour=9, minute=0, second=0, tzinfo=timezone.utc),
        name="recordatorios_24h"
    )

    logger.info("Scheduler de tareas inicializado correctamente.")
