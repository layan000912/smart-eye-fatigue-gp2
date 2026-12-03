import os
import sqlite3
import sys
from pathlib import Path


def data_dir() -> Path:
    """Where the database/log live. Source run: next to the code. Packaged .exe: %LOCALAPPDATA%\\SmartEyeFatigue
    (the install folder may be read-only and would be wiped on update)."""
    if getattr(sys, "frozen", False):
        return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "SmartEyeFatigue"
    return Path(__file__).resolve().parent


DB_PATH = data_dir() / "app.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_connection(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    conn = get_connection(db_path)
    try:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        conn.commit()
    finally:
        conn.close()
