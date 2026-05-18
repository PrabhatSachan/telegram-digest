# Telethon userbot — listens to all incoming messages and stores them in SQLite.

import logging
import asyncio
from datetime import datetime, timezone

from telethon import TelegramClient, events
from telethon.sessions import StringSession
from telethon.tl.types import User, Chat, Channel

from src.store import MessageStore
from src.config import TIER_DM, TIER_GROUP, TIER_CHANNEL

logger = logging.getLogger(__name__)


def _resolve_sender_type(event) -> str:
    """Determine message tier from the event's chat type."""
    if event.is_private:
        return TIER_DM
    if event.is_group:
        return TIER_GROUP
    if event.is_channel:
        return TIER_CHANNEL
    return TIER_GROUP  # safe fallback


async def _resolve_sender_name(event, client: TelegramClient) -> str:
    """Return a human-readable sender name from the event."""
    try:
        sender = await event.get_sender()
        if isinstance(sender, User):
            parts = [sender.first_name or "", sender.last_name or ""]
            name = " ".join(p for p in parts if p).strip()
            return name or f"User_{sender.id}"
        if hasattr(sender, "title"):
            return sender.title
    except Exception as exc:
        logger.warning("Could not resolve sender name: %s", exc)
    return "Unknown"


async def _resolve_chat_title(event, client: TelegramClient) -> str:
    """Return the chat title (group/channel name, or sender name for DMs)."""
    try:
        chat = await event.get_chat()
        if hasattr(chat, "title"):
            return chat.title
        if isinstance(chat, User):
            parts = [chat.first_name or "", chat.last_name or ""]
            return " ".join(p for p in parts if p).strip() or f"User_{chat.id}"
    except Exception as exc:
        logger.warning("Could not resolve chat title: %s", exc)
    return "Unknown"


class MessageListener:
    """Wraps a Telethon client and routes incoming messages to the store."""

    def __init__(self, api_id: int, api_hash: str, session_string: str, store: MessageStore):
        self._store = store
        self._client = TelegramClient(
            StringSession(session_string), api_id, api_hash
        )

    async def start(self) -> None:
        """Connect and begin listening. Blocks until disconnected."""
        await self._client.connect()

        if not await self._client.is_user_authorized():
            raise RuntimeError(
                "Telegram session is not authorised. "
                "Re-run setup to generate a fresh session string."
            )

        @self._client.on(events.NewMessage)
        async def handle_new_message(event):
            if not event.message or not event.message.text:
                return  # skip media-only messages

            try:
                sender_name = await _resolve_sender_name(event, self._client)
                chat_title = await _resolve_chat_title(event, self._client)
                sender_type = _resolve_sender_type(event)

                row = {
                    "chat_id": event.chat_id,
                    "message_id": event.message.id,
                    "sender_name": sender_name,
                    "sender_type": sender_type,
                    "chat_title": chat_title,
                    "message_text": event.message.text,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                }
                await self._store.save_async(row)
                logger.debug("Stored message %s from %s (%s)",
                             event.message.id, sender_name, sender_type)

            except Exception as exc:
                logger.error("Failed to store message: %s", exc)

        logger.info("Userbot connected. Listening for messages.")
        await self._client.run_until_disconnected()

    async def stop(self) -> None:
        await self._client.disconnect()


