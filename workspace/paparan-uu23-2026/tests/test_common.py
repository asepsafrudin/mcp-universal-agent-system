from pathlib import Path

import common


def test_slugify_menormalkan_nama_berkas():
    assert common.slugify("Share - Bappenas - Paparan 2026.pdf") == "share-bappenas-paparan-2026"
    assert common.slugify("FGD_REVISI-UU 23-2014 copy.pptx") == "fgd-revisi-uu-23-2014-copy"


def test_slugify_membatasi_panjang_dan_tetap_unik():
    panjang = "a" * 200 + ".pdf"
    slug = common.slugify(panjang)
    assert len(slug) <= 70
    assert not slug.endswith("-")


def test_unique_slugs_memberi_sufiks_pada_bentrok():
    files = [Path("Laporan 2026.pdf"), Path("Laporan-2026.pdf")]
    mapping = common.unique_slugs(files)
    assert len(set(mapping.values())) == 2


def test_discover_sources_mengabaikan_pdf_pasangan_pptx(tmp_path):
    (tmp_path / "A.pptx").write_bytes(b"pptx")
    (tmp_path / "A.pdf").write_bytes(b"pdf")
    (tmp_path / "B.pdf").write_bytes(b"pdf")
    names = [path.name for path in common.discover_sources(tmp_path)]
    assert names == ["A.pptx", "B.pdf"]


def test_strip_frontmatter_memisahkan_kepala_dan_badan():
    text = "---\ntotal_halaman: 3\n---\n\n# Judul\n\nIsi.\n"
    head, body = common.strip_frontmatter(text)
    assert "total_halaman: 3" in head
    assert body.strip() == "# Judul\n\nIsi."


def test_strip_frontmatter_tanpa_blok_mengembalikan_teks_utuh():
    text = "# Judul\n\nIsi tanpa frontmatter.\n"
    head, body = common.strip_frontmatter(text)
    assert head == ""
    assert body == text


def test_nonspace_len_mengabaikan_spasi_dan_newline():
    assert common.nonspace_len(" a b\n c\t") == 3


def test_tokens_membuang_stopword_dan_kata_pendek():
    hasil = common.tokens("Yang kewenangan dan fiskal pada daerah")
    assert "kewenangan" in hasil
    assert "fiskal" in hasil
    assert "yang" not in hasil
    assert "dan" not in hasil


def test_count_headings_mengembalikan_level_dan_anchor():
    body = "## Slide 1: Pembukaan\n\nteks\n\n### Sub Bagian\n"
    hasil = common.count_headings(body)
    assert hasil[0][0] == 2 and hasil[0][1] == "Slide 1: Pembukaan"
    assert hasil[0][2] == "slide-1-pembukaan"
    assert hasil[1][0] == 3


def test_split_ocr_appendix_memisahkan_lampiran_ocr():
    body = "Isi utama dokumen.\n\n## Lampiran OCR\n\n```text\nhasil\n```\n"
    head, tail = common.split_ocr_appendix(body)
    assert head.strip() == "Isi utama dokumen."
    assert tail.startswith("\n## Lampiran OCR")
    assert common.split_ocr_appendix("tanpa lampiran") == ("tanpa lampiran", "")


def test_split_appendices_memisahkan_ocr_dan_vision():
    body = (
        "Isi utama.\n\n## Lampiran OCR\n\n```text\nocr\n```\n\n"
        "## Lampiran Vision\n\nuraian model\n"
    )
    main, ocr_part, vision_part = common.split_appendices(body)
    assert main.strip() == "Isi utama."
    assert "ocr" in ocr_part and "Lampiran OCR" in ocr_part
    assert "uraian model" in vision_part and "Lampiran Vision" in vision_part
    assert "Lampiran Vision" not in ocr_part


def test_split_appendices_tanpa_lampiran():
    main, ocr_part, vision_part = common.split_appendices("Hanya isi.")
    assert main == "Hanya isi."
    assert ocr_part == "" and vision_part == ""


def test_image_only_indices_hanya_menandai_halaman_bergambar_tanpa_teks():
    texts = ["ada teks", "", "", "teks lagi"]
    images = [1, 2, 0, 0]
    assert common.image_only_indices(texts, images) == [2]


def test_thin_slide_indices_menandai_slide_bergambar_teks_tipis():
    texts = ["Judul slide yang panjang dan jelas", "x", "", "cukup panjang juga isinya"]
    images = [1, 3, 0, 1]
    assert common.thin_slide_indices(texts, images, min_chars=10) == [2]

