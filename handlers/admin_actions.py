import time
from telegram import Update
from telegram.ext import ContextTypes
from config import settings
from database import db_manager
from repositories.usuario_repository import usuario_repo
from services.telegram_service import retry_telegram
from security import requiere_permiso
from logger import logger

UPTIME_INICIO = time.time()

@requiere_permiso(settings.PERM_ADMIN)
async def health_check(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Diagnóstico clínico avanzado de telemetría, latencia de base de datos y tamaño WAL (Punto 8)."""
    user_id = update.effective_user.id
    logger.info(f"Admin {user_id} solicitó diagnóstico del sistema.")

    espera_msg = await update.effective_message.reply_text("⚡ _Recopilando datos clínicos de infraestructura..._")

    # 1. Ping de Latencia de Red con Telegram API
    api_inicio = time.time()
    bot_info = await retry_telegram(context.bot.get_me)
    api_latencia = int((time.time() - api_inicio) * 1000)

    # 2. Diagnóstico de Rendimiento SQLite (Punto 8)
    db_inicio = time.time()
    try:
        total_usuarios = usuario_repo.obtener_total_usuarios()
        activos = usuario_repo.obtener_total_usuarios_activos()
        db_latencia = round((time.time() - db_inicio) * 1000, 2)
        db_salud = "🟢 Operacional"
    except Exception as e:
        db_salud = f"🔴 Fallo: {e}"
        total_usuarios = activos = 0
        db_latencia = 999.9

    # 3. Métricas de almacenamiento del motor WAL y Base de Datos (Punto 8)
    info_disco = db_manager.obtener_estado_wal()
    espacio_libre = db_manager.obtener_espacio_disco()

    # 4. Estado de Tareas en Cola (Scheduler)
    jobs_activos = context.application.job_queue.jobs()
    job_names = [j.name for j in jobs_activos if j.name]
    jobs_salud = f"🟢 Activo ({len(job_names)} en ejecución)" if jobs_activos else "🟡 Inactivo"

    # 5. Uptime General
    uptime_segundos = int(time.time() - UPTIME_INICIO)
    dias = uptime_segundos // (24 * 3600)
    horas = (uptime_segundos % (24 * 3600)) // 3600
    minutos = (uptime_segundos % 3600) // 60

    reporte = (
        f"🤖 *MÉTRICAS CLÍNICAS DE SISTEMA VIP* (v{settings.VERSION})\n"
        f"───────────────────────────\n"
        f"⏱️ *Uptime del Bot:* `{dias}d {horas}h {minutos}m`\n"
        f"📡 *Latencia Red Telegram:* `{api_latencia} ms` (ID: `{bot_info.id}`)\n"
        f"🗄️ *Tiempo de Respuesta SQLite:* `{db_latencia} ms`\n\n"
        f"📊 *Estructura de Almacenamiento (SQLite WAL):*\n"
        f"  • *Estado general:* `{db_salud}`\n"
        f"  • *Tamaño Base de Datos:* `{info_disco['db_size_kb']} KB`\n"
        f"  • *Tamaño Archivo WAL:* `{info_disco['wal_size_kb']} KB`\n"
        f"  • *Espacio libre en Servidor:* `{espacio_libre}`\n\n"
        f"👥 *Registros de Suscripción:* \n"
        f"  • *Usuarios Totales:* `{total_usuarios}`\n"
        f"  • *Membresías Activas:* `{activos}`\n\n"
        f"⏰ *Estado del Planificador (Scheduler):*\n"
        f"  • *Salud:* `{jobs_salud}`\n"
        f"  • *Tareas en Curso:* `{', '.join(job_names) if job_names else 'Ninguna'}`\n"
        f"───────────────────────────"
    )

    await espera_msg.edit_text(reporte, parse_mode="Markdown")
