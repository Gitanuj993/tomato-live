from enum import Enum

from fastapi import APIRouter, Header, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field

from app.core.errors import not_implemented
from app.core.deps import Principal, get_principal
from app.services import order_service as service
from app.db.base import get_db

router = APIRouter(prefix="/orders", tags=["orders"])


class OrderStatus(str, Enum):
    PLACED = "PLACED"
    ACCEPTED = "ACCEPTED"
    READY = "READY"
    PICKED_UP = "PICKED_UP"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


class OrderItem(BaseModel):
    name: str = Field(min_length=1)
    quantity: int = Field(gt=0)
    unit_price: float = Field(gt=0)


class CreateOrderRequest(BaseModel):
    restaurant_id: str
    items: list[OrderItem] = Field(min_length=1)
    delivery_lat: float = Field(ge=-90, le=90)
    delivery_lng: float = Field(ge=-180, le=180)


class StatusUpdateRequest(BaseModel):
    status: OrderStatus


class OrderResponse(BaseModel):
    id: str
    status: OrderStatus
    total: float
    rider_id: str | None = None
    eta_seconds: int | None = None


@router.post("", response_model=OrderResponse, status_code=201)
async def create_order(
    body: CreateOrderRequest,
    idempotency_key: str = Header(
        min_length=1,
        alias="Idempotency-Key",
    ),
    db: AsyncSession = Depends(get_db),
    principal: Principal = Depends(get_principal),
):
    payload = body.model_dump()

    order, created = await service.create_order(
        db=db,
        customer_id=principal.id,
        idempotency_key=idempotency_key,
        payload=payload,
    )

    return to_response(order)


@router.post("/{order_id}/status", response_model=OrderResponse)
async def update_order_status(
    order_id: str,
    body: StatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
    principal: Principal = Depends(get_principal),
):
    order = await service.change_status(
        db=db,
        principal=principal,
        order_id=order_id,
        target=body.status,
    )

    return to_response(order)


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: str,
    db: AsyncSession = Depends(get_db),
    principal: Principal = Depends(get_principal),
):
    order = await service.get_order(db, order_id)

    service.ensure_can_view(principal, order)

    return to_response(order)

def to_response(order):
    return OrderResponse(
        id=order.id,
        status=order.status,
        total=order.total_cents / 100,
        rider_id=order.rider_id,
    )