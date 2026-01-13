"""
Configuració del sistema de logging amb Loguru
"""

import sys
from loguru import logger
from settings_manager import settings_manager

def setup_logging(queue_sink=None):
    """
    Configura i inicialitza el logger de l'aplicació.
    Neteja les configuracions anteriors i n'afegeix de noves
    basades en el fitxer de configuració.
    
    Args:
        queue_sink: Opcional. Funció o mètode per rebre logs en temps real (per a la GUI).
    """
    logger.remove()  # Eliminar handlers per defecte

    settings = settings_manager.get_settings()
    logger.debug(f"Configurant logger amb nivell: {settings.logging.level.upper()}")

    # Handler per a la consola
    if settings.logging.console:
        logger.add(sys.stderr, level=settings.logging.level.upper())

    # Handler per al fitxer
    if settings.logging.to_file:
        log_file = settings.get_log_file_path()
        logger.add(
            log_file,
            level=settings.logging.level.upper(),
            rotation=f"{settings.logging.max_size} MB",
            retention=settings.logging.backup_count,
            enqueue=True,  # Fa que sigui segur per a múltiples processos/threads
            format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}"
        )
    
    # Handler per a la GUI (si es proporciona)
    if queue_sink:
        logger.add(
            queue_sink,
            level=settings.logging.level.upper(),
            format="{time:HH:mm:ss} | {level} | {message}"
        )
    
    logger.info("Sistema de logging configurat correctament.")