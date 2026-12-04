import asyncio
from sqlalchemy import select, func
from src.auth_service import ensure_admin
from src.database import AsyncSessionLocal
from src import models


async def seed():
    async with AsyncSessionLocal() as db:
        admin = await ensure_admin(db)
        if admin is None:
            print("ADMIN_USERNAME / ADMIN_PASSWORD are not set: posts need an author, seed skipped")
            return
        author_id = admin.id

        existing = (await db.execute(select(func.count(models.Post.id)))).scalar()
        if existing > 0:
            print("Database already seeded")
            return

        p1 = models.Post(
            title="Hello world", content="hi everyone)",
            is_published=True, author_id=author_id,
        )
        p2 = models.Post(
            title="Bye World", content="bye everyone(",
            is_published=False, author_id=author_id,
        )
        db.add_all([p1, p2])
        await db.commit()
        await db.refresh(p1)

        db.add_all([
            models.Comment(text="hello", post_id=p1.id, author_id=author_id),
            models.Comment(text="it's cool", post_id=p1.id, author_id=author_id),
        ])
        await db.commit()
        print("Database seeded successfully")


if __name__ == "__main__":
    asyncio.run(seed())
