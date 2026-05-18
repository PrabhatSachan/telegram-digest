# Constants shared across all modules — urgency keywords, tier labels, limits.

# Sender type tiers — lower number = higher importance
TIER_DM = "dm"
TIER_GROUP = "group"
TIER_CHANNEL = "channel"

TIER_ORDER = [TIER_DM, TIER_GROUP, TIER_CHANNEL]

# Urgency keywords — matched case-insensitively against message text (word boundaries only)
URGENCY_KEYWORDS = [
    "urgent",
    "asap",
    "call me",
    "emergency",
    "please reply",
    "important",
]

# Telegram message length limit
MAX_TELEGRAM_LENGTH = 4096

# Reconnection settings for the userbot
MAX_RECONNECT_RETRIES = 3
RECONNECT_BACKOFF_SECONDS = 60

# Startup retry settings when Telegram is unreachable
MAX_STARTUP_RETRIES = 3
STARTUP_RETRY_SECONDS = 30

# Log directory (relative to project root)
LOG_DIR = "logs"
