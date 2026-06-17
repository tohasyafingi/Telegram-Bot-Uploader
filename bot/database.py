"""
Async SQLite database layer.

Tables
------
pending_videos  – tracks videos awaiting a title reply
uploads         – logs every successful download
"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

import aiosqlite

from bot.config import DATABASE_PATH

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------
_SCHEMA = """
CREATE TABLE IF NOT EXISTS pending_videos (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    chat_id     INTEGER NOT NULL,
    message_id  INTEGER NOT NULL,
    file_id     TEXT    NOT NULL,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    status      TEXT    NOT NULL DEFAULT 'pending'
);

CREATE INDEX IF NOT EXISTS idx_pending_lookup
    ON pending_videos (chat_id, message_id, status);

CREATE TABLE IF NOT EXISTS uploads (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL,
    original_title  TEXT    NOT NULL,
    saved_filename  TEXT    NOT NULL,
    file_size       INTEGER NOT NULL DEFAULT 0,
    storage_path    TEXT    NOT NULL,
    uploaded_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);
"""


# ---------------------------------------------------------------------------
# Database helper class
# ---------------------------------------------------------------------------
class Database:
    """Thin async wrapper around aiosqlite."""

    def __init__(self, path: str = DATABASE_PATH) -> None:
        self._path = path
        self._db: aiosqlite.Connection | None = None

    # -- lifecycle -----------------------------------------------------------

    async def connect(self) -> None:
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        self._db = await aiosqlite.connect(self._path)
        self._db.row_factory = aiosqlite.Row
        await self._db.executescript(_SCHEMA)
        await self._db.commit()
        logger.info("Database connected: %s", self._path)

    async def close(self) -> None:
        if self._db:
            await self._db.close()
            self._db = None
            logger.info("Database closed.")

    # -- pending_videos ------------------------------------------------------

    async def add_pending_video(
        self,
        user_id: int,
        chat_id: int,
        message_id: int,
        file_id: str,
    ) -> int:
        """Insert a pending video and return its row id."""
        assert self._db is not None
        cursor = await self._db.execute(
            """
            INSERT INTO pending_videos (user_id, chat_id, message_id, file_id, status)
            VALUES (?, ?, ?, ?, 'pending')
            """,
            (user_id, chat_id, message_id, file_id),
        )
        await self._db.commit()
        return cursor.lastrowid  # type: ignore[return-value]

    async def get_pending_video(
        self, chat_id: int, message_id: int
    ) -> aiosqlite.Row | None:
        """Look up a pending video by the message the user replied to."""
        assert self._db is not None
        cursor = await self._db.execute(
            """
            SELECT * FROM pending_videos
            WHERE chat_id = ? AND message_id = ? AND status = 'pending'
            ORDER BY created_at DESC LIMIT 1
            """,
            (chat_id, message_id),
        )
        return await cursor.fetchone()

    async def mark_completed(self, row_id: int) -> None:
        assert self._db is not None
        await self._db.execute(
            "UPDATE pending_videos SET status = 'completed' WHERE id = ?",
            (row_id,),
        )
        await self._db.commit()

    async def mark_failed(self, row_id: int) -> None:
        assert self._db is not None
        await self._db.execute(
            "UPDATE pending_videos SET status = 'failed' WHERE id = ?",
            (row_id,),
        )
        await self._db.commit()

    # -- uploads -------------------------------------------------------------

    async def log_upload(
        self,
        user_id: int,
        original_title: str,
        saved_filename: str,
        file_size: int,
        storage_path: str,
    ) -> int:
        assert self._db is not None
        now = datetime.now(timezone.utc).isoformat()
        cursor = await self._db.execute(
            """
            INSERT INTO uploads
                (user_id, original_title, saved_filename, file_size, storage_path, uploaded_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, original_title, saved_filename, file_size, storage_path, now),
        )
        await self._db.commit()
        return cursor.lastrowid  # type: ignore[return-value]
