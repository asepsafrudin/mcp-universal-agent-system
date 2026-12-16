"""Konfigurasi Agentic Task Manager.

Memuat variabel lingkungan dari config/env/ tanpa hardcode secret.
"""
from __future__ import annotations

import os
from pathlib import Path
from pydantic import BaseModel

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    load_dotenv = None

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_env() -> None:
    if load_dotenv is None:
        return
    for name in (".env.core", ".env.ai", ".env.workspace", ".env.messaging"):
        env_path = PROJECT_ROOT / "config" / "env" / name
        if env_path.exists():
            load_dotenv(env_path, override=False)


_load_env()


class TaskManagerSettings(BaseModel):
    """Pengaturan runtime untuk apps/task-manager."""

    backend: str = os.getenv("TASK_MANAGER_BACKEND", "sqlite")
    sqlite_path: str = os.getenv(
        "TASK_MANAGER_SQLITE_PATH",
        str(PROJECT_ROOT / "storage" / "admin_data" / "task_manager.db"),
    )

    pg_host: str = os.getenv("POSTGRES_SERVER") or os.getenv("PG_HOST", "localhost")
    pg_port: int = int(os.getenv("POSTGRES_PORT") or os.getenv("PG_PORT", "5433"))
    pg_db: str = os.getenv("POSTGRES_DB") or os.getenv("PG_DATABASE", "mcp_knowledge")
    pg_user: str = os.getenv("POSTGRES_USER") or os.getenv("PG_USER", "mcp_user")
    pg_password: str = os.getenv("POSTGRES_PASSWORD") or os.getenv("PG_PASSWORD", "")

    knowledge_url: str = os.getenv("MCP_KNOWLEDGE_URL", "http://127.0.0.1:8005")
    memory_url: str = os.getenv("MCP_MEMORY_URL", "http://127.0.0.1:8004")
    skills_url: str = os.getenv("MCP_SKILLS_URL", "http://127.0.0.1:8006")
    legal_url: str = os.getenv("MCP_LEGAL_URL", "http://127.0.0.1:8019")
    decision_url: str = os.getenv("MCP_DECISION_URL", "http://127.0.0.1:8009")
    orchestrator_url: str = os.getenv("MCP_ORCHESTRATOR_URL", "http://127.0.0.1:8010")

    default_namespace: str = os.getenv("TASK_MANAGER_NAMESPACE", "shared_tech")
    http_timeout_seconds: float = float(os.getenv("TASK_MANAGER_HTTP_TIMEOUT", "4.0"))

    max_concurrent_total: int = int(os.getenv("TASK_MANAGER_MAX_CONCURRENT", "4"))
    max_concurrent_io: int = int(os.getenv("TASK_MANAGER_MAX_IO", "2"))
    max_concurrent_llm: int = int(os.getenv("TASK_MANAGER_MAX_LLM", "2"))
    max_concurrent_general: int = int(os.getenv("TASK_MANAGER_MAX_GENERAL", "2"))

    api_host: str = os.getenv("TASK_MANAGER_HOST", "127.0.0.1")
    api_port: int = int(os.getenv("TASK_MANAGER_PORT", "8112"))
    admin_token: str = os.getenv("TASK_MANAGER_ADMIN_TOKEN") or os.getenv("MCP_WEBHOOK_SECRET", "")

    notify_enabled: bool = os.getenv("TASK_MANAGER_NOTIFY_ENABLED", "0") == "1"
    wa_gateway_url: str = os.getenv("WA_GATEWAY_URL", "http://127.0.0.1:3001")
    wa_notify_recipient: str = os.getenv("TASK_MANAGER_WA_RECIPIENT", "")

    def pg_dsn(self) -> str:
        """Bangun DSN PostgreSQL untuk psycopg."""
        return (
            f"host={self.pg_host} port={self.pg_port} dbname={self.pg_db} "
            f"user={self.pg_user} password={self.pg_password}"
        )


settings = TaskManagerSettings()
