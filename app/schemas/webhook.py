from typing import List, Literal, Optional
from pydantic import BaseModel, field_validator
from datetime import datetime
from uuid import UUID

EventName = Literal["payment.success", "payment.failed", "refund.success"]

class WebhookCreate(BaseModel):
    url: str
    events: List[EventName]

    @field_validator("events")
    @classmethod
    def check_events(cls, events):
        if not events:
            raise ValueError("events must not be empty")
        return list(dict.fromkeys(events))

class WebhookOut(BaseModel):
    id: UUID
    url: str
    events: List[str]
    is_active: bool
    created_at: datetime
    secret: Optional[str] = None
