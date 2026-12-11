import ctypes
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# On Windows MediaPipe must be loaded before PyQt5, otherwise its DLL fails to initialise
# and monitoring cannot start. Done here so every way of starting the app gets it.
try:
    import mediapipe  # noqa: F401,E402
except ImportError:
    pass  # reported later with a clear message when monitoring starts

from PyQt5.QtCore import QLocale, Qt  # noqa: E402
from PyQt5.QtGui import QIcon  # noqa: E402
from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402

from database.db import data_dir, init_db  # noqa: E402
from services.preferences import Preferences  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402
from ui.styles.fonts import load_bundled_fonts  # noqa: E402
from ui.translations.translator import translator  # noqa: E402


def _setup_logging() -> None:
    log_dir = data_dir() / "output" if getattr(sys, "frozen", False) else ROOT / "output"
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(log_dir / "smart_eye.log", encoding="utf-8"), logging.StreamHandler()],
    )


def _install_excepthook() -> None:
    """An unhandled exception inside a Qt slot would otherwise kill the whole desktop app."""

    def hook(exc_type, exc, tb):
        logging.getLogger("smart_eye").error("Unhandled error", exc_info=(exc_type, exc, tb))
        if QApplication.instance() is not None:
            QMessageBox.critical(None, "Smart Eye", f"Unexpected error:\n{exc}\n\nDetails were saved to the log file (output/smart_eye.log)")

    sys.excepthook = hook


def _selftest() -> int:
    """`SmartEye.exe --selftest`: checks the packaged app can start (database, MediaPipe, fonts, window)."""
    import numpy as np
    from PyQt5.QtCore import QTimer

    from database.db import DB_PATH
    from processing.landmark_extractor import LandmarkExtractor

    init_db()
    assert DB_PATH.exists(), "database was not created"
    # the PDF engine must work inside the packaged app (synthetic numbers, used only by this self-test)
    from datetime import datetime, timedelta

    from models.session import SessionRecord
    from services import weekly_report
    from services.pdf_report import build_weekly_pdf

    now = datetime.now()
    sample = [SessionRecord(1, now - timedelta(hours=3), now - timedelta(hours=1), 120, 0.3, 0.4, "Low", 2, [])]
    pdf = build_weekly_pdf(weekly_report.build_summary(sample, now), "Self-test", "", now)
    assert pdf.startswith(b"%PDF"), "PDF engine failed"
    with LandmarkExtractor() as extractor:  # loads the bundled MediaPipe face model
        extractor.extract(np.zeros((480, 640, 3), np.uint8))
    app = QApplication(sys.argv)
    load_bundled_fonts()
    assert (ROOT / "assets" / "logo.png").exists(), "assets missing"
    window = MainWindow()
    window.show()
    QTimer.singleShot(1200, app.quit)
    app.exec_()
    print(f"SELFTEST OK (database: {DB_PATH})")
    return 0


def main() -> int:
    if "--selftest" in sys.argv:
        return _selftest()
    _setup_logging()
    _install_excepthook()
    init_db()  # creates database/app.db from schema.sql if it doesn't exist yet
    preferences = Preferences()
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)
    if sys.platform == "win32":  # lets Windows show our icon in the taskbar instead of python's
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("smarteye.fatigue.gp2")
        except Exception:
            pass
    app = QApplication(sys.argv)
    app.setApplicationName("Smart Eye Fatigue")
    app.setQuitOnLastWindowClosed(False)  # the app keeps running in the tray when its window is hidden
    QLocale.setDefault(QLocale(QLocale.English, QLocale.UnitedStates))  # 0-9 digits, not Arabic-Indic digits

    logo = ROOT / "assets" / "logo.png"
    if logo.exists():
        app.setWindowIcon(QIcon(str(logo)))
    load_bundled_fonts()
    translator.set_language(preferences.language)
    window = MainWindow()
    signed_in = window.try_auto_sign_in()
    start_hidden = "--background" in sys.argv and signed_in and window.tray.available
    window.tray.show()
    if not start_hidden:
        window.show()
    # Quitting (tray menu or last window) must still save the session and release the camera.
    app.aboutToQuit.connect(lambda: window.ctx.session.stop() if window.ctx.session is not None else None)
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
