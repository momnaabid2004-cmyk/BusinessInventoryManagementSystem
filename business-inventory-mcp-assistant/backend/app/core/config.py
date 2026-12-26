"""Application configuration, loaded from environment variables / backend/.env."""
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    app_env: Literal["development", "production", "test"] = "development"
    database_url: str = "sqlite:///./data/shop.db"
    checkpoint_db_path: str = "./data/checkpoints.db"

    jwt_secret: str = ""
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    cookie_secure: bool = False
    frontend_origin: str = "http://localhost:5173"

    # Initial business settings (editable later on the Settings page).
    business_name: str = "My Retail Shop"
    business_timezone: str = "Asia/Karachi"
    currency: str = "PKR"

    llm_provider: Literal["auto", "openai", "gemini"] = "auto"
    openai_api_key: str = ""
    openai_model: str = "gpt-6-luna"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    llm_timeout_seconds: int = 60

    mcp_transport: Literal["stdio", "streamable-http"] = "stdio"
    mcp_server_url: str = "http://127.0.0.1:8765/mcp"
    mcp_host: str = "127.0.0.1"
    mcp_port: int = 8765
    mcp_actor: str = ""          # username for a standalone (stdio) MCP client
    mcp_allow_confirm: bool = False

    max_tool_rounds: int = 6
    tool_timeout_seconds: int = 20
    confirmation_ttl_minutes: int = 10
    max_request_bytes: int = 64 * 1024
    chat_rate_limit_per_minute: int = 20
    login_rate_limit_per_minute: int = 10
    log_level: str = "INFO"

    @model_validator(mode="after")
    def _check(self):
        if self.app_env == "production":
            if len(self.jwt_secret) < 32:
                raise ValueError("JWT_SECRET must be at least 32 characters in production")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be true in production (serve over HTTPS)")
        elif not self.jwt_secret:
            # Development only: random secret per process, so sessions reset on restart.
            self.jwt_secret = secrets.token_hex(32)
        return self

    def resolve_path(self, path: str) -> Path:
        """Relative paths are relative to backend/, not the current working directory."""
        p = Path(path)
        return p if p.is_absolute() else (BACKEND_DIR / p).resolve()

    @property
    def sqlalchemy_url(self) -> str:
        prefix = "sqlite:///"
        if not self.database_url.startswith(prefix):
            raise ValueError("Only SQLite database URLs are supported")
        path = self.resolve_path(self.database_url[len(prefix):])
        path.parent.mkdir(parents=True, exist_ok=True)
        return f"{prefix}{path}"

    @property
    def active_llm_provider(self) -> str | None:
        if self.llm_provider == "openai":
            return "openai" if self.openai_api_key else None
        if self.llm_provider == "gemini":
            return "gemini" if self.gemini_api_key else None
        return "openai" if self.openai_api_key else "gemini" if self.gemini_api_key else None


@lru_cache
def get_settings() -> Settings:
    return Settings()
