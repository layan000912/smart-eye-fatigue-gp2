from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout

from services.errors import ServiceError
from ui.components.buttons import Button
from ui.components.inputs import IconLineEdit
from ui.components.text import LinkLabel, Text
from ui.context import AppContext
from ui.pages.auth_shell import AuthShell


class RegisterPage(AuthShell):
    registered = pyqtSignal(str)
    login_requested = pyqtSignal()

    def __init__(self, ctx: AppContext, parent=None):
        super().__init__(parent)
        self._ctx = ctx
        self.add_heading("register.title", "register.subtitle")

        self.name = IconLineEdit("user", "register.name_placeholder")
        self.email = IconLineEdit("mail", "login.email_placeholder")
        self.password = IconLineEdit("lock", "register.password_placeholder", password=True)
        self.confirm = IconLineEdit("shield", "register.confirm_placeholder", password=True)
        self._fields = {"name": self.name, "email": self.email, "password": self.password, "confirm": self.confirm}
        self.add_field("register.name", self.name)
        self.add_field("login.email", self.email)
        self.add_field("login.password", self.password)
        self.add_field("register.confirm", self.confirm)

        self.message = self.make_message("danger")
        self.form.addWidget(self.message)
        self.form.addSpacing(10)

        self.submit = Button("register.submit", "primary", icon="chevron-right", trailing_icon=True)
        self.submit.setFixedHeight(52)
        self.submit.clicked.connect(self._submit)
        self.form.addWidget(self.submit)
        self.form.addSpacing(24)

        switch = QHBoxLayout()
        switch.addStretch(1)
        switch.addWidget(Text("register.have_account", role="small"))
        switch.addSpacing(6)
        link = LinkLabel("register.sign_in")
        link.clicked.connect(self.login_requested)
        switch.addWidget(link)
        switch.addStretch(1)
        self.form.addLayout(switch)

        self.name.returnPressed.connect(self.email.setFocus)
        self.email.returnPressed.connect(self.password.setFocus)
        self.password.returnPressed.connect(self.confirm.setFocus)
        self.confirm.returnPressed.connect(self._submit)

    def prepare(self) -> None:
        for field in self._fields.values():
            field.clear()
            field.set_error(False)
        self.message.hide()

    def _show_error(self, key: str, field: str = "") -> None:
        self.show_message(self.message, key)
        for name, widget in self._fields.items():
            widget.set_error(name == field)

    def _submit(self) -> None:
        try:
            user = self._ctx.auth.register(
                self.name.text(), self.email.text(), self.password.text(), self.confirm.text()
            )
        except ServiceError as exc:
            self._show_error(exc.code, exc.field or "")
            return
        self.registered.emit(user.email)
