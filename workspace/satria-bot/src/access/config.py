"""Konfigurasi modul akses web (TASK-273)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

# Diturunkan dari lokasi modul: <root>/workspace/satria-bot/src/access/config.py
MCP_ROOT = Path(__file__).resolve().parents[4]


@dataclass(frozen=True)
class AccessSettings:
    db_path: Path
    session_secret: str
    shared_secret: str
    public_base: str = "https://uu23.supd2.net"
    otp_ttl_sec: int = 300
    handoff_ttl_sec: int = 600
    session_hours: int = 8
    session_idle_min: int = 120
    audit_retention_days: int = 90
    require_admin_approval: bool = False
    enabled: bool = False


def load_settings() -> AccessSettings:
    return AccessSettings(
        db_path=Path(
            os.getenv("ACCESS_DB_PATH", str(MCP_ROOT / "storage/admin_data/satria_access.db"))
        ),
        session_secret=os.getenv("ACCESS_SESSION_SECRET", "dev-insecure-change-me"),
        shared_secret=os.getenv("ACCESS_SHARED_SECRET", ""),
        public_base=os.getenv("ACCESS_PUBLIC_BASE", "https://uu23.supd2.net").rstrip("/"),
        otp_ttl_sec=int(os.getenv("ACCESS_OTP_TTL_SEC", "300")),
        handoff_ttl_sec=int(os.getenv("ACCESS_HANDOFF_TTL_SEC", "600")),
        session_hours=int(os.getenv("ACCESS_SESSION_HOURS", "8")),
        session_idle_min=int(os.getenv("ACCESS_SESSION_IDLE_MIN", "120")),
        audit_retention_days=int(os.getenv("ACCESS_AUDIT_RETENTION_DAYS", "90")),
        require_admin_approval=os.getenv("ACCESS_REQUIRE_ADMIN_APPROVAL", "0") == "1",
        enabled=os.getenv("SATRIA_ACCESS_V2", "0") == "1",
    )
