"""
Telegram update handlers — video reception & title assignment.
"""

from __future__ import annotations

import logging

from telegram import Message, Update
from telegram.ext import ContextTypes

from bot.config import ALLOWED_USERS
from bot.database import Database
from bot.storage import download_and_save
from bot.utils import format_size

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _is_allowed(user_id: int | None) -> bool:
    return user_id is not None and user_id in ALLOWED_USERS


def _extract_file_id(message: Message) -> str | None:
    """
    Extract file_id from a video message.

    Supports:
    * Native Telegram video (message.video)
    * Video sent as document with MIME type video/*
    """
    if message.video:
        return message.video.file_id

    if message.document and message.document.mime_type:
        if message.document.mime_type.startswith("video/"):
            return message.document.file_id

    return None


# ---------------------------------------------------------------------------
# /start
# ---------------------------------------------------------------------------

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    assert update.effective_user and update.message
    if not _is_allowed(update.effective_user.id):
        await update.message.reply_text("⛔ You are not authorized to use this bot.")
        return

    await update.message.reply_text(
        "👋 *Welcome to Video Uploader Bot!*\n\n"
        "Send me a video and I'll save it for you.\n"
        "After sending, reply to the video message with the desired title.",
        parse_mode="Markdown",
    )


# ---------------------------------------------------------------------------
# /status
# ---------------------------------------------------------------------------

async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    assert update.effective_user and update.message
    if not _is_allowed(update.effective_user.id):
        await update.message.reply_text("⛔ You are not authorized to use this bot.")
        return

    await update.message.reply_text("✅ Bot is running and healthy.")


# ---------------------------------------------------------------------------
# Video handler
# ---------------------------------------------------------------------------

async def handle_video(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """Receives a video (native or document) and stores it as pending."""
    assert update.message and update.effective_user

    user_id = update.effective_user.id
    if not _is_allowed(user_id):
        await update.message.reply_text("⛔ You are not authorized to use this bot.")
        logger.warning("Unauthorized video from user %d", user_id)
        return

    file_id = _extract_file_id(update.message)
    if not file_id:
        return  # Not a video message — ignore silently

    db: Database = context.bot_data["db"]
    chat_id = update.message.chat_id
    message_id = update.message.message_id

    await db.add_pending_video(
        user_id=user_id,
        chat_id=chat_id,
        message_id=message_id,
        file_id=file_id,
    )

    logger.info(
        "Pending video saved: user=%d chat=%d msg=%d",
        user_id,
        chat_id,
        message_id,
    )

    await update.message.reply_text(
        "📹 *Video received.*\n"
        "Reply to this video message with the desired title.",
        parse_mode="Markdown",
        reply_to_message_id=message_id,
    )


# ---------------------------------------------------------------------------
# Title (text reply) handler
# ---------------------------------------------------------------------------

async def handle_title_reply(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    """
    Processes a text message that is a reply to a previously sent video.

    Workflow
    --------
    1. Verify the reply target is a pending video.
    2. Use the text as the title.
    3. Download and save.
    4. Log the upload.
    5. Confirm.
    """
    msg = update.message
    assert msg and update.effective_user

    user_id = update.effective_user.id
    if not _is_allowed(user_id):
        await msg.reply_text("⛔ You are not authorized to use this bot.")
        return

    # Must be a reply to another message
    if not msg.reply_to_message:
        return

    # Must contain text (the title)
    title = (msg.text or "").strip()
    if not title:
        return

    db: Database = context.bot_data["db"]
    replied_msg_id = msg.reply_to_message.message_id
    chat_id = msg.chat_id

    # Look up pending video
    row = await db.get_pending_video(chat_id, replied_msg_id)
    if row is None:
        # Not a reply to a tracked video — silently ignore
        return

    pending_id: int = row["id"]
    file_id: str = row["file_id"]

    # Send progress indicator
    progress = await msg.reply_text("⏳ Downloading video…")

    try:
        tg_file = await context.bot.get_file(file_id)
        saved_path, file_size = await download_and_save(tg_file, title)
    except Exception as exc:
        logger.error("Download failed for pending_id=%d: %s", pending_id, exc)
        await db.mark_failed(pending_id)
        await progress.edit_text(
            f"❌ *Download failed.*\n`{exc}`",
            parse_mode="Markdown",
        )
        return

    # Log the successful upload
    saved_filename = saved_path.rsplit("/", 1)[-1] if "/" in saved_path else saved_path
    await db.log_upload(
        user_id=user_id,
        original_title=title,
        saved_filename=saved_filename,
        file_size=file_size,
        storage_path=saved_path,
    )
    await db.mark_completed(pending_id)

    logger.info(
        "Upload complete: user=%d file=%s size=%d",
        user_id,
        saved_path,
        file_size,
    )

    await progress.edit_text(
        f"✅ *Video saved successfully!*\n\n"
        f"📁 `{saved_filename}`\n"
        f"📦 {format_size(file_size)}\n"
        f"📂 `{saved_path}`",
        parse_mode="Markdown",
    )


# ---------------------------------------------------------------------------
# Catch-all for unauthorized users
# ---------------------------------------------------------------------------

async def handle_unauthorized(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if update.message and update.effective_user:
        if not _is_allowed(update.effective_user.id):
            await update.message.reply_text(
                "⛔ You are not authorized to use this bot."
            )
            logger.info(
                "Blocked unauthorized user %d (%s)",
                update.effective_user.id,
                update.effective_user.username or "no-username",
            )
