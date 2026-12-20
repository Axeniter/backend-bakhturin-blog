import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from redis.exceptions import RedisError

from src.redis_client import EVENT_STREAM, redis

router = APIRouter(tags=["events"])


def public_event(fields: dict) -> tuple[str, dict]:
    try:
        name = fields["event"]
        data = json.loads(fields["data"])
        if not isinstance(data, dict):
            return "post.changed", {}
        if name == "comment.created" and type(data.get("post_id")) is int:
            return name, {"post_id": data["post_id"]}
        if (
            name in ("post.created", "post.updated", "post.deleted")
            and data.get("is_published") is True
            and type(data.get("id")) is int
        ):
            return name, {"id": data["id"]}
    except (KeyError, ValueError, TypeError):
        pass
    return "post.changed", {}


@router.get("/api/events")
async def events(request: Request):
    async def stream():
        cursor = request.headers.get("last-event-id")
        if cursor and (len(cursor) > 40 or not all(part.isdigit() for part in cursor.split("-")) or cursor.count("-") != 1):
            cursor = None
        while not await request.is_disconnected():
            try:
                if cursor is None:
                    entries = await redis.xrevrange(EVENT_STREAM, count=1)
                    cursor = entries[0][0] if entries else "0-0"
                    yield ": connected\nretry: 3000\n\n"
                batches = await redis.xread({EVENT_STREAM: cursor}, count=50, block=5000)
                if not batches:
                    yield ": ping\n\n"
                for _, entries in batches:
                    for cursor, fields in entries:
                        name, data = public_event(fields)
                        yield f"id: {cursor}\nevent: {name}\ndata: {json.dumps(data)}\n\n"
            except RedisError:
                break

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )
