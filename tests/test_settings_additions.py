import pytest
from PyQt5.QtWidgets import QApplication

from database import crud
from services.auth_service import AuthService
from services.errors import ServiceError


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_change_password_requires_the_current_one(conn):
    auth = AuthService(conn)
    profile = auth.register("sara", "sara@example.com", "Passw0rd!123", "Passw0rd!123")
    with pytest.raises(ServiceError):
        auth.change_password(profile.email, "wrong-password", "NewPassw0rd!9", "NewPassw0rd!9")
    with pytest.raises(ServiceError):  # too short / mismatch are still rejected
        auth.change_password(profile.email, "Passw0rd!123", "short", "short")
    auth.change_password(profile.email, "Passw0rd!123", "NewPassw0rd!9", "NewPassw0rd!9")
    assert auth.login(profile.email, "NewPassw0rd!9").id == profile.id


def test_csv_export_contains_only_the_users_own_sessions(app, conn, monkeypatch, tmp_path):
    import ui.weekly_controller as wc
    from services.preferences import Preferences
    from services.report_service import ReportService

    auth = AuthService(conn)
    mine = auth.register("sara", "sara@example.com", "Passw0rd!123", "Passw0rd!123")
    other = auth.register("noura", "noura@example.com", "Passw0rd!123", "Passw0rd!123")
    for user, blinks in ((mine, 111), (other, 999)):
        sid = crud.start_session(user.id, conn)
        crud.end_session(sid, blinks, 0.3, 0.4, "Low", 1, conn)
    monkeypatch.setattr(wc, "reports_folder", lambda: tmp_path)
    controller = wc.WeeklyReportController(ReportService(conn), Preferences())
    path = controller.export_csv(mine)
    text = path.read_text(encoding="utf-8-sig")
    assert ",111," in text and ",999," not in text
