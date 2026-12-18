from datetime import datetime
from typing import Annotated, Optional

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)
from pydantic_core import PydanticCustomError


def non_blank(value: str) -> str:
    if not value.strip():
        raise PydanticCustomError("blank_text", "Text must not be blank")
    return value


PostText = Annotated[str, Field(min_length=1), AfterValidator(non_blank)]


class PostCreate(BaseModel):
    title: PostText
    content: PostText
    is_published: bool = Field(False)


class PostUpdate(BaseModel):
    title: Optional[PostText] = None
    content: Optional[PostText] = None
    is_published: Optional[bool] = Field(None)

    @field_validator("title", "content", "is_published")
    @classmethod
    def reject_null(cls, value):
        if value is None:
            raise ValueError("Field must not be null")
        return value


class PostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    is_published: bool
    created_at: datetime
    author_id: int
    author_username: str | None = None


class PostStats(BaseModel):
    total_posts: int
    total_comments: int
    avg_comments_per_post: float
    published_posts: int


class CommentCreate(BaseModel):
    text: str = Field(..., min_length=1)


class CommentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    text: str
    post_id: int
    created_at: datetime
    author_id: int
    author_username: str | None = None


class UserCreate(BaseModel):
    username: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=3, max_length=64)
    ]
    password: Annotated[str, StringConstraints(min_length=6, max_length=128)]


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: str
    created_at: datetime


class LoginRequest(BaseModel):
    username: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
    ]
    password: Annotated[str, StringConstraints(min_length=1, max_length=128)]


class RefreshRequest(BaseModel):
    refresh_token: str = Field(..., min_length=1)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
