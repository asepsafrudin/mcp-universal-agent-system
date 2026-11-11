import build_page_diff_html as bd
import spatial


class Rect:
    def __init__(self, width, height):
        self.width = width
        self.height = height


class Header:
    def __init__(self, names):
        self.names = names


class Row:
    def __init__(self, cells):
        self.cells = cells


class Table:
    def __init__(self, bbox, rows=None, values=None, header=None):
        self.bbox = bbox
        self.rows = [Row(cells) for cells in (rows or [])]
        self._values = values or []
        self.col_count = len(self.rows[0].cells) if self.rows else 0
        self.header = Header(header or [])

    def extract(self):
        return self._values


class Finder:
    def __init__(self, tables):
        self.tables = tables


class Point:
    def __init__(self, x, y):
        self.x = x
        self.y = y


class DrawRect:
    def __init__(self, x0, y0, x1, y1):
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1

    @property
    def width(self):
        return self.x1 - self.x0

    @property
    def height(self):
        return self.y1 - self.y0


class FakePage:
    def __init__(self, width, height, blocks, tables=None, number=0, drawings=None):
        self.rect = Rect(width, height)
        self._blocks = blocks
        self._tables = tables
        self._drawings = drawings or []
        self.number = number

    def get_text(self, mode):
        assert mode == "dict"
        return {"blocks": self._blocks}

    def find_tables(self):
        return None if self._tables is None else Finder(self._tables)

    def get_drawings(self):
        return self._drawings


def drawing_line(x0, y0, x1, y1, width=1.0):
    return {"items": [("l", Point(x0, y0), Point(x1, y1))], "width": width,
            "rect": DrawRect(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))}


def drawing_rect(x0, y0, x1, y1):
    return {"items": [("re", DrawRect(x0, y0, x1, y1), 1)], "width": 1.0,
            "rect": DrawRect(x0, y0, x1, y1)}


def block(x0, y0, x1, y1, *lines, size=11.0, flags=0, color=0):
    return {
        "type": 0,
        "bbox": (x0, y0, x1, y1),
        "lines": [
            {"bbox": (x0, y0 + index * 10, x1, y0 + index * 10 + 10),
             "spans": [{"text": text, "size": size, "flags": flags, "color": color}]}
            for index, text in enumerate(lines)
        ],
    }


def two_column_page():
    return FakePage(700, 400, [
        block(0, 0, 700, 20, "Judul"),
        block(40, 40, 320, 60, "Kiri satu"),
        block(40, 90, 320, 110, "Kiri dua"),
        block(380, 40, 660, 60, "Kanan satu"),
        block(380, 90, 660, 110, "Kanan dua"),
    ])


def test_page_geometry_mendeteksi_dua_kolom_dan_konflik():
    geometry = spatial.page_geometry(two_column_page())
    assert [column["id"] for column in geometry["columns"]] == [1, 2]
    assert geometry["conflict"]["is_conflict"] is True
    assert geometry["conflict"]["switches"] >= 3
    orders = {block["id"]: block["order"] for block in geometry["blocks"]}
    assert [orders[index] for index in range(1, 6)] == [1, 2, 3, 4, 5]
    spatial_ranks = {block["id"]: block["order_spatial"] for block in geometry["blocks"]}
    assert spatial_ranks[3] == 4 and spatial_ranks[4] == 3


def test_page_geometry_menandai_blok_selebar_halaman():
    geometry = spatial.page_geometry(two_column_page())
    header = geometry["blocks"][0]
    assert header["full_width"] is True and header["column"] is None
    narrow = geometry["blocks"][1]
    assert narrow["full_width"] is False and narrow["column"] == 1


def test_page_geometry_satu_kolom_tanpa_konflik():
    page = FakePage(700, 400, [block(40, 40, 320, 60, f"Baris {index}") for index in range(5)])
    geometry = spatial.page_geometry(page)
    assert geometry["columns"] == []
    assert geometry["conflict"]["is_conflict"] is False


def test_page_geometry_mengabaikan_teks_dalam_tabel_dan_margin():
    page = FakePage(
        700, 400,
        [
            block(0, 0, 700, 10, "3"),
            block(10, 60, 300, 80, "sel tabel"),
            block(0, 320, 700, 360, "Narasi penutup"),
        ],
        tables=[Table((0, 50, 700, 300))],
    )
    geometry = spatial.page_geometry(page)
    texts = [
        line["text"]
        for item in geometry["blocks"] if item["type"] == "text"
        for line in item["lines"]
    ]
    assert texts == ["Narasi penutup"]
    assert any(item["type"] == "table" for item in geometry["blocks"])


def test_page_geometry_menyalin_gambar_dari_elements():
    elements = {
        "images": [{"bbox": [100, 100, 300, 260], "kind": "embedded_scan",
                    "area_ratio": 0.2, "aspect": 0.7}],
        "pairs": [{"image_bbox": [100, 100, 300, 260], "callout_bbox": [320, 120, 600, 300],
                   "side": "kanan", "gap": 20.0, "callout_excerpt": "Isi"}],
    }
    geometry = spatial.page_geometry(FakePage(700, 400, []), elements)
    assert geometry["images"][0]["kind"] == "embedded_scan"
    assert geometry["images"][0]["bbox"] == [100.0, 100.0, 300.0, 260.0]
    assert geometry["pairs"][0]["side"] == "kanan"


def test_percent_box_mengubah_poin_ke_persen():
    assert bd.percent_box([0, 0, 350, 200], 700, 400) == (
        "left:0.00%;top:0.00%;width:50.00%;height:50.00%"
    )
    assert bd.percent_box([100, 100, 300, 260], 700, 400) == (
        "left:14.29%;top:25.00%;width:28.57%;height:40.00%"
    )


def test_render_overlay_hanya_penanda_tanpa_kontrol():
    geometry = spatial.page_geometry(two_column_page())
    overlay = bd.render_overlay(geometry)
    assert "data-overlay" in overlay
    assert "pointer-events" not in overlay
    assert "<input" not in overlay
    assert "<button" not in overlay
    assert "contenteditable" not in overlay
    assert overlay.count("<span class='ov") == len(geometry["blocks"])


def test_render_overlay_kosong_tidak_menghasilkan_markup():
    assert bd.render_overlay({"width": 700, "height": 400, "blocks": [], "images": []}) == ""


def test_render_overlay_melewati_gambar_latar():
    geometry = {"width": 700, "height": 400, "blocks": [], "images": [
        {"bbox": [0, 0, 700, 400], "kind": "background"},
        {"bbox": [10, 10, 200, 200], "kind": "figure"},
    ]}
    overlay = bd.render_overlay(geometry)
    assert overlay.count("<span class='ov") == 1


def typography_page():
    return FakePage(700, 400, [
        block(0, 0, 700, 30, "Judul", size=15.0, flags=16, color=0x9C2027),
        block(40, 40, 320, 60, "Isi kiri", size=9.5, flags=0, color=0x1F3763),
    ])


def test_page_geometry_menyimpan_tipografi_baris():
    geometry = spatial.page_geometry(typography_page())
    title = geometry["blocks"][0]["lines"][0]
    assert title["size"] == 15.0
    assert title["bold"] is True and title["italic"] is False
    assert title["color"] == "#9c2027" and title["red"] is True
    body = geometry["blocks"][1]["lines"][0]
    assert body["size"] == 9.5 and body["bold"] is False and body["red"] is False
    assert body["color"] == "#1f3763"


def test_page_geometry_menyimpan_sel_tabel():
    table = Table(
        (0, 50, 700, 300),
        rows=[[(0, 50, 350, 100), (350, 50, 700, 100)],
              [(0, 100, 350, 160), (350, 100, 700, 160)]],
        values=[["Isu", "Arah"], ["Ketimpangan", "Harmonisasi"]],
        header=["Isu", "Arah"],
    )
    page = FakePage(700, 400, [block(0, 320, 700, 360, "Narasi")], tables=[table])
    geometry = spatial.page_geometry(page)
    payload = next(item for item in geometry["blocks"] if item["type"] == "table")
    assert payload["rows"] == 2 and payload["cols"] == 2
    assert payload["header"] == ["Isu", "Arah"]
    assert payload["cells"][3]["text"] == "Harmonisasi"
    assert payload["cells"][3]["bbox"] == [350.0, 100.0, 700.0, 160.0]


def test_render_tables_memuat_sel_dan_bbox():
    table = Table(
        (0, 50, 700, 300),
        rows=[[(0, 50, 350, 100), (350, 50, 700, 100)],
              [(0, 100, 350, 160), (350, 100, 700, 160)]],
        values=[["Isu", "Arah"], ["Ketimpangan", "Harmonisasi"]],
        header=["Isu", "Arah"],
    )
    page = FakePage(700, 400, [block(0, 320, 700, 360, "Narasi")], tables=[table])
    html = bd.render_tables(spatial.page_geometry(page))
    assert "2×2" in html and "4 sel" in html
    assert ">Isu</th>" in html
    assert "bbox 350,50,700,100" in html
    assert "Harmonisasi" in html
    assert html.count(">Isu<") == 1  # baris 0 = header, tidak diulang di body


def test_render_typography_note_meringkas_ukuran():
    html = bd.render_typography_note(spatial.page_geometry(typography_page()))
    assert "2 ukuran (9.5–15.0 pt)" in html
    assert "1 baris tebal" in html and "1 baris merah" in html


def test_overlay_menampilkan_sel_dan_tipografi():
    table = Table(
        (0, 50, 700, 300),
        rows=[[(0, 50, 350, 100), (350, 50, 700, 100)]],
        values=[["Isu", "Arah"]],
        header=["Isu", "Arah"],
    )
    page = FakePage(700, 400, [block(0, 0, 700, 30, "Judul", size=15.0, flags=16)],
                    tables=[table])
    overlay = bd.render_overlay(spatial.page_geometry(page))
    assert "ov-cell" in overlay
    assert "15.0 pt" in overlay and "tebal" in overlay


def test_drawings_features_mengambil_konektor_dan_kartu():
    page = FakePage(700, 400, [], drawings=[
        drawing_line(10, 10, 200, 10),
        drawing_line(10, 20, 20, 20),
        drawing_line(10, 30, 200, 30, width=4.0),
        drawing_rect(40, 100, 140, 160),
        drawing_rect(300, 100, 400, 160),
        drawing_rect(40, 250, 140, 310),
    ])
    features = spatial.drawings_features(page, [])
    assert features["segment_count"] == 1
    assert features["card_groups"][0]["count"] == 3
    assert abs(features["card_groups"][0]["width"] - 100.0) <= 6.0


def test_drawings_features_memakai_rect_gambar_utuh():
    curves = [
        {"items": [("c", Point(40, 100), Point(60, 140), Point(280, 140), Point(300, 220))],
         "width": 0, "rect": DrawRect(40, 100, 300, 220)},
        {"items": [("c", Point(340, 100), Point(360, 140), Point(580, 140), Point(600, 220))],
         "width": 0, "rect": DrawRect(340, 100, 600, 220)},
        {"items": [("c", Point(40, 260), Point(60, 300), Point(280, 300), Point(300, 380))],
         "width": 0, "rect": DrawRect(40, 260, 300, 380)},
    ]
    features = spatial.drawings_features(FakePage(960, 540, [], drawings=curves), [])
    assert features["rect_count"] == 3
    assert features["card_groups"][0]["count"] == 3


def test_drawings_features_membuang_isi_tabel():
    page = FakePage(700, 400, [], drawings=[
        drawing_line(10, 10, 200, 10),
        drawing_rect(40, 100, 140, 160),
    ])
    features = spatial.drawings_features(page, [(0, 0, 300, 300)])
    assert features["segment_count"] == 0
    assert features["card_groups"] == []


def test_attach_edges_menghubungkan_blok_terdekat():
    blocks = [{"id": 1, "bbox": [0, 0, 100, 50]},
              {"id": 2, "bbox": [200, 0, 300, 50]},
              {"id": 3, "bbox": [500, 0, 600, 50]}]
    edges = spatial.attach_edges(
        [{"p1": [100, 25], "p2": [200, 25], "length": 100.0},
         {"p1": [450, 25], "p2": [460, 25], "length": 10.0}],
        blocks,
    )
    assert len(edges) == 1
    assert edges[0]["from"] == 1 and edges[0]["to"] == 2
    assert edges[0]["sample"]["p1"] == [100, 25]


def test_band_groups_mengelompokkan_baris_visual():
    blocks = [
        {"id": 1, "bbox": [40, 40, 300, 80], "column": 1},
        {"id": 2, "bbox": [500, 45, 800, 85], "column": 2},
        {"id": 3, "bbox": [40, 120, 300, 160], "column": 1},
        {"id": 4, "bbox": [500, 125, 800, 165], "column": 2},
    ]
    bands = spatial.band_groups(blocks)
    assert len(bands) == 2
    assert [len(band) for band in bands] == [2, 2]


def test_geometry_layout_memisahkan_kolom():
    geometry = spatial.page_geometry(two_column_page())
    layout = spatial.geometry_layout(geometry)
    assert layout["full_top"] == ["Judul"]
    assert [column["blocks"] for column in layout["columns"]] == [
        ["Kiri satu", "Kiri dua"],
        ["Kanan satu", "Kanan dua"],
    ]
