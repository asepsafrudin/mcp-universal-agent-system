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


def _geometry():
    return {
        "page": 1, "width": 700, "height": 400,
        "columns": [{"id": 1, "x0": 0, "x1": 300, "blocks": 1},
                    {"id": 2, "x0": 380, "x1": 700, "blocks": 1}],
        "conflict": {"switches": 3, "rate": 1.0, "is_conflict": True},
        "blocks": [
            {"id": 1, "type": "text", "bbox": [0, 0, 700, 20], "order": 1,
             "column": None, "full_width": True, "order_spatial": 1,
             "lines": [{"bbox": [0, 0, 700, 20], "text": "Judul"}]},
            {"id": 2, "type": "text", "bbox": [40, 40, 320, 80], "order": 2,
             "column": 1, "full_width": False, "order_spatial": 2,
             "lines": [{"bbox": [40, 40, 320, 80], "text": "Kiri"}]},
            {"id": 3, "type": "text", "bbox": [380, 40, 660, 80], "order": 3,
             "column": 2, "full_width": False, "order_spatial": 3,
             "lines": [{"bbox": [380, 40, 660, 80], "text": "Kanan"}]},
        ],
        "images": [{"bbox": [100, 100, 300, 260], "kind": "embedded_scan", "area_ratio": 0.2}],
        "pairs": [],
    }


def test_page_block_menampilkan_tab_tata_letak():
    html = bd.page_block("dok", 1, "p001.png", "Teks", {"card": {}}, [], {}, {}, None, _geometry())
    assert "Tata letak (2 kolom)" in html
    assert "Kolom 1" in html and "Selebar halaman" in html
    assert "urutan baca: 3 lompatan kolom" in html
    assert "data-order-conflict='1'" in html


def test_page_block_menampilkan_overlay_read_only():
    html = bd.page_block("dok", 1, "p001.png", "Teks", {"card": {}}, [], {}, {}, None, _geometry())
    assert "class='page-canvas'" in html
    assert "data-overlay" in html
    assert "left:" in html and "top:" in html
    assert "data-overlay-toggle" in html
    assert "<input" not in html.split("data-overlay")[1].split("</div>")[0]
    assert "contenteditable" not in html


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


def test_page_block_menampilkan_tab_bukti_l4_dan_badge_presisi():
    ptrs = [
        {"card_path": "data[0]", "kategori": "data", "teks": "100.2.1.1/0583/OTDA", "status": "OK",
         "sumber": {"region_id": "body", "bbox": [133.2, 146.3, 245.9, 161.4], "kutipan_verbatim": "100.2.1.1/0583/OTDA"}},
        {"card_path": "data[1]", "kategori": "data", "teks": "2024", "status": "NO_REGION",
         "sumber": None, "catatan": "kemunculan ganda"},
    ]
    html = bd.page_block("dok", 1, "p001.png", "Teks 100.2.1.1/0583/OTDA halaman", {"card": {}}, [], {}, {},
                         None, _geometry(), pointers=ptrs)
    assert "Bukti L4 (2)" in html
    assert "bukti 2 · OK 1 · NO_REGION 1 · residual 0 · presisi 50%" in html
    assert "100.2.1.1/0583/OTDA" in html
    assert "halaman saja" in html
    assert 'data-highlight="100.2.1.1/0583/OTDA"' in html


def test_page_block_overlay_pointer_hanya_untuk_ok():
    ptrs = [
        {"card_path": "kutipan[0]", "kategori": "kutipan", "teks": "Undang-Undang 23", "status": "OK",
         "sumber": {"region_id": "body", "bbox": [10, 10, 200, 50]}},
        {"card_path": "data[0]", "kategori": "data", "teks": "2014", "status": "NO_REGION",
         "sumber": None},
    ]
    html = bd.page_block("dok", 1, "p001.png", "Teks", {"card": {}}, [], {}, {},
                         None, _geometry(), pointers=ptrs)
    assert "ov-ptr-kutipan" in html
    assert "<b>kutipan[0]</b>" in html
    # NO_REGION tidak boleh memiliki bbox/span overlay pointer
    assert "ov-ptr-data" not in html
    assert "<b>data[0]</b>" not in html


def test_page_block_residual_terpisah_dan_bukan_bukti():
    ptrs = [
        {"card_path": "kutipan[0]", "kategori": "kutipan", "teks": "Teks kutipan", "status": "OK",
         "sumber": {"region_id": "body", "bbox": [10, 10, 100, 40]}},
        {"card_path": "data[0]", "kategori": "data", "teks": "Angka citra", "status": "L0_GAP",
         "catatan": "hanya ada di citra"},
    ]
    html = bd.page_block("dok", 1, "p001.png", "Teks", {"card": {}}, [], {}, {},
                         None, _geometry(), pointers=ptrs)
    # Bukti hanya 1 (OK), bukan 2
    assert "Bukti L4 (1)" in html
    assert "Residual halaman ini (bukan bukti)" in html
    assert "Angka citra" in html
    # Residual tidak ada di tabel bukti utama
    assert "<span class='badge warn'>L0_GAP</span>" in html


def test_page_block_halaman_residual_only():
    ptrs = [
        {"card_path": "data[0]", "kategori": "data", "teks": "Rp11.682", "status": "L0_GAP",
         "catatan": "hanya ada di citra"},
    ]
    html = bd.page_block("dok", 11, "p011.png", "", {"card": {}}, [], {}, {},
                         None, _geometry(), pointers=ptrs)
    assert "residual-only — tidak menjadi slide kandidat" in html
    assert "Bukti L4 (0)" in html
    assert "Tidak ada bukti ber-region/halaman pada halaman ini." in html
    assert "Residual halaman ini (bukan bukti)" in html


def test_page_block_l6_ids_and_residual_only_title():
    # Halaman slide kandidat normal
    html1 = bd.page_block("dok", 2, "p002.png", "Teks", {"card": {}}, [], {}, {},
                          None, _geometry(), l6_id="SRC-001", slide_id="S-002")
    assert "<h2>Halaman 2 — SRC-001 · S-002</h2>" in html1

    # Halaman SRC-009 hlm 11 (residual-only, tanpa slide)
    html2 = bd.page_block("dok", 11, "p011.png", "Teks", {"card": {}}, [], {}, {},
                          None, _geometry(), l6_id="SRC-009", slide_id=None)
    assert "<h2>Halaman 11 — SRC-009 · tanpa slide</h2>" in html2


def test_page_block_layout_model_regions_and_edges():
    l_model = {
        "page": 1,
        "archetype": "TWO_COLUMNS",
        "confidence": 0.95,
        "evidence": "2 region vertikal terpisah",
        "order_mode": "reading_order",
        "regions": [
            {"role": "col_left", "archetype": "TEXT", "block_ids": [1], "bbox": [10, 10, 200, 400]},
            {"role": "col_right", "archetype": "TEXT", "block_ids": [2], "bbox": [210, 10, 400, 400]},
        ],
        "edges": [
            {"from": 1, "to": 2, "evidence": "reading_flow"}
        ],
    }
    geom = {
        "width": 500, "height": 400,
        "blocks": [
            {"id": 1, "type": "text", "bbox": [10, 10, 200, 200], "order": 1, "lines": [{"text": "Isi kolom kiri"}]},
            {"id": 2, "type": "text", "bbox": [210, 10, 400, 200], "order": 2, "lines": [{"text": "Isi kolom kanan"}]},
        ]
    }
    html = bd.page_block("dok", 1, "p001.png", "Teks", {"card": {}}, [], {}, {},
                          None, geom, layout_model=l_model)
    assert "Tata letak (2 region · 1 edge)" in html
    assert "Model kanonik <code>storage/layout</code>: <strong>TWO_COLUMNS</strong>" in html
    assert "Relasi Visual / Alur (1 edge)" in html
    assert "Region 1: <code>col_left</code>" in html
    assert "Isi kolom kiri" in html


def test_page_block_layout_fallback_geometri():
    # Model layout tanpa regions -> fallback ke layout geometri dasar (_geometry memiliki 2 kolom)
    l_model = {"page": 1, "regions": []}
    geom = _geometry()
    html = bd.page_block("dok", 1, "p001.png", "Teks", {"card": {}}, [], {}, {},
                          None, geom, layout_model=l_model)
    assert "Tata letak (2 kolom)" in html
    assert "Model layout L1+ tidak memiliki region terdeteksi; fallback ke layout geometri dasar." in html


def test_build_reproducible_output(tmp_path, monkeypatch):
    from pathlib import Path
    import common
    monkeypatch.setattr(bd, "DIFF_DIR", tmp_path)
    review = {
        "source": Path("dummy.pdf"), "file": "dummy.pdf", "slug": "dummy",
        "texts": {1: "Teks halaman satu"}, "elements": {}, "weak_map": {},
        "geometry": {}, "counts": {"error": 0, "warning": 0, "info": 0},
        "verdict": "PASS", "conflict_pages": [], "column_pages": [],
        "items": [{"page": 1, "entry": {}, "findings": []}],
    }
    monkeypatch.setattr(bd, "render_pages_pdf", lambda slug, src, reuse: (1, ["p001.png"]))
    monkeypatch.setattr(common, "source_path", lambda m: Path("dummy.pdf"))
    monkeypatch.setattr(common, "baseline_pages", lambda src: ["Teks baseline"])

    bd.build_doc("dummy", {"file": "dummy.pdf", "source": {"path": "dummy.pdf"}},
                 [{"slug": "dummy", "file": "dummy.pdf"}],
                 review, reuse=True, reproducible=True, manifest_sha="abc123456789xyz")
    html = (tmp_path / "dummy.html").read_text(encoding="utf-8")
    assert "reproducible (abc123456789)" in html


def test_load_pagemodel_pages():
    pages = bd.load_pagemodel_pages("0583-surat-ke-uke-i-lingkup-kemendagri-dan-bnpp-terkait-rekomendasi-ar")
    assert len(pages) == 2
    assert 1 in pages and 2 in pages
    assert "regions" in pages[1]
    assert "reading_order" in pages[1]


def test_load_identity_matches_dan_pengayaan_pointer():
    matches = bd.load_identity_matches()
    assert len(matches) > 0
    promoted = [m for m in matches.values() if m.get("status") == "PROMOTED"]
    assert len(promoted) >= 310
    assert all(m.get("v2_bbox") and len(m["v2_bbox"]) == 4 for m in promoted)

    ptrs_map = bd.load_pointers("0583-surat-ke-uke-i-lingkup-kemendagri-dan-bnpp-terkait-rekomendasi-ar")
    assert 1 in ptrs_map
    page1_ptrs = ptrs_map[1]
    promoted_ptrs = [p for p in page1_ptrs if p.get("evolution_status") == "PROMOTED"]
    assert len(promoted_ptrs) == 1
    assert promoted_ptrs[0]["card_path"] == "data[2]"
    assert promoted_ptrs[0]["v2_bbox"] is not None
    assert promoted_ptrs[0]["v2_grid"] == "4x4:r2c2"


def test_render_overlay_promoted_pointer():
    geometry = {"width": 1000, "height": 1000, "blocks": []}
    bukti = [
        {
            "card_path": "data[5]",
            "status": "NO_REGION",
            "evolution_status": "PROMOTED",
            "v2_bbox": [100, 200, 300, 400],
            "v2_grid": "4x4:r2c2",
            "v2_score": 0.95,
            "v2_match_type": "EXACT_DENSE",
            "label": "Item Rekomendasi Regulasi",
        }
    ]
    overlay = bd.render_overlay(geometry, bukti)
    assert "ov-ptr-promoted" in overlay
    assert "data[5] ★" in overlay
    assert "PROMOTED" in overlay
    assert "4x4:r2c2" in overlay
    assert "left:10.00%" in overlay
    assert "top:20.00%" in overlay
    assert "width:20.00%" in overlay
    assert "height:20.00%" in overlay


def test_render_evidence_tab_promoted_chip_dan_koordinat():
    bukti = [
        {
            "card_path": "data[2]",
            "status": "NO_REGION",
            "evolution_status": "PROMOTED",
            "v2_bbox": [50, 100, 250, 300],
            "v2_grid": "4x4:r2c2",
            "v2_score": 0.88,
            "v2_match_type": "EXACT_DENSE",
            "label": "Poin 2",
        },
        {
            "card_path": "data[1]",
            "status": "OK",
            "evolution_status": "SAME",
            "bbox": [10, 20, 100, 200],
            "label": "Poin 1",
        }
    ]
    html_tab = bd.render_evidence_tab(bukti, [])
    assert "PROMOTED 1" in html_tab
    assert "SAME 1" in html_tab
    assert "badge promoted" in html_tab
    assert "4x4:r2c2" in html_tab
    assert "50.0,100.0,250.0,300.0" in html_tab


def test_render_pagemodel_tab_dan_reading_order():
    pm_page = {
        "page_number": 1,
        "width": 1000,
        "height": 1000,
        "regions": [
            {
                "id": "r1",
                "node_id": "r1_node_id_12345",
                "role": "header",
                "bbox": [0, 0, 1000, 100],
                "reading_order": 0,
                "children": [
                    {
                        "id": "b1",
                        "node_id": "b1_node_id_67890",
                        "role": "heading",
                        "bbox": [50, 20, 950, 80],
                        "text": "Judul Naskah",
                        "leaf": True,
                    }
                ]
            },
            {
                "id": "r2",
                "node_id": "r2_node_id_abcde",
                "role": "kutipan",
                "bbox": [50, 120, 950, 400],
                "reading_order": 1,
                "text": "Pasal 1 UU 23/2014 berbunyi...",
                "leaf": True,
            },
            {
                "id": "r3",
                "node_id": "r3_node_id_fghij",
                "role": "figure",
                "bbox": [50, 420, 950, 800],
                "reading_order": 2,
                "vector_density": 0.72,
                "leaf": True,
            }
        ],
        "reading_order": ["r1", "r2", "r3"]
    }
    html_tab = bd.render_pagemodel_tab(pm_page)
    assert "pm-summary" in html_tab
    assert "pm-stat" in html_tab
    assert "pm-tree" in html_tab
    assert "pm-reading-order" in html_tab
    assert "kutipan" in html_tab
    assert "figure" in html_tab
    assert "densitas: 0.72" in html_tab
    assert "Pasal 1 UU 23/2014 berbunyi..." in html_tab
    assert "#r1_node" in html_tab


def test_page_block_memuat_tab_pagemodel_v2():
    pm_page = {
        "page_number": 1,
        "width": 1000,
        "height": 1000,
        "regions": [
            {"id": "r1", "role": "paragraph", "bbox": [10, 10, 100, 100], "leaf": True, "text": "Halo"}
        ],
        "reading_order": ["r1"]
    }
    block = bd.page_block(
        slug="test-slug",
        page=1,
        image="page-001.png",
        text="Halo",
        card_entry={},
        findings=[],
        l2={},
        weak={},
        pagemodel_page=pm_page,
    )
    assert "data-tab='pagemodel'" in block
    assert "PageModel v2 (1)" in block
    assert "data-pane='pagemodel'" in block
    assert "PageModel v2" in block

