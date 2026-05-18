# Importance ranking — DM > group > channel, urgency keywords, recency tie-breaking.

import re
from datetime import datetime, timezone
from src.config import TIER_ORDER, URGENCY_KEYWORDS, TIER_DM, TIER_GROUP, TIER_CHANNEL

# Re-export tier constants so tests can import from here directly
__all__ = ["rank_messages", "TIER_DM", "TIER_GROUP", "TIER_CHANNEL"]

# Pre-compile urgency pattern — word-boundary match, case-insensitive
# Exclude matches that are part of a URL (preceded by / or .)
_URGENCY_PATTERN = re.compile(
    r"(?<![/.\w])(" + "|".join(re.escape(k) for k in URGENCY_KEYWORDS) + r")(?![\w])",
    re.IGNORECASE,
)


def _is_urgent(messages: list[dict]) -> bool:
    """Return True if any message text contains an urgency keyword outside a URL context."""
    for msg in messages:
        text = msg.get("message_text", "")
        # Strip URLs before checking — avoids false positives like /important-docs
        text_without_urls = re.sub(r"https?://\S+", "", text)
        if _URGENCY_PATTERN.search(text_without_urls):
            return True
    return False


def _latest_timestamp(messages: list[dict]) -> datetime:
    """Return the most recent timestamp across a sender's messages."""
    timestamps = []
    for msg in messages:
        try:
            ts = datetime.fromisoformat(msg["timestamp"])
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            timestamps.append(ts)
        except (ValueError, KeyError):
            continue
    return max(timestamps) if timestamps else datetime.min.replace(tzinfo=timezone.utc)


def _sort_messages_by_time(messages: list[dict]) -> list[dict]:
    """Sort messages oldest-first within a sender block."""
    def parse_ts(msg):
        try:
            ts = datetime.fromisoformat(msg["timestamp"])
            return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)
        except (ValueError, KeyError):
            return datetime.min.replace(tzinfo=timezone.utc)

    return sorted(messages, key=parse_ts)


def rank_messages(messages: list[dict]) -> list[dict]:
    """
    Group messages by sender, rank blocks by:
      1. Tier (DM > group > channel)
      2. Urgency within tier (urgent senders first)
      3. Recency of most recent message within tier+urgency group

    Returns a list of sender blocks, each containing:
      sender_name, sender_type, urgent, message_count, messages (sorted oldest→newest)
    """
    if not messages:
        return []

    # Group messages by (sender_name, sender_type, chat_id)
    groups: dict[tuple, list[dict]] = {}
    for msg in messages:
        key = (msg["sender_name"], msg["sender_type"], msg.get("chat_id", 0))
        groups.setdefault(key, []).append(msg)

    # Build sender blocks
    blocks = []
    for (sender_name, sender_type, _chat_id), msgs in groups.items():
        sorted_msgs = _sort_messages_by_time(msgs)
        urgent = _is_urgent(msgs)
        blocks.append({
            "sender_name": sender_name,
            "sender_type": sender_type,
            "urgent": urgent,
            "message_count": len(msgs),
            "messages": sorted_msgs,
            "_latest": _latest_timestamp(msgs),
        })

    # Sort: tier → urgency (urgent first within tier) → recency (newest first within tier+urgency)
    tier_index = {tier: idx for idx, tier in enumerate(TIER_ORDER)}

    def sort_key(block):
        tier = tier_index.get(block["sender_type"], 99)
        urgency = 0 if block["urgent"] else 1          # urgent = 0 sorts before non-urgent = 1
        recency = -block["_latest"].timestamp()         # negate so newest = smallest = first
        return (tier, urgency, recency)

    blocks.sort(key=sort_key)

    # Remove internal sort key before returning
    for block in blocks:
        del block["_latest"]

    return blocks
