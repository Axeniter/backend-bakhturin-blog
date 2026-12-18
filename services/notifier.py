import asyncio

from redis.exceptions import RedisError, ResponseError

from src.redis_client import EVENT_STREAM, redis

GROUP = "notifiers"
CONSUMER = "notifier"


async def consume():
    try:
        await redis.xgroup_create(EVENT_STREAM, GROUP, id="0", mkstream=True)
    except ResponseError as exc:
        if "BUSYGROUP" not in str(exc):
            raise

    pending = True
    while True:
        messages = await redis.xreadgroup(
            GROUP, CONSUMER, {EVENT_STREAM: "0" if pending else ">"},
            count=50, block=None if pending else 5000,
        )
        entries = [entry for _, batch in messages for entry in batch]
        if pending and not entries:
            pending = False
        for message_id, fields in entries:
            if fields and fields.get("event"):
                print(f"{message_id} {fields['event']} {fields.get('data', '')}", flush=True)
            await redis.xack(EVENT_STREAM, GROUP, message_id)


async def main():
    try:
        while True:
            try:
                await consume()
            except RedisError as exc:
                print(f"Redis unavailable: {exc}", flush=True)
                await asyncio.sleep(2)
    finally:
        await redis.aclose()


if __name__ == "__main__":
    asyncio.run(main())
