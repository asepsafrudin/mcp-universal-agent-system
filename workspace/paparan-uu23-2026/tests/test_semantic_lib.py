import semantic_lib as sl

PAGE = (
    "## GAMBARAN USULAN\n\n"
    "Dari 38 instansi: 19 K/L dan 15 Pemda.\n\n"
    "## LAMPIRAN: 12\n\n"
    "1. Kemenko\n2. Bappenas\n3. BPOM\n"
)


def test_allowed_numbers_mencakup_angka_halaman_dan_panjang_daftar():
    allowed = sl.allowed_numbers(PAGE)
    assert {"38", "19", "15", "12", "3"} <= allowed


def test_verify_card_menolak_angka_di_luar_halaman():
    card = {"inti_pesan": "Ada 99 instansi yang mengusulkan.", "poin": ["19 K/L"]}
    findings = sl.verify_card(card, PAGE)
    assert any(f["gate"] == "semantic_number" and "99" in f["message"] for f in findings)
    assert not any("19" in f["message"] for f in findings)


def test_extract_numbers_lima_digit_dan_url():
    assert sl.extract_numbers("42.000 dan 16000") == {"42000", "16000"}
    assert sl.extract_numbers("print.kompas.com/baca/2015/11/09") == set()


def test_extract_content_numbers_mengabaikan_rujukan_hukum():
    numbers = sl.extract_content_numbers("UU 23/2014 dan Pasal 158 ayat (1)")
    assert "2014" not in numbers
    assert "158" not in numbers
    assert sl.extract_content_numbers("tahun 2014") == {"2014"}
    assert sl.extract_numbers("UU 23/2014") == {"23", "2014"}


def test_verify_card_kutipan_harus_verbatim():
    ok = sl.verify_card({"kutipan": ["19 K/L dan 15 Pemda"]}, PAGE)
    assert not [f for f in ok if f["gate"] == "semantic_quote"]
    bad = sl.verify_card({"kutipan": ["dua puluh instansi"]}, PAGE)
    assert any(f["gate"] == "semantic_quote" and f["severity"] == "ERROR" for f in bad)


def test_parse_json_block_dari_fence_dan_teks_bebas():
    assert sl.parse_json_block('```json\n{"judul": "A"}\n```') == {"judul": "A"}
    assert sl.parse_json_block('bla {"judul": "B"} bla') == {"judul": "B"}
    assert sl.parse_json_block("bukan json") is None


def test_verify_card_menerapkan_konteks_halaman():
    card = {"poin": ["Pasal 18"]}
    tanpa = sl.verify_card(card, "Pasal 18", None, None)
    assert any(f.get("code") == "RUJUKAN_TANPA_KONTEKS" for f in tanpa)
    dengan = sl.verify_card(
        card, "Pasal 18", "rekomendasi-penataan-desentralisasi-dan-kewenangan", 6
    )
    assert not any(f.get("code") == "RUJUKAN_TANPA_KONTEKS" for f in dengan)


def test_verify_card_menerapkan_errata_kartu():
    card = {"poin": ["Tahun Undang-Undang Nomor 2 Tahun 2022"]}
    findings = sl.verify_card(card, "Tahun Undang-Undang Nomor 2 Tahun 2022", "evaluasi-uu-23-tahun-2014", 8)
    assert any(f.get("code") == "ERRATA_TERKOREKSI" for f in findings)


def test_kutipan_dengan_penanda_markdown_dianggap_verbatim():
    page = "**Asimetri fiskal** sinkronkah dengan **outcome**?"
    card = {"kutipan": ["Asimetri fiskal sinkronkah dengan outcome?"]}
    assert not [f for f in sl.verify_card(card, page) if f["gate"] == "semantic_quote"]


def test_perbaikan_kutipan_mirip_verbatim():
    page = "Dari 38 instansi: 19 K/L dan 15 Pemda."
    card = {"kutipan": ["Dari 38 instansi: 19 KL dan 15 Pemda."]}
    repairs = sl.repair_quotes(card, page)
    assert repairs and repairs[0]["kemiripan"] >= 0.95
    assert card["kutipan"] == [page]


def test_kutipan_parafrase_dipindah_dengan_info():
    page = "Dari 38 instansi: 19 K/L dan 15 Pemda."
    card = {"kutipan": ["Banyak sekali instansi yang ikut serta"]}
    repairs = sl.repair_quotes(card, page)
    assert repairs == []
    assert "kutipan" not in card
    assert card["parafrase"] == ["Banyak sekali instansi yang ikut serta"]
    infos = [f for f in sl.verify_card(card, page) if f.get("code") == "KUTIPAN_PARAFRASE"]
    assert infos and infos[0]["severity"] == "INFO"


def test_repair_quotes_idempoten():
    page = "Dari 38 instansi: 19 K/L dan 15 Pemda."
    card = {"kutipan": ["Dari 38 instansi: 19 KL dan 15 Pemda."]}
    assert sl.repair_quotes(card, page)
    assert sl.repair_quotes(card, page) == []
    assert card["kutipan"] == [page]


def test_status_verifikasi_draft_bila_parafrase():
    assert sl.verification_status([]) == "terverifikasi"
    assert sl.verification_status([{"severity": "INFO", "code": "ERRATA_TERKOREKSI"}]) == "terverifikasi"
    assert sl.verification_status([{"severity": "INFO", "code": "KUTIPAN_PARAFRASE"}]) == "draft"
    assert sl.verification_status([{"severity": "WARNING", "gate": "semantic_number"}]) == "draft"


def test_normalize_number_desimal_dan_ribuan():
    assert sl.normalize_number("14,8") == sl.normalize_number("14.8") == "14.8"
    assert sl.normalize_number("0,379") == sl.normalize_number("0.379") == "0.379"
    assert sl.normalize_number("506.560,74") == "506560.74"
    assert sl.normalize_number("42.000") == "42000"
    assert sl.normalize_number("17.508") == "17508"
    assert sl.normalize_number("11.682.353.912.048,00") == "11682353912048"


def test_extract_numbers_nominal_rupiah_utuh():
    assert sl.extract_numbers("Rp506.560,74") == {"506560.74"}
    assert sl.extract_numbers("Rp11.682.353.912.048,00") == {"11682353912048"}


def test_extract_content_numbers_membuang_nomor_dokumen():
    assert sl.extract_content_numbers("Surat 100.2.1.1/2577/OTDA") == set()


def test_build_prompt_memuat_angka_dan_teks_halaman():
    seed = {
        "archetype": "CHART_AND_LIST",
        "layout_archetype": "RELATION_CARDS",
        "order_mode": "row-major",
        "title_hint": "Gambaran",
    }
    prompt = sl.build_prompt(seed, PAGE, has_image=True)
    assert "CHART_AND_LIST" in prompt
    assert "bentuk visual: RELATION_CARDS" in prompt
    assert "urutan: row-major" in prompt
    assert "38" in prompt and "12" in prompt
    assert "Gambar halaman terlampir" in prompt
    assert "TEKS HALAMAN" in prompt


def test_parse_article_range_dan_ekstraksi_rentang():
    ranges = sl.parse_article_range("Diatur dalam Ps.31 sd 56 dan Pasal 10–15 serta Psl. 1 s.d. 5")
    assert len(ranges) == 3
    assert ranges[0]["start"] == 31 and ranges[0]["end"] == 56 and ranges[0]["raw"] == "Ps.31 sd 56"
    assert ranges[1]["start"] == 10 and ranges[1]["end"] == 15
    assert ranges[2]["start"] == 1 and ranges[2]["end"] == 5


def test_extract_content_numbers_tidak_mengekstrak_angka_dari_rentang_pasal():
    # Angka 31, 56 tidak boleh bocor sebagai angka metrik kartu
    numbers = sl.extract_content_numbers("Bab VI Penataan Daerah (Ps.31 sd 56)")
    assert numbers == set()
    numbers2 = sl.extract_content_numbers("Pasal 10-15 tentang pembagian urusan, target 1700")
    assert numbers2 == {"1700"}


def test_verify_card_menerima_rentang_pasal_valid_tanpa_warning():
    page_text = "Bab VI Penataan Daerah (Ps.31 sd 56) mengatur kewenangan daerah."
    card = {
        "judul": "Penataan Daerah",
        "inti_pesan": "Kewenangan penataan daerah diatur lengkap.",
        "data": [
            {
                "nilai": "Ps.31 sd 56",
                "konteks": "Rentang pasal penataan daerah",
                "rentang": {"type": "article_range", "start": 31, "end": 56, "raw": "Ps.31 sd 56"}
            }
        ]
    }
    findings = sl.verify_card(card, page_text)
    # Tidak boleh ada semantic_number warning untuk 31, 56
    num_warnings = [f for f in findings if f.get("gate") == "semantic_number"]
    assert len(num_warnings) == 0
    # Harus ada status RANGE_VERIFIED
    range_infos = [f for f in findings if f.get("gate") == "semantic_range" and f.get("code") == "RANGE_VERIFIED"]
    assert len(range_infos) == 1


def test_canonical_legal_id_dan_varian_entitas_hukum():
    assert sl.canonical_legal_id("UU", 23, 2014) == "uu:23:2014"
    assert sl.canonical_legal_id("Undang-Undang", "1", "2022") == "uu:1:2022"
    assert sl.canonical_legal_id("Perppu", "1", "2020") == "perppu:1:2020"

    ents = sl.extract_legal_entities(
        "Rujukan UU 23/2014 dan UU No. 23 Tahun 2014 serta Perubahan UU 23/2014 dan PP 12/2021"
    )
    assert "uu:23:2014" in ents
    assert "pp:12:2021" in ents
    # 3 varian UU 23/2014 disatukan dalam satu entitas kanonik
    assert len(ents["uu:23:2014"]["raw_variants"]) >= 3


def test_verify_card_mencocokkan_varian_hukum_kanonik():
    # Halaman memakai UU No. 23 Tahun 2014, kartu memakai varian singkat UU 23/2014
    page_text = "Berdasarkan amanat UU No. 23 Tahun 2014 tentang Pemerintahan Daerah."
    card = {
        "judul": "Urusan Pemerintahan",
        "inti_pesan": "Diatur dalam UU 23/2014.",
        "poin": ["UU 23/2014 mengatur desentralisasi"]
    }
    findings = sl.verify_card(card, page_text)
    # Tidak boleh ada semantic_legal warning karena keduanya merujuk uu:23:2014
    legal_warnings = [f for f in findings if f.get("gate") == "semantic_legal"]
    assert len(legal_warnings) == 0
    # Angka 23 dan 2014 tidak boleh dilaporkan sebagai semantic_number
    num_warnings = [f for f in findings if f.get("gate") == "semantic_number"]
    assert len(num_warnings) == 0