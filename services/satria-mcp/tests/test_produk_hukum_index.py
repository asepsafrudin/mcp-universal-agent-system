"""Uji unit untuk parser indeks README dokumentasi produk hukum & integrasi satria-mcp."""

from __future__ import annotations

import asyncio
import sqlite3
import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from config import load_settings  # noqa: E402
from correspondence_store import InMemoryCorrespondenceStore  # noqa: E402
from dispatcher import ToolDispatcher  # noqa: E402
from produk_hukum_index import (  # noqa: E402
    enrich_knowledge_rows,
    load_produk_hukum_index,
    query_produk_hukum,
)
from profile_store import InMemoryProfileStore  # noqa: E402
from rbac import RoleTier, UserContext  # noqa: E402
from redis_backend import AsyncInMemoryQuotaManager, InMemoryJobQueue  # noqa: E402
from structured_query_cli import StructuredQueryInput  # noqa: E402
from upstream_bridge import UpstreamBridge  # noqa: E402

_SAMPLE_README = """# Dokumentasi Produk Hukum

## Indeks Peraturan dan Kebijakan

### Hirarki Peraturan Perundang-undangan

| No. | Nama Berkas | Judul Peraturan | Intisari/Pokok Substansi | Tautan Google Drive |
|-----|-------------|----------------|--------------------------|---------------------|
| 1 | permendagri_15_2026.pdf | Penyerahan PSU Perumahan | Penyerahan prasarana sarana utilitas perumahan kepada pemda. | [Buka berkas](https://drive.google.com/file/d/1PEU139WTkyKAIX3N3f92PIamyO7VDwxS/view?usp=drivesdk) |

### Produk Kebijakan

| No. | Nama Berkas | Judul Peraturan | Intisari/Pokok Substansi | Tautan Google Drive |
|-----|-------------|----------------|--------------------------|---------------------|
| 1 | SE_MBG.pdf | Peran Pemda dalam MBG | Dukungan pemda untuk Program Makan Bergizi Gratis. | [Buka berkas](https://drive.google.com/file/d/1OHpe91cpygKwrj-DO4u1iuBgR21aTKSV/view?usp=drivesdk) |

## Indeks Surat Menteri

### Tahun 2020 (1 Berkas)

| No | Nama Berkas | Intisari / Pokok Substansi | Tautan Berkas |
| :-: | :--- | :--- | :-: |
| 1 | `GDPK.pdf` | Evaluasi penyusunan Grand Design Pembangunan Kependudukan. | [PDF](https://drive.google.com/file/d/1b0GdwixIYApZlFwqKNebqE1wZaDN_2ZA/view?usp=drivesdk) |
"""


def test_parse_sample_readme_and_enrich_ocr(tmp_path: Path) -> None:
    readme = tmp_path / "README.md"
    readme.write_text(_SAMPLE_README, encoding="utf-8")

    entries, by_id = load_produk_hukum_index(readme)
    assert len(entries) == 3
    assert "1PEU139WTkyKAIX3N3f92PIamyO7VDwxS" in by_id
    assert by_id["1PEU139WTkyKAIX3N3f92PIamyO7VDwxS"].kategori == "hirarki_peraturan"
    assert by_id["1b0GdwixIYApZlFwqKNebqE1wZaDN_2ZA"].tahun == "2020"

    db_file = tmp_path / "knowledge_v2.db"
    conn = sqlite3.connect(db_file)
    conn.execute(
        "CREATE TABLE knowledge_chunks (id INTEGER PRIMARY KEY, project TEXT, file_path TEXT, "
        "chunk_index INTEGER, content TEXT, char_count INTEGER, created_at TEXT)"
    )
    conn.execute(
        "INSERT INTO knowledge_chunks (project, file_path, chunk_index, content, char_count, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            "puu:produk-hukum:ocr",
            "/tmp/1PEU139WTkyKAIX3N3f92PIamyO7VDwxS.md",
            1,
            "Pasal 2 Penyerahan PSU perumahan wajib dilakukan pengembang.",
            60,
            "2026-12-30 10:00:00",
        ),
    )
    conn.commit()
    conn.close()

    res_cat = query_produk_hukum(
        StructuredQueryInput(domain="produk_hukum", agregasi="hitung_per_kategori"),
        readme_path=readme,
        knowledge_db_path=str(db_file),
    )
    assert res_cat["total_katalog"] == 3

    res_list = query_produk_hukum(
        StructuredQueryInput(domain="produk_hukum", agregasi="daftar", kata_kunci="perumahan"),
        readme_path=readme,
        knowledge_db_path=str(db_file),
    )
    assert res_list["total"] >= 1
    assert any(r.get("drive_url", "").startswith("https://drive.google.com/") for r in res_list["rows"])

    enriched = enrich_knowledge_rows(
        [{"file_path": "/tmp/1OHpe91cpygKwrj-DO4u1iuBgR21aTKSV.md"}],
        readme_path=readme,
    )
    assert enriched[0]["judul"] == "Peran Pemda dalam MBG"


def test_real_readme_and_dispatcher_produk_hukum() -> None:
    """Pastikan README nyata terbaca & ToolDispatcher melayani domain produk_hukum."""
    cfg = load_settings()
    disp = ToolDispatcher(
        settings=cfg,
        profile_store=InMemoryProfileStore(),
        correspondence_store=InMemoryCorrespondenceStore(),
        quota_manager=AsyncInMemoryQuotaManager(),
        job_queue=InMemoryJobQueue(),
        upstream=UpstreamBridge(cfg),
    )
    ctx = UserContext(tenant_id="t1", user_id="u-legal", tier=RoleTier.FREE)
    out = asyncio.run(
        disp.execute_tool(
            ctx,
            "kueri_korpus_terstruktur",
            {"domain": "produk_hukum", "agregasi": "hitung_per_kategori"},
        )
    )
    assert out["result"]["ok"] is True
    assert out["result"]["total_katalog"] >= 50


def test_produk_hukum_pagination_triwulan_and_id_excerpt(tmp_path: Path, monkeypatch) -> None:
    """Pastikan paginasi offset, ekstraksi tanggal OCR, dan lookup id:<drive_id> bekerja."""
    readme = tmp_path / "README.md"
    readme.write_text(_SAMPLE_README, encoding="utf-8")

    ocr_dir = tmp_path / "ocr"
    ocr_dir.mkdir()
    (ocr_dir / "1PEU139WTkyKAIX3N3f92PIamyO7VDwxS.md").write_text(
        "PERATURAN MENTERI DALAM NEGERI NOMOR 15 TAHUN 2026\n"
        "Ditetapkan di Jakarta pada tanggal 14 Agustus 2026\n"
        "MENTERI DALAM NEGERI",
        encoding="utf-8",
    )
    monkeypatch.setenv("PRODUK_HUKUM_OCR_DIR", str(ocr_dir))

    # Paksa reload cache dengan file README berbeda
    page1 = query_produk_hukum(
        StructuredQueryInput(domain="produk_hukum", agregasi="daftar", limit=2, offset=0),
        readme_path=readme,
    )
    assert page1["total"] == 2
    assert page1["total_katalog"] == 3
    assert page1["has_more"] is True
    assert page1["next_offset"] == 2
    assert page1["rows"][0]["tanggal_penetapan"] == "2026-08-14"
    assert page1["rows"][0]["triwulan"] == "TW III"
    assert page1["rows"][0]["status_kelengkapan"] == "lengkap"

    page2 = query_produk_hukum(
        StructuredQueryInput(domain="produk_hukum", agregasi="daftar", limit=2, offset=2),
        readme_path=readme,
    )
    assert page2["total"] == 1
    assert page2["has_more"] is False
    assert page2["next_offset"] is None

    summary = query_produk_hukum(
        StructuredQueryInput(domain="produk_hukum", agregasi="ringkasan_periode"),
        readme_path=readme,
    )
    assert summary["by_triwulan"]["TW III"] == 1
    assert summary["by_status_kelengkapan"]["lengkap"] == 1

    excerpt = query_produk_hukum(
        StructuredQueryInput(
            domain="produk_hukum",
            agregasi="daftar",
            kata_kunci="id:1PEU139WTkyKAIX3N3f92PIamyO7VDwxS",
        ),
        readme_path=readme,
    )
    assert excerpt["total"] == 1
    assert "14 Agustus 2026" in excerpt["rows"][0]["signature_tail_snippet"]
