import json

import pytest

import build_legal_registry as blr
import legal_catalog
import legal_registry as lr
import legal_specs

HKPD_REVOCATIONS = legal_specs.load_specs()["UU-1-2022"]["revocations"]

REGISTRY = {
    "laws": {"UU-23-2014": {"pasal": {"1": {"teks": "..."}, "285": {"teks": "..."}}}},
    "catalog": [{"law_id": "UU-6-2023", "judul": "Cipta Kerja"}],
    "constitutional": {"pasal": [str(i) for i in range(1, 38)] + ["18A", "18B"]},
}

UU23_PASAL = {key: {"teks": "..."} for key in ("1", "245", "279", "285", "288", "289", "290", "291", "296", "302", "324", "325")}

REGISTRY_LENGKAP = {
    "laws": {
        "UU-23-2014": {"pasal": UU23_PASAL},
        "UUD-1945": {"pasal": {key: {"teks": "..."} for key in ["1", "18A", "18B", "28D", "37"]}},
        "UU-1-2022": {
            "pasal": {"1": {"teks": "..."}, "189": {"teks": "..."}, "193": {"teks": "..."}},
            "revocations": {
                "affects": [{
                    "law_id": "UU-23-2014",
                    "lingkup": "pasal_tertentu",
                    "pasal": [
                        {"pasal": "1", "sebagian": True, "pasal_terdampak": ["1"],
                         "cakupan": "angka 30"},
                        {"pasal": "245", "sebagian": True, "pasal_terdampak": ["245"]},
                        {"pasal": "279", "sebagian": False, "pasal_terdampak": ["279"]},
                    ],
                    "pasal_terdampak": ["1", "245", "279"],
                }],
            },
        },
    },
    "catalog": [],
    "constitutional": {"pasal": ["1", "18A", "18B", "28D", "37"]},
}


def test_status_hukum_tiga_tingkat():
    assert lr.law_status(REGISTRY, "UU", "23", "2014")["status"] == "PASAL_LEVEL"
    assert lr.law_status(REGISTRY, "UU", "6", "2023")["status"] == "TERDAFTAR"
    assert lr.law_status(REGISTRY, "UU", "1", "2022")["status"] == "TIDAK_TERDAFTAR"


def test_pasal_status():
    assert lr.pasal_status(REGISTRY, "UU-23-2014", "285") == "ADA"
    assert lr.pasal_status(REGISTRY, "UU-23-2014", "999") == "TIDAK_ADA"
    assert lr.pasal_status(REGISTRY, "UU-6-2023", "1") == "TIDAK_CAKUP"


def test_check_text_pasal_tidak_ada_ditandai_error():
    findings = lr.check_text(REGISTRY, "Sesuai UU No. 23 Tahun 2014 Pasal 999.")
    assert any(f["severity"] == "ERROR" and "999" in f["message"] for f in findings)


def test_check_text_hukum_tak_terdaftar_hanya_warning():
    findings = lr.check_text(REGISTRY, "Mengacu UU No. 1 Tahun 2022 tentang HKPD.")
    assert any(f["severity"] == "WARNING" and "1 Tahun 2022" in f["message"] for f in findings)
    assert not any(f["severity"] == "ERROR" for f in findings)


def test_check_text_uud_pasal_di_luar_whitelist():
    findings = lr.check_text(REGISTRY, "Pasal 184 UUD 1945 tidak dikenal.")
    assert any(f["severity"] == "ERROR" and "184" in f["message"] for f in findings)
    assert not lr.check_text(REGISTRY, "Pasal 18B UUD 1945")


def test_parse_uu23_membaca_bab_dan_pasal(tmp_path):
    md = tmp_path / "uu23.md"
    md.write_text(
        "# UU 23/2014\n\n## BAB I\nKETENTUAN UMUM\n\n#### Pasal 1\nIsi pasal satu.\n\n"
        "#### Pasal 2\nIsi pasal dua.\n\n## BAB II\nPEMBAGIAN\n\n#### Pasal 3\nIsi pasal tiga.\n",
        encoding="utf-8",
    )
    hasil = blr.parse_uu23(md)
    assert hasil["pasal_count"] == 3
    assert hasil["pasal"]["1"]["bab"] == "I"
    assert hasil["pasal"]["3"]["bab_judul"] == "PEMBAGIAN"
    assert "Isi pasal dua." in hasil["pasal"]["2"]["teks"]


def test_heading_number_varian_ocr():
    assert blr.heading_number("Pasa1 10")[0] == "10"
    assert blr.heading_number("Pasal 2 1")[0] == "21"
    assert blr.heading_number("PasaL 27")[0] == "27"
    assert blr.heading_number("pasal 52")[0] == "52"
    assert blr.heading_number("Pasal T2")[0] == "72"
    assert blr.heading_number("Pasal L77")[0] == "177"
    assert blr.heading_number("Pasal 9...")[0] == "9"
    assert blr.heading_number("Pasal 7B")[0] == "7B"
    assert blr.heading_number("Pasal 28I")[0] == "28I"
    assert blr.heading_number("Pasal I")[0] == "1"
    assert blr.heading_number("Pasal III")[0] == "3"
    assert blr.heading_number("Pasal 50 huruf b adalah penggunaan Tenaga Listrik") is None


def test_parse_law_markdown_menghormati_batas_penjelasan(tmp_path):
    md = tmp_path / "hukum.md"
    md.write_text(
        "---\nlaw_id: UJI\n---\n\n<!-- halaman 1 -->\nPasal 1\nIsi satu.\n"
        "Pasa1 2\nIsi dua.\nPasal 3\nIsi tiga.\n\nPENJELASAN\n\nPasal 1\nBukan batang tubuh.\n",
        encoding="utf-8",
    )
    hasil = blr.parse_law_markdown(md, law_id="UJI", jenis="UU", nomor="9", tahun="2020", judul="Uji")
    assert hasil["pasal_count"] == 3
    assert hasil["parse_audit"]["missing_numeric"] == []
    assert hasil["parse_audit"]["heading_ocr_variants"][0]["terdeteksi"] == "2"
    assert "Bukan batang tubuh" not in hasil["pasal"]["1"]["teks"]


REVOCATION_TEXT = """(1) Pada saat Undang-Undang ini mulai berlaku:
a. Undang-Undang Nomor 33 Tahun 2004 tentang Perimbangan Keuangan;
b. Undang-Undang Nomor 28 Tahun 2009 tentang Pajak Daerah;
c. Pasal L angka 30, Pasal 1 angka 38, Pasal 1 angka 47 sampai dengan angka 49,
Pasal 245 sepanjang terkait dengan Pajak Daerah dan Retribusi Daerah, Pasal 279,
Pasal 285 ayat (2) huruf a angka 1 sampai dengan angka 4, Pasal 288 sampai dengan Pasal 291,
Pasal 296, Pasal 302, Pasal 324, dan Pasal 325 Undang-Undang Nomor 23 Tahun 2014
tentang Pemerintahan Daerah; dan
d. Pasal 114 dan Pasal 176 angka 4 ayat (4) dalam Pasal 252 dan angka 7
Undang-Undang Nomor 11 Tahun 2020 tentang Cipta Kerja,
dicabut dan dinyatakan tidak berlaku."""


def test_parse_revocations_hkpd_mengenali_seluruh_pasal():
    hasil = blr.parse_revocations({"pasal": {"189": {"teks": REVOCATION_TEXT}}}, HKPD_REVOCATIONS)
    expected = HKPD_REVOCATIONS["article_targets"][0]["expected_pasal"]
    assert hasil["pasal_uu23_terdampak"] == sorted(expected, key=int)
    assert hasil["pasal_terdampak"]["UU-11-2020"] == ["114", "176"]
    law_ids = {affect["law_id"] for affect in hasil["affects"]}
    assert {"UU-33-2004", "UU-28-2009", "UU-23-2014", "UU-11-2020"} == law_ids
    assert hasil["kutipan_verbatim"] == REVOCATION_TEXT


def test_parse_revocations_menolak_teks_tanpa_frasa_pencabutan():
    with pytest.raises(ValueError):
        blr.parse_revocations({"pasal": {"189": {"teks": "Tidak memuat klausa pencabutan."}}}, HKPD_REVOCATIONS)


def test_parse_revocations_generik_tanpa_nomor_uu_hardcode():
    teks = (
        "(1) Pada saat Undang-Undang ini mulai berlaku:\n"
        "a. Undang-Undang Nomor 77 Tahun 2011 tentang Uji;\n"
        "b. Pasal 5, Pasal 9 Undang-Undang Nomor 88 Tahun 2012 tentang Uji Lain,\n"
        "dicabut dan dinyatakan tidak berlaku."
    )
    config = {
        "source_pasal": "3",
        "ayat": "2",
        "phrase": "dicabut dan dinyatakan tidak berlaku",
        "whole_laws": [{"nomor": "77", "tahun": "2011"}],
        "article_targets": [{
            "law_id": "UU-88-2012",
            "marker": "b.",
            "nomor": "88",
            "tahun": "2012",
            "expected_pasal": ["5", "9"],
        }],
    }
    hasil = blr.parse_revocations({"pasal": {"3": {"teks": teks}}}, config)
    assert hasil["pasal"] == "3"
    assert hasil["affects"][0]["law_id"] == "UU-77-2011"
    assert hasil["pasal_terdampak"]["UU-88-2012"] == ["5", "9"]
    assert "pasal_uu23_terdampak" not in hasil


def test_check_text_hkpd_pasal_level_tanpa_warning():
    findings = lr.check_text(REGISTRY_LENGKAP, "Mengacu UU No. 1 Tahun 2022 tentang HKPD.")
    assert not findings


def test_check_text_hkpd_pasal_tidak_ada_ditandai_error():
    findings = lr.check_text(REGISTRY_LENGKAP, "UU No. 1 Tahun 2022 Pasal 245 mengatur.")
    assert any(item["severity"] == "ERROR" and "245" in item["message"] for item in findings)


def test_check_text_multi_uu_tidak_salah_atribusi():
    teks = ("Dengan ditetapkannya UU No. 1 Tahun 2022, ketentuan Pasal 1 angka 30, "
            "Pasal 245, dan Pasal 325 Undang-Undang Nomor 23 Tahun 2014 dicabut.")
    assert not lr.check_text(REGISTRY_LENGKAP, teks)


def test_law_relations_membaca_indeks_dua_arah():
    registry = {"relations": {"by_law": {
        "UU-23-2014": {"revoked_by": [{"from": "UU-1-2022"}], "amended_by": [{"from": "UU-9-2015"}]},
    }}}
    assert lr.law_relations(registry, "UU-23-2014")["revoked_by"][0]["from"] == "UU-1-2022"
    assert lr.law_relations(registry, "UU-23-2014")["amended_by"][0]["from"] == "UU-9-2015"
    assert lr.law_relations(registry, "UU-9-2015") == {}


def test_constitutional_status_memakai_pasal_uud_registry():
    assert lr.constitutional_status(REGISTRY_LENGKAP, "28D") == "ADA"
    assert lr.constitutional_status(REGISTRY_LENGKAP, "184") == "TIDAK_ADA"


def test_revocation_status_tiga_keadaan():
    assert lr.revocation_status(REGISTRY_LENGKAP, "UU-23-2014", "279") == "DICABUT"
    assert lr.revocation_status(REGISTRY_LENGKAP, "UU-23-2014", "245") == "SEBAGIAN"
    assert lr.revocation_status(REGISTRY_LENGKAP, "UU-23-2014", "285") == "TIDAK_DICABUT"
    assert lr.revocation_status(REGISTRY_LENGKAP, "UU-1-2022", "1") == "TIDAK_DICABUT"


def test_revocation_scope_menghormati_angka():
    assert lr.revocation_status(REGISTRY_LENGKAP, "UU-23-2014", "1", angka="30") == "SEBAGIAN"
    assert lr.revocation_status(REGISTRY_LENGKAP, "UU-23-2014", "1", angka="8") == "TIDAK_DICABUT"
    assert lr.revocation_status(REGISTRY_LENGKAP, "UU-23-2014", "1") == "SEBAGIAN"


PERPRES_REGISTRY = {
    "laws": {"PERPRES-141-2024": {"pasal": {"1": {"teks": "..."}, "55": {"teks": "..."}}}},
    "catalog": [{"law_id": "PERPPU-2-2022", "judul": "Cipta Kerja"}],
    "constitutional": {"pasal": []},
}


def test_check_text_pasal_di_luar_perpres_ditandai_error():
    findings = lr.check_text(PERPRES_REGISTRY, "Berdasarkan Pasal 68 Perpres No. 141 Tahun 2024.")
    assert any(item["severity"] == "ERROR" and "68" in item["message"] for item in findings)


def test_perppu_dikenali_dan_terdaftar_di_katalog():
    teks = "Peraturan Pemerintah Pengganti Undang-Undang Nomor 2 Tahun 2022 tentang Cipta Kerja."
    assert not lr.check_text(PERPRES_REGISTRY, teks)


def test_law_id_jenis_perpres_uppercase():
    assert lr.law_id("Perpres", "141", "2024") == "PERPRES-141-2024"
    assert lr.law_id("Perppu", "2", "2022") == "PERPPU-2-2022"


def test_parse_law_markdown_pola_romawi_mengabaikan_pasal_kutipan(tmp_path):
    md = tmp_path / "uu.md"
    md.write_text(
        "Pasal I\nKetentuan Pasal 9 diubah sehingga berbunyi:\n\nPasal 9\n(1) Isi kutipan.\n\n"
        "Pasal II\nUndang-Undang ini mulai berlaku.\n\nPENJELASAN\nPasal I\nUraian penjelasan.\n",
        encoding="utf-8",
    )
    hasil = blr.parse_law_markdown(
        md, law_id="UU-9-2020", jenis="UU", nomor="9", tahun="2020", judul="Uji",
        heading_pattern=r"^(?:pasal)\s+([IVXLC]+)\s*$", stop_markers=["PENJELASAN"],
    )
    assert hasil["pasal_count"] == 2
    assert set(hasil["pasal"]) == {"1", "2"}
    assert "Pasal 9" in hasil["pasal"]["1"]["teks"]
    assert "mulai berlaku" in hasil["pasal"]["2"]["teks"]
    assert "Uraian penjelasan" not in hasil["pasal"]["1"]["teks"]


def test_parse_catalog_mengambil_nomor_dari_url(tmp_path):
    state = tmp_path / "state.json"
    state.write_text(
        json.dumps({
            "history": [{"id": "337869", "title": "Penyesuaian Pidana", "year": 2026}],
            "processed_urls": ["https://peraturan.bpk.go.id/Details/337869/uu-no-1-tahun-2026"],
        }),
        encoding="utf-8",
    )
    catalog = legal_catalog.parse_catalog(state, tmp_path)
    assert catalog[0]["law_id"] == "UU-1-2026"
    assert catalog[0]["nomor"] == "1"
    assert catalog[0]["tahun"] == "2026"