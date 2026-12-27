import pytest
from fastapi import HTTPException
from psycopg2 import OperationalError
from psycopg2.errors import UniqueViolation

from app.schemas.user import UserSignup
from app.services import auth_service


def _signup_data():
    return UserSignup(
        email="race@example.com",
        password="secret123",
        full_name="Race User",
    )


def _prepare_signup(monkeypatch, create_user):
    monkeypatch.setattr(auth_service.user_repo, "get_user_by_email", lambda email: None)
    monkeypatch.setattr(auth_service.security, "get_password_hash", lambda password: "hashed")
    monkeypatch.setattr(auth_service.user_repo, "create_user", create_user)


def test_signup_duplicate_email_race_returns_clean_error(monkeypatch):
    def create_user(**kwargs):
        raise UniqueViolation("duplicate key value violates unique constraint")

    _prepare_signup(monkeypatch, create_user)

    with pytest.raises(HTTPException) as exc_info:
        auth_service.signup(_signup_data())

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "Email already registered"


def test_signup_unrelated_database_error_propagates(monkeypatch):
    def create_user(**kwargs):
        raise OperationalError("connection failed")

    _prepare_signup(monkeypatch, create_user)

    with pytest.raises(OperationalError):
        auth_service.signup(_signup_data())
