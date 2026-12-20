from fastapi import FastAPI
from pydantic import BaseModel

from src.middleware import RequestLogMiddleware

app = FastAPI(title="Content check")
app.add_middleware(RequestLogMiddleware)


class Content(BaseModel):
    fields: dict[str, str]


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/validate")
async def validate(content: Content):
    invalid = next((name for name, value in content.fields.items() if not value.strip()), None)
    return {"valid": invalid is None, "field": invalid}
