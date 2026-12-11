# GigaMail — ping server
# Copyright (C) 2026 Adecubed
# Licensed under the GNU AGPL v3 or later. See LICENSE.
"""Storage for the ping server: Postgres when DATABASE_URL is set (on
Render), SQLite otherwise (local runs and tests). Queries are written with
`?` placeholders and turned into `%s` for Postgres."""
import os
import sqlite3
import threading
from contextlib import contextmanager

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS installs (
        id TEXT PRIMARY KEY,
        first_seen TEXT NOT NULL,
        last_seen TEXT NOT NULL,
        version TEXT NOT NULL,
        os TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS pings (
        day TEXT NOT NULL,
        id TEXT NOT NULL,
        version TEXT NOT NULL,
        os TEXT NOT NULL,
        PRIMARY KEY (day, id))""",
    """CREATE TABLE IF NOT EXISTS notices (
        id TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        payload TEXT NOT NULL,
        target_version TEXT,
        target_os TEXT,
        active INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS deliveries (
        notice_id TEXT NOT NULL,
        install_id TEXT NOT NULL,
        delivered_at TEXT NOT NULL,
        PRIMARY KEY (notice_id, install_id))""",
    """CREATE TABLE IF NOT EXISTS answers (
        notice_id TEXT NOT NULL,
        install_id TEXT NOT NULL,
        answers TEXT NOT NULL,
        created_at TEXT NOT NULL,
        PRIMARY KEY (notice_id, install_id))""",
]


class Database:
    def __init__(self, url: str = ""):
        self.url = url or os.environ.get("DATABASE_URL", "")
        self.postgres = self.url.startswith(("postgres://", "postgresql://"))
        self._lock = threading.Lock()
        if self.postgres:
            import psycopg
            self._psycopg = psycopg
            self._conn = None
        else:
            path = self.url.removeprefix("sqlite:///") if self.url else os.environ.get(
                "PING_SQLITE", "ping.db")
            self._conn = sqlite3.connect(path, check_same_thread=False)
        with self.tx() as cur:
            for stmt in SCHEMA:
                cur.execute(stmt)

    def _sql(self, sql: str) -> str:
        return sql.replace("?", "%s") if self.postgres else sql

    @contextmanager
    def tx(self):
        """One transaction; a cursor whose execute takes `?` placeholders."""
        with self._lock:
            conn = self._psycopg.connect(self.url) if self.postgres else self._conn
            try:
                cur = conn.cursor()
                outer = self

                class Cursor:
                    def execute(self, sql, params=()):
                        cur.execute(outer._sql(sql), params)
                        return self

                    def fetchone(self):
                        return cur.fetchone()

                    def fetchall(self):
                        return cur.fetchall()

                    @property
                    def rowcount(self):
                        return cur.rowcount

                yield Cursor()
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                if self.postgres:
                    conn.close()
