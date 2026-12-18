from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src import models, schemas
from src.cache import read_stats, store_stats
from src.database import get_db
from src.deps import ensure_can_modify, get_current_user, get_optional_user
from src.events import publish_change
from src.visibility import get_visible_post, visible_posts

router = APIRouter(prefix="/api/posts", tags=["posts"])


def post_response(post: models.Post, username: str) -> schemas.PostResponse:
    return schemas.PostResponse.model_validate(post).model_copy(
        update={"author_username": username}
    )


def event_payload(post: models.Post) -> dict:
    if not post.is_published:
        return {}
    return {"id": post.id, "is_published": True}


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
    await publish_change("post.created", event_payload(post))
    return post_response(post, user.username)


@router.get("/stats", response_model=schemas.PostStats)
async def get_stats(
    response: Response,
    db: AsyncSession = Depends(get_db),
    user: models.User | None = Depends(get_optional_user),
):
    response.headers["Cache-Control"] = "private, no-store"
    key, cached = await read_stats(user.id if user is not None else None)
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        return cached

    response.headers["X-Cache"] = "MISS"
    counts_subq = (
        select(
            models.Post.id,
            models.Post.is_published,
            func.count(models.Comment.id).label("cnt"),
        )
        .outerjoin(models.Comment)
        .where(visible_posts(user))
        .group_by(models.Post.id, models.Post.is_published)
        .subquery()
    )
    total_posts, total_comments, published, avg_comments = (
        await db.execute(select(
            func.count(),
            func.coalesce(func.sum(counts_subq.c.cnt), 0),
            func.count().filter(counts_subq.c.is_published.is_(True)),
            func.coalesce(func.avg(counts_subq.c.cnt), 0),
        ).select_from(counts_subq))
    ).one()

    stats = schemas.PostStats(
        total_posts=total_posts,
        total_comments=total_comments,
        avg_comments_per_post=round(float(avg_comments), 2),
        published_posts=published,
    )
    await store_stats(key, stats)
    return stats


@router.get("", response_model=list[schemas.PostResponse])
async def get_posts(
    response: Response,
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
    author_id: int | None = None,
    q: str | None = Query(None),
    is_published: bool | None = None,
    db: AsyncSession = Depends(get_db),
    user: models.User | None = Depends(get_optional_user),
):
    response.headers["Cache-Control"] = "private, no-store"
    stmt = (
        select(models.Post, models.User.username)
        .join(models.User, models.User.id == models.Post.author_id)
        .where(visible_posts(user))
    )
    if author_id is not None:
        stmt = stmt.where(models.Post.author_id == author_id)
    if q:
        stmt = stmt.where(models.Post.title.ilike(f"%{q}%"))
    if is_published is not None:
        stmt = stmt.where(models.Post.is_published == is_published)

    stmt = stmt.order_by(models.Post.id.desc()).offset(offset).limit(limit)
    rows = (await db.execute(stmt)).all()
    return [post_response(post, username) for post, username in rows]


@router.get("/{post_id}", response_model=schemas.PostResponse)
async def get_post(
    post_id: int,
    response: Response,
    db: AsyncSession = Depends(get_db),
    user: models.User | None = Depends(get_optional_user),
):
    response.headers["Cache-Control"] = "private, no-store"
    post = await get_visible_post(db, post_id, user)
    author = await db.get(models.User, post.author_id)
    return post_response(post, author.username)


@router.patch("/{post_id}", response_model=schemas.PostResponse)
async def update_post(
    post_id: int,
    data: schemas.PostUpdate,
    db: AsyncSession = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    post = await get_visible_post(db, post_id, user, lock=True)
    ensure_can_modify(post.author_id, user)

    changes = data.model_dump(exclude_unset=True)
    if changes.get("is_published") is False and post.author_id != user.id:
        raise HTTPException(status_code=403, detail="Only the author can make a post private")

    for key, value in changes.items():
        setattr(post, key, value)

    await db.commit()
    await db.refresh(post)
    author = await db.get(models.User, post.author_id)
    await publish_change("post.updated", event_payload(post))
    return post_response(post, author.username)


@router.delete("/{post_id}", status_code=204)
async def delete_post(
    post_id: int,
    db: AsyncSession = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    post = await get_visible_post(db, post_id, user, lock=True)
    ensure_can_modify(post.author_id, user)
    payload = event_payload(post)
    await db.delete(post)
    await db.commit()
    await publish_change("post.deleted", payload)
    return None
