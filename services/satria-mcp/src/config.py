"""Konfigurasi runtime untuk Satria MCP Facade Server."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class SatriaMcpSettings:
    """Konfigurasi terpusat yang dimuat dari environment variables."""

    host: str
    port: int
    deployment_mode: str
    free_token: str
    pro_token: str
    instansi_token: str
    pg_dsn: str
    redis_url: str
    mcp_unified_url: str
    jev_url: str
    maf_url: str
    vane_searxng_url: str
    doctr_ocr_url: str


def load_settings() -> SatriaMcpSettings:
    """Muat konfigurasi dari env tanpa hardcode rahasia produksi."""
    return SatriaMcpSettings(
        host=os.getenv("SATRIA_MCP_HOST", "127.0.0.1"),
        port=int(os.getenv("SATRIA_MCP_PORT", "8107")),
        deployment_mode=os.getenv("SATRIA_MCP_DEPLOYMENT_MODE", "retail").strip().lower(),
        free_token=os.getenv("SATRIA_MCP_FREE_TOKEN", ""),
        pro_token=os.getenv("SATRIA_MCP_PRO_TOKEN", ""),
        instansi_token=os.getenv("SATRIA_MCP_INSTANSI_TOKEN", ""),
        pg_dsn=os.getenv("SATRIA_MCP_PG_DSN", ""),
        redis_url=os.getenv("SATRIA_MCP_REDIS_URL", "redis://127.0.0.1:6379/2"),
        mcp_unified_url=os.getenv("MCP_LEGAL_URL", os.getenv("MCP_UNIFIED_URL", "http://127.0.0.1:8019")),
        jev_url=os.getenv("JEV_DECISION_URL", "http://127.0.0.1:8009"),
        maf_url=os.getenv("MAF_ORCHESTRATOR_URL", "http://127.0.0.1:8010"),
        vane_searxng_url=os.getenv("VANE_SEARXNG_URL", "http://127.0.0.1:8091"),
        doctr_ocr_url=os.getenv("DOCTR_OCR_URL", "http://127.0.0.1:8090"),
    )

