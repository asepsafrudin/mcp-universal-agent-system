import os
import re
import urllib.parse
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator
from typing import Optional

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

# Repo root: /home/aseps/MCP
PROJECT_ROOT = Path(__file__).resolve().parents[2]

def load_environment():
    """Load environment variables from standard config/env/ files."""
    if load_dotenv is None:
        return

    env_candidates = [
        PROJECT_ROOT / "config" / "env" / ".env.core",
        PROJECT_ROOT / "config" / "env" / ".env.ai",
        PROJECT_ROOT / "config" / "env" / ".env.workspace",
        PROJECT_ROOT / "config" / "env" / ".env.messaging",
        PROJECT_ROOT / ".env",
    ]

    for path in env_candidates:
        if path.exists():
            load_dotenv(path, override=False)

# Load secrets before creating Settings instance
load_environment()

_LOCAL_REDIS_HOSTS = {"localhost", "127.0.0.1", "::1"}

class Settings(BaseSettings):
    """Configuration settings for MCP Task Scheduler."""
    model_config = SettingsConfigDict(extra="ignore")

    PROJECT_NAME: str = "MCP Autonomous Task Scheduler"
    VERSION: str = "2.0.0"

    # Database
    POSTGRES_USER: str = os.getenv("POSTGRES_USER") or os.getenv("PG_USER", "mcp_user")
    POSTGRES_PASSWORD: str = os.getenv("POSTGRES_PASSWORD") or os.getenv("PG_PASSWORD", "")
    POSTGRES_SERVER: str = (
        os.getenv("POSTGRES_SERVER")
        or os.getenv("POSTGRES_HOST")
        or os.getenv("PG_HOST", "localhost")
    )
    POSTGRES_PORT: int = int(
        os.getenv("POSTGRES_PORT")
        or os.getenv("PG_PORT", "5433")
    )
    POSTGRES_DB: str = os.getenv("POSTGRES_DB") or os.getenv("PG_DATABASE", "mcp_knowledge")

    # Redis
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    JSON_LOGS: bool = True

    @field_validator("REDIS_URL", mode="after")
    @classmethod
    def _validate_redis_url(cls, value: str) -> str:
        if not value:
            raise ValueError("REDIS_URL cannot be empty")

        parsed = urllib.parse.urlparse(value)
        if parsed.scheme not in {"redis", "rediss"}:
            raise ValueError(f"REDIS_URL must use scheme 'redis://' or 'rediss://', got '{parsed.scheme}://'")

        host = parsed.hostname
        if not host:
            raise ValueError("REDIS_URL must include a host")

        port = parsed.port
        if port is not None and (port < 1 or port > 65535):
            raise ValueError(f"REDIS_URL port must be between 1 and 65535, got {port}")

        return value

settings = Settings()
