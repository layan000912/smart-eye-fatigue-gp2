"""Generate screenshots of all app pages and check for gross layout clipping.
Run from project root: python diagnostics/ui_visual_smoke.py
Screenshots are written to output/ui_visual_check/. Requires the project's GUI dependencies.
"""
import os
import sys
from pathlib import Path

# Offscreen mode permits automated screenshots on CI; it does not replace a real Windows visual check.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    from PyQt5.QtWidgets import QApplication
except Exception as exc:
    print(f"FAIL: PyQt5 is unavailable: {exc}")
    print("Use Python 3.12 and install requirements.txt before running this diagnostic.")
    raise SystemExit(2)

from database.db import init_db
from ui.main_window import MainWindow
from ui.styles.fonts import load_bundled_fonts


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    init_db()
    load_bundled_fonts()
    window = MainWindow()
    window.resize(1100, 720)
    window.show()
    app.processEvents()
    out = ROOT / "output" / "ui_visual_check"
    out.mkdir(parents=True, exist_ok=True)
    failures = []

    # Login/register pages and each authenticated page are captured separately.
    captures = [("login", window.login_page), ("register", window.register_page)]
    for name, page in captures:
        window.root_stack.setCurrentWidget(page)
        app.processEvents()
        if not window.grab().save(str(out / f"{name}.png")):
            failures.append(f"Could not save {name} screenshot")

    window.root_stack.setCurrentWidget(window.app_shell)
    for name, page in window._pages.items():
        window.page_stack.setCurrentWidget(page)
        app.processEvents()
        if not window.grab().save(str(out / f"{name}.png")):
            failures.append(f"Could not save {name} screenshot")
        # Check direct visible children don't extend outside the page viewport by a large amount.
        page_rect = page.rect()
        for child in page.findChildren(__import__('PyQt5.QtWidgets', fromlist=['QWidget']).QWidget):
            if not child.isVisible() or child.width() <= 0 or child.height() <= 0:
                continue
            rect = child.geometry()
            if rect.width() > page_rect.width() + 80 and child.parentWidget() is page:
                failures.append(f"{name}: direct child {child.objectName() or child.__class__.__name__} wider than page")
    window.close()
    app.processEvents()
    print(f"Screenshots saved to: {out}")
    print("Captured: login, register, dashboard, reports, break, settings")
    if failures:
        for failure in failures:
            print("FAIL:", failure)
        return 1
    print("PASS: screenshots generated and no gross direct-child width overflow found.")
    print("NOTE: inspect the PNGs and repeat on a real Windows laptop; offscreen checks cannot assess fonts/scaling perfectly.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
