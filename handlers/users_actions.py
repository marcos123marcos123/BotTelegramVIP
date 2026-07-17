from datetime import datetime, timezone
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from config import settings
from repositories.usuario_repository import usuario_repo
from services.invite_service import invite_service
from security import requiere_permiso
from logger import logger

async def _responder(update: Update, texto: str, reply_markup=None):
    if update.effective_message:
        await update.effective_message.reply_text(texto, parse_mode="Markdown", reply_markup=reply_markup)

def format_utc_timestamp(ts: int) -> str:
    if ts <= 0: return "Sin vencimiento"
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')

@requiere_permiso(settings.PERM_USER)
async def iniciar_prueba(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    usuario = usuario_repo.obtener_por_id(user_id)

    if not usuario:
        usuario_repo.registrar_u_actualizar(user_id, update.effective_user.username, update.effective_user.first_name)
        usuario = usuario_repo.obtener_por_id(user_id)

    if usuario["prueba_usada"] == 1:
        await _responder(update, "❌ Ya has disfrutado del periodo de prueba gratuita.")
        return

    now = int(datetime.now(timezone.utc).timestamp())
    nueva_expiracion = now + (settings.PRUEBA_GRATUITA_DIAS * 24 * 3600)

    try:
        with usuario_repo.transaccion_inmediata() as (conn, cursor):
            cursor.execute("""
                UPDATE usuarios 
                SET status = 'activo', 
                    fecha_expiracion = ?, 
                    prueba_usada = 1 
                WHERE user_id = ?
            """, (nueva_expiracion, user_id))
        
        await _responder(update, f"🎉 ¡Periodo de prueba de {settings.PRUEBA_GRATUITA_DIAS} días activado!\n\nVence el: `{format_utc_timestamp(nueva_expiracion)}`.")
    except Exception as e:
        logger.error(f"Error al otorgar prueba al usuario {user_id}: {e}")
        await _responder(update, "⚠️ Ocurrió un error al activar tu prueba.")


@requiere_permiso(settings.PERM_USER)
async def consultar_estado(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    usuario = usuario_repo.obtener_por_id(user_id)
    now = int(datetime.now(timezone.utc).timestamp())

    if not usuario or not invite_service.validar_estado_suscripcion(usuario):
        await _responder(update, "🎫 *Estado:* `Inactivo / Vencido`\n\nNo posees una membresía activa en este momento.")
        return

    tiempo_restante = usuario["fecha_expiracion"] - now
    dias = tiempo_restante // (24 * 3600)
    horas = (tiempo_restante % (24 * 3600)) // 3600

    await _responder(update, 
        f"✅ *Tu membresía está activa*\n\n"
        f"• *Vence:* `{format_utc_timestamp(usuario['fecha_expiracion'])}`\n"
        f"• *Tiempo restante:* `{dias}` días y `{horas}` horas."
    )


@requiere_permiso(settings.PERM_USER)
async def solicitar_enlace(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    try:
        enlace_tg = await invite_service.crear_enlace_invitacion(context.bot, user_id)
        
        markup = InlineKeyboardMarkup([[InlineKeyboardButton("Entrar al Canal VIP", url=enlace_tg.invite_link)]])
        await _responder(update, "🔗 *Tu enlace exclusivo de un solo uso ha sido generado:*", reply_markup=markup)
        
    except ValueError as ve:
        await _responder(update, f"❌ {str(ve)}")
    except PermissionError as pe:
        await _responder(update, f"{str(pe)}")
    except Exception as e:
        logger.error(f"Error en handler de solicitud de link para {user_id}: {e}")
        await _responder(update, "⚠️ No pudimos procesar tu enlace en este momento. Inténtalo más tarde.")
