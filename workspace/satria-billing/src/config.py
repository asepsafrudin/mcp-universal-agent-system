"""Konfigurasi runtime untuk layanan Satria Billing (:8108)."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class BillingSettings:
    """Konfigurasi layanan billing dari environment variables."""

    host: str
    port: int
    pg_dsn: str
    mongo_uri: str
    satria_mcp_url: str
    midtrans_server_key: str
    midtrans_client_key: str
    is_production: bool
    allow_local_simulator: bool
    merchant_name: str = "Satria SaaS"
    support_email: str = "support@supd2.net"
    support_contact: str = "https://satria.supd2.net"


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def load_settings() -> BillingSettings:
    """Muat konfigurasi dari env tanpa hardcode kredensial nyata."""
    is_prod = _env_bool("MIDTRANS_IS_PRODUCTION", False)
    allow_sim = _env_bool("MIDTRANS_ALLOW_LOCAL_SIMULATOR", False) and (not is_prod)
    return BillingSettings(
        host=os.getenv("SATRIA_BILLING_HOST", "127.0.0.1"),
        port=int(os.getenv("SATRIA_BILLING_PORT", "8108")),
        pg_dsn=os.getenv("SATRIA_BILLING_PG_DSN", ""),
        mongo_uri=os.getenv("SATRIA_BILLING_MONGO_URI", "mongodb://127.0.0.1:27017/librechat_app"),
        satria_mcp_url=os.getenv("SATRIA_MCP_URL", "http://127.0.0.1:8107"),
        midtrans_server_key=os.getenv("MIDTRANS_SERVER_KEY", ""),
        midtrans_client_key=os.getenv("MIDTRANS_CLIENT_KEY", ""),
        is_production=is_prod,
        allow_local_simulator=allow_sim,
        merchant_name=os.getenv("SATRIA_MERCHANT_NAME", "Satria SaaS"),
        support_email=os.getenv("SATRIA_SUPPORT_EMAIL", "support@supd2.net"),
        support_contact=os.getenv("SATRIA_SUPPORT_CONTACT", "https://satria.supd2.net"),
    )

