# Not implemented
# from fastapi import APIRouter
# from pydantic import BaseModel, Field

# from app.core.errors import not_implemented

# router = APIRouter(prefix="/riders", tags=["riders"])


# class LocationPing(BaseModel):
#     lat: float = Field(ge=-90, le=90)
#     lng: float = Field(ge=-180, le=180)


# class Offer(BaseModel):
#     offer_id: str
#     order_id: str


# class OffersResponse(BaseModel):
#     offers: list[Offer]


# class AcceptResponse(BaseModel):
#     offer_id: str
#     order_id: str
#     status: str


# @router.post("/{rider_id}/location", status_code=204)
# async def post_location(rider_id: str, body: LocationPing):
#     raise not_implemented("M4")


# @router.get("/{rider_id}/offers", response_model=OffersResponse)
# async def list_offers(rider_id: str):
#     raise not_implemented("M5")


# @router.post("/{rider_id}/offers/{offer_id}/accept", response_model=AcceptResponse)
# async def accept_offer(rider_id: str, offer_id: str):
#     raise not_implemented("M5")