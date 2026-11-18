"""Unit test untuk ekstraksi multi-unit, tembusan tanpa nomor, dan koreksi metadata verbatim-safe ULA."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from servers.ula.tools import db as ula_db
from servers.ula.tools.intake_tools import _build_canvas_markdown
from servers.ula.tools.pdf_extractor import parse_letter_metadata_from_text


def test_parse_multi_unit_and_unnumbered_tembusan() -> None:
    sample_text = """
KEMENTERIAN KEUANGAN REPUBLIK INDONESIA
DIREKTORAT JENDERAL PERIMBANGAN KEUANGAN

Nomor : S-159/PK.7/2026
17 November 2026
Sifat : Segera
Hal : Permintaan Masukan Konsep Mekanisme Kerja Forum Sinergi BAS

Yth. Daftar Terlampir

Tembusan:
Yth. Direktur Jenderal Perimbangan Keuangan

---
Lampiran
Kementerian Dalam Negeri
3. Sekretaris Direktorat Jenderal Bina Pembangunan Daerah;
4. Direktur Perencanaan, Evaluasi dan Informasi Pembangunan Daerah;
5. Direktur Sinkronisasi Urusan Pemerintahan Daerah I;
6. Direktur Sinkronisasi Urusan Pemerintahan Daerah II;
7. Direktur Sinkronisasi Urusan Pemerintahan Daerah III;
8. Direktur Sinkronisasi Urusan Pemerintahan Daerah IV;
"""
    meta = parse_letter_metadata_from_text(sample_text)

    assert meta["tembusan"] == ["Yth. Direktur Jenderal Perimbangan Keuangan"]
    assert meta["unit_tujuan_list_terdeteksi"] == [
        "SETDITJEN",
        "DIT_PEIPD",
        "DIT_SUPD_I",
        "DIT_SUPD_II",
        "DIT_SUPD_III",
        "DIT_SUPD_IV",
    ]
    assert meta["unit_tujuan_terdeteksi"] == "SETDITJEN"


def test_parse_single_unit_supd_iv_no_false_positive_supd_i() -> None:
    sample_text = """
Nomor : 100/ABC/2026
Hal : Undangan Rapat
Kepada Yth. Direktur Sinkronisasi Urusan Pemerintahan Daerah IV
"""
    meta = parse_letter_metadata_from_text(sample_text)
    assert meta["unit_tujuan_list_terdeteksi"] == ["DIT_SUPD_IV"]
    assert meta["unit_tujuan_terdeteksi"] == "DIT_SUPD_IV"


def test_update_intake_metadata_preserves_verbatim(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    test_db = tmp_path / "ula_test.db"
    monkeypatch.setattr(ula_db, "DB_PATH", test_db)
    ula_db.init_ula_db_schema()

    original_meta = {
        "source_sha256": "abc123deadbeef",
        "verbatim_retention_pct": 100.0,
        "verbatim_full_text": "TEKS VERBATIM ASLI YANG TIDAK BOLEH BERUBAH",
        "verbatim_markdown": "# Verbatim Asli\nTEKS VERBATIM ASLI YANG TIDAK BOLEH BERUBAH",
        "metadata_heuristics": {
            "tembusan": [],
            "unit_tujuan_terdeteksi": "DIT_SUPD_IV",
            "unit_tujuan_list_terdeteksi": ["DIT_SUPD_IV"],
        },
    }

    with sqlite3.connect(str(test_db)) as conn:
        conn.execute(
            """
            INSERT INTO ula_intake_records (
                intake_id, nomor_resi_sementara, waktu_registrasi_utc, kanal_asal,
                pengirim, perihal, sifat_surat, lampiran_path, catatan_loket,
                metadata_terekstrak_json, status_sync_srikandi, unit_tujuan,
                kategori_berkas, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "ULA-INTAKE-20261118-TEST01",
                "0121/L/2026",
                "2026-11-18T04:17:32+00:00",
                "FISIK_LOKET",
                "DJPK Kemenkeu",
                "Forum Sinergi BAS",
                "PENTING",
                "/tmp/test.pdf",
                None,
                json.dumps(original_meta),
                "PENDING_SRIKANDI_UPLOAD",
                "DIT_SUPD_IV",
                "EKSTERNAL",
                "2026-11-18T04:17:32+00:00",
            ),
        )

    updated = ula_db.update_intake_status(
        "0121/L/2026",
        unit_tujuan="SETDITJEN",
        unit_tujuan_list=["SETDITJEN", "DIT_PEIPD", "DIT_SUPD_I", "DIT_SUPD_II", "DIT_SUPD_III", "DIT_SUPD_IV"],
        tembusan=["Yth. Direktur Jenderal Perimbangan Keuangan"],
        alasan_koreksi="Koreksi multi-unit Bangda & tembusan",
    )

    assert updated is not None
    assert updated["unit_tujuan"] == "SETDITJEN"
    meta_after = updated["metadata_terekstrak"]
    assert meta_after["verbatim_full_text"] == original_meta["verbatim_full_text"]
    assert meta_after["verbatim_markdown"] == original_meta["verbatim_markdown"]
    assert meta_after["source_sha256"] == original_meta["source_sha256"]
    assert meta_after["metadata_heuristics"]["tembusan"] == ["Yth. Direktur Jenderal Perimbangan Keuangan"]
    assert len(meta_after["metadata_heuristics"]["unit_tujuan_list_terdeteksi"]) == 6
    assert len(meta_after["koreksi_operator"]) == 3


def test_build_canvas_markdown_structured_pages_and_audit() -> None:
    canvas = _build_canvas_markdown(
        mode_label="TEREGISTRASI RESMI (DIPERBARUI)",
        nomor_resi="0121/L/2026",
        kategori="EKSTERNAL",
        kanal="FISIK_LOKET",
        pengirim="DJPK Kemenkeu",
        perihal="Forum Sinergi BAS",
        sifat="PENTING",
        unit_tujuan="SETDITJEN",
        intake_id="ULA-INTAKE-20261118-EE8DAA",
        extracted_meta={
            "source_sha256": "7487b7d1",
            "verbatim_retention_pct": 100.0,
            "method": "pymupdf_geometric_verbatim",
            "total_pages": 2,
            "verbatim_full_text": "HALAMAN PERTAMA\nNomor: S-159/PK.7/2026\n\n---\n\nHALAMAN KEDUA\nLampiran Unit",
            "metadata_heuristics": {
                "tembusan": ["Yth. Dirjen Perimbangan Keuangan"],
                "unit_tujuan_list_terdeteksi": ["SETDITJEN", "DIT_PEIPD"],
            },
            "koreksi_operator": [
                {
                    "waktu_utc": "2026-11-18T06:30:00+00:00",
                    "field": "tembusan",
                    "nilai_lama": [],
                    "nilai_baru": ["Yth. Dirjen Perimbangan Keuangan"],
                    "alasan": "Koreksi operator",
                }
            ],
        },
    )

    assert "```text" not in canvas
    assert "### 📄 Halaman 1 dari 2" in canvas
    assert "### 📄 Halaman 2 dari 2" in canvas
    assert "> HALAMAN PERTAMA" in canvas
    assert "Unit Terkait (Multi-Unit)" in canvas
    assert "Riwayat Koreksi Metadata Operator" in canvas

