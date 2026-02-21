import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler
from app.config import settings


def setup_logging() -> logging.Logger:
    """Configure application-wide logging with console and file handlers."""

    # Ensure log directory exists
    settings.LOG_DIR.mkdir(parents=True, exist_ok=True)

    # Resolve log level from config
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    # Formatter — includes timestamp, level, module, and message
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s:%(funcName)s:%(lineno)d | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # ── Console Handler (stdout) ──
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(formatter)

    # ── File Handler (rotating, max 5MB × 3 backups) ──
    file_handler = RotatingFileHandler(
        filename=settings.LOG_DIR / "docintel.log",
        maxBytes=5 * 1024 * 1024,   # 5 MB per file
        backupCount=3,               # keep 3 rotated files
        encoding="utf-8"
    )
    file_handler.setLevel(logging.DEBUG)  # always capture DEBUG to file
    file_handler.setFormatter(formatter)

    # ── Error-only File Handler ──
    error_handler = RotatingFileHandler(
        filename=settings.LOG_DIR / "errors.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8"
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(formatter)

    # ── Root Logger ──
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)  # capture everything; handlers filter
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(error_handler)

    # Quieten noisy third-party loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)

    logger = logging.getLogger("docintel")
    logger.info("Logging initialised — level=%s, file=%s", settings.LOG_LEVEL, settings.LOG_DIR / "docintel.log")
    return logger


def get_logger(name: str) -> logging.Logger:
    """Get a child logger scoped to a module.

    Usage:
        from app.logger import get_logger
        logger = get_logger(__name__)

        logger.debug("Detailed trace info")
        logger.info("Document %s uploaded", doc_id)
        logger.warning("File size close to limit: %d bytes", size)
        logger.error("Text extraction failed for %s", doc_id)
        logger.critical("Database connection lost")
    """
    return logging.getLogger(f"docintel.{name}")
