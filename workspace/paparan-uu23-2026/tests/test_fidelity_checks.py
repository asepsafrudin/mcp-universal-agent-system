import fidelity_checks as fc

META_OK = {
    "slug": "uji",
    "file": "uji.pdf",
    "error": None,
    "engine": {"gate": {"is_pass": True, "quality_score": 100.0}},
}

FRONTMATTER_OK = (
    "---\n"
    + "".join(f"{key}: x\n" for key in fc.common.REQUIRED_FRONTMATTER)
    + "---\n\n"
)


def test_retention_ratio_mengukur_porsi_karakter():
    assert fc.retention_ratio("abcd", "abcdefgh") == 0.5
    assert fc.retention_ratio("apapun", "") is None


def test_page_coverage_menghitung_halaman_terwakili():
    pages = [
        "kewenangan provinsi kabupaten desentralisasi",
        "fiskal transfer pusat daerah otonomi",
    ]
    body = "Kewenangan provinsi kabupaten desentralisasi lengkap."
    hasil = fc.page_coverage(body, pages)
    assert hasil["counted"] == 2
    assert hasil["covered"] == 1
    assert hasil["ratio"] == 0.5
    assert hasil["weak_pages"][0]["page"] == 2


def test_page_coverage_menghitung_halaman_kosong_dalam_pembagi():
    hasil = fc.page_coverage("kewenangan provinsi", ["", "kewenangan provinsi daerah"])
    assert hasil["counted"] == 1
    assert hasil["empty_pages"] == 1
    assert hasil["empty_page_indices"] == [1]
    assert hasil["denominator"] == 2
    assert hasil["ratio"] == 0.5


def _checks_bersih(coverage: dict) -> dict:
    return {
        "retention": 0.95,
        "coverage": coverage,
        "mojibake": {"replacement_chars": 0, "suspicious_sequences": 0},
        "placeholders": [],
        "frontmatter": {"present": True, "complete": True, "missing_keys": []},
        "slide_parity": {"markers": 0, "expected": 0, "mismatch": False},
    }


def test_verdict_warn_memuat_alasan_halaman_kosong():
    cov = {"ratio": 0.9, "empty_pages": 2, "empty_page_indices": [3, 7]}
    verdict, reasons = fc.verdict_of(_checks_bersih(cov), META_OK)
    assert verdict == "WARN"
    assert any("2 halaman tanpa token baseline" in r and "[3, 7]" in r for r in reasons)


def test_halaman_kosong_tidak_memicu_fail():
    cov = {"ratio": 0.85, "empty_pages": 5, "empty_page_indices": [1, 2, 3, 4, 5]}
    assert fc.verdict_of(_checks_bersih(cov), META_OK)[0] != "FAIL"


def test_slide_markers_membaca_nomor_slide():
    body = "## Slide 1: A\n\n## Slide 2: B\n\nisi"
    assert fc.slide_markers(body) == [1, 2]


def test_mojibake_dan_placeholder_terdeteksi():
    hit = fc.mojibake_hits("teks rusak \ufffd dan Ã© serta ï¿½")
    assert hit["replacement_chars"] == 1
    assert hit["suspicious_sequences"] == 2
    assert fc.placeholder_hits("*[Halaman Gambar Pindaian — Memerlukan Pemrosesan RunPod OCR]*")


def test_structural_profile_menghitung_heading_dan_baris_tabel_terfragmentasi():
    body = "# Judul\n\n| a | b | c |\n| :-- | :-- | :-- |\n| 1 | 2 | 3 |\n| x |  |  |\n"
    profil = fc.structural_profile(body)
    assert profil["headings"] == 1
    assert profil["table_rows"] == 3
    assert profil["fragmented_rows"] == 1


def test_ocr_quality_menandai_teks_pendek_dan_kata_lepas():
    assert fc.ocr_quality("TERIMA KASIH")["weak"] is True
    assert fc.ocr_quality("Bahasan\ndan\nPokok\npenggabungan\nelaborasi\ndan\npenyesuaian")["weak"] is True
    coherent = (
        "Strategi penguatan kapasitas pemerintahan daerah dalam revisi undang undang "
        "nomor dua puluh tiga tahun dua ribu empat belas memerlukan penataan kewenangan "
        "yang jelas antara pusat provinsi dan kabupaten kota."
    )
    hasil = fc.ocr_quality(coherent)
    assert hasil["weak"] is False
    assert hasil["single_word_ratio"] == 0.0


def test_vision_quality_menolak_deskripsi_terlalu_pendek():
    assert fc.vision_quality("Diagram tentang otonomi daerah.")["weak"] is True
    panjang = (
        "Judul halaman: Arah Kebijakan Otonomi Daerah. Teks yang terbaca: Penataan kewenangan, "
        "penguatan fiskal, pengawasan. Struktur diagram: tiga kotak sejajar dengan panah dari kiri "
        "ke kanan, kotak pertama berisi pusat, kotak kedua provinsi, kotak ketiga kabupaten kota."
    )
    assert fc.vision_quality(panjang)["weak"] is False


def test_frontmatter_report_mencatat_kunci_hilang():
    laporan = fc.frontmatter_report(FRONTMATTER_OK + "isi")
    assert laporan["complete"] is True
    rusak = fc.frontmatter_report("---\nperihal: x\n---\n\nisi")
    assert rusak["present"] is True
    assert "quality_score" in rusak["missing_keys"]


def test_verdict_pass_bila_semua_di_atas_ambang():
    checks = {
        "retention": 0.95,
        "coverage": {"ratio": 0.95},
        "mojibake": {"replacement_chars": 0, "suspicious_sequences": 0},
        "placeholders": [],
        "frontmatter": {"present": True, "complete": True, "missing_keys": []},
        "slide_parity": {"markers": 2, "expected": 2, "mismatch": False},
    }
    verdict, reasons = fc.verdict_of(checks, META_OK)
    assert verdict == "PASS"
    assert reasons == []


def test_verdict_warn_bila_retensi_di_bawah_ambang_pass():
    checks = {
        "retention": 0.70,
        "coverage": {"ratio": 0.95},
        "mojibake": {"replacement_chars": 0, "suspicious_sequences": 0},
        "placeholders": [],
        "frontmatter": {"present": True, "complete": True, "missing_keys": []},
        "slide_parity": {"markers": 0, "expected": 0, "mismatch": False},
    }
    verdict, reasons = fc.verdict_of(checks, META_OK)
    assert verdict == "WARN"
    assert any("retensi" in r for r in reasons)


def test_verdict_fail_bila_placeholder_ocr_atau_error():
    checks = {
        "retention": 0.95,
        "coverage": {"ratio": 0.95},
        "mojibake": {"replacement_chars": 0, "suspicious_sequences": 0},
        "placeholders": ["Halaman Gambar Pindaian"],
        "frontmatter": {"present": True, "complete": True, "missing_keys": []},
        "slide_parity": {"markers": 0, "expected": 0, "mismatch": False},
    }
    assert fc.verdict_of(checks, META_OK)[0] == "FAIL"
    meta_error = {"slug": "x", "file": "x.pdf", "error": {"type": "E"}, "engine": {"gate": {"is_pass": True}}}
    assert fc.verdict_of(checks | {"placeholders": []}, meta_error)[0] == "FAIL"


def test_verdict_warn_bila_gate_engine_tidak_pass():
    checks = {
        "retention": 0.95,
        "coverage": {"ratio": 0.95},
        "mojibake": {"replacement_chars": 0, "suspicious_sequences": 0},
        "placeholders": [],
        "frontmatter": {"present": True, "complete": True, "missing_keys": []},
        "slide_parity": {"markers": 0, "expected": 0, "mismatch": False},
    }
    meta = {"slug": "x", "file": "x.pdf", "error": None, "engine": {"gate": {"is_pass": False}}}
    verdict, reasons = fc.verdict_of(checks, meta)
    assert verdict == "WARN"
    assert any("gate engine" in r for r in reasons)


def test_independent_score_penuh_bila_sempurna():
    checks = {
        "retention": 1.0,
        "coverage": {"ratio": 1.0},
        "mojibake": {"replacement_chars": 0, "suspicious_sequences": 0},
        "placeholders": [],
    }
    assert fc.independent_score(checks) == 100.0


def test_independent_score_turun_saat_ada_mojibake_dan_placeholder():
    checks = {
        "retention": 0.5,
        "coverage": {"ratio": 0.5},
        "mojibake": {"replacement_chars": 2, "suspicious_sequences": 1},
        "placeholders": ["Halaman Gambar Pindaian"],
    }
    assert fc.independent_score(checks) == 40.0
