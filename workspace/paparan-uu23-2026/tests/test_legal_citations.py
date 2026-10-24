import sys
from pathlib import Path

import common

SKILL_SCRIPTS = common.ROOT / ".commandcode" / "skills" / "legal-source-registry" / "scripts"
if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))

import legal_citations as lc
import legal_registry as lr
from validate_citations import apply_errata, context_for

REGISTRY = {
    "laws": {
        "UU-23-2014": {
            "jenis": "UU", "nomor": "23", "tahun": "2014",
            "pasal": {"1": {}, "236": {"teks": "(1) Isi satu.\n\n(2) Isi dua."},
                      "245": {}, "251": {}, "325": {}},
            "insertions": {"292A": {"oleh": "UU-6-2023", "sumber": "UU 6/2023 hlm 729"}},
            "revocations": {"affects": [{
                "law_id": "UU-23-2014", "lingkup": "pasal_tertentu",
                "pasal": [{"pasal": "245", "sebagian": True, "pasal_terdampak": ["245"]}],
                "pasal_terdampak": ["245"],
            }]},
        },
        "UU-12-2011": {
            "jenis": "UU", "nomor": "12", "tahun": "2011",
            "pasal": {"1": {}, "14": {}, "102": {}},
        },
        "UU-1-2022": {
            "jenis": "UU", "nomor": "1", "tahun": "2022",
            "pasal": {"1": {}, "189": {}},
        },
        "PERPRES-141-2024": {
            "jenis": "Perpres", "nomor": "141", "tahun": "2024",
            "pasal": {"1": {}, "55": {}},
        },
        "UUD-1945": {
            "jenis": "UUD", "nomor": "-", "tahun": "1945",
            "pasal": {"1": {}, "18A": {}, "18B": {}, "28D": {}},
        },
    },
    "catalog": [{"law_id": "PERPPU-2-2022", "judul": "Cipta Kerja"}],
    "constitutional": {"pasal": ["1", "18A", "18B", "28D"]},
    "relations": {
        "by_law": {
            "UU-23-2014": {
                "revoked_by": [{
                    "from": "UU-1-2022",
                    "pasal": ["245"],
                    "sumber": "UU-1-2022 Pasal 189 ayat (1)",
                }],
            },
        },
    },
}


def codes(text):
    return {finding["code"] for finding in lc.validate_text(REGISTRY, text)}


def test_perppu_tidak_dianggap_uu():
    text = "Peraturan Pemerintah Pengganti Undang-Undang Nomor 2 Tahun 2022 tentang Cipta Kerja."
    assert codes(text) == set()


def test_pasal_di_luar_perpres_error():
    findings = lc.validate_text(REGISTRY, "Berdasarkan Pasal 68 Perpres No. 141 Tahun 2024.")
    assert any(item["severity"] == "ERROR" and item["code"] == "PASAL_TIDAK_ADA" for item in findings)


def test_pasal_di_luar_uu_error():
    assert "PASAL_TIDAK_ADA" in codes("Sesuai UU No. 23 Tahun 2014 Pasal 999.")


def test_uud_pasal_di_luar_registry_error():
    assert "PASAL_UUD_TIDAK_ADA" in codes("Pasal 184 UUD 1945 tidak dikenal.")
    assert codes("Pasal 28D UUD 1945 menjamin hak.") == set()


def test_daftar_pencabutan_dua_hukum_menempel_ke_target():
    text = ("Dengan ditetapkannya UU No. 1 Tahun 2022, ketentuan Pasal 1 angka 30, "
            "Pasal 245, dan Pasal 325 Undang-Undang Nomor 23 Tahun 2014 dicabut.")
    findings = lc.validate_text(REGISTRY, text)
    assert not any(item["code"] == "RUJUKAN_AMBIGU" for item in findings)
    assert any(item["code"] == "PASAL_SEBAGIAN_DICABUT" and "245" in item["message"] for item in findings)


def test_atribusi_maju_uu12_pasal_102():
    findings = lc.validate_text(REGISTRY, "UU 12/2011 Pasal 102 mencabut UU 10/2004.")
    assert not any(item.get("code") == "PASAL_TIDAK_ADA" for item in findings)
    assert any(item.get("code") == "HUKUM_TIDAK_TERDAFTAR" for item in findings)


def test_pasal_dicabut_ditandai_warning():
    findings = lc.validate_text(REGISTRY, "Pasal 245 UU 23/2014 mengatur pajak daerah.")
    assert any(item["code"] == "PASAL_SEBAGIAN_DICABUT" for item in findings)


def test_konteks_warisan_pasal_hilang_hanya_warning():
    text = "Undang-Undang Nomor 23 Tahun 2014 mengatur pemerintahan daerah.\n\nPasal 999 tidak ada."
    findings = lc.validate_text(REGISTRY, text)
    assert findings
    assert findings[0]["code"] == "PASAL_TIDAK_ADA_KONTEKS_DIINFERENSI"
    assert findings[0]["severity"] == "WARNING"


def test_hukum_tak_terdaftar_law_only_warning():
    assert "HUKUM_TIDAK_TERDAFTAR" in codes("Mengacu UU No. 9 Tahun 1999.")


def test_errata_mengganti_sitasi_pasal_68():
    entries = [{
        "id": "ERR-001",
        "documents": ["paparan-rakor-uu-pemda-2026"],
        "pages": [3],
        "wrong": "Pasal 68 Perpres No. 141 Tahun 2024",
        "correct": "Pasal 68 Permenko Polkam No. 6 Tahun 2024",
    }]
    text = "Berdasarkan Pasal 68 Perpres No. 141 Tahun 2024, Asdep menyelenggarakan fungsi."
    corrected, findings = apply_errata(text, "paparan-rakor-uu-pemda-2026", 3, entries)
    assert "Pasal 68 Permenko Polkam No. 6 Tahun 2024" in corrected
    assert findings[0]["severity"] == "INFO"
    assert findings[0]["code"] == "ERRATA_TERKOREKSI"


def test_errata_tidak_berlaku_di_halaman_lain():
    entries = [{
        "id": "ERR-001",
        "documents": ["paparan-rakor-uu-pemda-2026"],
        "pages": [3],
        "wrong": "Pasal 68 Perpres No. 141 Tahun 2024",
        "correct": "Pasal 68 Permenko Polkam No. 6 Tahun 2024",
    }]
    text = "Berdasarkan Pasal 68 Perpres No. 141 Tahun 2024."
    corrected, findings = apply_errata(text, "paparan-rakor-uu-pemda-2026", 4, entries)
    assert corrected == text
    assert findings == []


def test_pasal_map_menyelesaikan_tabel_dua_kolom():
    text = ("UU 12/2011 dan Undang-Undang Nomor 23 Tahun 2014. "
            "Pasal 14 dan Pasal 236.")
    findings = lc.validate_text(
        REGISTRY, text, pasal_map={"14": "UU-12-2011", "236": "UU-23-2014"}
    )
    assert not any(item["code"] == "RUJUKAN_AMBIGU" for item in findings)


def test_default_law_menyelesaikan_ambiguitas_kartu():
    text = "UU No. 1 Tahun 2022 dan UU No. 23 Tahun 2014. Pasal 245 dan Pasal 325."
    findings = lc.validate_text(REGISTRY, text, default_law="UU-23-2014")
    assert not any(item["code"] == "RUJUKAN_AMBIGU" for item in findings)


def test_default_law_uud_menyelesaikan_rujukan_konstitusi():
    assert lc.validate_text(REGISTRY, "Pasal 28D menjamin hak.", default_law="UUD-1945") == []


def test_default_law_uud_pasal_hilang_warning():
    findings = lc.validate_text(REGISTRY, "Pasal 184 mengatur otonomi.", default_law="UUD-1945")
    assert any(
        item["code"] == "PASAL_UUD_TIDAK_ADA_KONTEKS_DIINFERENSI"
        and item["severity"] == "WARNING"
        and item["citation"]["attribution"] == "default"
        for item in findings
    )


def test_span_sitasi_absolut_per_halaman():
    text = "UU 23/2014 mengatur pemerintahan daerah.\n\nPasal 999 tidak ada."
    findings = lc.validate_text(REGISTRY, text)
    span = findings[0]["citation"]["span"]
    assert text[span[0]:span[1]] == "Pasal 999"


def test_ayat_di_luar_teks_pasal_ditandai():
    findings = lc.validate_text(REGISTRY, "Pasal 236 ayat (5) UU 23/2014 mengatur.")
    assert any(item["code"] == "AYAT_TIDAK_ADA" and item["severity"] == "WARNING"
               for item in findings)
    assert not any(item["code"] == "AYAT_TIDAK_ADA"
                   for item in lc.validate_text(REGISTRY, "Pasal 236 ayat (2) UU 23/2014."))


def test_pesan_pencabutan_menyebut_pelaku():
    findings = lc.validate_text(REGISTRY, "Pasal 245 UU 23/2014 mengatur.")
    target = next(item for item in findings if item["code"] == "PASAL_SEBAGIAN_DICABUT")
    assert "dicabut oleh UU-1-2022 Pasal 189 ayat (1)" in target["message"]


def test_context_for_mendahulukan_aturan_halaman():
    rules = [
        {"documents": ["d"], "default_law": "UU-1-2022"},
        {"documents": ["d"], "pages": [2], "default_law": "UU-23-2014"},
    ]
    assert context_for("d", 2, rules) == ("UU-23-2014", None)
    assert context_for("d", 9, rules) == ("UU-1-2022", None)
    assert context_for("lain", 2, rules) == (None, None)


def test_rujukan_undang_undang_dengan_spasi_ocr():
    findings = lc.validate_text(REGISTRY, "Pasal 251 Undang- Undang Nomor 23 Tahun 2014.")
    assert not any(item["code"] == "RUJUKAN_TANPA_KONTEKS" for item in findings)


def test_pasal_sisipan_dikenali_sebagai_info():
    assert lr.pasal_status(REGISTRY, "UU-23-2014", "292A") == "SISIPAN"
    findings = lc.validate_text(
        REGISTRY, "UU No. 23 Tahun 2014 Pasal 292A.",
        pasal_map={"292A": "UU-23-2014"},
    )
    assert any(item["code"] == "PASAL_SISIPAN" and item["severity"] == "INFO" for item in findings)
