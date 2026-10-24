import legal_tables as lt
from validate_citations import scan_text

REGISTRY = {
    "laws": {
        "UU-12-2011": {"jenis": "UU", "nomor": "12", "tahun": "2011",
                       "pasal": {"14": {}, "32": {}}},
        "UU-23-2014": {"jenis": "UU", "nomor": "23", "tahun": "2014",
                       "pasal": {"101": {}, "236": {}, "239": {}}},
        "UU-2-2015": {"jenis": "UU", "nomor": "2", "tahun": "2015", "pasal": {"1": {}}},
        "UU-6-2023": {"jenis": "UU", "nomor": "6", "tahun": "2023", "pasal": {"1": {}}},
    },
}


def test_tabel_dua_kolom_memetakan_per_kolom():
    text = "| UU 12/2011 | UU 23/2014 |\n| :--- | :--- |\n| Pasal 14 | Pasal 236 |"
    assert lt.table_pasal_map(REGISTRY, text) == {"14": "UU-12-2011", "236": "UU-23-2014"}


def test_tabel_amandemen_memakai_hukum_target():
    text = (
        "| No. | Jusul RUU | Perubahan |\n| :--- | :--- | :--- |\n"
        "| 1. | UU No 9 Tahun 2015 Tentang Perubahan Kedua Atas UU No 23 Tahun 2014 "
        "| Pasal 63 dan Pasal 101 |"
    )
    assert lt.table_pasal_map(REGISTRY, text)["101"] == "UU-23-2014"


def test_tabel_amandemen_baris_tanpa_atas_memakai_target_dominan():
    text = (
        "| No. | Jusul RUU | Perubahan |\n| :--- | :--- | :--- |\n"
        "| 1. | UU No 9 Tahun 2015 Tentang Perubahan Kedua Atas UU No 23 Tahun 2014 | Pasal 63 |\n"
        "| 2. | UU No 6 Tahun 2023 Tentang Penetapan Peraturan Pemerintah Pengganti "
        "Undang-Undang Nomor 2 Tahun 2022 | Pasal 16 |"
    )
    mapping = lt.table_pasal_map(REGISTRY, text)
    assert mapping["63"] == "UU-23-2014"
    assert mapping["16"] == "UU-23-2014"


def test_daftar_paralel_memetakan_run_berurutan():
    text = (
        "**Undang-Undang Nomor 12 Tahun 2011 Undang-Undang Nomor 23 Tahun 2014\n"
        "1. Materi (Pasal 14) 2. Perencanaan (Pasal 32) "
        "1. Materi (Pasal 236) 2. Perencanaan (Pasal 239)"
    )
    assert lt.list_pasal_map(REGISTRY, text) == {
        "14": "UU-12-2011", "32": "UU-12-2011", "236": "UU-23-2014", "239": "UU-23-2014",
    }


def test_pasal_bertentangan_dibuang():
    text = "| UU 12/2011 | UU 23/2014 |\n| :--- | :--- |\n| Pasal 14 | Pasal 14 |"
    assert "14" not in lt.table_pasal_map(REGISTRY, text)


def test_scan_text_memakai_peta_tabel():
    text = "| UU 12/2011 | UU 23/2014 |\n| :--- | :--- |\n| Pasal 14 |  |"
    _, findings = scan_text(REGISTRY, "dok", 1, "dok hlm 1", text, [], [])
    assert findings == []


def test_override_manual_mengalahkan_peta_tabel():
    text = "| UU 12/2011 | UU 23/2014 |\n| :--- | :--- |\n| Pasal 14 |  |"
    rules = [{"documents": ["dok"], "pages": [1], "pasal_map": {"14": "UU-23-2014"}}]
    _, findings = scan_text(REGISTRY, "dok", 1, "dok hlm 1", text, [], rules)
    assert any(item["code"] == "PASAL_TIDAK_ADA_KONTEKS_DIINFERENSI" for item in findings)
