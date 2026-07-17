import time
from datetime import datetime, timezone
from telegram import Bot, ChatInviteLink
from config import settings
from repositories.usuario_repository import usuario_repo
from repositories.auditoria_repository import auditoria_repo
from services.telegram_service import retry_telegram
from logger import logger

class InviteService:
    @staticmethod
    def validar_estado_suscripcion(usuario: dict) -> bool:
        if not usuario:
            return False
        if usuario["status"] != "activo":
            return False
        now = int(datetime.now(timezone.utc).timestamp())
        return usuario["fecha_expiracion"] > now

    @classmethod
    async def crear_enlace_invitacion(cls, bot: Bot, user_id: int) -> ChatInviteLink:
        usuario = usuario_repo.obtener_por_id(user_id)
        
        if not cls.validar_estado_suscripcion(usuario):
            auditoria_repo.registrar_accion(user_id, "LINK_GEN", "ERROR", 0, "Membresía inactiva.")
            raise ValueError("Tu suscripción no está activa o ya ha caducado.")

        now = int(datetime.now(timezone.utc).timestamp())
        limite_cooldown = now - settings.LINK_COOLDOWN_TIME
        limite_vida_reserva = now - settings.RESERVA_TIMEOUT_SEGUNDOS  # Expiración de reservas colgadas (60s)
        inicio_cronometro = time.time()

        # Paso 1: Intentamos transicionar del estado LIBRE (o restaurar RESERVADO viejo) -> RESERVADO (Puntos 4, 10)
        if not usuario_repo.intentar_reserva_estado(user_id, now, limite_cooldown, limite_vida_reserva):
            ultimo_enlace = usuario.get("ultimo_enlace_generado", 0) if usuario else 0
            tiempo_restante = settings.LINK_COOLDOWN_TIME - (now - ultimo_enlace)
            raise PermissionError(f"⏳ Cooldown activo o generación en curso. Espera {max(0, tiempo_restante)} segundos.")

        # Paso 2: Transición RESERVADO -> GENERANDO (Punto 10)
        usuario_repo.transicionar_estado(user_id, "RESERVADO", "GENERANDO")

        try:
            # Paso 3: Llamar de forma segura a Telegram recreando el callable
            enlace_tg = await retry_telegram(
                bot.create_chat_invite_link,
                chat_id=settings.CANAL_ID,
                expire_date=now + settings.LINK_EXPIRATION_TIME,
                member_limit=1
            )

            # Paso 4: Transición GENERANDO -> GENERADO tras éxito (Punto 10)
            usuario_repo.transicionar_estado(user_id, "GENERANDO", "GENERADO")
            
            duracion = int((time.time() - inicio_cronometro) * 1000)
            auditoria_repo.registrar_accion(
                user_id=user_id,
                accion="LINK_GENERADO",
                resultado="OK",
                duracion_ms=duracion,
                detalles=f"Enlace seguro generado: {enlace_tg.invite_link}"
            )
            return enlace_tg

        except Exception as e:
            # Mecanismo de Rollback: Revertimos asíncronamente el estado de vuelta a LIBRE
            logger.error(f"Fallo en API de Telegram. Liberando reserva del usuario {user_id}...")
            usuario_repo.liberar_reserva_con_rollback(user_id, restaurar_cooldown=True)
            
            duracion = int((time.time() - inicio_cronometro) * 1000)
            auditoria_repo.registrar_accion(
                user_id=user_id,
                accion="LINK_GENERADO",
                resultado="ERROR",
                duracion_ms=duracion,
                detalles=f"Excepción controlada en Telegram API: {str(e)}"
            )
            raise e

invite_service = InviteService()
