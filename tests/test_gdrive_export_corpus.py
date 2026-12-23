"""Unit tests untuk export_knowledge_corpus.py dengan layer kurasi verified/."""

import json
from pathlib import Path
import sys

APP_DIR = Path(__file__).resolve().parents[1] / "apps" / "gdrive-index"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

import export_knowledge_corpus as ekc  # noqa: E402


def test_export_corpus_applies_verified_override_and_detects_stale(tmp_path: Path):
    ocr_dir = tmp_path / "ocr_text"
    verified_dir = tmp_path / "verified"
    corpus_dir = tmp_path / "corpus"
    matrix_path = tmp_path / "reports" / "matriks.md"
    readme_path = tmp_path / "README.md"

    ocr_dir.mkdir(parents=True)
    verified_dir.mkdir(parents=True)
    readme_path.write_text("", encoding="utf-8")

    # Dokumen 1: terverifikasi & SHA cocok -> override harus menang
    (ocr_dir / "doc_verified_111.json").write_text(
        json.dumps({
            "file_id": "doc_verified_111",
            "sha256": "aaa111",
            "ocr_page_count": 1,
            "engine": "oar",
            "pages": [
                {"page": 1, "source": "ocr", "text": "NOMOR 10 TAHUN 202s\nDirektur Jenderal Bina Pernbangunan Daerah"},
            ],
        }),
        encoding="utf-8",
    )
    (verified_dir / "doc_verified_111.json").write_text(
        json.dumps({
            "schema_version": 1,
            "file_id": "doc_verified_111",
            "source_sha256": "aaa111",
            "status": "verified",
            "pages": {
                "1": {"verified_text": "NOMOR 10 TAHUN 2025\nDirektur Jenderal Bina Pembangunan Daerah"},
            },
        }),
        encoding="utf-8",
    )

    # Dokumen 2: SHA berubah -> status stale, override lama tidak boleh dipakai
    (ocr_dir / "doc_stale_222.json").write_text(
        json.dumps({
            "file_id": "doc_stale_222",
            "sha256": "new_sha_999",
            "ocr_page_count": 1,
            "engine": "oar",
            "pages": [
                {"page": 1, "source": "ocr", "text": "TEKS BARU DARI PDF BARU"},
            ],
        }),
        encoding="utf-8",
    )
    (verified_dir / "doc_stale_222.json").write_text(
        json.dumps({
            "schema_version": 1,
            "file_id": "doc_stale_222",
            "source_sha256": "old_sha_000",
            "status": "verified",
            "pages": {
                "1": {"verified_text": "TEKS LAMA YANG SUDAH STALE"},
            },
        }),
        encoding="utf-8",
    )

    summary = ekc.export_corpus(
        ocr_dir=ocr_dir,
        corpus_dir=corpus_dir,
        matrix_path=matrix_path,
        readme_path=readme_path,
        verified_dir=verified_dir,
    )

    assert summary["success"] is True
    assert summary["exported_docs"] == 2
    assert summary["verified_docs"] == 1
    assert summary["stale_docs"] == 1
    assert summary["matrix_docs"] == 1

    md_verified = (corpus_dir / "doc_verified_111.md").read_text(encoding="utf-8")
    assert "NOMOR 10 TAHUN 2025" in md_verified
    assert "## Halaman 1 (ocr-verified)" in md_verified
    assert "- **Status Verifikasi:** `verified`" in md_verified

    md_stale = (corpus_dir / "doc_stale_222.md").read_text(encoding="utf-8")
    assert "TEKS BARU DARI PDF BARU" in md_stale
    assert "TEKS LAMA YANG SUDAH STALE" not in md_stale
    assert "- **Status Verifikasi:** `stale`" in md_stale

    matrix_md = matrix_path.read_text(encoding="utf-8")
    assert "`verified`" in matrix_md
    assert "Dirjen Bina Pembangunan Daerah" in matrix_md
