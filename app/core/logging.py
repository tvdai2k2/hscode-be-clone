"""
app/core/logging.py
Cấu hình logging tập trung (loguru) dùng chung cho toàn bộ app + Celery workers.
"""
import sys

from loguru import logger

from app.config import get_settings

settings = get_settings()


def configure_logging() -> None:
    logger.remove()
    logger.add(
        sys.stdout,
        level="DEBUG" if settings.DEBUG else "INFO",
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level:<8}</level> | "
        "<cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
        colorize=True,
    )
