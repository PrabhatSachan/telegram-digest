# Telegram Daily Digest — 24-hour message summary, importance-ranked, delivered via bot

## Goal

The operator receives a single Telegram message each day (or on demand) summarising all messages from the past 24 hours — personal DMs ranked above group messages, importance signals surfaced at the top — so zero important messages are missed without manually reading hundreds.

---

## Non-goals

- No reply automation — the bot reads and summarises, it does not respond on your behalf.
- No secret chat access — Telegram's E2E encryption makes this technically impossible.
- No media summarisation (images, video, audio, stickers) — text only in v1.
- No multi-account support — single Telegram number only.
- No message history before the userbot session first runs — only messages received after the userbot is live are captured.
- No web dashboard, no mobile app — delivery is Telegram-native only.
- No AI-generated response suggestions.
- No read-receipt manipulation note: the userbot reads messages programmatically; this may mark DMs as "seen."

---

## User Journey

### Setup (one-time)

1. Operator creates a Telegram App on my.telegram.org — gets API ID + API hash.
2. Operator creates a Telegram bot via @BotFather — gets bot token. Starts a chat with the bot.
3. Operator deploys the userbot (Telethon) on a server or local machine.
   - First run: prompts for phone number + OTP, generates session string.
   - Session string saved to environment — never to git.
4. Operator sets environment variables:
   `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, `TELEGRAM_SESSION_STRING`, `BOT_TOKEN`, `OPERATOR_CHAT_ID`

### Runtime (daily)

- Userbot listens to all incoming messages (DMs, groups, channels) and stores in local SQLite:
  `sender_name`, `sender_type` (dm / group / channel), `message_text`, `timestamp`, `chat_title`, `message_id`, `chat_id`

- Trigger: scheduled daily at operator-defined time OR operator sends "summarise" to the bot.

- On trigger:
  1. Query last 24 hours of stored messages.
  2. Rank by importance (see Acceptance Criteria).
  3. Group by sender name.
  4. Format digest.
  5. Bot sends formatted digest to `OPERATOR_CHAT_ID`.

---

## Acceptance Criteria

- **Given** the userbot has been running for at least 1 minute, **when** any Telegram message is received (DM, group, channel), **then** it is stored in SQLite within 5 seconds with sender name, sender type, message text, and timestamp.

- **Given** messages exist in the last 24 hours, **when** the operator sends "summarise" to the bot, **then** the bot replies with the formatted digest within 30 seconds.

- **Given** messages exist in the last 24 hours, **when** the scheduled daily time is reached, **then** the bot sends the digest automatically without operator intervention.

- **Given** the digest is generated, **then** it is grouped by sender name, DM senders appear before group senders, and within each group the most urgent messages appear first.

- **Given** a message contains an urgency keyword (`urgent`, `asap`, `call me`, `important`, `emergency`, `please reply`), **then** that sender's block appears at the top of their tier with `[URGENT]` tagged in the summary.

- **Given** no messages exist in the last 24 hours, **when** summary is triggered, **then** the bot sends: "No messages in the last 24 hours."

- **Given** the userbot session expires or connection drops, **then** the userbot attempts reconnection automatically (max 3 retries, 60s backoff) and logs the failure.

- **Given** the bot token is invalid or `OPERATOR_CHAT_ID` is unset, **then** the process fails at startup with a clear error — not silently at delivery time.

### Summary format

```
--- Daily Digest | 24h | 14 May 2026 ---

[DMs]
Rahul Sharma (3 messages) [URGENT]
  > "Call me asap regarding the contract" — 11:42am
  > "Did you see my last message?" — 12:10pm
  > "Ok will try you later" — 1:05pm

Priya Mehta (1 message)
  > "Can we reschedule tomorrow's call?" — 9:30am

[Groups]
Team Bangalore — Rahul, Sneha, 2 others (5 messages)
  > Rahul: "Deployment is failing on prod" — 3:15pm
  > Sneha: "I'll check the logs" — 3:18pm
  ...

[Channels]
Product Updates (2 messages)
  > "v2.3 released — changelog linked" — 8:00am
  ...
```

---

## Money Flow

N/A — no financial transactions in this spec.

---

## Failure Modes

| Failure | Handling |
|---|---|
| Userbot session string expires | Auto-reconnect, max 3 retries, 60s backoff. If all fail — bot sends: "Userbot session lost. Re-run setup to regenerate session string." |
| Telegram FloodWaitError | Catch, sleep for Telegram-specified duration, resume. Log every occurrence. |
| SQLite write fails mid-session | Wrap each insert in a transaction. On failure, log and skip — do not crash the listener. |
| SQLite file missing or corrupt at summary time | Bot sends: "Local message store unavailable. Summary skipped." Log full error. |
| Bot token invalid at startup | Exit immediately: "BOT_TOKEN invalid or bot not started. Check @BotFather." |
| OPERATOR_CHAT_ID not set or unreachable | Exit at startup. Not a silent failure. |
| Summary exceeds Telegram 4096 character limit | Split into multiple messages, labelled "Digest (1/3)", "Digest (2/3)", etc. |
| Userbot cannot connect to Telegram at startup | Retry 3 times, 30s apart. If all fail — exit with: "Cannot reach Telegram. Check network / API credentials." |
| Duplicate message on restart | SQLite unique constraint on (chat_id, message_id). Upsert on conflict. |
| Bot removed from group/channel | Catch ChannelPrivateError silently, log, continue. No crash. |

---

## Regulatory Triggers

- **Personal data — YES.** Sender names, message content, phone-linked identities are personal data under DPDPA 2023.
  - Handling: data stays local in SQLite on operator's own machine/server. Nothing leaves the environment.
  - If an AI ranking layer is added later (message content sent to external API) — re-assess at that point.
- **Lending / credit — NO.**
- **Cross-border data flow — NO** (as long as SQLite stays on operator's own machine/VPS).
- **GST / TDS — NO.**
- **Sensitive financial / securities activity — NO.**

---

## Test Plan

### Unit tests
- Importance ranking — DMs above groups, urgency keywords surface correctly, recency tie-breaking.
- Message formatting — correct grouping by sender, format matches spec, long messages truncate cleanly.
- 4096 character split logic — single message, exactly 4096, over 4096 by 1 char, 3x over limit.
- Urgency keyword detection — case-insensitive, no false positives on "important" inside a URL.

### Integration tests
- SQLite insert → query round-trip — all fields intact.
- Duplicate insert — upsert on (chat_id, message_id), no duplicate rows.
- 24-hour window filter — boundary messages (exactly 24h ago, 24h+1s) handled correctly.

### End-to-end tests (manual, test Telegram account)
- Send 5 DMs from test account, trigger "summarise" — DMs appear before groups, urgency sender first.
- Trigger with zero messages — correct empty-state message received.
- Simulate session drop — userbot reconnects within 3 minutes without manual intervention.
- Summary exceeding 4096 chars — split messages received in correct order.

### Failure mode tests
- Invalid BOT_TOKEN at startup — exits with correct error, does not hang.
- SQLite file deleted mid-run — bot sends failure notice, listener does not crash.

---

## Open Questions

None. Spec is locked.

| Question | Resolution |
|---|---|
| Trigger mechanism | Both: scheduled daily + on-demand "summarise" command |
| Importance definition | DM > group > channel; within tier: urgency keywords → sender frequency → recency |
| Message history before session start | Out of scope for v1 |
| AI ranking | Not in v1. Keyword-based only. Revisit in v2. |
| Read receipts marking DMs as seen | Accepted risk. Operator aware. |
| Deployment target | Operator's own machine or VPS. Deployment Advisor handles post-build. |

---

*Spec locked. Generated by DhurandharOS PRD Writer v0.1.19 — 2026-05-16.*
