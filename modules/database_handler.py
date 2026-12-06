"""
SQLite storage for daily metrics, habits and journal entries.

Three small tables, one per concern:
    daily_metrics   -> numbers per day (sleep, energy, ...)
    daily_habits    -> habits marked as done per day
    journal_entries -> free text notes, many per day
"""

import sqlite3
from contextlib import closing

from modules import constants


def get_connection() -> sqlite3.Connection:
    # read the path at call time so tests can point it to a temp file
    conn = sqlite3.connect(constants.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with closing(get_connection()) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS daily_metrics (
                day   TEXT NOT NULL,
                key   TEXT NOT NULL,
                value REAL NOT NULL,
                PRIMARY KEY (day, key)
            );

            CREATE TABLE IF NOT EXISTS daily_habits (
                day TEXT NOT NULL,
                key TEXT NOT NULL,
                PRIMARY KEY (day, key)
            );

            CREATE TABLE IF NOT EXISTS journal_entries (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                day        TEXT NOT NULL,
                text       TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()


# --- WRITE ---

def save_metric(day: str, key: str, value: float) -> None:
    # logging the same metric twice on one day overwrites the old value
    with closing(get_connection()) as conn:
        conn.execute("""
            INSERT INTO daily_metrics (day, key, value) VALUES (?, ?, ?)
            ON CONFLICT(day, key) DO UPDATE SET value = excluded.value
        """, (day, key, value))
        conn.commit()


def save_habit(day: str, key: str) -> None:
    with closing(get_connection()) as conn:
        conn.execute("INSERT OR IGNORE INTO daily_habits (day, key) VALUES (?, ?)", (day, key))
        conn.commit()


def save_journal_entry(day: str, text: str) -> None:
    with closing(get_connection()) as conn:
        conn.execute("INSERT INTO journal_entries (day, text) VALUES (?, ?)", (day, text))
        conn.commit()


# --- READ ---

def get_metrics(start_day: str, end_day: str) -> dict[str, dict[str, float]]:
    """Returns {day: {metric_key: value}} for the inclusive range."""
    with closing(get_connection()) as conn:
        rows = conn.execute("""
            SELECT day, key, value FROM daily_metrics
            WHERE day BETWEEN ? AND ?
            ORDER BY day
        """, (start_day, end_day)).fetchall()

    metrics: dict[str, dict[str, float]] = {}
    for row in rows:
        metrics.setdefault(row["day"], {})[row["key"]] = row["value"]
    return metrics


def get_habits(start_day: str, end_day: str) -> dict[str, list[str]]:
    """Returns {day: [habit_key, ...]} for the inclusive range."""
    with closing(get_connection()) as conn:
        rows = conn.execute("""
            SELECT day, key FROM daily_habits
            WHERE day BETWEEN ? AND ?
            ORDER BY day, key
        """, (start_day, end_day)).fetchall()

    habits: dict[str, list[str]] = {}
    for row in rows:
        habits.setdefault(row["day"], []).append(row["key"])
    return habits


def get_journal_entries(start_day: str, end_day: str) -> dict[str, list[str]]:
    """Returns {day: [entry_text, ...]} for the inclusive range."""
    with closing(get_connection()) as conn:
        rows = conn.execute("""
            SELECT day, text FROM journal_entries
            WHERE day BETWEEN ? AND ?
            ORDER BY day, id
        """, (start_day, end_day)).fetchall()

    entries: dict[str, list[str]] = {}
    for row in rows:
        entries.setdefault(row["day"], []).append(row["text"])
    return entries
