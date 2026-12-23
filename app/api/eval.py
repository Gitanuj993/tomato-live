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
async def create_actors(body: ActorsRequest):
    if not get_settings().eval_enabled:
        raise AppError(404, "NOT_FOUND", "Not found")
    raise not_implemented("M1")