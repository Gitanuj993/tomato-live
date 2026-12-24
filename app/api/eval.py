
import logging
import random
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.errors import AppError
from app.core.security import create_access_token
from app.db.base import get_db
from app.db.models.user import Role
from app.db.redis import get_redis
from app.services import location_service
from app.services.user_service import add_user

log = logging.getLogger("tomato.eval")

router = APIRouter(prefix="/eval", tags=["eval"])


# -------------------------
# Request / Response Schemas
# -------------------------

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


# -------------------------
# Helpers
# -------------------------

def _jitter() -> float:
    """Generate small geographic variation around the requested location."""
    return random.uniform(-0.009, 0.009)


# -------------------------
# Create Evaluation Actors
# -------------------------

@router.post("/actors", response_model=ActorsResponse)
async def create_actors(
    body: ActorsRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Evaluation test hook.

    Creates riders, restaurants, and customers.
    Generates JWT tokens for each actor.
    Places riders online in Redis.

    Disabled unless EVAL_ENABLED=true.
    """

    settings = get_settings()

    if not settings.eval_enabled:
        raise AppError(404, "NOT_FOUND", "Not found")

    batch = uuid.uuid4().hex[:8]

    riders: list[RiderActor] = []
    restaurants: list[TokenActor] = []
    customers: list[TokenActor] = []

    try:
        # Create riders
        for i in range(body.riders):
            user = add_user(
                db,
                email=f"rider-{batch}-{i}@eval.local",
                password_hash=None,
                name=f"Rider {i}",
                role=Role.RIDER,
                capacity=body.rider_capacity,
            )

            await db.flush()

            riders.append(
                RiderActor(
                    id=user.id,
                    token=create_access_token(user.id, user.role),
                    capacity=body.rider_capacity,
                )
            )

        # Create restaurants
        for i in range(body.restaurants):
            user = add_user(
                db,
                email=f"restaurant-{batch}-{i}@eval.local",
                password_hash=None,
                name=f"Restaurant {i}",
                role=Role.RESTAURANT,
                lat=body.near.lat + _jitter(),
                lng=body.near.lng + _jitter(),
            )

            await db.flush()

            restaurants.append(
                TokenActor(
                    id=user.id,
                    token=create_access_token(user.id, user.role),
                )
            )

        # Create customers
        for i in range(body.customers):
            user = add_user(
                db,
                email=f"customer-{batch}-{i}@eval.local",
                password_hash=None,
                name=f"Customer {i}",
                role=Role.CUSTOMER,
            )

            await db.flush()

            customers.append(
                TokenActor(
                    id=user.id,
                    token=create_access_token(user.id, user.role),
                )
            )

        # Persist all actors
        await db.commit()

    except Exception:
        await db.rollback()
        log.exception("Failed to create evaluation actors")
        raise

    # Redis is intentionally outside the DB transaction.
    # Actor creation should remain successful even if Redis is unavailable.
    if riders:
        try:
            redis = get_redis()

            await location_service.record_pings(
                redis,
                [
                    (
                        rider.id,
                        body.near.lat + _jitter(),
                        body.near.lng + _jitter(),
                    )
                    for rider in riders
                ],
            )

        except Exception:
            log.exception("Could not place evaluation riders in Redis")

    return ActorsResponse(
        riders=riders,
        restaurants=restaurants,
        customers=customers,
    )
