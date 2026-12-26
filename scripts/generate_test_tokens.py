import asyncio

from sqlalchemy import select

from app.core.security import create_access_token
from app.db.base import SessionLocal
from app.db.models.user import User


async def main():
    async with SessionLocal() as db:
        result = await db.execute(
            select(User).order_by(User.role)
        )
        users = result.scalars().all()

        for user in users:
            token = create_access_token(
                user_id=user.id,
                role=user.role,
            )

            print(f"\nRole: {user.role}")
            print(f"Name: {user.name}")
            print(f"User ID: {user.id}")
            print(f"Token: {token}")


if __name__ == "__main__":
    asyncio.run(main())