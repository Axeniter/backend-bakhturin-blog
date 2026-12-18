from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from src.auth_service import ensure_admin
from src.database import AsyncSessionLocal, engine
from src.middleware import RequestLogMiddleware, SecurityHeadersMiddleware
from src.redis_client import redis
from src.routers import auth_router, comments_router, events_router, posts_router

STATIC_DIR = Path(__file__).resolve().parent / "static"

PAGE_CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "object-src 'none'; "
    "base-uri 'none'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with AsyncSessionLocal() as db:
        await ensure_admin(db)
    try:
        yield
    finally:
        await redis.aclose()
        await engine.dispose()


app = FastAPI(title="Blog", lifespan=lifespan)


@app.get("/health")
async def health():
    return {"status": "ok"}


app.include_router(auth_router)
app.include_router(posts_router)
app.include_router(comments_router)
app.include_router(events_router)

app.mount("/static/v2", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(
        STATIC_DIR / "index.html", headers={"Content-Security-Policy": PAGE_CSP}
    )


app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestLogMiddleware)


@app.exception_handler(RequestValidationError)
async def validation_handler(request: Request, exc: RequestValidationError):
    err = exc.errors()[0]
    loc = err["loc"]
    field = str(loc[-1]) if loc else "unknown"
    return JSONResponse(status_code=400, content={"error": err["msg"], "field": field})
