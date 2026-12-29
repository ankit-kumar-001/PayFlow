from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.db import cache
from app.schemas.refund import RefundCreate
from app.services import payment_link_service, refund_service


@pytest.fixture
def refund_state(monkeypatch):
    link = {
        "id": uuid4(),
        "status": "paid",
        "expires_at": None,
    }
    link_id = str(link["id"])
    transaction_id = str(uuid4())
    merchant_id = str(uuid4())
    transaction = {
        "payment_link_id": link["id"],
        "merchant_id": merchant_id,
        "amount": Decimal("100.00"),
        "status": "success",
    }

    # Exercise the real cache encoding/decoding with a stand-in for Redis.
    stored = {}
    redis = Mock()
    redis.get.side_effect = stored.get
    redis.setex.side_effect = lambda key, ttl, value: stored.__setitem__(key, value) or True
    redis.delete.side_effect = lambda key: int(stored.pop(key, None) is not None)
    monkeypatch.setattr(cache, "redis_client", redis)

    get_link = Mock(side_effect=lambda _: link.copy())
    monkeypatch.setattr(refund_service.payment_link_repo, "get_payment_link_by_id", get_link)

    def update_link(link_id, status):
        assert link_id == str(link["id"])
        link["status"] = status
        return link.copy()

    update_status = Mock(side_effect=update_link)
    monkeypatch.setattr(refund_service.payment_link_repo, "update_payment_link_status", update_status)
    monkeypatch.setattr(refund_service.transaction_repo, "get_transaction_by_id", Mock(return_value=transaction))
    sum_refunded = Mock(return_value=Decimal("0.00"))
    monkeypatch.setattr(refund_service.refund_repo, "sum_refunded_for_transaction", sum_refunded)
    refund = {"status": "success"}
    monkeypatch.setattr(refund_service.refund_repo, "create_refund", Mock(return_value=refund))

    return SimpleNamespace(
        link_id=link_id,
        transaction_id=transaction_id,
        merchant_id=merchant_id,
        transaction=transaction,
        redis=redis,
        get_link=get_link,
        update_status=update_status,
        sum_refunded=sum_refunded,
        refund=refund,
    )


@pytest.mark.parametrize("already_refunded", [Decimal("0.00"), Decimal("25.00")])
def test_full_refund_invalidates_cached_paid_link(refund_state, already_refunded):
    state = refund_state
    state.sum_refunded.return_value = already_refunded

    # Prime the same cache used by subsequent payment-link reads.
    assert payment_link_service.get_payment_link(state.link_id)["status"] == "paid"
    assert cache.get_json(f"payment_link:{state.link_id}")["status"] == "paid"

    assert refund_service.create_refund(
        state.transaction_id, state.merchant_id, RefundCreate()
    ) == state.refund

    assert payment_link_service.get_payment_link(state.link_id)["status"] == "refunded"
    state.update_status.assert_called_once_with(link_id=state.link_id, status="refunded")
    state.redis.delete.assert_called_once_with(f"payment_link:{state.link_id}")
    assert state.get_link.call_count == 2


def test_partial_refund_keeps_paid_link_cached(refund_state):
    state = refund_state
    assert payment_link_service.get_payment_link(state.link_id)["status"] == "paid"

    refund_service.create_refund(
        state.transaction_id, state.merchant_id, RefundCreate(amount=Decimal("25.00"))
    )

    state.update_status.assert_not_called()
    state.redis.delete.assert_not_called()
    assert payment_link_service.get_payment_link(state.link_id)["status"] == "paid"
    assert state.get_link.call_count == 1


def test_full_refund_without_payment_link(refund_state):
    state = refund_state
    state.transaction["payment_link_id"] = None

    assert refund_service.create_refund(
        state.transaction_id, state.merchant_id, RefundCreate()
    ) == state.refund

    state.update_status.assert_not_called()
    state.redis.delete.assert_not_called()
