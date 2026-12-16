"""Unit test untuk parser, aturan perbaikan 2023, dan mapper XLSX ULA ke Supabase."""
from __future__ import annotations

from pathlib import Path
import openpyxl

from scripts.ops.import_ula_xlsx_archive import (
    extract_units_from_disposisi,
    map_xlsx_row,
    parse_xlsx_rows,
)


def test_map_xlsx_row_applies_targeted_fixes_and_unit_extraction():
    row = [
        "Gubernur Kalimantan Barat",
        "500.9/0428/DPPESDM",
        "30 Januari 20239 fEBRUARI 2023",
        "9 Februari 2023",
        "0293",
        "Peningkatan Penggunaan Produk Dalam Negeri pada angkutan uadara",
        "DJ, kasubbag TU SUPD III dan kabagkeu proses lebih lanjut (9/12023)",
        None,
        None,
    ]
    mapped = map_xlsx_row(row, now_iso="2026-12-16T06:00:00+00:00", tahun=2023)
    assert mapped is not None
    assert mapped["doc_id"] == "2023_xlsx:0293"
    assert mapped["tahun"] == 2023
    assert mapped["tgl_surat"] == "30 Januari 2023"
    assert mapped["hal"] == "Peningkatan Penggunaan Produk Dalam Negeri pada angkutan udara"
    assert mapped["kode_klasifikasi"] == "500.9"
    assert mapped["kategori_pengirim"] == "pemda_provinsi"
    assert mapped["diteruskan_kepada"] == [
        "Dir. Sinkronisasi Urusan Pemda III",
        "Kabag Keuangan",
    ]
    assert "Kabagkeu" in mapped["arahan_lanjut"][0]
    assert "(9/1/2023)" in mapped["arahan_lanjut"][0]


def test_map_xlsx_row_contextual_date_and_marves_fixes():
    row_jateng = [
        "Gubernur Jawa Tengah",
        "522/001",
        "22 Januari 2023",
        "30 Januari 2023",
        "0166",
        "Penetapan Kawasan Ekosistem Esensial",
        "DJ, Dir. SUPD I (30/1/2023)",
        None,
        None,
    ]
    m1 = map_xlsx_row(row_jateng, is_duplicate_agenda=True, now_iso="2026-12-16T06:00:00+00:00")
    assert m1 is not None
    assert m1["tgl_surat"] == "22 Desember 2022"
    assert m1["doc_id"].startswith("2023_xlsx:0166_")

    row_marves = [
        "Menteri Koordinator Bidang Marves RI",
        "B-10/MENKO/2023",
        "12 Januari 2023",
        "27 Januari 2023",
        "0174",
        "Percepatan Produk Usha Mikro, UMK dan Bangda Buatan Indonesia",
        "DJ, kasubbag TU SUPD III (19/1/20230",
        None,
        None,
    ]
    m2 = map_xlsx_row(row_marves, now_iso="2026-12-16T06:00:00+00:00")
    assert m2 is not None
    assert "Produk Usaha Mikro, UMK" in m2["hal"]
    assert "Bangga Buatan Indonesia" in m2["hal"]
    assert "(19/1/2023)" in m2["arahan_lanjut"][0]


def test_extract_units_from_disposisi_variants():
    units = extract_units_from_disposisi(
        "DJ, Sesditjen dan Dir. PEIPD serta Koord. pada bagian PUU proses lebih lanjut",
        "Kabag umum, kabagren",
    )
    assert units == [
        "Dir. Perenc, Evaluasi & Informasi Bangda",
        "Sekretaris Dirjen",
        "Kabag Umum",
        "Kabag Perencanaan",
        "Bagian PUU",
    ]


def test_parse_xlsx_rows_preserves_duplicate_agendas_with_unique_doc_ids(tmp_path: Path):
    xlsx_file = tmp_path / "sample.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Office_Address_List"
    ws.append([
        "surat dari",
        "nomor surat",
        "tanggal surat",
        "tanggal diterima",
        "nomor agenda",
        "isi surat",
        "disposisi dirjen",
        "disposisi sekjen, MDN",
        "tujuan surat",
    ])
    ws.append(["Bupati Tuban", "001/2023", "3 Januari 2022", "4 Januari 2023", "0219", "Perihal A", None, None, None])
    ws.append(["Pemprov. Jawa Timur", "002/2023", "25 Januari 2023", "2 Februari 2023", "0219", "Perihal B", None, None, None])
    ws.append(["Kementerian PP & Perlindungan Anak RI", "-", "8 Februari 2-023", "9 Februari 2023", None, "Perihal C", None, None, None])
    wb.save(xlsx_file)

    items = parse_xlsx_rows(xlsx_file, now_iso="2026-12-16T06:00:00+00:00")
    assert len(items) == 3
    doc_ids = {item["doc_id"] for item in items}
    assert len(doc_ids) == 3
    assert items[0]["tgl_surat"] == "3 Januari 2023"
    assert items[2]["surat_dari"] == "Kementerian PP dan Perlindungan Anak RI"
    assert items[2]["tgl_surat"] == "8 Februari 2023"
    assert items[2]["doc_id"].startswith("2023_xlsx:row_")


def test_resolve_unit_tujuan_candidates_and_postgrest_cs():
    from servers.ula.tools.supabase_client import (
        _format_postgrest_cs_array,
        _resolve_unit_tujuan_candidates,
    )

    assert _resolve_unit_tujuan_candidates("SUPD III") == ["Dir. Sinkronisasi Urusan Pemda III"]
    assert _resolve_unit_tujuan_candidates("Dir. PEIPD") == ["Dir. Perenc, Evaluasi & Informasi Bangda"]
    assert len(_resolve_unit_tujuan_candidates("SUPD")) == 4
    assert _format_postgrest_cs_array("Dir. Sinkronisasi Urusan Pemda III") == 'cs.{"Dir. Sinkronisasi Urusan Pemda III"}'

