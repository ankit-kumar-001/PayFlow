import pytest
from pydantic import ValidationError

from app.schemas.user import UserSignup


@pytest.mark.parametrize(
    "fields",
    [{}, {"full_name": None}, {"full_name": "Test User"}, {"full_name": "A" * 255}],
)
def test_signup_accepts_optional_full_name(fields):
    signup = UserSignup(email="test@example.com", password="password123", **fields)
    assert signup.full_name == fields.get("full_name")


def test_signup_rejects_overlong_full_name():
    with pytest.raises(ValidationError) as exc:
        UserSignup(email="test@example.com", password="password123", full_name="A" * 256)
    assert exc.value.errors()[0]["loc"] == ("full_name",)
