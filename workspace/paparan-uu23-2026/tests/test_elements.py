import build_elements as be


def metrics(**kw):
    base = {"page": 2, "text": "isi halaman yang cukup panjang " * 20, "text_chars": 500,
            "words": 80, "drawings": 5, "list_runs": 0, "table_rows": 0, "figure_images": 0}
    base.update(kw)
    return base


def test_classify_image():
    assert be.classify_image(0.75, 1.4) == "background"
    assert be.classify_image(0.005, 1.0) == "icon"
    assert be.classify_image(0.20, 0.72) == "embedded_scan"
    assert be.classify_image(0.02, 1.5) == "figure_kecil"
    assert be.classify_image(0.30, 1.6) == "figure"


def test_recurring_signatures_menandai_templat():
    pages_with = {(120, 80): 8, (400, 560): 2}
    assert be.recurring_signatures(pages_with, 10) == {(120, 80)}
    banyak = {(120, 80): 8, (400, 560): 6}
    assert be.recurring_signatures(banyak, 20) == {(120, 80), (400, 560)}


def test_classify_page_closing_dan_cover():
    assert be.classify_page(metrics(text="TERIMA KASIH", text_chars=12, words=2)) == "CLOSING"
    assert be.classify_page(metrics(page=1, text="Judul Paparan", text_chars=20, words=2)) == "COVER"


def test_classify_page_outline_dan_divider():
    assert be.classify_page(metrics(text="OUTLINE: I. DASAR II. ISU", text_chars=60, words=6)) == "OUTLINE"
    assert be.classify_page(metrics(text="I. Dasar Revisi", text_chars=20, words=3)) == "SECTION_DIVIDER"


def test_classify_page_chart_table_dense_sparse():
    assert be.classify_page(metrics(drawings=80, list_runs=3)) == "CHART_AND_LIST"
    assert be.classify_page(metrics(drawings=80)) == "CHART"
    assert be.classify_page(metrics(table_rows=12)) == "TABLE_DENSE"
    assert be.classify_page(metrics(text_chars=400)) == "CONTENT_DENSE"
    assert be.classify_page(metrics(text="catatan " * 30, text_chars=220, words=30)) == "SPARSE"


def test_pair_elements_kanan_kiri_bawah():
    page_w, page_h = 1000, 700
    image = {"bbox": [100, 100, 400, 500], "area_ratio": 0.2, "kind": "embedded_scan"}
    blocks = [
        {"bbox": [410, 120, 700, 400], "chars": 60, "text": "Isi surat: ringkasan"},
        {"bbox": [100, 560, 400, 640], "chars": 40, "text": "Catatan bawah"},
        {"bbox": [800, 650, 900, 690], "chars": 20, "text": "footer jauh"},
    ]
    pairs = be.pair_elements([image], blocks, page_w, page_h)
    assert pairs and pairs[0]["side"] == "kanan"
    assert "Isi surat" in pairs[0]["callout_excerpt"]


def test_pair_elements_memilih_yang_terdekat():
    page_w, page_h = 1000, 700
    image = {"bbox": [100, 100, 400, 500], "area_ratio": 0.2, "kind": "embedded_scan"}
    blocks = [
        {"bbox": [430, 120, 700, 400], "chars": 60, "text": "kanan jauh"},
        {"bbox": [100, 510, 400, 590], "chars": 40, "text": "bawah dekat"},
    ]
    pairs = be.pair_elements([image], blocks, page_w, page_h)
    assert pairs and pairs[0]["side"] == "bawah"


def test_pair_elements_tanpa_pasangan():
    page_w, page_h = 1000, 700
    image = {"bbox": [100, 100, 300, 300], "area_ratio": 0.2, "kind": "embedded_scan"}
    blocks = [{"bbox": [800, 600, 900, 650], "chars": 30, "text": "jauh sekali"}]
    assert be.pair_elements([image], blocks, page_w, page_h) == []


def test_pair_elements_mengabaikan_background():
    image = {"bbox": [0, 0, 1000, 700], "area_ratio": 0.9, "kind": "background"}
    blocks = [{"bbox": [500, 300, 700, 400], "chars": 30, "text": "teks"}]
    assert be.pair_elements([image], blocks, 1000, 700) == []