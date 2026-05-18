# Changelog

All notable changes to this project will be documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [1.0.0] — 2026-05-18

### Added
- Telethon userbot listener — reads personal DMs, group messages, and channels
- SQLite local message store with upsert on conflict (no duplicates on restart)
- Importance ranking: DMs > groups > channels, urgency keywords, recency tie-breaking
- Urgency keyword detection (urgent, asap, call me, emergency, please reply, important) — case-insensitive, URL-safe
- Digest formatter with 4096-character Telegram split (labelled chunks)
- Bot delivery via Telegram Bot API (httpx)
- APScheduler daily digest at operator-configured UTC time
- On-demand digest via "summarise" command to the bot
- Startup environment validation — fails loudly on missing credentials, not silently at runtime
- Auto-reconnect on session drop (3 retries, 60s backoff)
- asyncio.Lock on SQLite store — safe concurrent reads/writes across coroutines
- Bot token redacted from error logs (CWE-532 fix)
- Windows-safe strftime — no Linux-only `%-d` / `%-I` directives
- Poll loop guard against malformed Telegram updates (no more infinite KeyError loops)
- First-time setup script (`setup.py`) — generates session string, writes `.env` automatically
- 37 tests covering ranker, formatter, and store modules
