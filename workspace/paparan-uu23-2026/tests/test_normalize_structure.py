import normalize_structure as ns


def test_baris_tebal_seluruhnya_diangkat_jadi_heading():
    body = "**I. DASAR REVISI UU NO. 23 TAHUN 2014**\n\nisi\n"
    hasil = ns.transform_body(body)
    assert hasil.startswith("## I. DASAR REVISI UU NO. 23 TAHUN 2014")


def test_tebal_inline_tidak_diubah():
    body = "Paragraf dengan **bagian tebal** di tengah kalimat.\n"
    assert ns.transform_body(body) == body


def test_fence_kode_dipertahankan_tanpa_heading():
    body = "```text\n**CONTOH PROGRAM**\nDua baris\n```\n"
    assert ns.transform_body(body) == body


def test_url_dan_baris_panjang_tidak_diangkat():
    assert ns.looks_like_title("www.unpad.ac.id") is False
    assert ns.looks_like_title("Kata" * 40) is False
    body = "**www.unpad.ac.id**\n\n**Ini judul yang bagus**\n"
    hasil = ns.transform_body(body)
    assert "## www.unpad.ac.id" not in hasil
    assert "## Ini judul yang bagus" in hasil


def test_tabel_dan_konten_lain_tetap_utuh():
    body = "**Matriks Urusan**\n\n| A | B |\n| :-- | :-- |\n| 1 | 2 |\n"
    hasil = ns.transform_body(body)
    assert hasil.startswith("## Matriks Urusan")
    assert "| 1 | 2 |" in hasil


def test_pointer_bernomor_inline_dipecah_menjadi_list():
    body = "Intervensi: 1. Penataan otonomi daerah yang harmonis. 2. Penguatan fondasi keuangan daerah."
    hasil = ns.transform_body(body)
    assert "1. Penataan otonomi daerah" in hasil and "2. Penguatan fondasi" in hasil
    assert hasil.count("\n") >= 2


def test_pointer_dengan_nama_pendek_tetap_dipecah():
    body = "1. Bappenas; 2. BPOM; 3. Badan Pangan Nasional"
    hasil = ns.transform_body(body)
    assert hasil.splitlines() == ["1. Bappenas;", "2. BPOM;", "3. Badan Pangan Nasional"]


def test_pointer_tidak_berurutan_tidak_dipecah():
    body = "Catatan: 1. poin satu yang cukup panjang. 3. poin tiga yang cukup panjang."
    assert ns.transform_body(body) == body


def test_glyph_bullet_dirapikan_menjadi_dash():
    assert ns.transform_body("• Poin pertama") == "- Poin pertama"
    assert ns.transform_body("► Poin kedua") == "- Poin kedua"


def test_baris_kapital_diangkat_menjadi_subjudul():
    body = "KERANGKA KEBERANGKATAN LOGIS\n"
    assert ns.transform_body(body).startswith("### KERANGKA KEBERANGKATAN LOGIS")


def test_transform_tetap_lossless():
    body = (
        "**JUDUL BAGIAN**\n\nIntervensi: 1. Penataan otonomi daerah. 2. Penguatan keuangan daerah.\n"
        "• Poin bullet\n"
    )
    hasil = ns.transform_body(body)
    assert ns.is_lossless(body, hasil) is True


def test_is_lossless_menyamakan_token_asal_dan_ternormalisasi():
    original = "**Judul Bagian** dan angkanya 23/2014.\n| A | B |\n| 1 | 2 |"
    nominal = "## Judul Bagian dan angkanya 23/2014.\n| A | B |\n| 1 | 2 |"
    assert ns.is_lossless(original, nominal) is True
    berbeda = "## Judul lain.\n"
    assert ns.is_lossless(original, berbeda) is False


def test_normalize_document_mempertahankan_lampiran_ocr_dan_vision():
    body = (
        "---\nperihal: x\n---\n\n**Pokok Bahasan**\n\nisi\n\n"
        "## Lampiran OCR\n\n```text\nocr\n```\n\n## Lampiran Vision\n\nuraian model\n"
    )
    hasil = ns.normalize_document("x", body)
    assert "## Pokok Bahasan" in hasil
    assert "## Lampiran OCR" in hasil
    assert "## Lampiran Vision" in hasil