# SQLite message store — insert, upsert on conflict, query last 24 hours.

import asyncio
import sqlite3
import logging
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)

CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id     INTEGER NOT NULL,
    message_id  INTEGER NOT NULL,
    sender_name TEXT    NOT NULL,
    sender_type TEXT    NOT NULL,
    chat_title  TEXT    NOT NULL,
    message_text TEXT   NOT NULL,
    timestamp   TEXT    NOT NULL,
    UNIQUE (chat_id, message_id)
);
"""

INSERT_SQL = """
INSERT INTO messages
    (chat_id, message_id, sender_name, sender_type, chat_title, message_text, timestamp)
VALUES
    (:chat_id, :message_id, :sender_name, :sender_type, :chat_title, :message_text, :timestamp)
ON CONFLICT (chat_id, message_id) DO NOTHING;
"""

QUERY_24H_SQL = """
SELECT chat_id, message_id, sender_name, sender_type, chat_title, message_text, timestamp
FROM messages
WHERE timestamp >= :cutoff
ORDER BY timestamp ASC;
"""


class MessageStore:
    """Thin wrapper around a SQLite database for storing Telegram messages."""

    def __init__(self, db_path: str):
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL;")
        self._conn.execute(CREATE_TABLE_SQL)
        self._conn.commit()
        # Asyncio lock — prevents interleaved reads/writes across coroutines
        self._lock = asyncio.Lock()

    def save(self, message: dict) -> None:
        """Insert a message, silently skip duplicates (same chat_id + message_id).

        Call from sync context (Telethon event handler). For async callers,
        use save_async() to acquire the lock.
        """
        try:
            with self._conn:
                self._conn.execute(INSERT_SQL, message)
        except sqlite3.Error as exc:
            logger.error("Store.save failed: %s | message_id=%s chat_id=%s",
                         exc, message.get("message_id"), message.get("chat_id"))

    async def save_async(self, message: dict) -> None:
        """Async-safe insert — acquires the lock before writing."""
        async with self._lock:
            self.save(message)

    def fetch_last_24h(self) -> list[dict]:
        """Return all messages received in the last 24 hours, oldest first."""
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
        try:
            cursor = self._conn.execute(QUERY_24H_SQL, {"cutoff": cutoff})
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as exc:
            logger.error("Store.fetch_last_24h failed: %s", exc)
            return []

    async def fetch_last_24h_async(self) -> list[dict]:
        """Async-safe fetch — acquires the lock before reading."""
        async with self._lock:
            return self.fetch_last_24h()

    def close(self) -> None:
        self._conn.close()
