import sys
from telegram.ext import ApplicationBuilder, CommandHandler
from config import settings
from logger import logger
from scheduler import registrar_jobs
from handlers.users_actions import iniciar_prueba, consultar_estado, solicitar_enlace
from handlers.admin_actions import health_check

def main() -> None:
    logger.info(f"=== Iniciando Bot VIP en Producción (v{settings.VERSION}) ===")
    
    try:
        # Instanciación y construcción de la API de Telegram
        application = ApplicationBuilder().token(settings.TOKEN).build()

        # Registro de Controladores de Usuario
        application.add_handler(CommandHandler("prueba", iniciar_prueba))
        application.add_handler(CommandHandler("estado", consultar_estado))
        application.add_handler(CommandHandler("enlace", solicitar_enlace))

        # Registro de Controladores de Staff / Diagnóstico
        application.add_handler(CommandHandler("health", health_check))

        # Orquestar las tareas en segundo plano
        registrar_jobs(application)

        # Inicio del Polling
        logger.info("Escuchando eventos de forma concurrente...")
        application.run_polling(close_loop=False)

    except Exception as e:
        logger.critical(f"Excepción fatal que detuvo el proceso principal: {e}", exc_info=True)
        sys.exit(1)
    finally:
        logger.info("=== El Bot VIP se ha apagado y liberado sus conexiones de forma segura ===")

if __name__ == "__main__":
    main()
