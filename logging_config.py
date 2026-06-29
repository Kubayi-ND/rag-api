"""Logging setup for the API."""

import logging

from config import settings


def configure_logging() -> None:
    """Configure root logging once at startup."""
    level = logging.INFO if settings.environment == "production" else logging.DEBUG
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    # ChromaDB and httpx are chatty; keep them at WARNING.
    logging.getLogger("chromadb").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
