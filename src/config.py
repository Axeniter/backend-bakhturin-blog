import os
from datetime import timedelta


class Settings:
    def __init__(self) -> None:
        secret = os.getenv("JWT_SECRET")
        if not secret:
            raise ValueError("JWT_SECRET environment variable is not set")
        self.jwt_secret: str = secret
        self.jwt_algorithm: str = "HS256"

        self.access_token_ttl = timedelta(
            minutes=int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
        )
        self.refresh_token_ttl = timedelta(
            days=int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))
        )

        self.admin_username: str | None = os.getenv("ADMIN_USERNAME") or None
        self.admin_password: str | None = os.getenv("ADMIN_PASSWORD") or None

        self.login_max_attempts: int = int(os.getenv("LOGIN_MAX_ATTEMPTS", "5"))
        self.login_window_seconds: int = int(os.getenv("LOGIN_WINDOW_SECONDS", "60"))

        self.content_check_url = os.getenv("CONTENT_CHECK_URL", "http://content-check:8000").rstrip("/")
        self.content_check_timeout = float(os.getenv("CONTENT_CHECK_TIMEOUT_SECONDS", "3"))
        self.cache_ttl = max(1, int(os.getenv("CACHE_TTL_SECONDS", "60")))


settings = Settings()
