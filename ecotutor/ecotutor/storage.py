"""Pseudonymous learner storage (SQLite).

Only a self-chosen nickname is stored - no names, emails or ages - in line with
UK GDPR data-minimisation. All SQL is parameterised to prevent injection.
"""
from __future__ import annotations

import os
import re
import sqlite3
import time
from pathlib import Path

NICK_RE = re.compile(r"^[A-Za-z0-9_-]{3,20}$")
DB_PATH = Path(os.environ.get("ECOTUTOR_DB", Path(__file__).resolve().parents[1] / "data" / "ecotutor.db"))


def valid_nickname(nick: str) -> bool:
    return bool(NICK_RE.fullmatch(nick or ""))


class Store:
    def __init__(self, path: str | Path = DB_PATH):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                learner TEXT NOT NULL,
                ts REAL NOT NULL,
                concept TEXT NOT NULL,
                correct INTEGER NOT NULL,
                misconception TEXT,
                p_before REAL, p_after REAL
            );
            CREATE INDEX IF NOT EXISTS ix_learner ON events(learner);
            """
        )

    def log(self, learner, concept, correct, misconception, p_before, p_after):
        if not valid_nickname(learner):
            raise ValueError("invalid nickname")
        self.conn.execute(
            "INSERT INTO events(learner, ts, concept, correct, misconception, p_before, p_after) "
            "VALUES (?,?,?,?,?,?,?)",
            (learner, time.time(), concept, int(correct), misconception, p_before, p_after))
        self.conn.commit()

    def history(self, learner):
        cur = self.conn.execute(
            "SELECT concept, correct, misconception FROM events WHERE learner=? ORDER BY id", (learner,))
        return cur.fetchall()

    def delete_learner(self, learner):
        self.conn.execute("DELETE FROM events WHERE learner=?", (learner,))
        self.conn.commit()
