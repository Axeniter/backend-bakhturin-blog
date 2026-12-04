import hashlib
import secrets
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from src import models, schemas
from src.config import settings
from src.rate_limit import login_limiter
from src.security import (
    DUMMY_HASH,
    create_access_token,
    hash_password,
    needs_rehash,
    verify_password,
)

AUTH_CHALLENGE = 'Bearer, Basic realm="blog"'


def unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(
        status_code=401, detail=detail, headers={"WWW-Authenticate": AUTH_CHALLENGE}
    )


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _hash_refresh(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


async def authenticate(db: AsyncSession, username: str, password: str) -> models.User:
    """checks password; 401 without hint; 429 if too many failed attempts"""
    username = username.strip()
    key = username.lower()[:128]

    retry_after = login_limiter.retry_after(key)
    if retry_after:
        raise HTTPException(
            status_code=429,
            detail="Too many failed login attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    result = await db.execute(select(models.User).where(models.User.username == username))
    user = result.scalar_one_or_none()

    password_ok = await run_in_threadpool(
        verify_password, password, user.password_hash if user else DUMMY_HASH
    )
    if user is None or not password_ok:
        login_limiter.register_failure(key)
        raise unauthorized("Invalid credentials")

    login_limiter.reset(key)

    if needs_rehash(user.password_hash):
        user.password_hash = await run_in_threadpool(hash_password, password)
        await db.commit()
    return user


def issue_tokens(
    db: AsyncSession, user_id: int, family_id: str | None = None
) -> schemas.TokenPair:
    """creates pair of access and refresh tokens; doesn't commit"""
    raw_refresh = secrets.token_urlsafe(48)
    db.add(
        models.RefreshToken(
            user_id=user_id,
            family_id=family_id or uuid.uuid4().hex,
            token_hash=_hash_refresh(raw_refresh),
            expires_at=_utcnow() + settings.refresh_token_ttl,
        )
    )
    return schemas.TokenPair(
        access_token=create_access_token(user_id),
        refresh_token=raw_refresh,
        expires_in=int(settings.access_token_ttl.total_seconds()),
    )


async def _revoke_family(db: AsyncSession, family_id: str, now: datetime) -> None:
    await db.execute(
        update(models.RefreshToken)
        .where(
            models.RefreshToken.family_id == family_id,
            models.RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )


async def rotate_refresh_token(db: AsyncSession, raw_token: str) -> schemas.TokenPair:
    """rotates refresh token; if token is used: it is considered as stolen - revoke all family"""
    now = _utcnow()
    result = await db.execute(
        select(models.RefreshToken)
        .where(models.RefreshToken.token_hash == _hash_refresh(raw_token))
        .with_for_update()
    )
    row = result.scalar_one_or_none()
    if row is None:
        raise unauthorized("Invalid refresh token")

    if row.revoked_at is not None:
        await _revoke_family(db, row.family_id, now)
        await db.commit()
        raise unauthorized("Invalid refresh token")

    if row.expires_at <= now:
        raise unauthorized("Invalid refresh token")

    user = await db.get(models.User, row.user_id)
    if user is None:
        raise unauthorized("Invalid refresh token")

    row.revoked_at = now
    pair = issue_tokens(db, user.id, family_id=row.family_id)
    await db.commit()
    return pair


async def revoke_refresh_family(db: AsyncSession, raw_token: str) -> None:
    """revokes all refresh token family"""
    result = await db.execute(
        select(models.RefreshToken).where(
            models.RefreshToken.token_hash == _hash_refresh(raw_token)
        )
    )
    row = result.scalar_one_or_none()
    if row is not None:
        await _revoke_family(db, row.family_id, _utcnow())
        await db.commit()


async def ensure_admin(db: AsyncSession) -> models.User | None:
    """creates/fixes admin via env"""
    if not settings.admin_username or not settings.admin_password:
        return None

    result = await db.execute(
        select(models.User).where(models.User.username == settings.admin_username)
    )
    user = result.scalar_one_or_none()

    if user is None:
        user = models.User(
            username=settings.admin_username,
            password_hash=await run_in_threadpool(hash_password, settings.admin_password),
            role=models.ROLE_ADMIN,
        )
        db.add(user)
    else:
        user.role = models.ROLE_ADMIN
        if not await run_in_threadpool(verify_password, settings.admin_password, user.password_hash):
            user.password_hash = await run_in_threadpool(hash_password, settings.admin_password)

    await db.commit()
    await db.refresh(user)
    return user
