from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.security import hash_password
from app.db.models.user import Restaurant, Rider, Role, User, new_id


async def add_user(
    db: AsyncSession,
    *,
    email: str,
    password_hash: str | None,
    name: str,
    role: Role,
    capacity: int = 2,
    lat: float | None = None,
    lng: float | None = None,
) -> User:

    if role == Role.RESTAURANT and (lat is None or lng is None):
        raise AppError(
            422,
            "VALIDATION_ERROR",
            "Restaurants need lat and lng",
        )

    user = User(
        id=new_id(),
        email=email.lower(),
        password_hash=password_hash,
        name=name,
        role=role.value,
    )

    db.add(user)

    # IMPORTANT: Insert User into PostgreSQL first.
    await db.flush()

    if role == Role.RIDER:
        db.add(
            Rider(
                user_id=user.id,
                capacity=capacity,
                load=0,
            )
        )

    elif role == Role.RESTAURANT:
        db.add(
            Restaurant(
                user_id=user.id,
                name=name,
                lat=lat,
                lng=lng,
            )
        )

    return user


async def create_user(
    db: AsyncSession,
    *,
    email: str,
    password: str,
    name: str,
    role: Role,
    capacity: int = 2,
    lat: float | None = None,
    lng: float | None = None,
) -> User:
    if role == Role.RESTAURANT and (lat is None or lng is None):
        raise AppError(422, "VALIDATION_ERROR", "Restaurants need lat and lng")
    user = await add_user(
        db,
        email=email,
        password_hash=await hash_password(password),
        name=name,
        role=role,
        capacity=capacity,
        lat=lat,
        lng=lng,
    )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise AppError(409, "EMAIL_TAKEN", "An account with this email already exists")
    return user


async def get_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email.lower()))
    return result.scalar_one_or_none()


async def seed_admin(db: AsyncSession, email: str, password: str) -> None:
    if await get_by_email(db, email) is None:
        await create_user(db, email=email, password=password, name="Admin", role=Role.ADMIN)
