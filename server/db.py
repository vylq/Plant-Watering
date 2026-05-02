import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "watering.db"


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init() -> None:
    with connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS readings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                moisture INTEGER NOT NULL,
                pump INTEGER NOT NULL,
                manual INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_readings_ts ON readings(ts);

            CREATE TABLE IF NOT EXISTS pump_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ts REAL NOT NULL,
                action TEXT NOT NULL,
                source TEXT NOT NULL
            );
            """
        )


def insert_reading(ts: float, moisture: int, pump: bool, manual: bool) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO readings(ts, moisture, pump, manual) VALUES (?,?,?,?)",
            (ts, moisture, int(pump), int(manual)),
        )


def insert_pump_event(ts: float, action: str, source: str) -> None:
    with connect() as conn:
        conn.execute(
            "INSERT INTO pump_events(ts, action, source) VALUES (?,?,?)",
            (ts, action, source),
        )


def fetch_history(limit: int = 200) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT ts, moisture, pump, manual FROM readings ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in reversed(rows)]


def fetch_pump_events(limit: int = 50) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT ts, action, source FROM pump_events ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]
