"""
Application entry point — wires handlers, manages lifecycle, runs polling.
"""

from __future__ import annotations

import asyncio
import logging
import signal
import sys

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
)

from bot.config import BOT_TOKEN
from bot.database import Database
from bot.handlers import (
    cmd_start,
    cmd_status,
    handle_title_reply,
    handle_unauthorized,
    handle_video,
)

# ---------------------------------------------------------------------------
# Structured logging → stdout (Portainer-friendly)
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[logging.StreamHandler(sys.stdout)],
)
# Silence noisy third-party loggers
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger("bot.main")


# ---------------------------------------------------------------------------
# Lifecycle callbacks
# ---------------------------------------------------------------------------

async def post_init(app: Application) -> None:
    """Called after the Application is initialised but before polling starts."""
    db = Database()
    await db.connect()
    app.bot_data["db"] = db
    logger.info("Bot initialised — polling will start shortly.")


async def post_shutdown(app: Application) -> None:
    """Called during graceful shutdown."""
    db: Database | None = app.bot_data.get("db")
    if db:
        await db.close()
    logger.info("Graceful shutdown complete.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    logger.info("Starting Telegram Video Bot…")

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .post_shutdown(post_shutdown)
        .concurrent_updates(True)
        .build()
    )

    # --- Command handlers ---
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("status", cmd_status))

    # --- Video handler (native video + document with video/* MIME) ---
    video_filter = filters.VIDEO | (
        filters.Document.MimeType("video/mp4")
        | filters.Document.MimeType("video/x-matroska")
        | filters.Document.MimeType("video/quicktime")
        | filters.Document.MimeType("video/webm")
        | filters.Document.MimeType("video/x-msvideo")
        | filters.Document.MimeType("video/mpeg")
        | filters.Document.MimeType("video/3gpp")
        | filters.Document.MimeType("video/x-flv")
    )
    app.add_handler(MessageHandler(video_filter, handle_video))

    # --- Title reply handler (text that is a reply) ---
    app.add_handler(
        MessageHandler(
            filters.TEXT & filters.REPLY & ~filters.COMMAND,
            handle_title_reply,
        )
    )

    # --- Catch-all for unauthorized users ---
    app.add_handler(
        MessageHandler(filters.ALL, handle_unauthorized),
    )

    # --- Run ---
    logger.info("Bot is now polling for updates…")
    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
        drop_pending_updates=False,
        close_loop=False,
    )


if __name__ == "__main__":
    main()
