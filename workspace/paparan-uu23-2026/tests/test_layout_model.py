import layout_model as lm


def text_block(block_id, bbox, column=None, full_width=False, text="isi", size=11.0):
    return {
        "id": block_id, "type": "text", "bbox": list(bbox), "column": column,
        "full_width": full_width, "unassigned": column is None and not full_width,
        "lines": [{"bbox": list(bbox), "text": text, "size": size,
                   "bold": False, "italic": False, "color": "#000000", "red": False}],
    }


def table_block(block_id, bbox, cells=8):
    return {"id": block_id, "type": "table", "bbox": list(bbox), "order": block_id,
            "rows": 4, "cols": 2, "header": ["A", "B"],
            "cells": [{"row": index // 2, "col": index % 2, "bbox": list(bbox),
                       "text": f"sel {index}"} for index in range(cells)]}


def geometry(blocks, columns=(), images=(), width=960, height=540):
    return {
        "page": 1, "width": width, "height": height,
        "columns": [{"id": index, "x0": x0, "x1": x0 + 300, "blocks": 1}
                    for index, x0 in enumerate(columns, start=1)],
        "blocks": list(blocks), "images": list(images), "pairs": [], "conflict": {},
    }


def drawings(edges=(), cards=(), segments=0):
    return {
        "segments": [], "segment_count": segments, "rect_count": 0,
        "card_groups": list(cards),
        "edges": [{"from": left, "to": right, "segments": 1, "directed": False,
                   "evidence": "line"} for left, right in edges],
    }


def test_split_regions_judul_badan_kaki():
    blocks = [
        text_block(1, (40, 20, 920, 60), text="JUDUL", size=20, full_width=True),
        text_block(2, (40, 200, 400, 260)),
        text_block(3, (40, 500, 300, 515), text="5", size=8),
    ]
    regions = lm.split_regions(blocks, 960, 540)
    assert [block["id"] for block in regions["title"]] == [1]
    assert [block["id"] for block in regions["body"]] == [2]
    assert [block["id"] for block in regions["footer"]] == [3]


def test_judul_kompak_besar_dikenali():
    blocks = [
        text_block(1, (40, 40, 280, 80), text="Detail Isu Strategis", size=22),
        text_block(2, (40, 160, 900, 220), text="Uraian isi halaman", size=10),
    ]
    result = lm.page_layout(geometry(blocks), drawings())
    roles = [(region["role"], region["block_ids"]) for region in result["regions"]]
    assert ("title", [1]) in roles


def test_table_dominan_dikenali():
    page = geometry([
        text_block(1, (40, 30, 900, 60), text="Judul", size=18, full_width=True),
        text_block(2, (40, 420, 400, 470), text="Catatan"),
        table_block(3, (40, 100, 920, 400)),
    ])
    result = lm.page_layout(page, drawings())
    assert result["archetype"] == "TABLE"
    assert result["order_mode"] == "row-major-table"
    assert result["regions"][0]["role"] == "title"


def test_tabel_kecil_tersebar_bukan_table():
    blocks = [text_block(index, (40, 100 + 40 * index, 700, 130 + 40 * index),
                         text=f"Paragraf {index}") for index in range(6)]
    blocks.append(table_block(20, (40, 400, 240, 460), cells=12))
    result = lm.page_layout(geometry(blocks), drawings())
    assert result["archetype"] != "TABLE"


def test_relation_cards_dari_dua_kolom_berpasangan():
    blocks = [
        text_block(1, (40, 30, 900, 60), text="Judul", size=18, full_width=True),
        text_block(2, (40, 120, 380, 180), column=1, text="Isu A"),
        text_block(3, (500, 120, 840, 180), column=2, text="Arah A"),
        text_block(4, (40, 220, 380, 280), column=1, text="Isu B"),
        text_block(5, (500, 220, 840, 280), column=2, text="Arah B"),
    ]
    result = lm.page_layout(geometry(blocks, columns=(40, 500)), drawings())
    assert result["archetype"] == "RELATION_CARDS"
    assert result["order_mode"] == "row-major"
    assert len(result["bands"]) == 2


def test_matriks_2x2_dari_kartu_berulang():
    cards = [{
        "width": 260, "height": 100, "count": 4,
        "bboxes": [[40, 100, 300, 200], [340, 100, 600, 200],
                   [40, 220, 300, 320], [340, 220, 600, 320]],
    }]
    result = lm.page_layout(geometry([]), drawings(cards=cards))
    assert result["archetype"] == "MATRIX_2X2"
    assert result["order_mode"] == "row-major"


def test_card_grid_3x3():
    bboxes = [[40 + 300 * col, 100 + 130 * row, 280 + 300 * col, 200 + 130 * row]
              for row in range(3) for col in range(3)]
    cards = [{"width": 240, "height": 100, "count": 9, "bboxes": bboxes}]
    result = lm.page_layout(geometry([]), drawings(cards=cards))
    assert result["archetype"] == "CARD_GRID"
    assert result["order_mode"] == "row-major"


def test_sidebar_list_dari_kolom_timpang():
    blocks = [
        text_block(1, (40, 120, 300, 180), column=1, text="Panel A"),
        text_block(2, (40, 200, 300, 260), column=1, text="Panel B"),
        text_block(3, (40, 300, 300, 360), column=1, text="Panel C"),
        text_block(4, (40, 500, 300, 560), column=1, text="Panel D"),
    ]
    blocks += [text_block(10 + index, (420, 120 + 60 * index, 900, 160 + 60 * index),
                          column=2, text=f"Butir {index}") for index in range(8)]
    result = lm.page_layout(geometry(blocks, columns=(40, 420), height=800), drawings())
    assert result["archetype"] == "SIDEBAR_LIST"
    assert result["order_mode"] == "column-major"


def test_diagram_dari_kepadatan_segmen():
    blocks = [text_block(index, (100 + 150 * index, 200, 220 + 150 * index, 260))
              for index in range(5)]
    result = lm.page_layout(geometry(blocks), drawings(segments=60))
    assert result["archetype"] == "DIAGRAM"
    assert result["order_mode"] == "graph"


def test_quote_dan_statement_dari_teks_besar():
    blocks = [text_block(1, (80, 200, 880, 280), text="Pernyataan", size=24),
              text_block(2, (80, 300, 880, 340), text="Penjelas", size=20)]
    result = lm.page_layout(geometry(blocks), drawings())
    assert result["archetype"] == "QUOTE"
    assert result["order_mode"] == "linear"

    rows = [text_block(index, (80, 120 + 80 * index, 880, 180 + 80 * index),
                       text="Baris besar", size=20) for index in range(4)]
    statement = lm.page_layout(geometry(rows), drawings())
    assert statement["archetype"] == "STATEMENT"
    assert statement["order_mode"] == "linear"


def test_hierarki_tanpa_konektor_dari_tingkatan():
    blocks = [text_block(1, (400, 100, 560, 140), text="Induk")]
    blocks += [text_block(2 + index, (100 + 300 * index, 200, 260 + 300 * index, 240))
               for index in range(3)]
    blocks += [text_block(5 + index, (40 + 140 * index, 300, 150 + 140 * index, 340))
               for index in range(5)]
    result = lm.page_layout(geometry(blocks), drawings())
    assert result["archetype"] == "HIERARCHY"
    assert result["order_mode"] == "tree"


def test_hierarki_dari_simpul_bercabang():
    blocks = [
        text_block(1, (400, 100, 560, 140), text="Induk"),
        text_block(2, (100, 240, 260, 280), text="Anak 1"),
        text_block(3, (400, 240, 560, 280), text="Anak 2"),
        text_block(4, (700, 240, 860, 280), text="Anak 3"),
    ]
    result = lm.page_layout(geometry(blocks), drawings(edges=[(1, 2), (1, 3), (1, 4)]))
    assert result["archetype"] == "HIERARCHY"
    assert result["order_mode"] == "tree"
    assert result["features"]["edges"] == 3


def test_alur_rantai_dan_siklus():
    chain = [text_block(index, (100 * index, 200, 100 * index + 80, 240))
             for index in (1, 2, 3)]
    flow = lm.page_layout(geometry(chain), drawings(edges=[(1, 2), (2, 3)]))
    assert flow["archetype"] == "PROCESS_FLOW"
    assert flow["order_mode"] == "flow"

    cycle = lm.page_layout(geometry(chain), drawings(edges=[(1, 2), (2, 3), (1, 3)]))
    assert cycle["archetype"] == "CYCLE"


def test_timeline_dari_blok_bertahun():
    blocks = [
        text_block(1, (40, 200, 240, 240), column=1, text="2019"),
        text_block(2, (360, 200, 560, 240), column=2, text="2021"),
        text_block(3, (680, 200, 880, 240), column=3, text="2024"),
    ]
    result = lm.page_layout(geometry(blocks, columns=(40, 360, 680)), drawings())
    assert result["archetype"] in ("TIMELINE", "HORIZONTAL_TIMELINE")
    assert result["order_mode"] in ("linear", "linear-horizontal")


def test_kpi_dan_piramida():
    kpi_blocks = [text_block(index, (40 + 200 * index, 120, 200 + 200 * index, 200),
                             text=f"{index * 25}%", size=24) for index in range(3)]
    kpi_blocks += [text_block(10 + index, (40, 300 + 20 * index, 900, 320 + 20 * index),
                              text="keterangan panjang tanpa angka", size=9)
                   for index in range(4)]
    assert lm.page_layout(geometry(kpi_blocks), drawings())["archetype"] == "KPI_STAT"

    pyramid_blocks = [
        text_block(1, (380, 100, 580, 140), text="Puncak"),
        text_block(2, (280, 180, 680, 220), text="Tengah"),
        text_block(3, (180, 260, 780, 300), text="Dasar"),
    ]
    assert lm.page_layout(geometry(pyramid_blocks), drawings())["archetype"] == "PYRAMID"


def test_quote_dan_list_berbutir():
    quote = [text_block(1, (80, 200, 880, 320), text="Pernyataan panjang", size=20)]
    assert lm.page_layout(geometry(quote), drawings())["archetype"] == "QUOTE"

    bullets = [text_block(index, (80, 120 + 40 * index, 700, 150 + 40 * index),
                          text=f"• butir {index}") for index in range(5)]
    assert lm.page_layout(geometry(bullets), drawings())["archetype"] == "LIST_BULLETS"


def test_conf_low_dan_alternatif_dicatat():
    page = geometry([text_block(1, (40, 30, 900, 60), text="Judul", full_width=True)])
    result = lm.page_layout(page, drawings())
    assert "alternatives" in result or result["archetype"] == "STATEMENT"
    assert 0.0 <= result["confidence"] <= 1.0
    assert result["features"]["blocks"] >= 0
