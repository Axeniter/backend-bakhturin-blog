from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src import models, schemas
from src.database import get_db
from src.deps import ensure_can_modify, get_current_user
from src.events import broker

router = APIRouter(prefix="/api/posts", tags=["posts"])


def _post_payload(post: models.Post) -> dict:
    return schemas.PostResponse.model_validate(post).model_dump(mode="json")


@router.post("", status_code=201, response_model=schemas.PostResponse)
async def create_post(
    data: schemas.PostCreate,
    db: AsyncSession = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    post = models.Post(**data.model_dump(), author_id=user.id)
    db.add(post)
    await db.commit()
    await db.refresh(post)
    broker.publish("post.created", _post_payload(post))
    return post


@router.get("/stats", response_model=schemas.PostStats)
async def get_stats(db: AsyncSession = Depends(get_db)):
    total_posts = (await db.execute(select(func.count(models.Post.id)))).scalar() or 0
    total_comments = (
        await db.execute(select(func.count(models.Comment.id)))
    ).scalar() or 0
    published = (
        await db.execute(
            select(func.count(models.Post.id)).where(models.Post.is_published == True)
        )
    ).scalar() or 0

    counts_subq = (
        select(models.Post.id, func.count(models.Comment.id).label("cnt"))
        .outerjoin(models.Comment)
        .group_by(models.Post.id)
        .subquery()
    )
    avg_comments = (
        await db.execute(select(func.avg(counts_subq.c.cnt)))
    ).scalar() or 0.0

    return schemas.PostStats(
        total_posts=total_posts,
        total_comments=total_comments,
        avg_comments_per_post=round(float(avg_comments), 2),
        published_posts=published,
    )


@router.get("", response_model=List[schemas.PostResponse])
async def get_posts(
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    author_id: Optional[int] = None,
    q: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(models.Post)
    if author_id is not None:
        stmt = stmt.where(models.Post.author_id == author_id)
    if q:
        stmt = stmt.where(models.Post.title.ilike(f"%{q}%"))
    stmt = stmt.offset(offset).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/{post_id}", response_model=schemas.PostResponse)
async def get_post(post_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(models.Post).where(models.Post.id == post_id))
    post = result.scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return post


@router.patch("/{post_id}", response_model=schemas.PostResponse)
async def update_post(
    post_id: int,
    data: schemas.PostUpdate,
    db: AsyncSession = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    result = await db.execute(select(models.Post).where(models.Post.id == post_id))
    post = result.scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    ensure_can_modify(post.author_id, user)

    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(post, key, value)

    await db.commit()
    await db.refresh(post)
    broker.publish("post.updated", _post_payload(post))
    return post


@router.delete("/{post_id}", status_code=204)
async def delete_post(
    post_id: int,
    db: AsyncSession = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    result = await db.execute(select(models.Post).where(models.Post.id == post_id))
    post = result.scalar_one_or_none()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    ensure_can_modify(post.author_id, user)
    await db.delete(post)
    await db.commit()
    broker.publish("post.deleted", {"id": post_id})
    return None
