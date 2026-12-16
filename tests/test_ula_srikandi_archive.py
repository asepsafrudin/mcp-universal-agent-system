"""Unit test untuk tool ula_search_srikandi_archive dan pembaca srikandi_korespondensi.db."""
from __future__ import annotations

import json
from pathlib import Path
import sqlite3

import pytest

from servers.ula.main import _ULA_TOOL_CAPABILITY
from servers.ula.tools.archive_tools import UlaSearchSrikandiArchiveTool
from servers.ula.tools.srikandi_archive import search_srikandi_archive


def _create_sample_srikandi_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE srikandi_surat (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                profile_id TEXT,
                module_source TEXT,
                nomor_naskah TEXT,
                tanggal_naskah TEXT,
                tanggal_diterima TEXT,
                tanggal_surat TEXT,
                pengirim TEXT,
                penerima TEXT,
                perihal TEXT,
                sifat_naskah TEXT,
                status_disposisi TEXT,
                isi_ringkas TEXT,
                local_file_path TEXT,
                detail_url TEXT,
                detail_metadata TEXT,
                verifikator_json TEXT,
                penandatangan_json TEXT,
                linimasa_json TEXT,
                lampiran_urls TEXT,
                raw_text TEXT,
                scraped_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE srikandi_lampiran (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nomor_naskah TEXT,
                filename TEXT,
                file_type TEXT,
                file_size INTEGER,
                sha256 TEXT,
                local_path TEXT,
                download_url TEXT,
                downloaded_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE srikandi_vector_index (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nomor_naskah TEXT,
                perihal TEXT,
                tanggal_naskah TEXT,
                pengirim TEXT,
                filename TEXT,
                local_path TEXT,
                chunk_index INTEGER,
                chunk_text TEXT,
                embedding_json TEXT,
                namespace TEXT,
                created_at TEXT
            )
            """
        )
        conn.execute(
            """
            INSERT INTO srikandi_surat (
                profile_id, module_source, nomor_naskah, tanggal_naskah, pengirim,
                penerima, perihal, sifat_naskah, status_disposisi, isi_ringkas,
                local_file_path, detail_url, verifikator_json, penandatangan_json,
                linimasa_json, raw_text, scraped_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "default",
                "surat_masuk",
                "100.4/555/SJ",
                "2026-11-05",
                "Sekretariat Jenderal Kemendagri",
                "Ditjen Bina Pembangunan Daerah",
                "Fasilitasi Ranperda RPJMD Provinsi Jawa Barat",
                "Penting",
                "SETUJU",
                "Permohonan fasilitasi rancangan peraturan daerah tentang RPJMD.",
                "/tmp/srikandi_rpjmd.pdf",
                "https://srikandi.arsip.go.id/detail/1",
                json.dumps([{"nama": "Verifikator A", "status": "Disetujui"}]),
                json.dumps([{"nama": "Dirjen Bangda", "jabatan": "Direktur Jenderal"}]),
                json.dumps([{"waktu": "2026-11-05", "aksi": "Diterima"}]),
                "Teks lengkap naskah dinas RPJMD Jawa Barat.",
                "2026-11-06T08:00:00",
            ),
        )
        conn.execute(
            """
            INSERT INTO srikandi_surat (
                profile_id, module_source, nomor_naskah, tanggal_naskah, pengirim,
                penerima, perihal, sifat_naskah, status_disposisi, isi_ringkas,
                scraped_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "default",
                "verifikasi_naskah",
                "050/888/BANGDA",
                "2026-11-08",
                "Direktorat SUPD II",
                "Sekretaris Ditjen",
                "Laporan Rakornas Perencanaan Pembangunan",
                "Biasa",
                "PROSES",
                "Laporan hasil rapat koordinasi nasional.",
                "2026-11-09T09:00:00",
            ),
        )
        conn.execute(
            """
            INSERT INTO srikandi_lampiran (
                nomor_naskah, filename, file_type, file_size, local_path, download_url, downloaded_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "100.4/555/SJ",
                "lampiran_rpjmd_jabar.pdf",
                "application/pdf",
                123456,
                "/tmp/lampiran_rpjmd_jabar.pdf",
                "https://srikandi.arsip.go.id/dl/1",
                "2026-11-06T08:01:00",
            ),
        )
        conn.execute(
            """
            INSERT INTO srikandi_vector_index (
                nomor_naskah, perihal, tanggal_naskah, pengirim, filename, local_path, chunk_index, chunk_text
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "100.4/555/SJ",
                "Fasilitasi Ranperda RPJMD Provinsi Jawa Barat",
                "2026-11-05",
                "Sekretariat Jenderal Kemendagri",
                "lampiran_rpjmd_jabar.pdf",
                "/tmp/lampiran_rpjmd_jabar.pdf",
                0,
                "Pasal 12 memuat indikator makro pembangunan daerah berkelanjutan.",
            ),
        )


@pytest.mark.asyncio
async def test_search_srikandi_archive_query_and_vector(tmp_path: Path) -> None:
    db_file = tmp_path / "srikandi_korespondensi.db"
    _create_sample_srikandi_db(db_file)

    res = await search_srikandi_archive(query="indikator makro", db_path=db_file)
    assert res["success"] is True
    assert res["total"] == 0
    assert len(res["lampiran_matches"]) == 1
    assert res["lampiran_matches"][0]["nomor_naskah"] == "100.4/555/SJ"
    assert "lampiran_rpjmd_jabar.pdf" == res["lampiran_matches"][0]["filename"]


@pytest.mark.asyncio
async def test_search_srikandi_archive_filters_and_details(tmp_path: Path) -> None:
    db_file = tmp_path / "srikandi_korespondensi.db"
    _create_sample_srikandi_db(db_file)

    res_mod = await search_srikandi_archive(module_source="surat_masuk", db_path=db_file)
    assert res_mod["success"] is True
    assert res_mod["total"] == 1
    item = res_mod["items"][0]
    assert item["nomor_naskah"] == "100.4/555/SJ"
    assert len(item["lampiran"]) == 1
    assert "verifikator" not in item

    res_det = await search_srikandi_archive(surat_id=1, db_path=db_file)
    assert res_det["success"] is True
    det = res_det["items"][0]
    assert det["verifikator"][0]["nama"] == "Verifikator A"
    assert det["penandatangan"][0]["nama"] == "Dirjen Bangda"
    assert det["linimasa"][0]["aksi"] == "Diterima"
    assert "RPJMD Jawa Barat" in det["raw_text_excerpt"]


@pytest.mark.asyncio
async def test_search_srikandi_archive_missing_db(tmp_path: Path) -> None:
    missing = tmp_path / "tidak_ada.db"
    res = await search_srikandi_archive(query="test", db_path=missing)
    assert res["success"] is False
    assert "tidak ditemukan" in res["error"].lower()


@pytest.mark.asyncio
async def test_ula_search_srikandi_tool_and_capability(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "srikandi_korespondensi.db"
    _create_sample_srikandi_db(db_file)
    monkeypatch.setenv("SRIKANDI_ARCHIVE_DB_PATH", str(db_file))

    assert _ULA_TOOL_CAPABILITY.get("ula_search_srikandi_archive") == "ula_read_unit"

    tool = UlaSearchSrikandiArchiveTool()
    result = await tool.execute({"query": "RPJMD", "include_details": True})
    assert result.success is True
    assert result.data["total"] == 1
    assert result.data["items"][0]["nomor_naskah"] == "100.4/555/SJ"
