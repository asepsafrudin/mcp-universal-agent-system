"""
workspace/nspk-registry/nspk_core/db.py
Sentralisasi konfigurasi dan koneksi database PostgreSQL (mcp_knowledge) untuk NSPK Living Registry.
"""

from __future__ import annotations

import os
from pathlib import Path
import psycopg
from dotenv import load_dotenv

MODULE_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = MODULE_ROOT.parents[1]

CORE_ENV = REPO_ROOT / "config" / "env" / ".env.core"
if CORE_ENV.exists():
    load_dotenv(CORE_ENV)
load_dotenv(REPO_ROOT / ".env")

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = int(os.getenv("PG_PORT", "5433"))
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASS = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")


def get_db() -> psycopg.Connection:
    """Membuka koneksi PostgreSQL ke database mcp_knowledge."""
    if not DB_PASS:
        raise RuntimeError(
            "Kredensial DB tidak ditemukan: set PG_PASSWORD atau POSTGRES_PASSWORD di config/env/.env.core"
        )
    return psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
    )
