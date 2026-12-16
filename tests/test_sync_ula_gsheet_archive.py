"""Unit test untuk parser dan mapper sinkronisasi Google Sheet ULA 2026 ke Supabase."""
from __future__ import annotations

from scripts.cron.sync_ula_gsheet_archive import map_gsheet_row, parse_csv_rows


def test_map_gsheet_row_normalizes_drive_and_disposisi():
    row = {
        "Agenda ULA": "0003/L",
        "Surat Dari": "Kemenko bidang perekonomian ",
        "Nomor Surat": "INV.01.02/1/D.V.M.EKON/01/2026",
        "Tgl Surat Masuk": "05/01/2026",
        "Tgl Diterima ULA": "06/01/2026",
        "Perihal": "penyampaian risalah rapat borobudur",
        "Arahan Menteri": "null",
        "Arahan Sekjen": "",
        "Diteruskan Kepada (DJ/TU Pim)": "Dir SUPD III, Kabag Umum",
        "Arahan (DJ/TU Pim)": "Proses lebih lanjut, Teliti/cermati",
        "Unggahan (DJ/TU Pim)": "https://drive.google.com/open?id=1oDjHM2Z9FPo-oqHESrl5zzbRpmsZLBBH",
        "Status Disposisi": "Dispo DJ/TU Pim",
    }
    mapped = map_gsheet_row(row, now_iso="2026-12-14T08:00:00+00:00")
    assert mapped["doc_id"] == "2026_gsheet:0003/L"
    assert mapped["tahun"] == 2026
    assert mapped["stream"] == "dirjen"
    assert mapped["file_name"] == "0003_L - Agenda ULABangda.pdf"
    assert mapped["kategori_pengirim"] == "kementerian_lembaga"
    assert mapped["gdrive_file_id"] == "1oDjHM2Z9FPo-oqHESrl5zzbRpmsZLBBH"
    assert mapped["gdrive_url"] == "https://drive.google.com/file/d/1oDjHM2Z9FPo-oqHESrl5zzbRpmsZLBBH/view"
    assert mapped["diteruskan_kepada"] == ["Dir. Sinkronisasi Urusan Pemda III", "Kabag Umum"]
    assert mapped["sifat_pekerjaan"] == "administratif"
    assert "Proses lebih lanjut" in mapped["arahan_lanjut"]
    assert mapped["catatan_tulisan_tangan"] == "Status: Dispo DJ/TU Pim"


def test_parse_csv_rows_dedup_and_fallback_id():
    csv_text = (
        "Agenda ULA,Surat Dari,Nomor Surat,Tgl Surat Masuk,Tgl Diterima ULA,Perihal,"
        "Arahan Menteri,Arahan Sekjen,Tgl Disposisi DJ/TU Pim,Diteruskan Kepada (DJ/TU Pim),"
        "Arahan (DJ/TU Pim),Catatan (DJ/TU Pim),Unggahan (DJ/TU Pim),No Agenda Ses,"
        "Tgl Disposisi Ses,Diteruskan kepada (Ses),Arahan Ses,Catatan (Ses),Unggahan (Ses),Status Disposisi\n"
        "0003/L,Instansi A,01/2026,05/01/2026,06/01/2026,Perihal Lama,,,,,,,,,,,,,,,\n"
        "0003/L,Instansi A,01/2026,05/01/2026,06/01/2026,Perihal Baru,,,,,,,,,,,,,,,\n"
        ",Instansi B,02/2026,05/01/2026,06/01/2026,Tanpa Agenda,,,,,,,,,,,,,,,\n"
    )
    items = parse_csv_rows(csv_text, now_iso="2026-12-14T08:00:00+00:00")
    assert len(items) == 2
    by_id = {x["doc_id"]: x for x in items}
    assert by_id["2026_gsheet:0003/L"]["hal"] == "Perihal Baru"
    fallback_ids = [k for k in by_id if k.startswith("2026_gsheet:row_")]
    assert len(fallback_ids) == 1


def test_map_gsheet_row_2025_eksport_variant():
    row = {
        "Agenda ULA": "0002/L",
        "Surat Dari": "Kementerian PPn/Bappenas",
        "Nomor Surat": "25702/D.2/PP.03.01/12/2024",
        "Tgl Surat Masuk": "23/12/2024",
        "Tgl Diterima ULA": "02/01/2025",
        "Perihal": "permohonan persetujuan RPerpres percepatan pembangunan papua",
        "Arahan Menteri": "null",
        "Arahan Sekjen": "proses lebih lanjut",
        "Status Mailmerge": "Selesai",
        "Diteruskan Kepada (DJ/TU Pim)": "Sekretaris Dirjen",
        "Unggahan (DJ/TU Pim)": "https://drive.google.com/open?id=1JsPu1VG5aH2ZH3GsfCLgslke7cfPY7UA",
        "Diteruskan kepada (Dispo Ses)": "Substansi PUU",
        "No Agenda Ses": "0001/SET/L/2024",
    }
    mapped = map_gsheet_row(row, now_iso="2026-12-14T08:30:00+00:00", tahun=2025)
    assert mapped["doc_id"] == "2025_gsheet:0002/L"
    assert mapped["tahun"] == 2025
    assert mapped["jenis_halaman_1"] == "gsheet_agenda_2025"
    assert mapped["stream"] == "dirjen"
    assert mapped["diteruskan_kepada"] == ["Sekretaris Dirjen", "Bagian PUU"]
    assert mapped["gdrive_file_id"] == "1JsPu1VG5aH2ZH3GsfCLgslke7cfPY7UA"


def test_normalize_units_peipd_and_kasubbag_variants():
    row = {
        "Agenda ULA": "0999/L",
        "Surat Dari": "Pemprov Bali",
        "Perihal": "Evaluasi Ranperda",
        "Diteruskan Kepada (DJ/TU Pim)": "Dir PEIPD, Kasubbag TU SUPD III, Kasubbag TU Dit.SUPD II, bagian umum",
    }
    mapped = map_gsheet_row(row, now_iso="2026-12-14T08:30:00+00:00", tahun=2025)
    assert mapped["diteruskan_kepada"] == [
        "Dir. Perenc, Evaluasi & Informasi Bangda",
        "Dir. Sinkronisasi Urusan Pemda III",
        "Dir. Sinkronisasi Urusan Pemda II",
        "Kabag Umum",
    ]

