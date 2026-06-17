"""
Storage module — handles downloading files from Telegram and saving to disk.
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timezone

from telegram import File as TGFile

from bot.config import DOWNLOAD_MAX_RETRIES, DOWNLOAD_RETRY_DELAY, STORAGE_PATH
from bot.utils import sanitize_filename, unique_filepath

logger = logging.getLogger(__name__)


async def download_and_save(
    tg_file: TGFile,
    title: str,
) -> tuple[str, int]:
    """
    Download a Telegram file and persist it to the date-partitioned storage.

    Parameters
    ----------
    tg_file : telegram.File
        The resolved Telegram file object.
    title : str
        Raw title supplied by the user (will be sanitised).

    Returns
    -------
    (saved_path, file_size)

    Raises
    ------
    RuntimeError
        If download fails after all retries.
    """
    # Build date-based directory
    now = datetime.now(timezone.utc)
    date_dir = os.path.join(
        STORAGE_PATH,
        str(now.year),
        f"{now.month:02d}",
        f"{now.day:02d}",
    )
    os.makedirs(date_dir, exist_ok=True)

    # Sanitise and deduplicate filename
    stem = sanitize_filename(title)
    dest = unique_filepath(date_dir, stem, ".mp4")

    # Download with retries
    last_error: Exception | None = None
    for attempt in range(1, DOWNLOAD_MAX_RETRIES + 1):
        try:
            logger.info(
                "Download attempt %d/%d → %s",
                attempt,
                DOWNLOAD_MAX_RETRIES,
                dest,
            )
            await tg_file.download_to_drive(dest)

            file_size = os.path.getsize(dest)
            logger.info("Saved %s (%d bytes)", dest, file_size)
            return dest, file_size

        except Exception as exc:  # noqa: BLE001
            last_error = exc
            logger.warning(
                "Download attempt %d failed: %s",
                attempt,
                exc,
            )
            # Clean up partial file
            if os.path.exists(dest):
                try:
                    os.remove(dest)
                except OSError:
                    pass
            if attempt < DOWNLOAD_MAX_RETRIES:
                await asyncio.sleep(DOWNLOAD_RETRY_DELAY * attempt)

    raise RuntimeError(
        f"Download failed after {DOWNLOAD_MAX_RETRIES} attempts: {last_error}"
    )
