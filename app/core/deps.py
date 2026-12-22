from dataclasses import dataclass

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import AppError
from app.core.security import decode_access_token
from app.db.models.user import Role

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    """The authenticated caller, taken from JWT claims (no database hit per request)."""

    id: str
    role: Role


async def get_principal(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> Principal:
    if creds is None:
        raise AppError(401, "UNAUTHENTICATED", "Missing bearer token")
    claims = decode_access_token(creds.credentials)
    try:
        role = Role(claims["role"])
    except ValueError:
        raise AppError(401, "INVALID_TOKEN", "Invalid authentication token")
    return Principal(id=claims["sub"], role=role)


def require_roles(*roles: Role):
    """Dependency factory: `Depends(require_roles(Role.ADMIN))`."""

    async def checker(principal: Principal = Depends(get_principal)) -> Principal:
        if principal.role not in roles:
            raise AppError(403, "FORBIDDEN", "You do not have access to this resource")
        return principal

    return checker


def require_self_or_admin(principal: Principal, resource_owner_id: str) -> None:
    """For routes like /riders/:id/... where a rider may only act on their own id."""
    if principal.role != Role.ADMIN and principal.id != resource_owner_id:
        raise AppError(403, "FORBIDDEN", "You can only act on your own resources")