from nole_smart_assistant.config.logging_config import setup_logger
from nole_smart_assistant.config.settings import load_settings


def run() -> None:
    settings = load_settings()
    logger = setup_logger()

    logger.info("=" * 60)
    logger.info("%s started.", settings.app_name)
    logger.info("Environment: %s", settings.app_env)
    logger.info("Application initialized successfully.")
    logger.info("=" * 60)
