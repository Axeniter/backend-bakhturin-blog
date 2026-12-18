import asyncio

from sqlalchemy import func, select

from src import models
from src.auth_service import ensure_admin
from src.database import AsyncSessionLocal, engine
from src.events import publish_change
from src.redis_client import redis


async def seed():
    async with AsyncSessionLocal() as db:
        admin = await ensure_admin(db)
        if admin is None:
            print(
                "ADMIN_USERNAME / ADMIN_PASSWORD are not set: posts need an author, seed skipped"
            )
            return
        author_id = admin.id

        existing = (await db.execute(select(func.count(models.Post.id)))).scalar()
        if existing > 0:
            print("Database already seeded")
            return

        p1 = models.Post(
            title="Hello world",
            content="hi everyone)",
            is_published=True,
            author_id=author_id,
        )
        p2 = models.Post(
            title="Bye World",
            content="bye everyone(",
            is_published=False,
            author_id=author_id,
        )
        db.add_all([p1, p2])
        await db.flush()

        db.add_all(
            [
                models.Comment(text="hello", post_id=p1.id, author_id=author_id),
                models.Comment(text="it's cool", post_id=p1.id, author_id=author_id),
            ]
        )
        await db.commit()
        await publish_change("post.seeded", {"count": 2})
        print("Database seeded successfully")


async def main():
    try:
        await seed()
    finally:
        await redis.aclose()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
