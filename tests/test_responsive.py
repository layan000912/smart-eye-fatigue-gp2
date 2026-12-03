"""Regression tests for the start-up crash on small windows and for the new screen-fit logic."""
import pytest
from PyQt5.QtWidgets import QApplication

from database import crud
from ui.components.sidebar import Sidebar


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_sidebar_compact_mode_does_not_crash(app):
    sidebar = Sidebar()
    sidebar.set_compact(True)    # used to raise AttributeError: 'QVBoxLayout' has no attribute 'setVisible'
    sidebar.set_compact(False)


def test_main_window_survives_every_window_width(app, monkeypatch, tmp_path):
    import database.db as db

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    from ui.main_window import MainWindow

    window = MainWindow()
    window.show()
    for width, height in ((1366, 768), (1179, 700), (1000, 600), (760, 520), (1500, 900)):
        window.resize(width, height)
        app.processEvents()
        assert window.sidebar.width() > 0


def test_new_accounts_get_quiet_banner_notifications(conn):
    from services.auth_service import AuthService
    from services.settings_service import SettingsService

    profile = AuthService(conn).register("sara", "sara@example.com", "Passw0rd!123", "Passw0rd!123")
    assert SettingsService(conn).load(profile.id).notification_mode == "Banner"


def test_settings_card_is_as_tall_as_the_tab_not_the_tallest_tab(app, monkeypatch, tmp_path):
    import database.db as db

    monkeypatch.setattr(db, "DB_PATH", tmp_path / "s.db")
    from ui.pages.settings_page import _AutoHeightStack
    from PyQt5.QtWidgets import QLabel, QWidget, QVBoxLayout

    stack = _AutoHeightStack()
    short, tall = QWidget(), QWidget()
    QVBoxLayout(short).addWidget(QLabel("short"))
    layout = QVBoxLayout(tall)
    for i in range(30):
        layout.addWidget(QLabel(f"row {i}"))
    stack.addWidget(short)
    stack.addWidget(tall)
    stack.resize(400, 100)
    stack.show()
    app.processEvents()
    assert stack.sizeHint().height() < 100       # follows the short page
    stack.setCurrentIndex(1)
    app.processEvents()
    assert stack.sizeHint().height() > 300       # and the tall one when it is shown
