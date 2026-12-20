import asyncio

import httpx
from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError

from src.config import settings


async def validate_content(fields: dict[str, str]) -> None:
    try:
        async with asyncio.timeout(settings.content_check_timeout):
            async with httpx.AsyncClient(timeout=settings.content_check_timeout, trust_env=False) as client:
                for attempt in range(6):
                    try:
                        response = await client.post(
                            f"{settings.content_check_url}/validate", json={"fields": fields}
                        )
                        break
                    except (httpx.ConnectError, httpx.RemoteProtocolError):
                        if attempt == 5:
                            raise
                        await asyncio.sleep(0.4)
                response.raise_for_status()
                result = response.json()
                if not isinstance(result, dict) or type(result.get("valid")) is not bool:
                    raise ValueError("Invalid content-check response")
                if not result["valid"] and result.get("field") not in fields:
                    raise ValueError("Invalid content-check field")
    except (httpx.HTTPError, TimeoutError, ValueError) as exc:
        raise HTTPException(
            status_code=503, detail="Content check service unavailable"
        ) from exc
    if not result["valid"]:
        raise RequestValidationError([{
            "loc": ("body", result["field"]),
            "msg": "Text must not be blank",
            "type": "value_error",
        }])
