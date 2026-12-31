"""Uji integrasi modular servers/, 2-stage rerank, semantic cache, dan memori privat."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

_SRC_DIR = Path(__file__).resolve().parents[1] / "src"
_REPO_ROOT = Path(__file__).resolve().parents[3]
for _p in (str(_SRC_DIR), str(_REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from config import SatriaMcpSettings, load_settings  # noqa: E402
from dispatcher import ToolDispatcher, ToolExecutionError  # noqa: E402
from profile_store import InMemoryProfileStore  # noqa: E402
from rbac import RoleTier, UserContext  # noqa: E402
from redis_backend import AsyncInMemoryQuotaManager, InMemoryJobQueue  # noqa: E402
from semantic_cache import SemanticQueryCache  # noqa: E402
from upstream_bridge import UpstreamBridge  # noqa: E402


class _InMemoryCorrStore:
    def search(self, *args, **kwargs):
        return []


def _make_settings() -> SatriaMcpSettings:
    return load_settings()


def _make_dispatcher(tmp_path: Path) -> ToolDispatcher:
    cfg = _make_settings()
    bridge = UpstreamBridge(cfg, repo_root=_REPO_ROOT)
    return ToolDispatcher(
        settings=cfg,
        profile_store=InMemoryProfileStore(),
        correspondence_store=_InMemoryCorrStore(),
        quota_manager=AsyncInMemoryQuotaManager(),
        job_queue=InMemoryJobQueue(),
        upstream=bridge,
    )


def test_call_modular_server_legal_verify_hierarchy(tmp_path: Path) -> None:
    """UpstreamBridge memanggil servers/legal langsung tanpa daemon :8000."""
    cfg = _make_settings()
    bridge = UpstreamBridge(cfg, repo_root=_REPO_ROOT)
    res = asyncio.run(
        bridge.call_modular_server(
            "legal_verify_hierarchy",
            {"text": "Rancangan Peraturan Daerah tentang Pajak Daerah", "jenis_peraturan": "PERDA"},
            timeout_seconds=10.0,
        )
    )
    assert res is not None
    assert res["source"] == "servers_modular"
    assert res["ok"] is True


def test_semantic_cache_exact_and_cosine_hit(monkeypatch: pytest.MonkeyPatch) -> None:
    """SemanticQueryCache mendukung hit eksak dan kemiripan cosine semantik."""
    cache = SemanticQueryCache(max_entries=16, ttl_seconds=60.0, similarity_threshold=0.9)

    def _fake_embed(text: str, model: str | None = None) -> list[float]:
        if "urusan" in text or "kewenangan" in text:
            return [0.9, 0.4, 0.1]
        return [0.0, 0.0, 1.0]

    monkeypatch.setattr("shared.embedding_client.SIDECAR_ENABLED", True)
    monkeypatch.setattr("shared.embedding_client.get_embedding", _fake_embed)

    cache.put("cari_regulasi", "urusan pemerintahan daerah", {"ok": True, "output": "UU 23/2014"})
    exact = cache.get("cari_regulasi", "  Urusan   Pemerintahan Daerah ")
    assert exact is not None
    assert exact["cache_hit"] == "exact"

    sem = cache.get("cari_regulasi", "kewenangan pemda")
    assert sem is not None
    assert sem["cache_hit"] == "semantic"
    assert sem["cache_similarity"] >= 0.9

    # Mode exact-only untuk query terstruktur: tidak memicu semantic hit
    cache.put(
        "kueri_korpus_terstruktur",
        '{"domain":"produk_hukum","query":"urusan"}',
        {"ok": True, "output": "v1"},
        allow_semantic=False,
    )
    assert (
        cache.get(
            "kueri_korpus_terstruktur",
            '{"domain":"produk_hukum","query":"kewenangan"}',
            allow_semantic=False,
        )
        is None
    )

    stats = cache.stats()
    assert stats["exact_hits"] == 1
    assert stats["semantic_hits"] == 1
    assert stats["misses"] == 1
    assert cache.invalidate("cari_regulasi") == 1
    assert cache.stats()["size"] == 1


def test_rerank_and_compress_output(monkeypatch: pytest.MonkeyPatch) -> None:
    """Kompresi konteks memangkas output panjang dan rerank menyusun ulang hasil."""
    monkeypatch.setattr("shared.embedding_client.SIDECAR_ENABLED", True)
    monkeypatch.setattr(
        "shared.embedding_client.rerank_documents",
        lambda q, docs, top_n=6: [
            {"index": 1, "relevance_score": 0.95},
            {"index": 0, "relevance_score": 0.12},
        ],
    )

    raw = {
        "ok": True,
        "raw_data": {
            "results": [
                {"title": "Dokumen A", "snippet": "catatan acak " * 40},
                {"title": "Dokumen B", "snippet": "kewenangan daerah UU 23/2014 " * 40},
            ]
        },
        "output": "x" * 15000,
    }
    compressed = ToolDispatcher._rerank_and_compress_search_result(
        "kewenangan daerah", raw, max_output_chars=500, top_n=2
    )
    assert compressed["reranked"] is True
    assert compressed["raw_data"]["results"][0]["title"] == "Dokumen B"
    assert compressed["context_compressed"] is True
    assert len(compressed["output"]) < 700


def test_profile_remember_rejects_pii_and_isolates_namespace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Aksi remember menolak PII dan memakai namespace terisolasi puu:satria:*."""
    disp = _make_dispatcher(tmp_path)
    ctx = UserContext(tenant_id="t1", user_id="u123", tier=RoleTier.FREE)

    with pytest.raises(ToolExecutionError) as exc_info:
        asyncio.run(
            disp.execute_tool(
                ctx,
                "kelola_profil_saya",
                {"action": "remember", "note": "NIK saya 3201011234560001"},
            )
        )
    assert exc_info.value.status_code == 422

    captured: dict[str, object] = {}

    async def _fake_modular(tool_name: str, arguments: dict, timeout_seconds: float = 10.0):
        captured["tool_name"] = tool_name
        captured["arguments"] = arguments
        return {"ok": True, "source": "servers_modular", "raw_data": {"success": True}}

    monkeypatch.setattr(disp._upstream, "call_modular_server", _fake_modular)
    res = asyncio.run(
        disp.execute_tool(
            ctx,
            "kelola_profil_saya",
            {"action": "remember", "note": "Fokus analisis pada Raperda Retribusi Daerah"},
        )
    )
    assert res["result"]["status"] == "remembered"
    assert str(res["result"]["namespace"]).startswith("puu:satria:")
    assert captured["tool_name"] == "memory_save"


def test_knowledge_search_rerank_hook(monkeypatch: pytest.MonkeyPatch) -> None:
    """_rerank_candidates pada servers/knowledge menyusun ulang kandidat via sidecar."""
    from servers.knowledge.tools.database import _rerank_candidates

    monkeypatch.setattr("shared.embedding_client.SIDECAR_ENABLED", True)
    monkeypatch.setattr(
        "shared.embedding_client.rerank_documents",
        lambda q, docs, top_n=2, fallback_on_error=True: [
            {"index": 1, "relevance_score": 0.88},
            {"index": 0, "relevance_score": 0.21},
        ],
    )
    candidates = [
        {"content": "Lampiran administratif", "score": 0.9},
        {"content": "Pasal 12 UU 23/2014 tentang Urusan Wajib", "score": 0.7},
    ]
    reordered, reranked = _rerank_candidates("urusan wajib UU 23/2014", candidates, limit=2)
    assert reranked is True
    assert reordered[0]["content"].startswith("Pasal 12")
    assert reordered[0]["rerank_score"] == 0.88
