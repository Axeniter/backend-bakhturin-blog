from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBasicCredentials
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from src import models, schemas
from src.auth_service import (
    authenticate,
    issue_tokens,
    revoke_refresh_family,
    rotate_refresh_token,
    unauthorized,
)
from src.config import settings
from src.database import get_db
from src.deps import basic_scheme, get_current_user
from src.security import hash_password

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201, response_model=schemas.UserResponse)
async def register(data: schemas.UserCreate, db: AsyncSession = Depends(get_db)):
    conflict = HTTPException(status_code=409, detail="User already exists")

    if settings.admin_username and data.username == settings.admin_username:
        raise conflict

    existing = await db.execute(select(models.User.id).where(models.User.username == data.username))
    if existing.scalar_one_or_none() is not None:
        raise conflict

    user = models.User(
        username=data.username,
        password_hash=await run_in_threadpool(hash_password, data.password),
        role=models.ROLE_USER,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise conflict
    await db.refresh(user)
    return user


@router.post("/login", response_model=schemas.TokenPair)
async def login(
    body: Optional[schemas.LoginRequest] = None,
    basic: Optional[HTTPBasicCredentials] = Depends(basic_scheme),
    db: AsyncSession = Depends(get_db),
):
    if body is not None:
        username, password = body.username, body.password
    elif basic is not None:
        username, password = basic.username, basic.password
    else:
        raise unauthorized()

    user = await authenticate(db, username, password)
    pair = issue_tokens(db, user.id)
    await db.commit()
    return pair


@router.post("/refresh", response_model=schemas.TokenPair)
async def refresh(data: schemas.RefreshRequest, db: AsyncSession = Depends(get_db)):
    return await rotate_refresh_token(db, data.refresh_token)


@router.post("/logout", status_code=204)
async def logout(data: schemas.RefreshRequest, db: AsyncSession = Depends(get_db)):
    await revoke_refresh_family(db, data.refresh_token)
    return None


@router.get("/me", response_model=schemas.UserResponse)
async def me(user: models.User = Depends(get_current_user)):
    return user
