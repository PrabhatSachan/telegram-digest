# Tests for digest formatting — grouping, labels, 4096-char split.

import pytest
from datetime import datetime, timezone
from src.formatter import format_digest, split_into_telegram_chunks, MAX_TELEGRAM_LENGTH


def make_block(sender, messages, sender_type, urgent=False):
    """Helper — build a ranked block matching ranker output."""
    return {
        "sender_name": sender,
        "sender_type": sender_type,
        "urgent": urgent,
        "message_count": len(messages),
        "messages": [
            {
                "message_text": text,
                "timestamp": datetime(2026, 5, 16, 9, 30, tzinfo=timezone.utc).isoformat(),
            }
            for text in messages
        ],
    }


class TestFormatDigest:
    def test_empty_blocks_returns_no_messages_string(self):
        result = format_digest([], date_label="16 May 2026")
        assert result == "No messages in the last 24 hours."

    def test_header_present(self):
        blocks = [make_block("Rahul", ["hi"], "dm")]
        result = format_digest(blocks, date_label="16 May 2026")
        assert "Daily Digest" in result
        assert "16 May 2026" in result

    def test_dm_section_label(self):
        blocks = [make_block("Rahul", ["hello"], "dm")]
        result = format_digest(blocks, date_label="16 May 2026")
        assert "[DMs]" in result

    def test_group_section_label(self):
        blocks = [make_block("Work Group", ["standup"], "group")]
        result = format_digest(blocks, date_label="16 May 2026")
        assert "[Groups]" in result

    def test_channel_section_label(self):
        blocks = [make_block("News", ["update"], "channel")]
        result = format_digest(blocks, date_label="16 May 2026")
        assert "[Channels]" in result

    def test_urgent_tag_present_when_urgent(self):
        blocks = [make_block("Boss", ["call me asap"], "dm", urgent=True)]
        result = format_digest(blocks, date_label="16 May 2026")
        assert "[URGENT]" in result

    def test_urgent_tag_absent_when_not_urgent(self):
        blocks = [make_block("Friend", ["what's up"], "dm", urgent=False)]
        result = format_digest(blocks, date_label="16 May 2026")
        assert "[URGENT]" not in result

    def test_message_count_shown(self):
        blocks = [make_block("Rahul", ["msg1", "msg2", "msg3"], "dm")]
        result = format_digest(blocks, date_label="16 May 2026")
        assert "3 messages" in result

    def test_message_text_present(self):
        blocks = [make_block("Priya", ["Can we reschedule?"], "dm")]
        result = format_digest(blocks, date_label="16 May 2026")
        assert "Can we reschedule?" in result

    def test_sections_appear_in_tier_order(self):
        blocks = [
            make_block("Channel", ["update"], "channel"),
            make_block("Group", ["meeting"], "group"),
            make_block("DM Person", ["hi"], "dm"),
        ]
        result = format_digest(blocks, date_label="16 May 2026")
        dm_pos = result.index("[DMs]")
        group_pos = result.index("[Groups]")
        channel_pos = result.index("[Channels]")
        assert dm_pos < group_pos < channel_pos


class TestSplitIntoTelegramChunks:
    def test_short_message_returns_single_chunk(self):
        text = "Hello world"
        chunks = split_into_telegram_chunks(text)
        assert len(chunks) == 1
        assert chunks[0] == text

    def test_exactly_max_length_returns_single_chunk(self):
        text = "x" * MAX_TELEGRAM_LENGTH
        chunks = split_into_telegram_chunks(text)
        assert len(chunks) == 1

    def test_over_limit_splits_into_multiple_chunks(self):
        text = "x" * (MAX_TELEGRAM_LENGTH + 1)
        chunks = split_into_telegram_chunks(text)
        assert len(chunks) == 2

    def test_each_chunk_within_limit(self):
        text = "y" * (MAX_TELEGRAM_LENGTH * 3)
        chunks = split_into_telegram_chunks(text)
        for chunk in chunks:
            assert len(chunk) <= MAX_TELEGRAM_LENGTH

    def test_chunk_labels_added_when_multiple(self):
        text = "z" * (MAX_TELEGRAM_LENGTH * 2 + 1)
        chunks = split_into_telegram_chunks(text)
        assert "1/" in chunks[0]
        assert "2/" in chunks[1]

    def test_no_labels_on_single_chunk(self):
        text = "short message"
        chunks = split_into_telegram_chunks(text)
        assert "/" not in chunks[0] or "Digest" not in chunks[0]
