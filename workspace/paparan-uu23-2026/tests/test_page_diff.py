import build_page_diff_html as bd


def test_clean_display_text_membuang_tag_inline():
    text = 'A <span style="color:red">B</span><br>C &amp; D'
    assert bd.clean_display_text(text) == "A B\nC & D"


def test_clean_display_text_membuang_script_dan_komentar():
    text = "awal <script>x()</script><!-- catatan -->akhir"
    assert " ".join(bd.clean_display_text(text).split()) == "awal akhir"


def test_clean_display_text_mempertahankan_perbandingan():
    assert bd.clean_display_text("jika a < b dan c > d") == "jika a < b dan c > d"


def test_clean_display_text_membuang_bold_lintas_baris():
    text = "**Indikator PP\n1. Satu\n2. Dua**"
    cleaned = bd.clean_display_text(text)
    assert "**" not in cleaned
    assert "Indikator PP" in cleaned and "2. Dua" in cleaned


def test_segment_pages_mendukung_penanda_pdf_dan_slide():
    pdf = "<!-- halaman 1 -->\nalpha\n<!-- halaman 2 -->\nbeta"
    assert bd.segment_pages(pdf) == {1: "alpha", 2: "beta"}
    slides = "## Slide 1\ngamma\n## Slide 2\ndelta"
    assert bd.segment_pages(slides) == {1: "gamma", 2: "delta"}


def test_render_findings_memuat_filter_snippet_dan_sorotan():
    html = bd.render_findings([{
        "severity": "warning", "code": "PASAL_DICABUT", "message": "pesan",
        "origin": "kartu", "raw": "Pasal 1", "snippet": "konteks halaman",
    }])
    assert "data-severity='warning'" in html
    assert "data-origin='kartu'" in html
    assert 'data-highlight="Pasal 1"' in html
    assert "konteks halaman" in html


def test_page_chips_menautkan_halaman_bermasalah():
    chips = bd.page_chips({
        "slug": "dok", "issue_pages": [2], "page_levels": {2: "error"},
        "weak_pages": [3], "ocr_pages": [4], "vision_pages": [],
    })
    assert "dok.html#pg2" in chips and "chip error" in chips
    assert "dok.html#pg3" in chips and "chip warn" in chips
    assert "dok.html#pg4" in chips and "chip info" in chips


def _block(x0, y0, x1, y1, text):
    return {"x0": x0, "y0": y0, "x1": x1, "y1": y1, "text": text}


def test_cluster_layout_mengenali_dua_kolom_dan_header():
    blocks = [
        _block(0, 0, 700, 20, "Judul"),
        _block(40, 40, 320, 60, "Kiri satu"),
        _block(40, 70, 320, 90, "Kiri dua"),
        _block(380, 40, 660, 60, "Kanan satu"),
        _block(380, 70, 660, 90, "Kanan dua"),
    ]
    layout = bd.cluster_layout(blocks, 700)
    assert layout["full_top"] == ["Judul"]
    assert [column["blocks"] for column in layout["columns"]] == [
        ["Kiri satu", "Kiri dua"], ["Kanan satu", "Kanan dua"],
    ]


def test_cluster_layout_menerima_satu_blok_besar_per_kolom():
    blocks = [
        _block(0, 0, 700, 20, "Judul"),
        _block(40, 40, 320, 400, "A" * 90),
        _block(380, 40, 660, 400, "B" * 90),
    ]
    layout = bd.cluster_layout(blocks, 700)
    assert len(layout["columns"]) == 2


def test_cluster_layout_satu_kolom_mengembalikan_none():
    blocks = [_block(40, 20 * index, 320, 20 * index + 10, f"Baris {index}") for index in range(5)]
    assert bd.cluster_layout(blocks, 700) is None


def test_page_block_menampilkan_tab_tata_letak():
    layout = {"columns": [{"x0": 0, "blocks": ["A"]}, {"x0": 400, "blocks": ["B"]}],
              "full_top": ["Judul"], "full_bottom": []}
    html = bd.page_block("dok", 1, "p001.png", "Teks", {"card": {}}, [], {}, {}, None, layout)
    assert "Tata letak (2 kolom)" in html
    assert "Kolom 1" in html and "Selebar halaman" in html


def test_token_diff_menghitung_hilang_dan_tambahan():
    info = bd.token_diff("kewenangan daerah fiskal 2024", "kewenangan daerah 2024 tambahan")
    assert info["coverage"] == 75
    assert info["missing"] == ["fiskal"]
    assert info["extra"] == ["tambahan"]


def test_page_block_menampilkan_tab_beda_token():
    info = {"coverage": 90, "missing": ["fiskal"], "extra": [], "baseline_text": "fiskal"}
    html = bd.page_block("dok", 1, "p001.png", "Teks halaman", {"card": {}}, [], {}, {}, info)
    assert "Beda token (90%)" in html
    assert "Token sumber tidak ditemukan" in html


def test_page_block_punya_aria_tab_dan_skip_target():
    html = bd.page_block("dok", 1, "p001.png", "Teks halaman", {"card": {}}, [], {}, {})
    assert "aria-controls='pane-1-text'" in html
    assert "id='pane-1-card'" in html and "aria-labelledby='tab-1-card'" in html
    assert "tabindex='-1'" in html


def test_build_index_menulis_semua_dokumen(tmp_path, monkeypatch):
    def summary(slug, warnings=0):
        return {
            "slug": slug, "file": f"{slug}.pdf", "pages": 2, "verdict": "PASS",
            "counts": {"error": 0, "warning": warnings, "info": 0},
            "weak": 0, "ocr": 0, "vision": 0, "ratio": 1.0,
            "issue_pages": [1] if warnings else [], "page_levels": {1: "warning"} if warnings else {},
            "weak_pages": [], "ocr_pages": [], "vision_pages": [],
        }

    monkeypatch.setattr(bd, "DIFF_DIR", tmp_path)
    bd.build_index([summary("dok-a", 2), summary("dok-b")])
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "dok-a" in html and "dok-b" in html
    assert html.count("<tr data-issues=") == 2
    assert "Lompat ke konten" in html and "id='main'" in html


def test_render_card_menampilkan_riwayat_perbaikan():
    html = bd.render_card({
        "card": {"judul": "Kartu"},
        "kutipan_perbaikan": [{"asli": "Dari 38 instansi", "verbatim": "Dari 38 instansi:",
                               "kemiripan": 0.97}],
    })
    assert "Perbaikan kutipan" in html
    assert "kemiripan 0.97" in html
    assert "Dari 38 instansi" in html


def test_render_card_membersihkan_tag_bocor():
    html = bd.render_card({"card": {"judul": 'A <span style="color:red">B</span>',
                                    "kutipan": ['<span style="color:red">kutipan</span>']}})
    assert "&lt;span" not in html
    assert "color:red" not in html
    assert "A B" in html and "kutipan" in html
