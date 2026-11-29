"""Tes drift & kelengkapan taksonomi SKP (manifest -> DAFTAR_TUGAS kanonik).

Taksonomi tidak boleh mengubah teks opsi dropdown: teks kanonik dipakai apa adanya
oleh ``core.skp.choose_option`` saat injeksi. Tes ini menggagalkan build bila
manifest dan dropdown bercabang.
"""

import ast
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST = REPO_ROOT / "config" / "sikerja" / "taksonomi-skp.json"
PROCESSOR = REPO_ROOT / "workspace" / "sikerja_kemendagri" / "groq_logbook_processor.py"


def daftar_tugas() -> list[str]:
    """Ambil DAFTAR_TUGAS lewat AST (tanpa mengimpor modul Groq)."""

    pohon = ast.parse(PROCESSOR.read_text(encoding="utf-8"))
    for simpul in pohon.body:
        if isinstance(simpul, ast.Assign):
            for target in simpul.targets:
                if getattr(target, "id", "") == "DAFTAR_TUGAS":
                    return [str(item) for item in ast.literal_eval(simpul.value)]
    raise AssertionError("DAFTAR_TUGAS tidak ditemukan")


def manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_manifest_ada_dan_valid():
    assert MANIFEST.is_file(), f"manifest hilang: {MANIFEST}"
    isi = manifest()
    for kunci in ("versi", "disetujui", "aturan", "pemetaan_default", "opsi"):
        assert kunci in isi, f"kunci wajib hilang: {kunci}"


def test_teks_kanonik_identik_dengan_dropdown():
    kanonik = daftar_tugas()
    opsi = {item["no"]: item["teks_kanonik"] for item in manifest()["opsi"]}
    assert sorted(opsi) == list(range(1, 9)), "nomor opsi harus 1..8 tepat sekali"
    for nomor, teks in opsi.items():
        assert teks == kanonik[nomor - 1], (
            f"opsi {nomor} menyimpang dari DAFTAR_TUGAS:\n  manifest: {teks!r}\n  dropdown: {kanonik[nomor - 1]!r}"
        )


def test_pemetaan_default_menunjuk_opsi_sah():
    isi = manifest()
    nomor_sah = {item["no"] for item in isi["opsi"]}
    for jenis, nomor in isi["pemetaan_default"].items():
        assert nomor in nomor_sah, f"jenis {jenis!r} menunjuk opsi tak dikenal: {nomor}"


def test_override_menunjuk_opsi_sah():
    isi = manifest()
    nomor_sah = {item["no"] for item in isi["opsi"]}
    for aturan in isi["override"]:
        assert aturan["opsi"] in nomor_sah, f"override {aturan['nama']!r} menunjuk opsi {aturan['opsi']}"
        assert aturan.get("syarat"), f"override {aturan['nama']!r} tanpa syarat"


def test_opini_wajib_bukti_tidak_tumpang_tindih_dengan_default():
    isi = manifest()
    wajib_bukti = set(isi["aturan"]["opsi_wajib_bukti"])
    default = set(isi["pemetaan_default"].values())
    assert not (wajib_bukti & default), (
        "opsi wajib bukti tidak boleh menjadi default: " + str(sorted(wajib_bukti & default))
    )


def test_blok_kerja_berakhir_jam_kantor():
    isi = manifest()
    aturan = isi["aturan"]
    assert aturan["maks_baris_per_hari"] == 2
    blok = aturan["blok_kerja"]
    assert [b["nama"] for b in blok] == ["PAGI", "SIANG"]
    assert blok[-1]["selesai"] == aturan["batas_akhir_jam_kerja"] == "16:00"


def test_setiap_opsi_punya_kategori_dan_cakupan():
    for item in manifest()["opsi"]:
        assert item.get("kategori"), f"opsi {item['no']} tanpa kategori"
        assert item.get("cakupan"), f"opsi {item['no']} tanpa cakupan"
        assert item.get("jenis_naskah") is not None, f"opsi {item['no']} tanpa jenis_naskah"
