import time
from collections import defaultdict
from telegram import Update
from telegram.ext import ContextTypes
from config import PERM_USER, PERM_MOD, PERM_ADMIN, PERM_SUPERADMIN, SUPERADMIN_ID
from database import db
from logger import logger

# Caché en memoria para control de spam (Punto 10)
# Guarda los timestamps de los últimos comandos ejecutados por cada usuario
# Formato: {user_id: [timestamp1, timestamp2, ...]}
_historial_comandos = defaultdict(list)

# Umbral de antispam: máximo 5 comandos cada 10 segundos
ANTISPAM_MAX_COMANDOS = 5
ANTISPAM_VENTANA_TIEMPO = 10 

def verificar_antispam(user_id: int) -> bool:
    """
    Verifica si el usuario está abusando de los comandos (Spam Prevention).
    Retorna True si la acción está permitida, False si debe ser bloqueada.
    """
    if user_id == SUPERADMIN_ID:
        return True # El Superadmin está exento de limitaciones de uso local

    now = time.time()
    historial = _historial_comandos[user_id]
    
    # Filtrar marcas de tiempo fuera de la ventana de monitoreo
    historial = [t for t in historial if now - t < ANTISPAM_VENTANA_TIEMPO]
    _historial_comandos[user_id] = historial

    if len(historial) >= ANTISPAM_MAX_COMANDOS:
        logger.warning(f"Spam detectado para el usuario {user_id}. Petición bloqueada.")
        return False

    # Registrar el comando actual
    _historial_comandos[user_id].append(now)
    return True


def obtener_nivel_permiso(user_id: int) -> int:
    """Retorna el nivel de privilegios del usuario desde la base de datos."""
    if user_id == SUPERADMIN_ID:
        return PERM_SUPERADMIN
        
    usuario = db.obtener_usuario(user_id)
    if not usuario:
        return PERM_USER
        
    return usuario.get("permiso_level", PERM_USER)


def requiere_permiso(nivel_requerido: int):
    """Decorador para restringir comandos según nivel de staff y antispam."""
    def decorador(func):
        async def envoltura(update: Update, context: ContextTypes.DEFAULT_TYPE, *args, **kwargs):
            if not update.effective_user:
                return

            user_id = update.effective_user.id

            # 1. Aplicar control de spam primero (Punto 10)
            if not verificar_antispam(user_id):
                await update.message.reply_text(
                    "⚠️ Has enviado demasiados comandos en poco tiempo. Por favor, espera unos segundos."
                )
                return

            # 2. Comprobar si el usuario está en la lista negra
            if db.es_baneado(user_id):
                await update.message.reply_text("🚫 Tu cuenta ha sido bloqueada de este sistema.")
                return

            # 3. Comprobar jerarquía de permisos (Punto 8 del diseño)
            nivel_actual = obtener_nivel_permiso(user_id)
            if nivel_actual < nivel_requerido:
                await update.message.reply_text("⛔ No tienes permisos suficientes para ejecutar este comando.")
                return

            return await func(update, context, *args, **kwargs)
        return envoltura
    return decorador


async def verificar_permisos_canal(bot, chat_id: str) -> bool:
    """
    Verifica si el bot es administrador en el canal objetivo y tiene 
    el permiso necesario para generar enlaces de invitación (Punto 9).
    """
    try:
        miembro = await bot.get_chat_member(chat_id=chat_id, user_id=bot.id)
        # Comprobar si es administrador o creador y tiene permiso para invitar usuarios
        if miembro.status in ["administrator", "creator"]:
            if miembro.can_invite_users:
                logger.info("Permisos en el canal verificados con éxito.")
                return True
            else:
                logger.error("El bot es administrador en el canal pero NO tiene permiso para invitar usuarios.")
                return False
        else:
            logger.error("El bot no es administrador en el canal objetivo.")
            return False
    except Exception as e:
        logger.error(f"Error al verificar los permisos del bot en el canal {chat_id}: {e}")
        return False
