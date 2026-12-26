from typing import Optional
from decimal import Decimal
from pydantic import BaseModel, Field, field_validator
from datetime import datetime
from uuid import UUID

class PaySimulationRequest(BaseModel):
    payment_method: str = Field(..., max_length=100)
    simulate_failure: bool = False

    @field_validator("payment_method")
    @classmethod
    def _not_blank(cls, v):
        if not v.strip():
            raise ValueError("payment_method must not be blank")
        return v

class TransactionOut(BaseModel):
    id: UUID
    payment_link_id: Optional[UUID]
    merchant_id: UUID
    amount: Decimal
    currency: str
    status: str
    payment_method: Optional[str] = None
    created_at: datetime

class TransactionListResponse(BaseModel):
    items: list[TransactionOut]
    total: int
    limit: int
    offset: int

class TransactionSummaryOut(BaseModel):
    status: str
    total_count: int
    total_amount: Decimal
