# Tests for importance ranking logic — DM > group > channel, urgency, recency.

import pytest
from datetime import datetime, timedelta, timezone
from src.ranker import rank_messages, TIER_DM, TIER_GROUP, TIER_CHANNEL


def make_msg(sender, text, sender_type, minutes_ago, chat_title=None):
    """Helper — build a message dict matching the store schema."""
    return {
        "sender_name": sender,
        "sender_type": sender_type,
        "message_text": text,
        "timestamp": (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat(),
        "chat_title": chat_title or sender,
        "message_id": abs(hash(f"{sender}{text}{minutes_ago}")),
        "chat_id": abs(hash(sender)),
    }


class TestTierOrdering:
    def test_dm_ranks_above_group(self):
        msgs = [
            make_msg("Group Person", "hello from group", TIER_GROUP, 10),
            make_msg("DM Person", "hello from dm", TIER_DM, 60),
        ]
        ranked = rank_messages(msgs)
        senders = [block["sender_name"] for block in ranked]
        assert senders.index("DM Person") < senders.index("Group Person")

    def test_dm_ranks_above_channel(self):
        msgs = [
            make_msg("Some Channel", "channel update", TIER_CHANNEL, 5),
            make_msg("DM Friend", "dm text", TIER_DM, 30),
        ]
        ranked = rank_messages(msgs)
        senders = [block["sender_name"] for block in ranked]
        assert senders.index("DM Friend") < senders.index("Some Channel")

    def test_group_ranks_above_channel(self):
        msgs = [
            make_msg("News Channel", "breaking news", TIER_CHANNEL, 2),
            make_msg("Work Group", "standup notes", TIER_GROUP, 45),
        ]
        ranked = rank_messages(msgs)
        senders = [block["sender_name"] for block in ranked]
        assert senders.index("Work Group") < senders.index("News Channel")

    def test_all_three_tiers_ordered(self):
        msgs = [
            make_msg("Channel A", "update", TIER_CHANNEL, 1),
            make_msg("Group B", "meeting", TIER_GROUP, 20),
            make_msg("DM C", "urgent call", TIER_DM, 60),
        ]
        ranked = rank_messages(msgs)
        senders = [block["sender_name"] for block in ranked]
        assert senders == ["DM C", "Group B", "Channel A"]


class TestUrgencyKeywords:
    def test_urgent_dm_ranks_first_within_dm_tier(self):
        msgs = [
            make_msg("Rahul", "how are you", TIER_DM, 30),
            make_msg("Priya", "call me asap", TIER_DM, 60),
        ]
        ranked = rank_messages(msgs)
        dm_senders = [b["sender_name"] for b in ranked if b["sender_type"] == TIER_DM]
        assert dm_senders[0] == "Priya"

    def test_urgency_case_insensitive(self):
        msgs = [
            make_msg("Amit", "all good", TIER_DM, 10),
            make_msg("Neha", "URGENT matter", TIER_DM, 5),
        ]
        ranked = rank_messages(msgs)
        dm_senders = [b["sender_name"] for b in ranked if b["sender_type"] == TIER_DM]
        assert dm_senders[0] == "Neha"

    def test_urgency_tagged_in_block(self):
        msgs = [make_msg("Boss", "please reply immediately", TIER_DM, 5)]
        ranked = rank_messages(msgs)
        assert ranked[0]["urgent"] is True

    def test_non_urgent_not_tagged(self):
        msgs = [make_msg("Friend", "what's up", TIER_DM, 5)]
        ranked = rank_messages(msgs)
        assert ranked[0]["urgent"] is False

    def test_urgency_keyword_in_url_is_not_flagged(self):
        # "important" inside a URL should not trigger urgency
        msgs = [make_msg("Bot", "check https://example.com/important-docs", TIER_DM, 5)]
        ranked = rank_messages(msgs)
        # URL-only urgency should not tag the message as urgent
        assert ranked[0]["urgent"] is False

    def test_multiple_urgency_keywords(self):
        keywords_msgs = [
            make_msg("A", "this is urgent", TIER_DM, 1),
            make_msg("B", "call me asap", TIER_DM, 2),
            make_msg("C", "emergency situation", TIER_DM, 3),
            make_msg("D", "please reply now", TIER_DM, 4),
            make_msg("E", "important update", TIER_DM, 5),
        ]
        ranked = rank_messages(keywords_msgs)
        for block in ranked:
            assert block["urgent"] is True


class TestGroupingBySender:
    def test_messages_grouped_by_sender(self):
        msgs = [
            make_msg("Rahul", "message 1", TIER_DM, 30),
            make_msg("Rahul", "message 2", TIER_DM, 25),
            make_msg("Rahul", "message 3", TIER_DM, 20),
        ]
        ranked = rank_messages(msgs)
        rahul_blocks = [b for b in ranked if b["sender_name"] == "Rahul"]
        assert len(rahul_blocks) == 1
        assert len(rahul_blocks[0]["messages"]) == 3

    def test_messages_within_sender_sorted_by_recency(self):
        msgs = [
            make_msg("Rahul", "oldest", TIER_DM, 60),
            make_msg("Rahul", "newest", TIER_DM, 5),
            make_msg("Rahul", "middle", TIER_DM, 30),
        ]
        ranked = rank_messages(msgs)
        rahul = next(b for b in ranked if b["sender_name"] == "Rahul")
        texts = [m["message_text"] for m in rahul["messages"]]
        assert texts == ["oldest", "middle", "newest"]

    def test_message_count_in_block(self):
        msgs = [make_msg("Priya", f"msg {i}", TIER_DM, i * 5) for i in range(1, 6)]
        ranked = rank_messages(msgs)
        priya = next(b for b in ranked if b["sender_name"] == "Priya")
        assert priya["message_count"] == 5


class TestRecencyTieBreaking:
    def test_more_recent_dm_sender_ranks_higher_within_tier(self):
        msgs = [
            make_msg("Old Sender", "old message", TIER_DM, 120),
            make_msg("Recent Sender", "recent message", TIER_DM, 10),
        ]
        ranked = rank_messages(msgs)
        dm_blocks = [b for b in ranked if b["sender_type"] == TIER_DM]
        assert dm_blocks[0]["sender_name"] == "Recent Sender"
