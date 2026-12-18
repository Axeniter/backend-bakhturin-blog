import time


class SecurityHeadersMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                if not any(
                    name.lower() == b"x-content-type-options" for name, _ in headers
                ):
                    headers.append((b"x-content-type-options", b"nosniff"))
                if scope["path"] == "/" or scope["path"].startswith("/static/"):
                    headers = [(key, value) for key, value in headers if key != b"cache-control"]
                    headers.append((b"cache-control", b"no-cache"))
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_headers)


class RequestLogMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        start = time.monotonic()
        logged = False

        def log(status):
            nonlocal logged
            if not logged:
                elapsed_ms = (time.monotonic() - start) * 1000
                print(f"{scope['method']} {scope['path']} {status} {elapsed_ms:.1f}ms", flush=True)
                logged = True

        async def send_and_remember(message):
            if message["type"] == "http.response.start":
                log(message["status"])
            await send(message)

        try:
            await self.app(scope, receive, send_and_remember)
        finally:
            if not logged:
                log(500)
