# -*- coding: utf-8 -*-
"""Память диалога и заявки. SQLite, без внешних зависимостей."""
from __future__ import annotations

import sqlite3
import threading
from datetime import datetime, timezone

from config import DB_PATH

_lock = threading.Lock()
_conn = None


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect():
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
    return _conn


def init_db():
    with _lock:
        db = connect()
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id    INTEGER NOT NULL,
                role       TEXT    NOT NULL,
                content    TEXT    NOT NULL,
                created_at TEXT    NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_messages_chat ON messages(chat_id, id);

            CREATE TABLE IF NOT EXISTS leads (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id    INTEGER,
                username   TEXT,
                full_name  TEXT,
                niche      TEXT,
                pain       TEXT,
                budget     TEXT,
                results    TEXT,
                site       TEXT,
                summary    TEXT,
                created_at TEXT
            );

            CREATE TABLE IF NOT EXISTS state (
                chat_id     INTEGER PRIMARY KEY,
                silent_msgs INTEGER DEFAULT 0,
                reminded    INTEGER DEFAULT 0,
                lead_saved  INTEGER DEFAULT 0
            );
            """
        )
        # миграция: в старых базах колонки site нет
        cols = {r["name"] for r in db.execute("PRAGMA table_info(leads)")}
        if "site" not in cols:
            db.execute("ALTER TABLE leads ADD COLUMN site TEXT")
        db.commit()


def add_message(chat_id, role, content):
    with _lock:
        db = connect()
        db.execute(
            "INSERT INTO messages (chat_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (chat_id, role, content, _now()),
        )
        db.commit()


def history(chat_id, limit):
    """Последние limit сообщений в хронологическом порядке — окно памяти."""
    with _lock:
        db = connect()
        rows = db.execute(
            "SELECT role, content FROM messages WHERE chat_id = ? ORDER BY id DESC LIMIT ?",
            (chat_id, limit),
        ).fetchall()
    return [{"role": r["role"], "content": r["content"]} for r in reversed(rows)]


def clear_history(chat_id):
    with _lock:
        db = connect()
        db.execute("DELETE FROM messages WHERE chat_id = ?", (chat_id,))
        db.execute("DELETE FROM state WHERE chat_id = ?", (chat_id,))
        db.commit()


def _state_row(db, chat_id):
    db.execute("INSERT OR IGNORE INTO state (chat_id) VALUES (?)", (chat_id,))
    return db.execute("SELECT * FROM state WHERE chat_id = ?", (chat_id,)).fetchone()


def bump_silent(chat_id):
    """Плюс одно сообщение бота без ответа. Возвращает новое значение."""
    with _lock:
        db = connect()
        _state_row(db, chat_id)
        db.execute("UPDATE state SET silent_msgs = silent_msgs + 1 WHERE chat_id = ?", (chat_id,))
        db.commit()
        return int(_state_row(db, chat_id)["silent_msgs"])


def reset_silent(chat_id):
    with _lock:
        db = connect()
        _state_row(db, chat_id)
        db.execute("UPDATE state SET silent_msgs = 0, reminded = 0 WHERE chat_id = ?", (chat_id,))
        db.commit()


def get_state(chat_id):
    with _lock:
        db = connect()
        row = _state_row(db, chat_id)
        db.commit()
        return dict(row)


def mark_reminded(chat_id):
    with _lock:
        db = connect()
        _state_row(db, chat_id)
        db.execute("UPDATE state SET reminded = 1 WHERE chat_id = ?", (chat_id,))
        db.commit()


def mark_lead_saved(chat_id):
    with _lock:
        db = connect()
        _state_row(db, chat_id)
        db.execute("UPDATE state SET lead_saved = 1 WHERE chat_id = ?", (chat_id,))
        db.commit()


def save_lead(chat_id, username, full_name, data):
    with _lock:
        db = connect()
        cur = db.execute(
            """INSERT INTO leads (chat_id, username, full_name, niche, pain, budget, results, site, summary, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                chat_id,
                username,
                full_name,
                str(data.get("niche") or ""),
                str(data.get("pain") or ""),
                str(data.get("budget") or ""),
                str(data.get("results") or ""),
                str(data.get("site") or ""),
                str(data.get("summary") or ""),
                _now(),
            ),
        )
        db.commit()
        return int(cur.lastrowid)


def all_leads():
    with _lock:
        db = connect()
        rows = db.execute("SELECT * FROM leads ORDER BY id").fetchall()
    return [dict(r) for r in rows]

def chats_for_reminder(min_silent):
    """Чаты, где бот написал min_silent раз подряд без ответа и ещё не напоминал."""
    with _lock:
        db = connect()
        rows = db.execute(
            """SELECT chat_id FROM state
               WHERE silent_msgs >= ? AND reminded = 0 AND lead_saved = 0""",
            (min_silent,),
        ).fetchall()
    return [int(r["chat_id"]) for r in rows]
