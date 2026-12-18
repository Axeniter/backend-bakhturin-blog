import json

from redis.exceptions import RedisError

from src.redis_client import EVENT_STREAM, STATS_VERSION, redis


async def publish_change(event: str, data: dict) -> None:
    try:
        async with redis.pipeline(transaction=True) as pipeline:
            pipeline.incr(STATS_VERSION)
            pipeline.xadd(EVENT_STREAM, {
                "event": event,
                "data": json.dumps(data, ensure_ascii=False),
            }, maxlen=10000, approximate=True)
            await pipeline.execute()
    except RedisError as exc:
        print(f"Redis publication failed: {exc}", flush=True)
