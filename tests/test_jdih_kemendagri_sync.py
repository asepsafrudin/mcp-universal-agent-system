"""Unit test untuk sinkronisasi API JDIH Kemendagri & konsumsi lokal `satria-bot`."""

from __future__ import annotations

import sys
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
SATRIA_SRC = REPO_ROOT / "apps" / "satria-bot" / "src"
if str(SATRIA_SRC) not in sys.path:
    sys.path.insert(0, str(SATRIA_SRC))

from handlers.rag_handler import search_jdih_local_catalog  # noqa: E402
from scripts.ops.sync_jdih_kemendagri import normalize_jdih_item, sync_jdih_catalog  # noqa: E402


def test_normalize_jdih_item_and_incremental_sync(tmp_path: Path) -> None:
    state_file = tmp_path / "jdih_state.json"

    def handler(request: httpx.Request) -> httpx.Response:
        page = request.url.params.get("page", "1")
        if page == "1":
            return httpx.Response(
                200,
                json={
                    "success": True,
                    "data": {
                        "current_page": 1,
                        "last_page": 1,
                        "total": 1,
                        "data": [
                            {
                                "id": 1885,
                                "title": "Peraturan Menteri Dalam Negeri Nomor 19 Tahun 2026",
                                "slug": "peraturan-menteri-dalam-negeri-nomor-19-tahun-2026",
                                "nomor": "19",
                                "tahun": 2026,
                                "tentang": "Standar KTP Elektronik",
                                "subjek": "KTP - ADMINISTRASI KEPENDUDUKAN",
                                "status_berlaku": None,
                                "teu_badan": "Kementerian Dalam Negeri",
                                "updated_at": "2026-12-15T08:08:19.000000Z",
                            }
                        ],
                    },
                },
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    res1 = sync_jdih_catalog(max_pages=2, state_path=state_file, transport=transport)
    assert res1["added"] == 1
    assert res1["local_count"] == 1

    # Sync kedua dengan watermark sama -> tidak menambah/mengubah
    res2 = sync_jdih_catalog(max_pages=2, state_path=state_file, transport=transport)
    assert res2["added"] == 0
    assert res2["updated"] == 0

    # Uji konsumsi lokal oleh satria-bot rag_handler
    hits = search_jdih_local_catalog("KTP Elektronik 19 2026", top_k=3, state_path=state_file)
    assert len(hits) == 1
    assert hits[0]["engine"] == "local_catalog:jdih_kemendagri"
    assert "Permendagri" in hits[0]["title"] or "Peraturan Menteri Dalam Negeri Nomor 19 Tahun 2026" in hits[0]["title"]

    norm = normalize_jdih_item({"title": "Keputusan Menteri Dalam Negeri Nomor 1 Tahun 2026", "slug": "kepmendagri-1-2026", "nomor": "1", "tahun": 2026})
    assert norm["jenis_regulasi"] == "KEPMENDAGRI"
