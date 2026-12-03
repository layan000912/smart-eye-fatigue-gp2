from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QDialog, QHBoxLayout, QVBoxLayout, QWidget

from services.errors import ServiceError
from services.password_reset import MODE_EMAILED, PasswordResetService
from ui.components.buttons import Button
from ui.components.inputs import IconLineEdit
from ui.components.text import Text


def field_block(label: Text, field: QWidget) -> QWidget:
    block = QWidget()
    inner = QVBoxLayout(block)
    inner.setContentsMargins(0, 0, 0, 14)
    inner.setSpacing(6)
    inner.addWidget(label)
    inner.addWidget(field)
    return block


class ResetPasswordDialog(QDialog):
    def __init__(self, service: PasswordResetService, email: str = "", parent=None):
        super().__init__(parent)
        self._service = service
        self._mode = None
        self.setObjectName("Root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setModal(True)
        self.setFixedWidth(460)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 28, 30, 26)
        layout.setSpacing(0)
        layout.addWidget(Text("reset.title", role="heading"))
        layout.addSpacing(8)
        layout.addWidget(Text("reset.subtitle", role="body", wrap=True))
        layout.addSpacing(20)

        self.email = IconLineEdit("mail", "login.email_placeholder")
        self.email.setText(email)
        layout.addWidget(field_block(Text("login.email", role="label"), self.email))

        self.step2 = []
        self.blocks = {}
        self.code = IconLineEdit("lock", "reset.code_placeholder")
        self.password = IconLineEdit("shield", "reset.new_password", password=True)
        self.confirm = IconLineEdit("shield", "reset.confirm", password=True)
        self.code_label = Text("reset.code", role="label")
        for label, field in (
            (self.code_label, self.code),
            (Text("reset.new_password", role="label"), self.password),
            (Text("reset.confirm", role="label"), self.confirm),
        ):
            block = field_block(label, field)
            self.blocks[field] = block
            layout.addWidget(block)
            self.step2.append(block)
        for block in self.step2:
            block.hide()

        self.message = Text(role="small_strong", tone="danger", wrap=True, text="")
        self.message.hide()
        layout.addWidget(self.message)
        layout.addSpacing(12)

        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        self.primary = Button("reset.continue", "primary")
        self.primary.setFixedHeight(46)
        cancel = Button("reset.cancel", "secondary")
        cancel.setFixedHeight(46)
        buttons.addWidget(self.primary, 1)
        buttons.addWidget(cancel)
        layout.addLayout(buttons)
        self.primary.clicked.connect(self._on_primary)
        cancel.clicked.connect(self.reject)
        self.email.returnPressed.connect(self._on_primary)

    def _show(self, key: str, tone: str, **values) -> None:
        self.message.set_tone(tone)
        self.message.set_key(key, **values)
        self.message.show()

    def _on_primary(self) -> None:
        if self._mode is None:
            self._request_code()
        else:
            self._submit()

    def _request_code(self) -> None:
        try:
            self._mode = self._service.request(self.email.text())
        except ServiceError as exc:
            self._show(exc.code, "danger")
            return
        self.email.set_error(False)
        for block in self.step2:
            block.show()
        emailed = self._mode == MODE_EMAILED
        self.blocks[self.code].setVisible(emailed)
        self._show("reset.code_sent" if emailed else "reset.offline_notice", "accent", email=self.email.text().strip())
        self.primary.bind("reset.submit")
        (self.code if emailed else self.password).setFocus()

    def _submit(self) -> None:
        email = self.email.text()
        try:
            if self._mode == MODE_EMAILED:
                self._service.reset_with_code(email, self.code.text(), self.password.text(), self.confirm.text())
            else:
                self._service.reset_offline(email, self.password.text(), self.confirm.text())
        except ServiceError as exc:
            self._show(exc.code, "danger")
            return
        self.accept()
