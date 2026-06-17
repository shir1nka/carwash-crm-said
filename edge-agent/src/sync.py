import sqlite3
import json
import os
from datetime import datetime
from typing import Optional

DB_PATH = os.getenv("SQLITE_PATH", "/data/edge.db")


def get_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS visits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plate_number TEXT NOT NULL,
            car_model TEXT,
            tariff_code TEXT,
            employee_id TEXT,
            status TEXT DEFAULT 'entered',
            post_number INTEGER DEFAULT 1,
            session_id TEXT,
            entered_at TEXT,
            exited_at TEXT,
            synced INTEGER DEFAULT 0
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            data TEXT,
            created_at TEXT,
            synced INTEGER DEFAULT 0
        )
    """)
    conn.commit()
    return conn


def insert_visit(conn, plate: str, session_id: str, post: int = 1):
    now = datetime.utcnow().isoformat()
    conn.execute(
        "INSERT INTO visits (plate_number, session_id, post_number, entered_at, status) VALUES (?, ?, ?, ?, 'entered')",
        (plate, session_id, post, now),
    )
    conn.commit()
    return conn.execute("SELECT last_insert_rowid()").fetchone()[0]


def get_unsynced_visits(conn) -> list[dict]:
    rows = conn.execute("SELECT * FROM visits WHERE synced=0").fetchall()
    return [dict(r) for r in rows]


def get_unsynced_events(conn) -> list[dict]:
    rows = conn.execute("SELECT * FROM events WHERE synced=0").fetchall()
    return [dict(r) for r in rows]


def mark_synced(conn, table: str, ids: list[int]):
    placeholders = ",".join("?" for _ in ids)
    conn.execute(f"UPDATE {table} SET synced=1 WHERE id IN ({placeholders})", ids)
    conn.commit()


def add_event(conn, event_type: str, data: dict):
    now = datetime.utcnow().isoformat()
    conn.execute(
        "INSERT INTO events (type, data, created_at) VALUES (?, ?, ?)",
        (event_type, json.dumps(data), now),
    )
    conn.commit()
