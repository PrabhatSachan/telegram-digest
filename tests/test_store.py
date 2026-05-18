# Tests for SQLite store — insert, query 24h window, upsert on conflict.

import pytest
import sqlite3
import tempfile
import os
from datetime import datetime, timedelta, timezone
from src.store import MessageStore


@pytest.fixture
def store():
    """Provide a fresh in-memory store for each test."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name
    s = MessageStore(db_path)
    yield s
    s.close()
    os.unlink(db_path)


def make_row(sender="Rahul", text="hello", sender_type="dm",
             minutes_ago=30, chat_title=None, message_id=None, chat_id=1001):
    ts = (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat()
    return {
        "sender_name": sender,
        "sender_type": sender_type,
        "message_text": text,
        "timestamp": ts,
        "chat_title": chat_title or sender,
        "message_id": message_id or abs(hash(f"{sender}{text}{minutes_ago}")),
        "chat_id": chat_id,
    }


class TestStoreInsertAndQuery:
    def test_insert_and_retrieve_single_message(self, store):
        row = make_row()
        store.save(row)
        results = store.fetch_last_24h()
        assert len(results) == 1
        assert results[0]["sender_name"] == "Rahul"
        assert results[0]["message_text"] == "hello"

    def test_messages_outside_24h_excluded(self, store):
        old_row = make_row(text="old message", minutes_ago=25 * 60)  # 25 hours ago
        recent_row = make_row(text="recent message", minutes_ago=30)
        store.save(old_row)
        store.save(recent_row)
        results = store.fetch_last_24h()
        texts = [r["message_text"] for r in results]
        assert "recent message" in texts
        assert "old message" not in texts

    def test_messages_at_24h_boundary_included(self, store):
        boundary_row = make_row(text="boundary message", minutes_ago=23 * 60 + 59)
        store.save(boundary_row)
        results = store.fetch_last_24h()
        assert len(results) == 1

    def test_all_fields_returned(self, store):
        row = make_row(sender="Priya", text="test text",
                       sender_type="group", chat_title="Work Group",
                       message_id=12345, chat_id=9999)
        store.save(row)
        results = store.fetch_last_24h()
        r = results[0]
        assert r["sender_name"] == "Priya"
        assert r["sender_type"] == "group"
        assert r["message_text"] == "test text"
        assert r["chat_title"] == "Work Group"
        assert r["message_id"] == 12345
        assert r["chat_id"] == 9999


class TestUpsertOnConflict:
    def test_duplicate_message_id_and_chat_id_not_duplicated(self, store):
        row = make_row(message_id=42, chat_id=100)
        store.save(row)
        store.save(row)  # same message_id + chat_id
        results = store.fetch_last_24h()
        assert len(results) == 1

    def test_different_message_id_same_chat_both_stored(self, store):
        row1 = make_row(text="first", message_id=1, chat_id=100)
        row2 = make_row(text="second", message_id=2, chat_id=100)
        store.save(row1)
        store.save(row2)
        results = store.fetch_last_24h()
        assert len(results) == 2


class TestMultipleMessages:
    def test_multiple_messages_from_different_senders(self, store):
        store.save(make_row(sender="Rahul", chat_id=1001, message_id=1))
        store.save(make_row(sender="Priya", chat_id=1002, message_id=2))
        store.save(make_row(sender="Amit", chat_id=1003, message_id=3))
        results = store.fetch_last_24h()
        senders = {r["sender_name"] for r in results}
        assert senders == {"Rahul", "Priya", "Amit"}
