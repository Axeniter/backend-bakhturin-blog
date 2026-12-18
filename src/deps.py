from typing import Optional

from fastapi import Depends, HTTPException
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBasic,
    HTTPBasicCredentials,
    HTTPBearer,
)
from sqlalchemy.ext.asyncio import AsyncSession

from src import models
from src.auth_service import authenticate, unauthorized
from src.database import get_db
from src.security import InvalidToken, decode_access_token

basic_scheme = HTTPBasic(auto_error=False)
bearer_scheme = HTTPBearer(auto_error=False)


async def get_optional_user(
    basic: Optional[HTTPBasicCredentials] = Depends(basic_scheme),
    bearer: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> models.User | None:
    if bearer is not None:
        try:
            user_id = decode_access_token(bearer.credentials)
        except InvalidToken:
            raise unauthorized("Invalid or expired token")
        user = await db.get(models.User, user_id)
        if user is None:
            raise unauthorized("Invalid or expired token")
        return user

    if basic is not None:
        return await authenticate(db, basic.username, basic.password)

    return None


async def get_current_user(
    user: models.User | None = Depends(get_optional_user),
) -> models.User:
    if user is None:
        raise unauthorized()
    return user


def ensure_can_modify(author_id: int, user: models.User) -> None:
    if user.role == models.ROLE_ADMIN:
        return
    if author_id == user.id:
        return
    raise HTTPException(status_code=403, detail="You can modify only your own records")
