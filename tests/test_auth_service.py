import pytest

from services.auth_service import AuthService
from services.errors import InvalidCredentialsError, ServiceError, ValidationError


def test_register_creates_profile(conn):
    auth = AuthService(conn)
    user = auth.register("Sara Ahmed", "sara@example.com", "secret123", "secret123")
    assert user.name == "Sara Ahmed"
    assert user.email == "sara@example.com"
    assert user.id > 0


def test_register_rejects_duplicate_email(conn):
    auth = AuthService(conn)
    auth.register("Sara Ahmed", "sara@example.com", "secret123", "secret123")
    with pytest.raises(ServiceError) as excinfo:
        auth.register("Someone Else", "sara@example.com", "secret123", "secret123")
    assert excinfo.value.code == "error.duplicate_email"


def test_register_rejects_duplicate_name(conn):
    auth = AuthService(conn)
    auth.register("Sara Ahmed", "sara@example.com", "secret123", "secret123")
    with pytest.raises(ServiceError) as excinfo:
        auth.register("Sara Ahmed", "other@example.com", "secret123", "secret123")
    assert excinfo.value.code == "error.duplicate_name"


def test_register_rejects_password_mismatch(conn):
    auth = AuthService(conn)
    with pytest.raises(ValidationError) as excinfo:
        auth.register("Sara Ahmed", "sara@example.com", "secret123", "different")
    assert excinfo.value.field == "confirm"


def test_register_rejects_short_password(conn):
    auth = AuthService(conn)
    with pytest.raises(ValidationError) as excinfo:
        auth.register("Sara Ahmed", "sara@example.com", "short", "short")
    assert excinfo.value.code == "error.password_short"


def test_login_succeeds_with_correct_password(conn):
    auth = AuthService(conn)
    auth.register("Sara Ahmed", "sara@example.com", "secret123", "secret123")
    user = auth.login("sara@example.com", "secret123")
    assert user.email == "sara@example.com"


def test_login_rejects_wrong_password(conn):
    auth = AuthService(conn)
    auth.register("Sara Ahmed", "sara@example.com", "secret123", "secret123")
    with pytest.raises(InvalidCredentialsError):
        auth.login("sara@example.com", "wrongpass")


def test_login_rejects_unknown_email(conn):
    auth = AuthService(conn)
    with pytest.raises(InvalidCredentialsError):
        auth.login("missing@example.com", "secret123")


def test_rename_updates_profile(conn):
    auth = AuthService(conn)
    user = auth.register("Sara Ahmed", "sara@example.com", "secret123", "secret123")
    renamed = auth.rename(user.id, "Sara A.")
    assert renamed.name == "Sara A."


def test_rename_rejects_taken_name(conn):
    auth = AuthService(conn)
    auth.register("Sara Ahmed", "sara@example.com", "secret123", "secret123")
    other = auth.register("Omar Khaled", "omar@example.com", "secret123", "secret123")
    with pytest.raises(ServiceError) as excinfo:
        auth.rename(other.id, "Sara Ahmed")
    assert excinfo.value.code == "error.duplicate_name"
