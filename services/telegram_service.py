import asyncio
from typing import Callable, Any
from telegram.error import RetryAfter, TelegramError
from logger import logger
from config import settings

async def retry_telegram(funcion_api: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """
    Ejecuta un método callable de la API de Telegram de manera segura contra Flood Control,
    recreando la invocación y los argumentos en cada intento (Punto 3).
    """
    intentos = 0
    while intentos < settings.MAX_API_RETRIES:
        try:
            # Recreamos la invocación asíncrona pasando los parámetros originales de manera segura
            return await funcion_api(*args, **kwargs)
        except RetryAfter as e:
            intentos += 1
            logger.warning(
                f"Rate Limit detectado (RetryAfter). Reintento {intentos}/{settings.MAX_API_RETRIES}. "
                f"Esperando {e.retry_after} segundos..."
            )
            await asyncio.sleep(e.retry_after)
        except TelegramError as te:
            logger.error(f"Error de API de Telegram durante operación: {te}")
            raise te
        except Exception as ex:
            logger.error(f"Error inesperado en llamada de Telegram: {ex}")
            raise ex
            
    raise TelegramError(f"Se excedió el número máximo de reintentos ({settings.MAX_API_RETRIES}) de la API de Telegram.")
