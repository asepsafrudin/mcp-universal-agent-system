"""Unit test untuk indeks peraturan hasil scraping cronjob (`peraturan_scraped_index`)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from peraturan_scraped_index import _infer_jenis, query_peraturan_scraped, search_peraturan_scraped  # noqa: E402
from structured_query_cli import StructuredQueryFilter, StructuredQueryInput  # noqa: E402


def _write_fixtures(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
    bpk_pdf = tmp_path / "bpk_pdf"
    goid_pdf = tmp_path / "goid_pdf"
    bpk_pdf.mkdir()
    goid_pdf.mkdir()
    (bpk_pdf / "350096.pdf").write_bytes(b"%PDF-1.4")

    bpk_state = tmp_path / "peraturan_bpk_state.json"
    bpk_state.write_text(
        json.dumps(
            {
                "processed_urls": [
                    "https://peraturan.bpk.go.id/Details/350096/uu-no-5-tahun-2026",
                    "https://peraturan.bpk.go.id/Details/123456/permendagri-no-53-tahun-2020",
                ],
                "history": [
                    {
                        "id": "350096",
                        "title": "Perubahan Ketiga atas UU Nomor 2 Tahun 2002 tentang Kepolisian",
                        "year": 2026,
                        "processed_at": "2026-09-01T15:56:13",
                    },
                    {
                        "id": "123456",
                        "title": "Permendagri tentang Pengendalian Inflasi Daerah",
                        "year": 2020,
                        "processed_at": "2026-09-02T10:00:00",
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    goid_state = tmp_path / "peraturan_goid_state.json"
    goid_state.write_text(
        json.dumps(
            {
                "processed_urls": [
                    "https://peraturan.go.id/id/pp-no-30-tahun-2026",
                ],
                "history": [
                    {
                        "id": "pp-no-30-tahun-2026",
                        "title": "Peraturan Pemerintah tentang Pengendalian Inflasi",
                        "year": 2026,
                        "processed_at": "2026-10-05T16:27:58",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return bpk_state, goid_state, bpk_pdf, goid_pdf


def test_query_peraturan_scraped_daftar_and_aggregations(tmp_path: Path, monkeypatch) -> None:
    bpk_state, goid_state, bpk_pdf, goid_pdf = _write_fixtures(tmp_path)
    monkeypatch.setenv("PERATURAN_BPK_PDF_DIR", str(bpk_pdf))
    monkeypatch.setenv("PERATURAN_GOID_PDF_DIR", str(goid_pdf))

    req = StructuredQueryInput(
        domain="peraturan_scraped",
        agregasi="daftar",
        kata_kunci="inflasi",
        limit=10,
    )
    res = query_peraturan_scraped(req, bpk_state_path=bpk_state, goid_state_path=goid_state)
    assert res["domain"] == "peraturan_scraped"
    assert res["total"] == 2
    assert res["items"][0]["year"] == 2026

    req_tahun = StructuredQueryInput(
        domain="peraturan_scraped",
        agregasi="daftar",
        kata_kunci="inflasi",
        filter=StructuredQueryFilter(tanggal_dari="2020-01-01", tanggal_sampai="2020-12-31"),
    )
    res_2020 = query_peraturan_scraped(req_tahun, bpk_state_path=bpk_state, goid_state_path=goid_state)
    assert res_2020["total"] == 1
    assert res_2020["items"][0]["jenis"] == "permendagri"

    req_cat = StructuredQueryInput(domain="peraturan_scraped", agregasi="hitung_per_kategori")
    res_cat = query_peraturan_scraped(req_cat, bpk_state_path=bpk_state, goid_state_path=goid_state)
    assert res_cat["total"] == 3
    assert res_cat["per_sumber"] == {"peraturan_bpk": 2, "peraturan_goid": 1}

    req_yr = StructuredQueryInput(domain="peraturan_scraped", agregasi="ringkasan_periode")
    res_yr = query_peraturan_scraped(req_yr, bpk_state_path=bpk_state, goid_state_path=goid_state)
    assert res_yr["per_tahun"] == {"2026": 2, "2020": 1}

    total, hits = search_peraturan_scraped(
        "Kepolisian",
        bpk_state_path=bpk_state,
        goid_state_path=goid_state,
    )
    assert total == 1
    assert hits[0]["pdf_available"] is True

    # AND-first & stopword filtering: "pp tahun 2026" hanya cocok ke PP 2026, bukan UU 2026
    req_pp = StructuredQueryInput(
        domain="peraturan_scraped",
        agregasi="daftar",
        kata_kunci="pp tahun 2026",
    )
    res_pp = query_peraturan_scraped(req_pp, bpk_state_path=bpk_state, goid_state_path=goid_state)
    assert res_pp["total"] == 1
    assert res_pp["items"][0]["jenis"] == "pp"


def test_infer_jenis_prioritizes_slug_over_title_references() -> None:
    assert (
        _infer_jenis(
            "permentan-no-03-tahun-2026",
            "Perubahan atas Permentan 15/2025 tentang Pelaksanaan Peraturan Presiden Nomor 6 Tahun 2025",
        )
        == "permen"
    )
    assert _infer_jenis("inpres-no-2-tahun-2026", "Percepatan Swasembada Pangan") == "inpres"
    assert _infer_jenis("keppres-no-1-tahun-2026", "Satuan Tugas") == "keppres"


def test_canonical_dedup_and_extracted_metadata(tmp_path: Path, monkeypatch) -> None:
    bpk_pdf = tmp_path / "bpk_pdf"
    goid_pdf = tmp_path / "goid_pdf"
    bpk_pdf.mkdir()
    goid_pdf.mkdir()
    (bpk_pdf / "343427.pdf").write_bytes(b"%PDF-1.4")
    monkeypatch.setenv("PERATURAN_BPK_PDF_DIR", str(bpk_pdf))
    monkeypatch.setenv("PERATURAN_GOID_PDF_DIR", str(goid_pdf))

    bpk_state = tmp_path / "peraturan_bpk_state.json"
    bpk_state.write_text(
        json.dumps(
            {
                "processed_urls": ["https://peraturan.bpk.go.id/Details/343427/perpres-no-1-tahun-2026"],
                "history": [
                    {
                        "id": "343427",
                        "title": "Peraturan Presiden (Perpres) Nomor 1 Tahun 2026",
                        "year": 2026,
                        "processed_at": "2026-10-01T10:00:00",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    goid_state = tmp_path / "peraturan_goid_state.json"
    goid_state.write_text(
        json.dumps(
            {
                "processed_urls": ["https://peraturan.go.id/id/perpres-no-1-tahun-2026"],
                "history": [
                    {
                        "id": "perpres-no-1-tahun-2026",
                        "title": "Perubahan atas Perpres Nomor 148 Tahun 2024 tentang Kementerian Sekretariat Negara",
                        "year": 2026,
                        "processed_at": "2026-10-02T10:00:00",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    meta_path = tmp_path / "metadata.json"
    meta_path.write_text(
        json.dumps(
            {
                "items": {
                    "peraturan_bpk:343427": {
                        "intisari": "untuk menata organisasi Kementerian Sekretariat Negara",
                        "tanggal_penetapan": "2026-01-15",
                        "tanggal_sumber": "pdf_penetapan",
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    req = StructuredQueryInput(domain="peraturan_scraped", agregasi="daftar", kata_kunci="perpres")
    res = query_peraturan_scraped(
        req,
        bpk_state_path=bpk_state,
        goid_state_path=goid_state,
        extracted_meta_path=meta_path,
    )
    assert res["total"] == 1
    item = res["items"][0]
    assert item["canonical_key"] == "perpres:1:2026"
    assert item["sources"] == ["peraturan_bpk", "peraturan_goid"]
    assert "Kementerian Sekretariat Negara" in item["title"]
    assert item["tanggal_penetapan"] == "2026-01-15"
    assert item["triwulan"] == "TW I"
    assert item["status_kelengkapan"] == "lengkap"
