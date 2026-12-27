# Not implemented fully
from fastapi import APIRouter
from pydantic import BaseModel, EmailStr

from app.core.errors import not_implemented

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest):
    raise not_implemented("M1")