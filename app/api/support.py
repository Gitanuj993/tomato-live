# not implemented
# from fastapi import APIRouter
# from pydantic import BaseModel, Field

# from app.core.errors import not_implemented

# router = APIRouter(prefix="/support", tags=["support"])


# class AskRequest(BaseModel):
#     question: str = Field(min_length=1, max_length=500)
#     order_id: str | None = None


# class AskResponse(BaseModel):
#     answer: str
#     order_id: str | None = None
#     delay_reason: str | None = None


# @router.post("/ask", response_model=AskResponse)
# async def ask(body: AskRequest):
#     raise not_implemented("M7")