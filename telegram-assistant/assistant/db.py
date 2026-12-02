"""Хранилище SQLite: работники, задачи, сданные работы, входящие для сводки."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS workers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tg_id INTEGER UNIQUE NOT NULL,
    username TEXT,
    name TEXT NOT NULL,
    role TEXT,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    worker_id INTEGER NOT NULL REFERENCES workers(id),
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    deadline TEXT,
    status TEXT NOT NULL DEFAULT 'open',
    reminders_sent TEXT NOT NULL DEFAULT '[]',
    last_overdue_ping TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER NOT NULL REFERENCES tasks(id),
    worker_id INTEGER NOT NULL REFERENCES workers(id),
    content TEXT NOT NULL,
    verdict TEXT,
    score INTEGER,
    feedback TEXT,
    notes TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    owner_msg_id INTEGER,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS inbox (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id INTEGER NOT NULL,
    chat_title TEXT NOT NULL,
    text TEXT NOT NULL,
    importance TEXT NOT NULL,
    summary TEXT NOT NULL,
    digested INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS alerts (
    bot_msg_id INTEGER PRIMARY KEY,
    chat_id INTEGER NOT NULL,
    msg_id INTEGER
);
CREATE TABLE IF NOT EXISTS kv (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""

OPEN_STATUSES = ("open", "revision", "submitted")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.astimezone(timezone.utc).isoformat() if dt else None


def parse_iso(value: Optional[str]) -> Optional[datetime]:
    return datetime.fromisoformat(value) if value else None


class DB:
    def __init__(self, path: Path | str):
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def _exec(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        cur = self.conn.execute(sql, params)
        self.conn.commit()
        return cur

    def _all(self, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
        return [dict(r) for r in self.conn.execute(sql, params).fetchall()]

    def _one(self, sql: str, params: tuple = ()) -> Optional[dict[str, Any]]:
        row = self.conn.execute(sql, params).fetchone()
        return dict(row) if row else None

    # --- workers ---
    def add_worker(self, tg_id: int, name: str, username: Optional[str] = None, role: Optional[str] = None) -> dict:
        existing = self.worker_by_tg(tg_id)
        if existing:
            self._exec(
                "UPDATE workers SET name=?, username=COALESCE(?, username), role=COALESCE(?, role), active=1 WHERE id=?",
                (name, username, role, existing["id"]),
            )
            return self.worker(existing["id"])  # type: ignore[return-value]
        cur = self._exec(
            "INSERT INTO workers (tg_id, username, name, role, created_at) VALUES (?, ?, ?, ?, ?)",
            (tg_id, username, name, role, iso(utcnow())),
        )
        return self.worker(cur.lastrowid)  # type: ignore[return-value]

    def worker(self, worker_id: int) -> Optional[dict]:
        return self._one("SELECT * FROM workers WHERE id=?", (worker_id,))

    def worker_by_tg(self, tg_id: int) -> Optional[dict]:
        return self._one("SELECT * FROM workers WHERE tg_id=?", (tg_id,))

    def active_worker_by_tg(self, tg_id: int) -> Optional[dict]:
        return self._one("SELECT * FROM workers WHERE tg_id=? AND active=1", (tg_id,))

    def workers(self) -> list[dict]:
        return self._all("SELECT * FROM workers WHERE active=1 ORDER BY name")

    def deactivate_worker(self, worker_id: int) -> None:
        self._exec("UPDATE workers SET active=0 WHERE id=?", (worker_id,))

    # --- tasks ---
    def add_task(self, worker_id: int, title: str, description: str, deadline: Optional[datetime]) -> dict:
        now = iso(utcnow())
        cur = self._exec(
            "INSERT INTO tasks (worker_id, title, description, deadline, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (worker_id, title, description, iso(deadline), now, now),
        )
        return self.task(cur.lastrowid)  # type: ignore[return-value]

    def task(self, task_id: int) -> Optional[dict]:
        return self._one("SELECT * FROM tasks WHERE id=?", (task_id,))

    def update_task(self, task_id: int, **fields: Any) -> dict:
        if "deadline" in fields and isinstance(fields["deadline"], datetime):
            fields["deadline"] = iso(fields["deadline"])
        if "reminders_sent" in fields and not isinstance(fields["reminders_sent"], str):
            fields["reminders_sent"] = json.dumps(fields["reminders_sent"])
        if "last_overdue_ping" in fields and isinstance(fields["last_overdue_ping"], datetime):
            fields["last_overdue_ping"] = iso(fields["last_overdue_ping"])
        fields["updated_at"] = iso(utcnow())
        cols = ", ".join(f"{k}=?" for k in fields)
        self._exec(f"UPDATE tasks SET {cols} WHERE id=?", (*fields.values(), task_id))
        return self.task(task_id)  # type: ignore[return-value]

    def open_tasks(self, worker_id: Optional[int] = None) -> list[dict]:
        sql = (
            "SELECT t.*, w.name AS worker_name, w.tg_id AS worker_tg_id FROM tasks t "
            "JOIN workers w ON w.id = t.worker_id WHERE t.status IN (?, ?, ?)"
        )
        params: tuple = OPEN_STATUSES
        if worker_id is not None:
            sql += " AND t.worker_id=?"
            params = (*params, worker_id)
        sql += " ORDER BY t.deadline IS NULL, t.deadline"
        return self._all(sql, params)

    # --- submissions ---
    def add_submission(self, task_id: int, worker_id: int, content: str, verdict: str, score: int,
                       feedback: str, notes: str) -> dict:
        cur = self._exec(
            "INSERT INTO submissions (task_id, worker_id, content, verdict, score, feedback, notes, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (task_id, worker_id, content, verdict, score, feedback, notes, iso(utcnow())),
        )
        return self.submission(cur.lastrowid)  # type: ignore[return-value]

    def submission(self, sub_id: int) -> Optional[dict]:
        return self._one("SELECT * FROM submissions WHERE id=?", (sub_id,))

    def submission_by_owner_msg(self, owner_msg_id: int) -> Optional[dict]:
        return self._one("SELECT * FROM submissions WHERE owner_msg_id=?", (owner_msg_id,))

    def update_submission(self, sub_id: int, **fields: Any) -> None:
        cols = ", ".join(f"{k}=?" for k in fields)
        self._exec(f"UPDATE submissions SET {cols} WHERE id=?", (*fields.values(), sub_id))

    def pending_submissions(self) -> list[dict]:
        return self._all("SELECT * FROM submissions WHERE status='pending' ORDER BY id")

    # --- inbox / digest ---
    def add_inbox(self, chat_id: int, chat_title: str, text: str, importance: str, summary: str,
                  digested: bool = False) -> None:
        self._exec(
            "INSERT INTO inbox (chat_id, chat_title, text, importance, summary, digested, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (chat_id, chat_title, text, importance, summary, int(digested), iso(utcnow())),
        )

    def undigested(self) -> list[dict]:
        return self._all("SELECT * FROM inbox WHERE digested=0 ORDER BY id")

    def mark_digested(self, ids: list[int]) -> None:
        if ids:
            marks = ",".join("?" * len(ids))
            self._exec(f"UPDATE inbox SET digested=1 WHERE id IN ({marks})", tuple(ids))

    # --- alerts (для ответа владельца через бота) ---
    def add_alert(self, bot_msg_id: int, chat_id: int, msg_id: Optional[int]) -> None:
        self._exec("INSERT OR REPLACE INTO alerts (bot_msg_id, chat_id, msg_id) VALUES (?, ?, ?)",
                   (bot_msg_id, chat_id, msg_id))

    def alert(self, bot_msg_id: int) -> Optional[dict]:
        return self._one("SELECT * FROM alerts WHERE bot_msg_id=?", (bot_msg_id,))

    # --- kv ---
    def get(self, key: str) -> Optional[str]:
        row = self._one("SELECT value FROM kv WHERE key=?", (key,))
        return row["value"] if row else None

    def set(self, key: str, value: str) -> None:
        self._exec("INSERT OR REPLACE INTO kv (key, value) VALUES (?, ?)", (key, value))
