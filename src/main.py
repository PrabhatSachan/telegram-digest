# Entry point — validates environment, wires all modules, runs the event loop.

import asyncio
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from src.config import (
    LOG_DIR,
    MAX_STARTUP_RETRIES,
    STARTUP_RETRY_SECONDS,
)
from src.store import MessageStore
from src.ranker import rank_messages
from src.formatter import format_digest
from src.sender import DigestSender
from src.scheduler import build_scheduler, today_label
from src.listener import MessageListener


# ---------------------------------------------------------------------------
# Logging setup — one file per day inside /logs/
# ---------------------------------------------------------------------------

def _setup_logging() -> None:
    log_dir = Path(LOG_DIR)
    log_dir.mkdir(exist_ok=True)
    log_file = log_dir / f"{datetime.now(timezone.utc).strftime('%Y-%m-%d')}.log"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


# ---------------------------------------------------------------------------
# Environment validation — fail loudly at startup, not silently at runtime
# ---------------------------------------------------------------------------

_REQUIRED_ENV = [
    "TELEGRAM_API_ID",
    "TELEGRAM_API_HASH",
    "TELEGRAM_SESSION_STRING",
    "BOT_TOKEN",
    "OPERATOR_CHAT_ID",
]

_OPTIONAL_ENV = {
    "DIGEST_HOUR_UTC": "20",    # 8pm UTC ≈ 1:30am IST (next day)
    "DIGEST_MINUTE_UTC": "0",
    "DB_PATH": "messages.db",
}


def _load_env() -> dict:
    """Read required and optional env vars. Exit with clear message on missing."""
    config = {}
    missing = []
    for key in _REQUIRED_ENV:
        value = os.environ.get(key, "").strip()
        if not value:
            missing.append(key)
        config[key] = value

    if missing:
        print(
            f"\nStartup failed — missing environment variables:\n"
            + "\n".join(f"  {k}" for k in missing)
            + "\n\nCopy .env.example to .env and fill in the values.",
            file=sys.stderr,
        )
        sys.exit(1)

    for key, default in _OPTIONAL_ENV.items():
        config[key] = os.environ.get(key, default).strip()

    return config


# ---------------------------------------------------------------------------
# Digest generation — called by scheduler and by the on-demand bot command
# ---------------------------------------------------------------------------

async def generate_and_send_digest(store: MessageStore, sender: DigestSender) -> None:
    """Fetch last 24h of messages, rank, format, and send to operator."""
    logger = logging.getLogger(__name__)
    try:
        messages = await store.fetch_last_24h_async()
        ranked = rank_messages(messages)
        digest = format_digest(ranked, date_label=today_label())
        sender.send(digest)
        logger.info("Digest sent. %d messages, %d sender blocks.", len(messages), len(ranked))
    except Exception as exc:
        logger.error("Digest generation failed: %s", exc)
        try:
            sender.send("Digest generation failed. Check logs for details.")
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Bot command handler — listens for "summarise" via polling
# ---------------------------------------------------------------------------

async def poll_bot_commands(
    bot_token: str, operator_chat_id: str, store: MessageStore, sender: DigestSender
) -> None:
    """
    Long-poll the bot for incoming messages. Responds to 'summarise' command.
    Runs as a background asyncio task alongside the userbot.
    """
    logger = logging.getLogger(__name__)
    import httpx
    base_url = f"https://api.telegram.org/bot{bot_token}"
    offset = 0

    while True:
        try:
            async with httpx.AsyncClient(timeout=35) as client:
                response = await client.get(
                    f"{base_url}/getUpdates",
                    params={"offset": offset, "timeout": 30, "allowed_updates": ["message"]},
                )
                response.raise_for_status()
                updates = response.json().get("result", [])

            for update in updates:
                # Always advance offset — even on malformed updates — so we
                # never re-fetch the same update and block the poll loop.
                update_id = update.get("update_id")
                if update_id is None:
                    logger.warning("Received update with no update_id — skipping.")
                    continue
                offset = update_id + 1

                # Only process plain messages — skip channel_post, inline_query, etc.
                message = update.get("message")
                if not message:
                    continue

                chat_id = str(message.get("chat", {}).get("id", ""))
                text = message.get("text", "").strip().lower()

                if chat_id != operator_chat_id:
                    continue  # ignore messages from anyone other than operator

                if text in ("summarise", "summarize", "/summarise", "/summarize"):
                    logger.info("On-demand digest requested.")
                    await generate_and_send_digest(store, sender)

        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("Bot polling error: %s", exc)
            await asyncio.sleep(5)


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

async def _run(config: dict) -> None:
    logger = logging.getLogger(__name__)

    store = MessageStore(config["DB_PATH"])
    sender = DigestSender(config["BOT_TOKEN"], config["OPERATOR_CHAT_ID"])

    digest_hour = int(config["DIGEST_HOUR_UTC"])
    digest_minute = int(config["DIGEST_MINUTE_UTC"])

    async def scheduled_digest():
        await generate_and_send_digest(store, sender)

    scheduler = build_scheduler(scheduled_digest, hour=digest_hour, minute=digest_minute)
    scheduler.start()
    logger.info("Scheduler started — daily digest at %02d:%02d UTC.", digest_hour, digest_minute)

    listener = MessageListener(
        api_id=int(config["TELEGRAM_API_ID"]),
        api_hash=config["TELEGRAM_API_HASH"],
        session_string=config["TELEGRAM_SESSION_STRING"],
        store=store,
    )

    # Run bot polling and userbot listener concurrently
    poll_task = asyncio.create_task(
        poll_bot_commands(
            config["BOT_TOKEN"],
            config["OPERATOR_CHAT_ID"],
            store,
            sender,
        )
    )

    try:
        await listener.start()
    except Exception as exc:
        logger.error("Userbot disconnected: %s", exc)
    finally:
        poll_task.cancel()
        scheduler.shutdown(wait=False)
        store.close()


def main() -> None:
    _setup_logging()
    logger = logging.getLogger(__name__)

    # Load .env file if present (python-dotenv optional)
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    config = _load_env()
    logger.info("DhurandharOS Telegram Digest starting.")

    retries = 0
    while retries <= MAX_STARTUP_RETRIES:
        try:
            asyncio.run(_run(config))
            break
        except KeyboardInterrupt:
            logger.info("Stopped by operator.")
            break
        except Exception as exc:
            retries += 1
            if retries > MAX_STARTUP_RETRIES:
                logger.error(
                    "Cannot reach Telegram after %d retries. "
                    "Check network / API credentials. Last error: %s",
                    MAX_STARTUP_RETRIES, exc,
                )
                sys.exit(1)
            logger.warning(
                "Startup error (%s). Retrying in %ds (%d/%d).",
                exc, STARTUP_RETRY_SECONDS, retries, MAX_STARTUP_RETRIES,
            )
            import time
            time.sleep(STARTUP_RETRY_SECONDS)


if __name__ == "__main__":
    main()
