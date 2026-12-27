# not implemented
from typing import Literal

from fastapi import APIRouter, Header
from pydantic import BaseModel

from app.core.errors import not_implemented

router = APIRouter(prefix="/payments", tags=["payments"])


class PaymentData(BaseModel):
    order_id: str
    amount: float


class WebhookEvent(BaseModel):
    id: str
    type: Literal["payment.succeeded"]
    data: PaymentData


@router.post("/webhook")
async def payment_webhook(
    event: WebhookEvent,
    x_signature: str = Header(alias="X-Signature"),
):
    # M3: verify HMAC over "<t>.<raw body>" using the raw request bytes,
    # reject stale timestamps, dedupe on event id.
    raise not_implemented("M3")