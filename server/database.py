import os
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Iterator

from server.auth import get_settings


def utc_now() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def get_db_path() -> str:
    return get_settings().database_path


def init_db() -> None:
    db_path = Path(get_db_path())
    if db_path.parent:
        os.makedirs(db_path.parent, exist_ok=True)

    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS agents (
                agent_id TEXT PRIMARY KEY,
                hostname TEXT NOT NULL,
                username TEXT NOT NULL,
                os TEXT NOT NULL,
                ip_address TEXT NOT NULL,
                label TEXT DEFAULT '',
                campaign_id TEXT DEFAULT 'default',
                user_agent TEXT DEFAULT '',
                first_seen TEXT NOT NULL,
                last_seen TEXT NOT NULL,
                status TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS tasks (
                task_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL,
                task_type TEXT NOT NULL,
                command TEXT NOT NULL,
                args TEXT DEFAULT '{}',
                created_at TEXT NOT NULL,
                dispatched_at TEXT,
                executed_at TEXT,
                cancelled_at TEXT,
                updated_at TEXT,
                parent_task_id TEXT,
                notes TEXT DEFAULT '',
                status TEXT NOT NULL,
                output TEXT DEFAULT '',
                error TEXT DEFAULT '',
                FOREIGN KEY(agent_id) REFERENCES agents(agent_id)
            );

            CREATE TABLE IF NOT EXISTS heartbeats (
                heartbeat_id INTEGER PRIMARY KEY AUTOINCREMENT,
                agent_id TEXT NOT NULL,
                seen_at TEXT NOT NULL,
                hostname TEXT DEFAULT '',
                ip_address TEXT DEFAULT '',
                status TEXT NOT NULL,
                FOREIGN KEY(agent_id) REFERENCES agents(agent_id)
            );

            CREATE TABLE IF NOT EXISTS operator_logs (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT NOT NULL,
                details TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_tasks_agent_status
                ON tasks(agent_id, status);
            CREATE INDEX IF NOT EXISTS idx_agents_campaign
                ON agents(campaign_id);
            CREATE INDEX IF NOT EXISTS idx_heartbeats_agent_seen
                ON heartbeats(agent_id, seen_at);
            """
        )
        _ensure_column(conn, "tasks", "cancelled_at", "TEXT")
        _ensure_column(conn, "tasks", "updated_at", "TEXT")
        _ensure_column(conn, "tasks", "parent_task_id", "TEXT")
        _ensure_column(conn, "tasks", "notes", "TEXT DEFAULT ''")


def _ensure_column(
    conn: sqlite3.Connection,
    table_name: str,
    column_name: str,
    definition: str,
) -> None:
    columns = {
        row[1]
        for row in conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    }
    if column_name not in columns:
        conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")


@contextmanager
def db() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict]:
    return [dict(row) for row in rows]


def log_operator_action(action: str, details: str) -> None:
    with db() as conn:
        conn.execute(
            "INSERT INTO operator_logs(action, details, created_at) VALUES (?, ?, ?)",
            (action, details, utc_now()),
        )
