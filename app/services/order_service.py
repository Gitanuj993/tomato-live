import logging

from sqlalchemy import exc

from app import db

logger = logging.getLogger(__name__)
#
import hashlib
import json

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import Principal
from app.core.errors import AppError
from app.db.models.order import IdempotencyKey, Order, OrderEvent
from app.db.models.user import Restaurant, Role, new_id, utcnow
from app.services import state_machine as sm
from app.services.state_machine import OrderStatus


def _request_hash(payload: dict) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


async def create_order(
    db: AsyncSession, customer_id: str, idempotency_key: str, payload: dict
) -> tuple[Order, bool]:
    """Create an order exactly once per (customer, Idempotency-Key).

    Returns (order, created). `created` is False when this is a replay of an earlier request.
    """
    restaurant = await db.get(Restaurant, payload["restaurant_id"])
    if restaurant is None:
        raise AppError(404, "RESTAURANT_NOT_FOUND", "Restaurant not found")

    # The server computes the total. A client-supplied total is never trusted.
    total_cents = sum(
        round(i["unit_price"] * 100) * i["quantity"] for i in payload["items"]
    )

    order = Order(
        id=new_id(),
        customer_id=customer_id,
        restaurant_id=restaurant.user_id,
        status=OrderStatus.PLACED.value,
        payment_status="PENDING",
        total_cents=total_cents,
        items=payload["items"],
        delivery_lat=payload["delivery_lat"],
        delivery_lng=payload["delivery_lng"],
    )
    req_hash = _request_hash(payload)
    result = await db.execute(
    select(IdempotencyKey).where(
        IdempotencyKey.user_id == customer_id,
        IdempotencyKey.key == idempotency_key,
    )
)

    existing = result.scalar_one_or_none()
    if existing:
        if existing.request_hash != req_hash:
            raise AppError(
            409,
            "IDEMPOTENCY_KEY_REUSED",
            "This Idempotency-Key was already used with a different request body",
            )

        order = await db.get(Order, existing.order_id)
        raise AppError(
                    200,
                    "Order is replayed",
                    "Order is already created,no need to order again!",
                    )
    

    db.add(order)
    # Persist the order first within the current transaction.
    # This does NOT commit the transaction.
    await db.flush()
    
    db.add(
        IdempotencyKey(
            user_id=customer_id, key=idempotency_key, request_hash=req_hash, order_id=order.id
        )
    )
    db.add(
        OrderEvent(
            order_id=order.id,
            from_status=None,
            to_status=OrderStatus.PLACED.value,
            actor_id=customer_id,
            actor_role=Role.CUSTOMER.value,
        )
    )
    try:
        await db.commit()
        return order, True
    
    except IntegrityError as exc:
        logger.exception(
            "Order creation failed due to database integrity error: %s",
            exc.orig,
                )
        await db.rollback()

    result = await db.execute(
        select(IdempotencyKey).where(
            IdempotencyKey.user_id == customer_id, IdempotencyKey.key == idempotency_key
        )
    )
    existing = result.scalar_one_or_none()
    if existing is None:
        raise AppError(409, "CONFLICT", "Could not create the order, please retry")
    if existing.request_hash != req_hash:
        raise AppError(
            409,
            "IDEMPOTENCY_KEY_REUSED",
            "This Idempotency-Key was already used with a different request body",
        )
    return await db.get(Order, existing.order_id), False


async def get_order(db: AsyncSession, order_id: str) -> Order:
    order = await db.get(Order, order_id)
    if order is None:
        raise AppError(404, "ORDER_NOT_FOUND", "Order not found")
    return order


def _relation(principal: Principal, order: Order) -> dict[str, bool]:
    return {
        "is_customer": principal.id == order.customer_id,
        "is_restaurant": principal.id == order.restaurant_id,
        "is_rider": order.rider_id is not None and principal.id == order.rider_id,
    }


def ensure_can_view(principal: Principal, order: Order) -> None:
    if principal.role == Role.ADMIN or any(_relation(principal, order).values()):
        return
    raise AppError(403, "FORBIDDEN", "You do not have access to this order")


async def change_status(
    db: AsyncSession, principal: Principal, order_id: str, target: OrderStatus
) -> Order:
    order = await get_order(db, order_id)
    ensure_can_view(principal, order)  # strangers learn nothing about the order's state

    current = OrderStatus(order.status)
    sm.ensure_legal(current, target)  # 409 for impossible moves

    rel = _relation(principal, order)
    if not sm.actor_may(role=principal.role, current=current, target=target, **rel):
        raise AppError(
            403, "FORBIDDEN", f"Your role cannot move this order to {target.value}"
        )

    # An order is only accepted after the payment provider confirmed payment (M3).
    if target == OrderStatus.ACCEPTED and order.payment_status != "PAID":
        raise AppError(
            409, "PAYMENT_REQUIRED", "The order cannot be accepted until payment succeeds"
        )

    # Compare-and-set: the update only applies if the status is still what we read.
    # Two racing requests cannot both win.
    result = await db.execute(
        update(Order)
        .where(Order.id == order.id, Order.status == current.value)
        .values(status=target.value, updated_at=utcnow())
    )
    if result.rowcount != 1:
        await db.rollback()
        raise AppError(
            409, "CONCURRENT_UPDATE", "The order changed while processing; please retry"
        )

    db.add(
        OrderEvent(
            order_id=order.id,
            from_status=current.value,
            to_status=target.value,
            actor_id=principal.id,
            actor_role=principal.role.value,
        )
    )
    # M5 hooks in here: READY writes a dispatch job to the outbox, and CANCELLED releases
    # any rider offer or assignment, all in this same transaction.
    await db.commit()
    await db.refresh(order)
    return order
