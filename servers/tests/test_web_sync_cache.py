"""Unit test untuk pola 4 langkah `WebSyncCache` (local-first + incremental update)."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from servers.knowledge.web_sync_cache import WebSyncCache, canonicalize_url


def test_canonicalize_url_and_namespace_guard(tmp_path: Path) -> None:
    assert canonicalize_url("HTTPS://Example.COM/Path#sec1") == "https://example.com/Path"
    cache = WebSyncCache(cache_dir=tmp_path)
    with pytest.raises(ValueError, match="dilarang"):
        cache.lookup_local("https://example.com", "default")


@pytest.mark.asyncio
async def test_web_sync_cache_four_step_lifecycle(tmp_path: Path) -> None:
    pages = {"v": 1, "md": "# Versi 1\n\nIsi awal."}
    calls = {"fetch": 0, "upsert": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["fetch"] += 1
        assert request.url.path == "/v1/scrape"
        body = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "url": body["url"],
                "final_url": body["url"],
                "status_code": 200,
                "title": "Regulasi Uji",
                "markdown": pages["md"],
                "likely_js_rendered": False,
                "truncated": False,
            },
        )

    def fake_upsert(doc: dict) -> bool:
        calls["upsert"] += 1
        assert doc["namespace"] == "puu:regulasi:bot"
        return True

    cache = WebSyncCache(cache_dir=tmp_path, transport=httpx.MockTransport(handler))

    # 1. Belum ada di lokal -> created (tanpa pgvector approval dulu)
    r1 = await cache.get_or_refresh(
        "https://example.com/uu#pasal1",
        namespace="puu:regulasi:bot",
        approved_for_pgvector=False,
        pgvector_upsert_fn=fake_upsert,
    )
    assert r1.sync_status == "created"
    assert r1.pgvector_updated is False
    assert calls["fetch"] == 1
    assert calls["upsert"] == 0
    assert Path(r1.local_file).is_file()

    # 2. Dalam TTL -> cache_hit (nol panggilan HTTP)
    r2 = await cache.get_or_refresh(
        "https://example.com/uu",
        namespace="puu:regulasi:bot",
        ttl_seconds=3600,
    )
    assert r2.sync_status == "cache_hit"
    assert r2.markdown == "# Versi 1\n\nIsi awal."
    assert calls["fetch"] == 1

    # 3. Force refresh dengan konten sama -> unchanged (nol upsert)
    r3 = await cache.get_or_refresh(
        "https://example.com/uu",
        namespace="puu:regulasi:bot",
        force_refresh=True,
        approved_for_pgvector=True,
        pgvector_upsert_fn=fake_upsert,
    )
    assert r3.sync_status == "unchanged"
    assert r3.pgvector_updated is False
    assert calls["fetch"] == 2
    assert calls["upsert"] == 0

    # 4. Konten berubah + approved_for_pgvector=True -> updated + upsert dipanggil
    pages["md"] = "# Versi 2\n\nPasal diubah."
    r4 = await cache.get_or_refresh(
        "https://example.com/uu",
        namespace="puu:regulasi:bot",
        force_refresh=True,
        approved_for_pgvector=True,
        pgvector_upsert_fn=fake_upsert,
    )
    assert r4.sync_status == "updated"
    assert r4.pgvector_updated is True
    assert calls["fetch"] == 3
    assert calls["upsert"] == 1
    # Berkas versi lama terhapus otomatis saat konten berubah (GC)
    assert not Path(r1.local_file).exists()
    assert Path(r4.local_file).is_file()

    # Berkas yatim manual dibersihkan oleh prune_orphans()
    orphan = tmp_path / "puu_regulasi_bot" / "orphan_deadbeef.md"
    orphan.write_text("yatim", encoding="utf-8")
    assert cache.prune_orphans() == 1
    assert not orphan.exists()
