"""Uji unit untuk parser master struktur organisasi & tim kerja Bangda (tanpa NIP)."""

from __future__ import annotations

import asyncio
import json
import re
import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from config import load_settings  # noqa: E402
from correspondence_store import InMemoryCorrespondenceStore  # noqa: E402
from dispatcher import ToolDispatcher  # noqa: E402
from profile_store import InMemoryProfileStore  # noqa: E402
from rbac import RoleTier, UserContext  # noqa: E402
from redis_backend import AsyncInMemoryQuotaManager, InMemoryJobQueue  # noqa: E402
from structured_query_cli import StructuredQueryInput  # noqa: E402
from struktur_tim_index import query_struktur_tim  # noqa: E402
from upstream_bridge import UpstreamBridge  # noqa: E402


def test_query_struktur_tim_real_data_and_no_nip_leak() -> None:
    """Data nyata struktur organisasi & tim kerja terbaca tanpa kebocoran NIP."""
    res_list = query_struktur_tim(
        StructuredQueryInput(
            domain="struktur_tim",
            agregasi="daftar",
            kata_kunci="Perencanaan",
            limit=10,
        )
    )
    assert res_list["ok"] is True
    assert res_list["nip_redacted"] is True
    assert res_list["total"] >= 1

    serialized = json.dumps(res_list, ensure_ascii=False)
    assert not re.search(r"\b\d{18}\b", serialized)
    assert not re.search(r"\b\d{8}\s+\d{6}\s+\d\s+\d{3}\b", serialized)

    res_unit = query_struktur_tim(
        StructuredQueryInput(domain="struktur_tim", agregasi="hitung_per_kategori", limit=10)
    )
    assert res_unit["ok"] is True
    assert res_unit["total_entri"] >= 300


def test_dispatcher_struktur_tim_role_summary() -> None:
    """ToolDispatcher melayani domain struktur_tim untuk ringkasan peran."""
    cfg = load_settings()
    disp = ToolDispatcher(
        settings=cfg,
        profile_store=InMemoryProfileStore(),
        correspondence_store=InMemoryCorrespondenceStore(),
        quota_manager=AsyncInMemoryQuotaManager(),
        job_queue=InMemoryJobQueue(),
        upstream=UpstreamBridge(cfg),
    )
    ctx = UserContext(tenant_id="t1", user_id="u-staff", tier=RoleTier.FREE)
    out = asyncio.run(
        disp.execute_tool(
            ctx,
            "kueri_korpus_terstruktur",
            {"domain": "struktur_tim", "agregasi": "ringkasan_periode", "limit": 10},
        )
    )
    assert out["result"]["ok"] is True
    assert out["result"]["nip_redacted"] is True
    assert out["result"]["total"] >= 3
