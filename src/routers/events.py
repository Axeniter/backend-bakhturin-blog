import asyncio
import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from src.events import broker

router = APIRouter(tags=["events"])


@router.get("/api/events")
async def events(request: Request):
    async def stream():
        queue = broker.subscribe()
        try:
            yield ": connected\nretry: 3000\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event, data = await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
                    continue
                yield f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
        finally:
            broker.unsubscribe(queue)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
