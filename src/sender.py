# Bot delivery — sends digest chunks to OPERATOR_CHAT_ID via Telegram Bot API.

import logging
import httpx
from src.formatter import split_into_telegram_chunks

logger = logging.getLogger(__name__)

TELEGRAM_API_BASE = "https://api.telegram.org/bot{token}/sendMessage"


class DigestSender:
    """Sends digest text to the operator via a Telegram bot."""

    def __init__(self, bot_token: str, operator_chat_id: str):
        if not bot_token:
            raise ValueError("BOT_TOKEN is not set. Check your .env file.")
        if not operator_chat_id:
            raise ValueError("OPERATOR_CHAT_ID is not set. Check your .env file.")
        self._token = bot_token
        self._chat_id = operator_chat_id
        self._url = TELEGRAM_API_BASE.format(token=bot_token)

    def send(self, text: str) -> None:
        """Send text to the operator, splitting into chunks if needed."""
        chunks = split_into_telegram_chunks(text)
        for chunk in chunks:
            self._send_chunk(chunk)

    def _send_chunk(self, text: str) -> None:
        payload = {
            "chat_id": self._chat_id,
            "text": text,
        }
        try:
            response = httpx.post(self._url, json=payload, timeout=10)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            logger.error("Bot delivery failed: HTTP %s — %s",
                         exc.response.status_code, exc.response.text)
            raise
        except httpx.RequestError as exc:
            # Redact the bot token from the exception string before logging —
            # httpx includes the full URL (which contains the token) in RequestError.
            safe_msg = str(exc).replace(self._token, "[REDACTED]")
            logger.error("Bot delivery network error: %s", safe_msg)
            raise
