"""
Configuration module — loads and validates all settings from environment variables.
"""

from __future__ import annotations

import os
import sys
import logging

from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Load .env if present (dev convenience; in Docker the env is injected)
# ---------------------------------------------------------------------------
load_dotenv()

logger = logging.getLogger(__name__)


def _require_env(key: str) -> str:
    """Return the value of *key* from the environment or exit fatally."""
    value = os.getenv(key)
    if not value:
        logger.critical("Missing required environment variable: %s", key)
        sys.exit(1)
    return value


# ---------------------------------------------------------------------------
# Bot configuration
# ---------------------------------------------------------------------------
BOT_TOKEN: str = _require_env("BOT_TOKEN")

ALLOWED_USERS: set[int] = set()
_raw_users = os.getenv("ALLOWED_USERS", "")
for _uid in _raw_users.split(","):
    _uid = _uid.strip()
    if _uid:
        try:
            ALLOWED_USERS.add(int(_uid))
        except ValueError:
            logger.warning("Ignoring invalid user ID in ALLOWED_USERS: %s", _uid)

if not ALLOWED_USERS:
    logger.critical("ALLOWED_USERS is empty — no one can use the bot.")
    sys.exit(1)

STORAGE_PATH: str = os.getenv("STORAGE_PATH", "/storage/videos")
DATABASE_PATH: str = os.getenv("DATABASE_PATH", "/data/bot.db")

# ---------------------------------------------------------------------------
# Download retry configuration
# ---------------------------------------------------------------------------
DOWNLOAD_MAX_RETRIES: int = int(os.getenv("DOWNLOAD_MAX_RETRIES", "3"))
DOWNLOAD_RETRY_DELAY: float = float(os.getenv("DOWNLOAD_RETRY_DELAY", "2.0"))
