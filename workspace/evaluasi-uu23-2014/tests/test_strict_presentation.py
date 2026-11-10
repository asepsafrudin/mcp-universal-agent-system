"""TASK-238: kontrak peta presentasi strict dan renderer I/II + K1–K4."""

import importlib.util
import re
from collections import Counter
from pathlib import Path

import pytest

BASE = Path("/home/aseps/MCP")
GEN = BASE / "workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py"

SECTIONS = {
    "I_REDLINE_BATANG": 157,
    "II_REDLINE_LAMPIRAN": 231,
    "K1_KAJIAN_EKSPLISIT": 75,
    "K2_KAJIAN_PERMASALAHAN": 116,
    "K3_HARMONISASI_KLARIFIKASI": 99,
    "K4_STATUS_TINDAK_LANJUT": 91,
}
BAGIAN_I = {"I_REDLINE_BATANG", "II_REDLINE_LAMPIRAN"}


@pytest.fixture(scope="module")
def gen():
    spec = importlib.util.spec_from_file_location("gen_strict_238", GEN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def rows(gen):
    return gen.load_strict_map()


@pytest.fixture(scope="module")
def records(gen):
    return gen.load_atomik()


@pytest.fixture(scope="module")
def rendered(gen, rows, records):
    pasal_map, _ = gen.load_naskah_asli()
    bidang_map, canon_norm, sub2kode = gen.load_lampiran_baseline()
    meta_map = gen.load_metadata()
    return gen.render_strict(records, pasal_map, bidang_map, canon_norm, sub2kode,
                             meta_map, rows)


def test_kontrak_769_id_unik(gen, rows, records):
    summary = gen.validate_strict(rows, records)
    assert summary["total"] == 769
    assert summary["unique"] == 769
    assert summary["sections"] == SECTIONS
    assert len({r["id_usulan"] for r in rows}) == len(rows)


def test_setiap_record_punya_presentasi_alasan_lokus(rows):
    for row in rows:
        assert row["presentasi"] == row["section"] in SECTIONS
        assert str(row["alasan"]).strip()
        assert str(row["lokus"]).strip()


def test_master_aktif_tercakup_penuh(rows, records):
    active = {r["id_usulan"] for r in records}
    mapped = {r["id_usulan"] for r in rows}
    assert mapped - active == set()
    assert active - mapped == set()


def test_tidak_ada_record_ganda(rows):
    counts = Counter(r["id_usulan"] for r in rows)
    assert set(counts.values()) == {1}


def test_i_ii_hanya_teks_normatif(gen, rows, records):
    by_id = {r["id_usulan"]: r for r in records}
    for row in rows:
        if row["section"] not in BAGIAN_I:
            continue
        teks = row.get("teks_bersih") or by_id[row["id_usulan"]].get("usulan_norma_baru")
        assert gen.norm_plain(teks), row["id_usulan"]
        assert "*Rekomendasi:*" not in str(teks), row["id_usulan"]


def test_render_rekonsiliasi_769(rendered):
    doc, stats = rendered
    text = "\n".join(doc)
    assert stats["total"] == 769
    assert sum(stats["sections"].values()) == 769
    assert stats["sections"] == SECTIONS
    assert text.count("ID: SARM-") == 769
    assert "*Rekomendasi:*" not in text
    assert "dipindah" in text


def test_kutipan_dipadatkan_bisa_diekspand(rendered):
    doc, _ = rendered
    text = "\n".join(doc)
    assert '<details class="kutipan">' in text
    assert "kutipan-full" in text
    assert "klik untuk membuka" in text


def test_rujukan_internal_tertaut(rendered):
    doc, _ = rendered
    text = "\n".join(doc)
    assert 'class="ref-internal"' in text
    assert "id='i-SARM-DAERAH-08-026'" in text
    assert "href=\"#i-SARM-DAERAH-08-003\"" in text


def test_k3_judul_dan_komposisi(rendered):
    doc, _ = rendered
    text = "\n".join(doc)
    assert "BAGIAN K3 — HARMONISASI HUKUM & SINKRONISASI REGULASI (UJI MATERI MK & PERATURAN PERUNDANG-UNDANGAN)" in text
    assert "id='bagian-k3-harmonisasi-klarifikasi'" in text
    assert "78 harmonisasi" in text and "74 regulasi" in text and "4 putusan MK" in text


def test_k4_matriks_5_kolom(rendered):
    doc, _ = rendered
    text = "\n".join(doc)
    assert "BAGIAN K4 — STATUS REKOMENDASI & TINDAK LANJUT REGULASI" in text
    assert "id='bagian-k4-status-tindak-lanjut'" in text
    assert "tetap dipertahankan" in text
    assert text.count('<p class="lokus-head">') == 0
    sec = text.split("BAGIAN K4")[1]
    assert sec.count('<table class="k1-table kajian-table">') == 8
    assert sec.count('<tr id="k4-') == 91
    assert sec.count('<td class="k1-c') == 91 * 5
    for gl in ("a", "b", "c", "d"):
        assert f"id='k4-kelompok-{gl}-bt'" in sec
        assert f"id='k4-kelompok-{gl}-lampiran'" in sec
    for label in ("No", "Lokus Usulan", "Naskah Asli Eksisting UU 23/2014",
                  "Tindak Lanjut &amp; Substansi", "Pengusul &amp; Sumber Verifikasi"):
        assert f'<th scope="col">{label}</th>' in sec, label
    assert sec.count("teks pasal lengkap") == 12
    assert sec.count("BAB ini memuat") == 22
    assert "KELOMPOK A" in sec and "KELOMPOK B" in sec and "KELOMPOK C" in sec and "KELOMPOK D" in sec
    for tbl in re.findall(r'<table class="k1-table kajian-table">.*?</table>', sec, re.S):
        assert "**" not in tbl and "«" not in tbl


def test_k2_matriks_5_kolom(rendered):
    doc, _ = rendered
    text = "\n".join(doc)
    assert "BAGIAN K2 — INVENTARISASI MASALAH YURIDIS & EVALUASI EMPIRIS (BATANG TUBUH & LAMPIRAN)" in text
    assert "94 butir Batang Tubuh" in text and "22 butir Urusan Konkuren Lampiran" in text
    assert "id='bagian-k2-kajian-permasalahan'" in text
    sec = text.split("BAGIAN K2")[1].split("BAGIAN K3")[0]
    assert sec.count('<table class="k1-table kajian-table">') == 8
    assert sec.count('<tr id="k2-') == 116
    assert sec.count('<td class="k1-c') == 116 * 5
    for label in ("No", "Lokus Usulan", "Naskah Asli Eksisting UU 23/2014",
                  "Kajian Permasalahan", "Pengusul &amp; Sumber Verifikasi"):
        assert f'<th scope="col">{label}</th>' in sec, label
    assert sec.count("teks pasal lengkap") == 47
    assert sec.count("BAB ini memuat") == 46
    assert sec.count("lokus lampiran") == 3
    assert sec.count("TANPA LOKUS") == 0
    assert "KELOMPOK A" in sec
    assert "KELOMPOK B" in sec
    for tbl in re.findall(r'<table class="k1-table kajian-table">.*?</table>', sec, re.S):
        assert "**" not in tbl and "«" not in tbl


def test_k3_matriks_5_kolom(rendered):
    doc, _ = rendered
    text = "\n".join(doc)
    sec = text.split("BAGIAN K3")[1].split("BAGIAN K4")[0]
    assert sec.count('<table class="k1-table kajian-table">') == 16
    assert sec.count('<tr id="k3-') == 99
    assert sec.count('<td class="k1-c') == 99 * 5
    for label in ("No", "Lokus Usulan", "Naskah Asli Eksisting UU 23/2014",
                  "Harmonisasi &amp; Klarifikasi", "Pengusul &amp; Sumber Verifikasi"):
        assert f'<th scope="col">{label}</th>' in sec, label
    assert sec.count("teks pasal lengkap") == 60
    assert sec.count("BAB ini memuat") == 12
    assert sec.count("bidang tidak terpetakan di baseline") == 3
    assert sec.count("TANPA LOKUS") == 12
    assert sec.count('<details class="k1-asli">') == 7
    assert "KELOMPOK A" in sec and "KELOMPOK B" in sec and "KELOMPOK C" in sec and "KELOMPOK D" in sec
    for tbl in re.findall(r'<table class="k1-table kajian-table">.*?</table>', sec, re.S):
        assert "**" not in tbl and "«" not in tbl


def test_residual_cue_rekomendasi_tercatat(rendered):
    _, stats = rendered
    assert stats["kualitas"]["i_ii_cue_rekomendasi"] == 9
    assert len(stats["kualitas"]["ids"]) == 9


def test_k1_matriks_5_kolom(rendered):
    doc, _ = rendered
    text = "\n".join(doc)
    assert "BAGIAN K1 — KAJIAN NARATIF & PERTIMBANGAN AKADEMIK (LAMPIRAN URUSAN)" in text
    assert "73 bidang urusan Lampiran" in text
    assert "id='bagian-k1-kajian-eksplisit'" in text
    assert text.count('<table class="k1-table">') == 22  # Sub-tabel per bidang urusan + lintas
    assert text.count('<tr id="k1-') == 75
    for label in ("No", "Lokus Usulan", "Naskah Asli Eksisting UU 23/2014",
                  "Pertimbangan Pengusul", "Pengusul &amp; Sumber Verifikasi"):
        assert f'<th scope="col">{label}</th>' in text, label
    assert "Data Kajian Lain" not in text
    assert '<span class="k1-badge">KAJIAN · non-normatif</span>' in text
    assert "Navigasi Cepat Kajian Urusan" in text
    assert "KLASTER 1: URUSAN PEMERINTAHAN WAJIB PELAYANAN DASAR" in text


def test_k1_lokus_status_kandidat(gen, rows, records):
    by_id = {r["id_usulan"]: r for r in records}
    bidang_map, canon_norm, _ = gen.load_lampiran_baseline()
    k1 = [r for r in rows if r["section"] == "K1_KAJIAN_EKSPLISIT"]
    status = {r["id_usulan"]: gen.k1_lokus(by_id[r["id_usulan"]], canon_norm, bidang_map)
              for r in k1}
    counts = Counter(v["status"] for v in status.values())
    assert counts == Counter({"INFERENSI-BIDANG": 73, "EKSPLISIT-PASAL": 1, "TANPA-LOKUS": 1})
    assert status["SARM-DAERAH-06-059"]["status"] == "TANPA-LOKUS"
    assert status["SARM-KL-26-003"]["pasal"] == ["11", "12", "24"]
    assert status["SARM-KL-26-003"]["kode"] == "Z"


def test_k1_eksisting_tanpa_pemotongan(rendered):
    doc, _ = rendered
    text = "\n".join(doc)
    sec = text.split("BAGIAN K1")[1].split("BAGIAN K2")[0]
    assert "Tingkat target:" not in sec
    assert sec.count("bidang tidak terpetakan di baseline") == 1
    assert "belum diatur" in sec
    assert "kutipan dipadatkan" not in sec
    assert "<b>Dasar hukum:</b>" not in sec
    assert '<span class="k1-more">' not in sec
    assert sec.count('<details class="k1-asli">') == 14
    assert sec.count('<span class="k1-tipe">') == 0
    assert sec.count('class="k1-tipe"') == 75
    assert "Kolom tambahan" not in sec
    table = sec.split('<table class="k1-table">')[1]
    assert "**" not in table


def test_clean_pii_text_buang_nip(gen):
    assert gen.clean_pii_text("dr. X, M.Kes (Pembina, NIP. 19681231 199603 1 005)") == \
        "dr. X, M.Kes (Pembina)"
    assert gen.clean_pii_text("Nama (NIP: 196812311996031005)") == "Nama"
    assert gen.clean_pii_text("Nama Tanpa NIP") == "Nama Tanpa NIP"


def test_k1_tanpa_placeholder_pii(rendered):
    doc, _ = rendered
    sec = "\n".join(doc).split("BAGIAN K1")[1].split("BAGIAN K2")[0]
    table = sec.split('<table class="k1-table">')[1]
    assert "«" not in table
    assert "NIP." not in table


def test_k1_eksisting_target_first(gen, records):
    by_id = {r["id_usulan"]: r for r in records}
    bidang_map, canon_norm, _ = gen.load_lampiran_baseline()

    kosong = by_id["SARM-DAERAH-02-074"]
    cell = gen.k1_eksisting_cell(gen.k1_lokus(kosong, canon_norm, bidang_map), kosong, bidang_map)
    assert cell.count('<div class="k1-tier') == 0
    assert cell.count("Kabupaten/Kota belum diatur") == 5
    assert "<details" not in cell

    berisi = by_id["SARM-DAERAH-02-082"]
    cell = gen.k1_eksisting_cell(gen.k1_lokus(berisi, canon_norm, bidang_map), berisi, bidang_map)
    assert 'k1-tier-n">Provinsi' in cell
    assert 'k1-tier-n">Pusat' not in cell
    assert 'k1-tier-n">Kabupaten/Kota' not in cell
    assert cell.count("<details") == cell.count("butir lengkap") > 0


def test_peta_klaster_32_urusan_dan_xbanner(rendered):
    doc, stats = rendered
    text = "\n".join(doc)
    um = stats.get("urusan_matrix")
    assert um is not None, "stats['urusan_matrix'] wajib tersedia"
    assert sum(v["II"] for v in um.values()) == 231
    assert sum(v["K1"] for v in um.values()) == 75
    assert sum(v["K2"] for v in um.values()) == 22
    assert sum(v["K3"] for v in um.values()) == 21
    assert sum(v["K4"] for v in um.values()) == 48
    assert sum(v["total"] for v in um.values()) == 397

    # Huruf H (PPPA) dan Huruf I (Pangan) memiliki 0 di Bagian II tapi aktif di K1-K4
    assert um["H"]["II"] == 0 and um["H"]["total"] == 4
    assert um["I"]["II"] == 0 and um["I"]["total"] == 5
    assert "*Status: Nihil usulan perubahan (ketentuan naskah asli tetap dipertahankan).*" not in text

    # Tabel Peta 32 Urusan & Cross-Link Banner ter-render
    assert '<div class="urusan-matrix-panel" id="peta-klaster-urusan">' in text
    assert '<table class="urusan-matrix-table">' in text
    assert text.count('class="urusan-xbanner"') == 32
    assert 'data-focus-urusan="A"' in text
    assert 'data-focus-urusan="FF"' in text
    # P1: Badge Sub-Urusan Kanonik pada Bagian II
    assert "Sub #1:" in text
    # P2: Rincian Batang Tubuh vs Lampiran Urusan pada Kelompok K4
    assert "9 Batang Tubuh · 34 Lampiran Urusan" in text
    assert "23 Batang Tubuh · 8 Lampiran Urusan" in text
    # P4: Tautan silang Pasal Batang Tubuh terkait Urusan Konkuren
    assert "data-related-urusan=" in text


def test_p5_kanonisasi_atribut_strict_presentasi(rows):
    assert all("urusan_kode" in r and r["urusan_kode"] for r in rows)
    bt_rows = [r for r in rows if r["urusan_kode"] == "BT"]
    lamp_rows = [r for r in rows if r["urusan_kode"] != "BT"]
    assert len(bt_rows) == 372
    assert len(lamp_rows) == 397
    assert sum(1 for r in bt_rows if r.get("related_urusan")) == 143
    assert sum(1 for r in lamp_rows if r.get("sub_urusan_kanonik")) == 234


def test_p5_modul_urusan_resolver_terpisah(gen):
    resolver_path = BASE / "workspace/korespondensi-server/scripts/urusan_resolver.py"
    assert resolver_path.exists()
    spec = importlib.util.spec_from_file_location("urusan_resolver_test", resolver_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    for sym in mod.__all__:
        assert hasattr(mod, sym), f"Simbol {sym} tidak ada di urusan_resolver"
        assert hasattr(gen, sym), f"Simbol {sym} tidak di-reexport di generator"
    assert len(mod.KLASTER_REGISTRY) == 3
    assert mod.canonical_urusan_index("A") == 0
    assert mod.canonical_urusan_index("FF") == 31
    assert mod.canonical_urusan_index("LINTAS") == 32




