from redis.exceptions import RedisError

from src.config import settings
from src.redis_client import STATS_VERSION, redis
from src.schemas import PostStats


async def read_stats(user_id: int | None = None) -> tuple[str | None, PostStats | None]:
    try:
        version = await redis.get(STATS_VERSION) or "0"
        scope = f"user:{user_id}" if user_id is not None else "public"
        key = f"blog:stats:visible:{scope}:{version}"
        value = await redis.get(key)
        return key, PostStats.model_validate_json(value) if value else None
    except (RedisError, ValueError):
        return None, None


async def store_stats(key: str | None, stats: PostStats) -> None:
    if key is not None:
        try:
            await redis.set(key, stats.model_dump_json(), ex=settings.cache_ttl)
        except RedisError:
            pass
