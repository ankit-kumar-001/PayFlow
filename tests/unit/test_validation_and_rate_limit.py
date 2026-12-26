import pytest
from pydantic import ValidationError

from app.schemas.payment_link import PaymentLinkCreate
from app.schemas.transaction import PaySimulationRequest
from app.middleware import rate_limiter


def _link(**kw):
    return PaymentLinkCreate(amount="10", currency="USD", **kw)


@pytest.mark.parametrize("v", [1, 525600, None])
def test_expiry_ok(v):
    assert _link(expires_in_minutes=v).expires_in_minutes == v


@pytest.mark.parametrize("v", [0, -1, 525601, 10**12])
def test_expiry_rejected(v):
    with pytest.raises(ValidationError):
        _link(expires_in_minutes=v)


@pytest.mark.parametrize("m", ["card", "x", "a" * 100])
def test_method_ok(m):
    assert PaySimulationRequest(payment_method=m).payment_method == m


@pytest.mark.parametrize("m", ["", "   ", "\t\n", "a" * 101])
def test_method_rejected(m):
    with pytest.raises(ValidationError):
        PaySimulationRequest(payment_method=m)


class _Redis:
    def incr(self, k):
        return 99

    def expire(self, k, s):
        pass


class _Req:
    headers = {"x-api-key": "k"}
    client = None


@pytest.mark.parametrize("now,expected", [(120.0, 60), (150.5, 30), (179.9, 1), (179.999, 1)])
def test_retry_after_is_remaining_window(monkeypatch, now, expected):
    monkeypatch.setattr(rate_limiter, "redis_client", _Redis())
    monkeypatch.setattr(rate_limiter.time, "time", lambda: now)
    with pytest.raises(rate_limiter.HTTPException) as e:
        rate_limiter.rate_limit(1, 60)(_Req())
    assert e.value.headers["Retry-After"] == str(expected)
