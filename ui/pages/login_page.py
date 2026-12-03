from PyQt5.QtCore import pyqtSignal
from PyQt5.QtWidgets import QHBoxLayout

from models.user import UserProfile
from services.errors import InvalidCredentialsError, ServiceError, ValidationError
from ui.components.buttons import Button
from ui.components.inputs import CheckBox, IconLineEdit
from ui.components.text import LinkLabel, Text
from ui.context import AppContext
from ui.pages.auth_shell import AuthShell


from ui.pages.reset_password_dialog import ResetPasswordDialog  # noqa: E402


class LoginPage(AuthShell):
    authenticated = pyqtSignal(object)
    create_account_requested = pyqtSignal()

    def __init__(self, ctx: AppContext, parent=None):
        super().__init__(parent)
        self._ctx = ctx
        self.add_heading("login.title", "login.subtitle")

        self.email = IconLineEdit("user", "login.email_placeholder")
        self.password = IconLineEdit("shield", "login.password_placeholder", password=True)
        self.add_field("login.email", self.email)
        self.add_field("login.password", self.password)

        self.remember = CheckBox("login.remember")
        forgot = LinkLabel("login.forgot")
        forgot.clicked.connect(self._forgot_password)
        options = QHBoxLayout()
        options.addWidget(self.remember)
        options.addStretch(1)
        options.addWidget(forgot)
        self.form.addLayout(options)
        self.form.addSpacing(18)

        self.message = self.make_message("danger")
        self.form.addWidget(self.message)
        self.form.addSpacing(10)

        self.submit = Button("login.submit", "primary", icon="chevron-right", trailing_icon=True)
        self.submit.setFixedHeight(52)
        self.submit.clicked.connect(self._submit)
        self.form.addWidget(self.submit)
        self.form.addSpacing(26)

        switch = QHBoxLayout()
        switch.addStretch(1)
        switch.addWidget(Text("login.new_here", role="small"))
        switch.addSpacing(6)
        link = LinkLabel("login.create_account")
        link.clicked.connect(self.create_account_requested)
        switch.addWidget(link)
        switch.addStretch(1)
        self.form.addLayout(switch)

        self.email.returnPressed.connect(self.password.setFocus)
        self.password.returnPressed.connect(self._submit)

    def prepare(self, email: str = "", notice_key: str = "") -> None:
        remembered = self._ctx.preferences.remembered_email
        self.email.setText(email or remembered)
        self.remember.setChecked(bool(remembered))
        self.password.clear()
        self.email.set_error(False)
        self.password.set_error(False)
        self.message.hide()
        if notice_key:
            self._show_info(notice_key)

    def _show_info(self, key: str) -> None:
        self.message.set_tone("accent")
        self.show_message(self.message, key)

    def _show_error(self, key: str, fields: tuple[str, ...] = ()) -> None:
        self.message.set_tone("danger")
        self.show_message(self.message, key)
        self.email.set_error("email" in fields)
        self.password.set_error("password" in fields)

    def _submit(self) -> None:
        try:
            user = self._ctx.auth.login(self.email.text(), self.password.text())
        except ValidationError as exc:
            self._show_error(exc.code, (exc.field or "",))
            return
        except InvalidCredentialsError as exc:
            self._show_error(exc.code, ("email", "password"))
            return
        except ServiceError as exc:
            self._show_error(exc.code)
            return
        self._remember(user)
        self.authenticated.emit(user)

    def _forgot_password(self) -> None:
        dialog = ResetPasswordDialog(self._ctx.password_reset, self.email.text(), self.window())
        if dialog.exec_():
            self.password.clear()
            self._show_info("reset.done")

    def _remember(self, user: UserProfile) -> None:
        if self.remember.isChecked():
            self._ctx.preferences.remember_email(user.email)
            self._ctx.preferences.remember_sign_in(user.id)  # stay signed in on this computer
        else:
            self._ctx.preferences.forget_email()
            self._ctx.preferences.forget_sign_in()
