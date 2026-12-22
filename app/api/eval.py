from fastapi import APIRouter

from app.core.errors import AppError, not_implemented
from pydantic import BaseModel, Field

from app.config import get_settings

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


@router.post("/actors", response_model=ActorsResponse)
async def create_actors(body: ActorsRequest):
    if not get_settings().eval_enabled:
        raise AppError(404, "NOT_FOUND", "Not found")
    raise not_implemented("M1")