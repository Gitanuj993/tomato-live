"""Order state machine. Pure functions, no I/O, so it is trivial to unit test.

    PLACED -> ACCEPTED -> READY -> PICKED_UP -> DELIVERED
       \\         \\          \\
        +---------+----------+--> CANCELLED   (not possible once PICKED_UP)
"""
from enum import Enum

from app.core.errors import AppError
from app.db.models.user import Role


class OrderStatus(str, Enum):
    PLACED = "PLACED"
    ACCEPTED = "ACCEPTED"
    READY = "READY"
    PICKED_UP = "PICKED_UP"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


S = OrderStatus

FLOW: dict[OrderStatus, set[OrderStatus]] = {
    S.PLACED: {S.ACCEPTED},
    S.ACCEPTED: {S.READY},
    S.READY: {S.PICKED_UP},
    S.PICKED_UP: {S.DELIVERED},
    S.DELIVERED: set(),
    S.CANCELLED: set(),
}

CANCELLABLE = {S.PLACED, S.ACCEPTED, S.READY}
# The customer may cancel only before the restaurant has finished cooking.
CUSTOMER_CANCELLABLE = {S.PLACED, S.ACCEPTED}


def allowed_next(current: OrderStatus) -> set[OrderStatus]:
    nxt = set(FLOW[current])
    if current in CANCELLABLE:
        nxt.add(S.CANCELLED)
    return nxt


def ensure_legal(current: OrderStatus, target: OrderStatus) -> None:
    if target not in allowed_next(current):
        raise AppError(
            409,
            "ILLEGAL_TRANSITION",
            f"Cannot move an order from {current.value} to {target.value}",
            {
                "from": current.value,
                "to": target.value,
                "allowed": sorted(s.value for s in allowed_next(current)),
            },
        )


def actor_may(
    *,
    role: Role,
    current: OrderStatus,
    target: OrderStatus,
    is_customer: bool,
    is_restaurant: bool,
    is_rider: bool,
) -> bool:
    """Who may trigger which transition. `is_*` say whether the caller is the
    customer / restaurant / assigned rider of this particular order."""
    if role == Role.ADMIN:
        return True
    if target in (S.ACCEPTED, S.READY):
        return is_restaurant
    if target in (S.PICKED_UP, S.DELIVERED):
        return is_rider
    if target == S.CANCELLED:
        if is_restaurant:
            return current in CANCELLABLE
        if is_customer:
            return current in CUSTOMER_CANCELLABLE
    return False
