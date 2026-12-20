from fastapi import HTTPException
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src import models


def visible_posts(user: models.User | None):
    published = models.Post.is_published.is_(True)
    if user is None:
        return published
    return or_(published, models.Post.author_id == user.id)


async def get_visible_post(
    db: AsyncSession,
    post_id: int,
    user: models.User | None,
    lock: bool = False,
) -> models.Post:
    stmt = select(models.Post).where(models.Post.id == post_id, visible_posts(user))
    if lock:
        stmt = stmt.with_for_update()
    post = (await db.execute(stmt)).scalar_one_or_none()
    if post is None:
        raise HTTPException(
            status_code=404, detail="Post not found",
            headers={"Cache-Control": "private, no-store"},
        )
    return post
