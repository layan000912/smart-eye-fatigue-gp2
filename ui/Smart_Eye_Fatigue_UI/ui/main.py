import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt5.QtWidgets import QApplication  # noqa: E402

from database.db import init_db  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402


def main() -> int:
    init_db()  # creates database/app.db from schema.sql if it doesn't exist yet
    app = QApplication(sys.argv)
    app.setApplicationName("Smart Eye Fatigue")
    window = MainWindow()
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
