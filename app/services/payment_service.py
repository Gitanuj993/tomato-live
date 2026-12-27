# not implementeed
# import hashlib
# import hmac
# import json
# import time

# from pydantic import BaseModel, Field, ValidationError
# from sqlalchemy import update
# from sqlalchemy.exc import IntegrityError
# from sqlalchemy.ext.asyncio import AsyncSession

# from app.core.errors import AppError
# from app.db.models.order import Order, PaymentEvent
# from app.db.models.user import utcnow

# SUPPORTED_TYPE = "payment.succeeded"


# class PaymentData(BaseModel):
#     order_id: str
#     amount: float = Field(ge=0)


# class PaymentSucceeded(BaseModel):
#     id: str = Field(min_length=1, max_length=100)
#     type: str
#     data: PaymentData


# # ---- signature --------------------------------------------------------------

# def sign_webhook(secret: str, raw_body: bytes, timestamp: int | None = None) -> str:
#     """Build an X-Signature header value: `t=<unix>,v1=<hex HMAC-SHA256(secret, "<t>.<body>")>`.
#     Used by tests and the mock payment provider."""
#     t = int(time.time()) if timestamp is None else timestamp
#     mac = hmac.new(secret.encode(), f"{t}.".encode() + raw_body, hashlib.sha256)
#     return f"t={t},v1={mac.hexdigest()}"


# def _parse_header(header: str) -> tuple[int, list[str]]:
#     timestamp: int | None = None
#     signatures: list[str] = []
#     for part in header.split(","):
#         key, _, value = part.strip().partition("=")
#         if key == "t":
#             try:
#                 timestamp = int(value)
#             except ValueError:
#                 pass
#         elif key == "v1" and value:
#             signatures.append(value)
#     if timestamp is None or not signatures:
#         raise AppError(401, "INVALID_SIGNATURE", "Malformed X-Signature header")
#     return timestamp, signatures


# def verify_webhook(
#     secret: str, raw_body: bytes, header: str | None, tolerance_seconds: int,
#     now: float | None = None,
# ) -> None:
#     """Raises AppError(401) unless the signature is valid and fresh.

#     The HMAC covers the timestamp too, so an attacker cannot refresh an old signed
#     request by editing `t`. The signature is computed over the raw bytes exactly as
#     received; the body is never parsed before this check passes.
#     """
#     if not header:
#         raise AppError(401, "INVALID_SIGNATURE", "Missing X-Signature header")
#     timestamp, candidates = _parse_header(header)

#     expected = hmac.new(
#         secret.encode(), f"{timestamp}.".encode() + raw_body, hashlib.sha256
#     ).hexdigest()
#     if not any(hmac.compare_digest(expected, c) for c in candidates):
#         raise AppError(401, "INVALID_SIGNATURE", "Signature does not match")

#     current = time.time() if now is None else now
#     if abs(current - timestamp) > tolerance_seconds:
#         raise AppError(401, "STALE_SIGNATURE", "Webhook timestamp is outside the allowed window")


# # ---- processing -------------------------------------------------------------

# def parse_event(raw_body: bytes) -> PaymentSucceeded | None:
#     """Returns the event, or None for event types we deliberately ignore."""
#     try:
#         doc = json.loads(raw_body)
#     except ValueError:
#         raise AppError(422, "VALIDATION_ERROR", "Body is not valid JSON")
#     if not isinstance(doc, dict):
#         raise AppError(422, "VALIDATION_ERROR", "Body must be a JSON object")
#     if doc.get("type") != SUPPORTED_TYPE:
#         return None
#     try:
#         return PaymentSucceeded.model_validate(doc)
#     except ValidationError as e:
#         details = [
#             {"field": ".".join(str(p) for p in err["loc"]), "message": err["msg"]}
#             for err in e.errors()
#         ]
#         raise AppError(422, "VALIDATION_ERROR", "Invalid webhook payload", details)


# async def process_payment_succeeded(db: AsyncSession, event: PaymentSucceeded) -> str:
#     """Mark the order paid, exactly once. Returns "processed", "duplicate" or "already_paid"."""
#     order = await db.get(Order, event.data.order_id)
#     if order is None:
#         raise AppError(404, "ORDER_NOT_FOUND", "Order not found")

#     amount_cents = round(event.data.amount * 100)
#     if amount_cents != order.total_cents:
#         raise AppError(
#             422,
#             "AMOUNT_MISMATCH",
#             "Payment amount does not match the order total",
#             {"expected": order.total_cents / 100, "received": event.data.amount},
#         )

#     db.add(PaymentEvent(id=event.id, order_id=order.id, amount_cents=amount_cents))
#     try:
#         # Flushes the event insert. If this event id was already stored, this raises.
#         await db.flush()
#     except IntegrityError:
#         await db.rollback()
#         return "duplicate"

#     # Compare-and-set: only the first payment for an order flips PENDING -> PAID.
#     result = await db.execute(
#         update(Order)
#         .where(Order.id == order.id, Order.payment_status == "PENDING")
#         .values(payment_status="PAID", paid_at=utcnow(), updated_at=utcnow())
#     )
#     await db.commit()
#     return "processed" if result.rowcount == 1 else "already_paid"
