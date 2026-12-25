
import logging
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.errors import AppError
from app.core.security import create_access_token
from app.db.base import get_db
from app.db.models.user import Role
from app.services.user_service import add_user

log = logging.getLogger("tomato.eval")

router = APIRouter(prefix="/eval", tags=["eval"])


# -------------------------
# Schemas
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
# Actor Creation
# -------------------------

@router.post("/actors", response_model=ActorsResponse)
async def create_actors(
    body: ActorsRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Evaluation endpoint.

    Creates test riders, restaurants and customers.
    Returns their IDs and JWT tokens.

    Enabled only when EVAL_ENABLED=true.
    """

    if not get_settings().eval_enabled:
        raise AppError(404, "NOT_FOUND", "Not found")

    batch = uuid.uuid4().hex[:8]

    riders = []
    restaurants = []
    customers = []

    try:
        # Create riders
        for i in range(body.riders):
            user = await add_user(
                db,
                email=f"rider-{batch}-{i}@eval.local",
                password_hash=None,
                name=f"Rider {i}",
                role=Role.RIDER,
                capacity=body.rider_capacity,
            )

            riders.append(
                RiderActor(
                    id=user.id,
                    token=create_access_token(user.id, user.role),
                    capacity=body.rider_capacity,
                )
            )

        # Create restaurants
        for i in range(body.restaurants):
            user = await add_user(
                db,
                email=f"restaurant-{batch}-{i}@eval.local",
                password_hash=None,
                name=f"Restaurant {i}",
                role=Role.RESTAURANT,
                lat=body.near.lat,
                lng=body.near.lng,
            )

            restaurants.append(
                TokenActor(
                    id=user.id,
                    token=create_access_token(user.id, user.role),
                )
            )

        # Create customers
        for i in range(body.customers):
            user = await add_user(
                db,
                email=f"customer-{batch}-{i}@eval.local",
                password_hash=None,
                name=f"Customer {i}",
                role=Role.CUSTOMER,
            )

            customers.append(
                TokenActor(
                    id=user.id,
                    token=create_access_token(user.id, user.role),
                )
            )

        await db.commit()

    except Exception:
        await db.rollback()
        log.exception("Evaluation actor creation failed")
        raise

    return ActorsResponse(
        riders=riders,
        restaurants=restaurants,
        customers=customers,
    )