import logging
import random
import uuid

from fastapi import APIRouter , Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, not_implemented
from app.core.security import create_access_token
from app.config import get_settings
from app.db.base import get_db
from app.db.models.user import Role
from app.db.redis import get_redis
from app.services import location_service
from app.services.user_service import add_user

log = logging.getLogger("tomato.eval")

router = APIRouter(prefix="/eval", tags=["eval"])


class LatLng(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)


class ActorsRequest(BaseModel):
    riders: int = Field(ge=0, le=1000)
    restaurants: int = Field(ge=0, le=1000)
    customers: int = Field(ge=0, le=1000)
    near: LatLng
    rider_capacity: int = Field(default=2, ge=1)


class RiderActor(BaseModel):
    id: str
    token: str
    capacity: int


class TokenActor(BaseModel):
    id: str
    token: str


class ActorsResponse(BaseModel):
    riders: list[RiderActor]
    restaurants: list[TokenActor]
    customers: list[TokenActor]

def _jitter() -> float:
    # ~ +/- 1 km
    return random.uniform(-0.009, 0.009)


@router.post("/actors", response_model=ActorsResponse)
async def create_actors(body: ActorsRequest, db: AsyncSession = Depends(get_db)):
    """Test hook: mint users and tokens in bulk. Disabled unless EVAL_ENABLED=true."""
    if not get_settings().eval_enabled:
        raise AppError(404, "NOT_FOUND", "Not found")

    batch = uuid.uuid4().hex[:8]
    riders, restaurants, customers = [], [], []

    for i in range(body.riders):
        u = add_user(
            db, email=f"rider-{batch}-{i}@eval.local", password_hash=None,
            name=f"Rider {i}", role=Role.RIDER, capacity=body.rider_capacity,
        )
        riders.append(RiderActor(
            id=u.id, token=create_access_token(u.id, u.role), capacity=body.rider_capacity
        ))

    for i in range(body.restaurants):
        u = add_user(
            db, email=f"restaurant-{batch}-{i}@eval.local", password_hash=None,
            name=f"Restaurant {i}", role=Role.RESTAURANT,
            lat=body.near.lat + _jitter(), lng=body.near.lng + _jitter(),
        )
        restaurants.append(TokenActor(id=u.id, token=create_access_token(u.id, u.role)))

    for i in range(body.customers):
        u = add_user(
            db, email=f"customer-{batch}-{i}@eval.local", password_hash=None,
            name=f"Customer {i}", role=Role.CUSTOMER,
        )
        customers.append(TokenActor(id=u.id, token=create_access_token(u.id, u.role)))

    await db.commit()

    # Start every rider online near the requested point so dispatch works immediately.
    # Riders go offline after 60s of silence like any other, so real pings must follow.
    try:
        await location_service.record_pings(
            get_redis(),
            [
                (r.id, body.near.lat + _jitter(), body.near.lng + _jitter())
                for r in riders
            ],
        )
    except Exception:
        log.exception("could not place eval riders in Redis")

    return ActorsResponse(riders=riders, restaurants=restaurants, customers=customers)
