import pytest
from pydantic import ValidationError
from app.schemas.webhook import WebhookCreate

URL = "https://example.com/hook"

def test_valid_events_remove_duplicates():
    hook = WebhookCreate(url=URL, events=["payment.success", "payment.success"])
    assert hook.events == ["payment.success"]

@pytest.mark.parametrize("events", [[], ["payment.sucess"]])
def test_invalid_events(events):
    with pytest.raises(ValidationError):
        WebhookCreate(url=URL, events=events)