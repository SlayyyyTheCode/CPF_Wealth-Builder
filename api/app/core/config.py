import os

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    DATABASE_URL: str = "postgresql+psycopg://cpf:cpf@localhost:5432/cpf"
    CORS_ORIGINS: str = "http://localhost:3000"
    # Optional regex to allow a family of origins (e.g. all this project's Vercel
    # preview/prod URLs, plus any localhost port for local dev) without listing
    # each one.
    CORS_ORIGIN_REGEX: str = r"^(https://.*\.vercel\.app|http://localhost:\d+)$"
    ANTHROPIC_API_KEY: str = ""

    # --- Admin auth ---
    ADMIN_USERNAME: str = "useradmin"
    # Production: set ADMIN_PASSWORD_HASH (bcrypt). Dev fallback: ADMIN_PASSWORD
    # (plaintext). If neither is set, admin login is disabled.
    ADMIN_PASSWORD_HASH: str = ""
    ADMIN_PASSWORD: str = "P@ssw0rd2022"
    JWT_SECRET: str = "dev-insecure-change-me-0000000000000000"
    JWT_EXPIRE_MINUTES: int = 720
    # Member (per-client password) tokens are deliberately short-lived: a
    # protected profile re-locks 30 minutes after unlock even if the token
    # leaks. The frontend additionally auto-locks after 30 min of inactivity.
    MEMBER_TOKEN_EXPIRE_MINUTES: int = 30

    # --- Observability (optional) ---
    # Blank = disabled. See app/core/logging.py.
    SENTRY_DSN: str = ""

    # --- Password-reset email (optional) ---
    # Reset is switched off until SMTP_HOST, MAIL_FROM and APP_BASE_URL are set.
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587  # 465 = implicit TLS; anything else uses STARTTLS
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    MAIL_FROM: str = ""
    # Public URL of the web app, used to build the link. Deliberately not taken
    # from the request: a forged Host header would redirect the reset link.
    APP_BASE_URL: str = ""

    # --- Rate limiting ---
    # Per-client-IP, applies to every route by default (see app/core/limiter.py).
    # Auth login attempts have their own, stricter, DB-backed lockout on top of this.
    RATE_LIMIT_DEFAULT: str = "120/minute"

    @field_validator("DATABASE_URL")
    @classmethod
    def _use_psycopg3_driver(cls, v: str) -> str:
        # Managed hosts (Render, Heroku, etc.) hand out plain `postgres://` or
        # `postgresql://` URLs. Pin the psycopg (v3) driver so SQLAlchemy doesn't
        # default to psycopg2. SQLite and already-qualified URLs pass through.
        if v.startswith("postgres://"):
            v = "postgresql://" + v[len("postgres://"):]
        if v.startswith("postgresql://"):
            v = "postgresql+psycopg://" + v[len("postgresql://"):]
        return v

    @model_validator(mode="after")
    def _db_from_managed_env(self):
        # Managed Postgres add-ons (Vercel/Neon) inject POSTGRES_URL rather than
        # DATABASE_URL. If DATABASE_URL is unset/localhost default, adopt theirs.
        if not self.DATABASE_URL or "localhost" in self.DATABASE_URL:
            alt = (
                os.getenv("POSTGRES_URL")
                or os.getenv("POSTGRES_PRISMA_URL")
                or os.getenv("DATABASE_URL_UNPOOLED")
            )
            if alt:
                object.__setattr__(self, "DATABASE_URL", self._use_psycopg3_driver(alt))
        return self

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


settings = Settings()
