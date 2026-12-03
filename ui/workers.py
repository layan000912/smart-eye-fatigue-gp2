from typing import Callable

from PyQt5.QtCore import QThread, pyqtSignal


class TaskThread(QThread):
    """Runs a blocking function (sending email) off the UI thread."""

    succeeded = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, function: Callable, parent=None):
        super().__init__(parent)
        self._function = function

    def run(self) -> None:
        try:
            self.succeeded.emit(self._function())
        except Exception as exc:  # shown to the user, never crashes the app
            self.failed.emit(str(exc) or exc.__class__.__name__)
