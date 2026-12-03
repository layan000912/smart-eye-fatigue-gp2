import os
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication  # noqa: E402

from database.db import SCHEMA_PATH  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def qt_app():
    """One QApplication for the whole run, so module-level Qt objects outlive each test."""
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture
def conn():
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys = ON")
    connection.row_factory = sqlite3.Row
    with open(SCHEMA_PATH, "r", encoding="utf-8") as handle:
        connection.executescript(handle.read())
    yield connection
    connection.close()
