from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.auth import EMAIL_PATTERN
from app.core.deps import require_roles
from app.core.errors import AppError
from app.db.base import get_db
from app.db.models.user import Role
from app.db.redis_client import get_redis
from app.services import location_service, user_service
from app.services.location_service import MAX_LAT

router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_roles(Role.ADMIN))],
)


class CreateUserRequest(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(min_length=1, max_length=100)
    role: Role
    capacity: int = Field(default=2, ge=1, le=10)  # riders
    lat: float | None = Field(default=None, ge=-90, le=90)  # restaurants
    lng: float | None = Field(default=None, ge=-180, le=180)


class NearbyRiderOut(BaseModel):
    rider_id: str
    distance_m: float


@router.get("/riders/nearby", response_model=list[NearbyRiderOut])
async def nearby_riders(
    lat: float = Query(ge=-MAX_LAT, le=MAX_LAT),
    lng: float = Query(ge=-180, le=180),
    radius_m: float = Query(default=3000, gt=0, le=50000),
    limit: int = Query(default=20, ge=1, le=100),
    redis: Redis = Depends(get_redis),
):
    """Online riders near a point, nearest first (the same query dispatch uses)."""
    found = await location_service.nearest_riders(redis, lat, lng, radius_m, limit)
    return [NearbyRiderOut(rider_id=f.rider_id, distance_m=round(f.distance_m, 1)) for f in found]


class CreatedUser(BaseModel):
    id: str
    email: str
    role: Role


@router.post("/users", response_model=CreatedUser, status_code=201)
async def create_user(body: CreateUserRequest, db: AsyncSession = Depends(get_db)):
    if body.role == Role.CUSTOMER:
        raise AppError(422, "VALIDATION_ERROR", "Customers register themselves")
    user = await user_service.create_user(
        db,
        email=body.email,
        password=body.password,
        name=body.name,
        role=body.role,
        capacity=body.capacity,
        lat=body.lat,
        lng=body.lng,
    )
    return CreatedUser(id=user.id, email=user.email, role=Role(user.role))
