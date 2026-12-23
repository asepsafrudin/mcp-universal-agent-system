"""Unit & integration tests untuk router Produk Hukum Bangda (Fase 1 TASK-362)."""

import hashlib
import json
from pathlib import Path

import fitz
from fastapi.testclient import TestClient
import pytest

from src import config as app_config
from src.routers import produk_hukum
from src.web_app import app


client = TestClient(app)


def _make_sample_pdf(path: Path, text: str = "Contoh Halaman") -> str:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    doc.save(path)
    doc.close()
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture()
def produk_hukum_env(tmp_path: Path, monkeypatch):
    gdrive_dir = tmp_path / "gdrive_index"
    files_dir = gdrive_dir / "files"
    ocr_dir = gdrive_dir / "ocr_text"
    files_dir.mkdir(parents=True)
    ocr_dir.mkdir(parents=True)

    readme_path = tmp_path / "README.md"
    readme_path.write_text(
        "| No. | Nama Berkas | Judul Peraturan | Intisari/Pokok Substansi | Tautan Google Drive |\n"
        "|---:|---|---|---|---|\n"
        "| 1 | `doc1.pdf` | Peraturan Contoh 1 | Ringkasan | [Buka](https://drive.google.com/file/d/doc_alpha_11111/view) |\n",
        encoding="utf-8",
    )

    sha_a = _make_sample_pdf(files_dir / "doc_alpha_11111.pdf", "Halaman 1")
    sha_b = _make_sample_pdf(files_dir / "doc_beta_22222.pdf", "Halaman 1")
    # Duplikat identik dengan doc_alpha_11111
    (files_dir / "doc_dup_33333.pdf").write_bytes((files_dir / "doc_alpha_11111.pdf").read_bytes())
    # PDF tanpa ocr_text
    _make_sample_pdf(files_dir / "doc_noocr_44444.pdf", "Belum OCR")

    (ocr_dir / "doc_alpha_11111.json").write_text(
        json.dumps({
            "schema_version": 1,
            "file_id": "doc_alpha_11111",
            "sha256": sha_a,
            "page_count": 2,
            "ocr_page_count": 1,
            "pages": [
                {"page": 1, "source": "digital", "text": "NOMOR 10 TAHUN 2026\nDitetapkan di Jakarta\npada tanggal 15 Maret 2026\nDirektur Jenderal Bina Pembangunan Daerah"},
                {"page": 2, "source": "ocr", "text": "LAMPIRAN\npada tanggal 01 Januari 2020\nREPUBLTK INDONESTA"},
            ],
        }),
        encoding="utf-8",
    )
    (ocr_dir / "doc_dup_33333.json").write_text(
        json.dumps({
            "schema_version": 1,
            "file_id": "doc_dup_33333",
            "sha256": sha_a,
            "page_count": 1,
            "ocr_page_count": 1,
            "pages": [
                {"page": 1, "source": "ocr", "text": "SALINAN\nTENTANG PEDOMAN PEMBINAAN\npada tanggal 10 Mei 2025"},
            ],
        }),
        encoding="utf-8",
    )
    (ocr_dir / "doc_beta_22222.json").write_text(
        json.dumps({
            "schema_version": 1,
            "file_id": "doc_beta_22222",
            "sha256": sha_b,
            "page_count": 1,
            "ocr_page_count": 0,
            "pages": [{"page": 1, "source": "digital", "text": "KERANGKA ACUAN KERJA TOR 2027"}],
        }),
        encoding="utf-8",
    )
    (gdrive_dir / "cache.json").write_text(
        json.dumps({
            "schema_version": 1,
            "entries": {
                "doc_beta_22222": {"fingerprint": "2026-10-06T16:00:55.324Z|12345"}
            },
        }),
        encoding="utf-8",
    )

    monkeypatch.setattr(app_config, "GDRIVE_INDEX_DIR", gdrive_dir)
    monkeypatch.setattr(app_config, "GDRIVE_README_PATH", readme_path)
    produk_hukum._INDEX_CACHE["sig"] = None
    produk_hukum._INDEX_CACHE["items"] = []
    produk_hukum._INDEX_CACHE["quality_summary"] = {}
    return gdrive_dir


def test_list_produk_hukum_dates_duplicates_and_not_ocr(produk_hukum_env):
    resp = client.get("/api/produk-hukum")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 4
    assert body["summary"]["duplicate_groups"] == 1
    assert body["summary"]["not_ocr_docs"] == 1

    by_id = {it["file_id"]: it for it in body["items"]}
    # Tanggal penetapan harus ambil sebelum LAMPIRAN (15 Maret 2026, bukan 01 Januari 2020)
    assert by_id["doc_alpha_11111"]["tanggal"] == "15 Maret 2026"
    assert by_id["doc_alpha_11111"]["tanggal_iso"] == "2026-03-15"
    assert by_id["doc_alpha_11111"]["tanggal_sumber"] == "penetapan"
    assert "doc_dup_33333" in by_id["doc_alpha_11111"]["duplicate_of"]

    # Judul fallback lewat TENTANG
    assert "PEDOMAN PEMBINAAN" in by_id["doc_dup_33333"]["judul"]

    # Fallback tanggal Drive dari cache.json
    assert by_id["doc_beta_22222"]["tanggal_iso"] == "2026-10-06"
    assert by_id["doc_beta_22222"]["tanggal_sumber"] == "drive"

    # Graceful PDF tanpa ocr_text
    assert by_id["doc_noocr_44444"]["status_verifikasi"] == "not_ocr"

    # Filter only_duplicates
    dup_resp = client.get("/api/produk-hukum?only_duplicates=true")
    assert dup_resp.status_code == 200
    assert dup_resp.json()["total"] == 2

    # Cek jenis_peraturan & sort_by=hierarki (Permendagri/Kepmen/SE lebih tinggi dari TOR)
    h_resp = client.get("/api/produk-hukum?sort_by=hierarki")
    assert h_resp.status_code == 200
    assert "TOR / Surat / Naskah" in h_resp.json()["jenis_options"]
    assert by_id["doc_beta_22222"]["jenis_peraturan"] == "TOR / Surat / Naskah"
    assert "quality_flags" in by_id["doc_alpha_11111"]
    assert "pejabat_penandatangan" in by_id["doc_alpha_11111"]
    assert (produk_hukum_env / "catalog_clean.json").is_file()


def test_detail_and_page_image_and_validation(produk_hukum_env):
    assert client.get("/api/produk-hukum/bad..id").status_code == 400
    assert client.get("/api/produk-hukum/tidak_ada_99999").status_code == 404

    detail = client.get("/api/produk-hukum/doc_alpha_11111")
    assert detail.status_code == 200
    assert detail.json()["page_count"] == 2

    img = client.get("/api/produk-hukum/doc_alpha_11111/page/1/image")
    assert img.status_code == 200
    assert img.headers["content-type"] == "image/png"
    assert img.content.startswith(b"\x89PNG")

    assert client.get("/api/produk-hukum/doc_alpha_11111/page/99/image").status_code == 404


def test_verify_page_auth_and_stale_detection(produk_hukum_env, monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "kunci-rahasia-test")

    # Tanpa header admin -> ditolak 403
    denied = client.post(
        "/api/produk-hukum/doc_alpha_11111/page/2/verify",
        json={"verified_text": "LAMPIRAN\nREPUBLIK INDONESIA"},
    )
    assert denied.status_code == 403

    # Dengan header admin -> tersimpan terpisah di verified/
    ok = client.post(
        "/api/produk-hukum/doc_alpha_11111/page/2/verify",
        headers={"X-Admin-Key": "kunci-rahasia-test"},
        json={"verified_text": "LAMPIRAN\nREPUBLIK INDONESIA", "verified_by": "aseps"},
    )
    assert ok.status_code == 200
    assert ok.json()["doc_status"] == "verified"

    ver_file = produk_hukum_env / "verified" / "doc_alpha_11111.json"
    assert ver_file.is_file()
    # Pastikan ocr_text asli tidak berubah
    raw_ocr = json.loads((produk_hukum_env / "ocr_text" / "doc_alpha_11111.json").read_text(encoding="utf-8"))
    assert "REPUBLTK INDONESTA" in raw_ocr["pages"][1]["text"]

    # Simulasikan perubahan SHA-256 sumber -> status menjadi stale
    raw_ocr["sha256"] = "0" * 64
    (produk_hukum_env / "ocr_text" / "doc_alpha_11111.json").write_text(json.dumps(raw_ocr), encoding="utf-8")
    produk_hukum._INDEX_CACHE["sig"] = None
    refreshed = client.get("/api/produk-hukum/doc_alpha_11111")
    assert refreshed.json()["status_verifikasi"] == "stale"


def test_reocr_page_does_not_overwrite_ocr_text(produk_hukum_env, monkeypatch):
    monkeypatch.setenv("ADMIN_API_KEY", "kunci-rahasia-test")
    monkeypatch.setattr(produk_hukum, "_run_reocr_single_page", lambda *a, **kw: "TEKS HASIL REOCR")

    resp = client.post(
        "/api/produk-hukum/doc_alpha_11111/page/1/reocr",
        headers={"X-Admin-Key": "kunci-rahasia-test"},
        json={"engine": "tesseract", "dpi": 150},
    )
    assert resp.status_code == 200
    assert resp.json()["text"] == "TEKS HASIL REOCR"
