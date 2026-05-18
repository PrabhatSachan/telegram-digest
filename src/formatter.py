# Digest formatting — groups sender blocks into sections, splits on Telegram 4096-char limit.

from datetime import datetime, timezone
from src.config import TIER_DM, TIER_GROUP, TIER_CHANNEL, MAX_TELEGRAM_LENGTH

SECTION_LABELS = {
    TIER_DM: "[DMs]",
    TIER_GROUP: "[Groups]",
    TIER_CHANNEL: "[Channels]",
}

TIER_ORDER = [TIER_DM, TIER_GROUP, TIER_CHANNEL]


def _format_timestamp(iso_str: str) -> str:
    """Convert ISO timestamp to human-readable time string (IST, 12-hour clock)."""
    try:
        from datetime import timedelta
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        # Convert to IST (UTC+5:30) for display
        dt_ist = dt + timedelta(hours=5, minutes=30)
        # Use %I for 12-hour clock, strip leading zero manually — %-I is Linux-only
        hour = dt_ist.strftime("%I").lstrip("0") or "12"
        minute = dt_ist.strftime("%M")
        ampm = dt_ist.strftime("%p").lower()
        return f"{hour}:{minute}{ampm}"
    except (ValueError, AttributeError):
        return iso_str


def _format_sender_block(block: dict) -> str:
    """Render a single sender block as plain text."""
    lines = []
    urgent_tag = " [URGENT]" if block["urgent"] else ""
    count = block["message_count"]
    count_label = f"{count} message{'s' if count != 1 else ''}"
    lines.append(f"{block['sender_name']} ({count_label}){urgent_tag}")

    for msg in block["messages"]:
        text = msg["message_text"]
        # Truncate individual messages longer than 200 chars
        if len(text) > 200:
            text = text[:197] + "..."
        try:
            time_label = _format_timestamp(msg["timestamp"])
        except Exception:
            time_label = ""
        lines.append(f'  > "{text}" — {time_label}')

    return "\n".join(lines)


def format_digest(ranked_blocks: list[dict], date_label: str) -> str:
    """
    Format ranked sender blocks into a full digest string.
    Returns 'No messages in the last 24 hours.' when blocks is empty.
    """
    if not ranked_blocks:
        return "No messages in the last 24 hours."

    sections: dict[str, list[str]] = {tier: [] for tier in TIER_ORDER}

    for block in ranked_blocks:
        tier = block.get("sender_type", TIER_DM)
        if tier in sections:
            sections[tier].append(_format_sender_block(block))

    parts = [f"--- Daily Digest | 24h | {date_label} ---"]

    for tier in TIER_ORDER:
        if not sections[tier]:
            continue
        parts.append("")
        parts.append(SECTION_LABELS[tier])
        parts.extend(sections[tier])

    return "\n".join(parts)


def split_into_telegram_chunks(text: str) -> list[str]:
    """
    Split text into chunks that fit within Telegram's 4096-character limit.
    Labels chunks as 'Digest (1/N)' etc. when there are multiple.
    Single-chunk messages are returned as-is without labels.
    """
    if len(text) <= MAX_TELEGRAM_LENGTH:
        return [text]

    # Reserve space for chunk labels like "\nDigest (1/9)"
    label_overhead = 15
    chunk_size = MAX_TELEGRAM_LENGTH - label_overhead

    raw_chunks = []
    start = 0
    while start < len(text):
        raw_chunks.append(text[start:start + chunk_size])
        start += chunk_size

    total = len(raw_chunks)
    labelled = []
    for idx, chunk in enumerate(raw_chunks, start=1):
        labelled.append(f"Digest ({idx}/{total})\n{chunk}")

    return labelled
