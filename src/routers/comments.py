from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src import models, schemas
from src.content import validate_content
from src.database import get_db
from src.deps import get_current_user, get_optional_user
from src.events import publish_change
from src.visibility import get_visible_post, visible_posts

router = APIRouter(prefix="/api/posts/{post_id}/comments", tags=["comments"])


def comment_response(comment: models.Comment, username: str) -> schemas.CommentResponse:
    return schemas.CommentResponse.model_validate(comment).model_copy(
        update={"author_username": username}
    )


@router.post("", status_code=201, response_model=schemas.CommentResponse)
async def create_comment(
    post_id: int,
    data: schemas.CommentCreate,
    db: AsyncSession = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    post = await get_visible_post(db, post_id, user, lock=True)
    if not post.is_published:
        raise HTTPException(
            status_code=409, detail="You can comment only published post",
        )

    await validate_content({"text": data.text})
    comment = models.Comment(**data.model_dump(), post_id=post_id, author_id=user.id)
    db.add(comment)
    await db.commit()
    await db.refresh(comment)
    result = comment_response(comment, user.username)
    await publish_change("comment.created", result.model_dump(mode="json"))
    return result


@router.get("", response_model=list[schemas.CommentResponse])
async def get_comments(
    post_id: int,
    response: Response,
    db: AsyncSession = Depends(get_db),
    user: models.User | None = Depends(get_optional_user),
):
    response.headers["Cache-Control"] = "private, no-store"
    await get_visible_post(db, post_id, user)
    stmt = (
        select(models.Comment, models.User.username)
        .join(models.User, models.User.id == models.Comment.author_id)
        .join(models.Post, models.Post.id == models.Comment.post_id)
        .where(models.Comment.post_id == post_id, visible_posts(user))
        .order_by(models.Comment.id)
    )
    rows = (await db.execute(stmt)).all()
    return [comment_response(comment, username) for comment, username in rows]
