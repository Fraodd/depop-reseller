"""SQLite connection with WAL and schema initialization."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path
from typing import Iterator


def _schema_path() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "depop_reseller" / "storage" / "schema.sql"
    return Path(__file__).with_name("schema.sql")


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_schema(conn: sqlite3.Connection) -> None:
    sql = _schema_path().read_text(encoding="utf-8")
    conn.executescript(sql)
    conn.commit()


def ensure_schema(conn: sqlite3.Connection) -> None:
    row = conn.execute("PRAGMA user_version").fetchone()
    version = row[0] if row else 0
    if version < 1:
        init_schema(conn)


def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Cursor]:
    try:
        yield conn.cursor()
        conn.commit()
    except Exception:
        conn.rollback()
        raise
