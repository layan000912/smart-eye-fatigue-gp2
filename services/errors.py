from typing import Optional


class ServiceError(Exception):
    def __init__(self, code: str = "error.unexpected", field: Optional[str] = None):
        super().__init__(code)
        self.code = code
        self.field = field


class ValidationError(ServiceError):
    pass


class InvalidCredentialsError(ServiceError):
    def __init__(self, code: str = "error.invalid_credentials"):
        super().__init__(code)
