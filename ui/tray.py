from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import QAction, QMenu, QSystemTrayIcon

from services import autostart
from ui.translations.translator import t, translator


class TrayController(QObject):
    """System-tray icon: keeps the app reachable while its window is hidden and shows Windows notifications."""

    open_requested = pyqtSignal()
    toggle_monitoring_requested = pyqtSignal()
    autostart_toggled = pyqtSignal(bool)
    quit_requested = pyqtSignal()
    notification_clicked = pyqtSignal()

    def __init__(self, icon: QIcon, parent=None):
        super().__init__(parent)
        self.available = QSystemTrayIcon.isSystemTrayAvailable()
        self._monitoring = False
        self._signed_in = False
        self._icon = icon
        self._tray = QSystemTrayIcon(icon, self)
        self._menu = QMenu()
        self._open = QAction(self._menu)
        self._toggle = QAction(self._menu)
        self._autostart = QAction(self._menu)
        self._autostart.setCheckable(True)
        self._quit = QAction(self._menu)
        self._menu.addAction(self._open)
        self._menu.addAction(self._toggle)
        if autostart.supported():
            self._menu.addAction(self._autostart)
        self._menu.addSeparator()
        self._menu.addAction(self._quit)
        self._tray.setContextMenu(self._menu)
        self._open.triggered.connect(self.open_requested)
        self._toggle.triggered.connect(self.toggle_monitoring_requested)
        self._autostart.toggled.connect(self.autostart_toggled)
        self._quit.triggered.connect(self.quit_requested)
        self._tray.activated.connect(self._on_activated)
        self._tray.messageClicked.connect(self.notification_clicked)
        translator.language_changed.connect(lambda _l: self._retranslate())
        self._retranslate()

    def show(self) -> None:
        if self.available:
            self._tray.show()

    def hide(self) -> None:
        self._tray.hide()

    def set_state(self, signed_in: bool, monitoring: bool) -> None:
        self._signed_in, self._monitoring = signed_in, monitoring
        self._retranslate()

    def set_autostart_checked(self, checked: bool) -> None:
        self._autostart.blockSignals(True)
        self._autostart.setChecked(checked)
        self._autostart.blockSignals(False)

    def notify(self, title: str, message: str, milliseconds: int = 10000) -> bool:
        if not self.available or not self._tray.isVisible():
            return False
        self._tray.showMessage(title, message, self._icon, milliseconds)
        return True

    def _on_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.open_requested.emit()

    def _retranslate(self) -> None:
        self._open.setText(t("tray.open"))
        self._toggle.setText(t("tray.stop_monitoring" if self._monitoring else "tray.start_monitoring"))
        self._toggle.setEnabled(self._signed_in)
        self._autostart.setText(t("tray.autostart"))
        self._quit.setText(t("tray.quit"))
        self._tray.setToolTip(t("tray.tooltip_active" if self._monitoring else "tray.tooltip_idle"))
