import logging
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

LOG_FILE = LOG_DIR / "genie_errors.log"

logger = logging.getLogger("twiggy_genie")
logger.setLevel(logging.ERROR)

if not logger.handlers:
    handler = logging.FileHandler(
        LOG_FILE,
        encoding="utf-8",
    )

    handler.setFormatter(
        logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s"
        )
    )

    logger.addHandler(handler)


def log_error(component: str, error: Exception):
    """Log nested exception types and sanitized messages."""

    def sanitize(message: str) -> str:
        import os

        for secret in (
            os.getenv("GEMINI_API_KEY"),
            os.getenv("JWT_SECRET_KEY"),
        ):
            if secret:
                message = message.replace(secret, "[REDACTED]")

        return message[:500]

    logger.error(
        "%s failed: %s",
        component,
        type(error).__name__,
    )

    def log_nested(exc, level=0):
        nested_errors = getattr(exc, "exceptions", None)

        if nested_errors:
            for nested in nested_errors:
                log_nested(nested, level + 1)
        else:
            logger.error(
                "Nested error level %s: %s: %s",
                level,
                type(exc).__name__,
                sanitize(str(exc)),
            )

    log_nested(error)