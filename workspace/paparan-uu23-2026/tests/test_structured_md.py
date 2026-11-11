from collections import Counter

import build_structured_md as bs


def text_block(block_id, bbox, text="isi", column=None, full_width=False, order=0):
    return {
        "id": block_id, "type": "text", "bbox": list(bbox), "column": column,
        "full_width": full_width, "unassigned": column is None and not full_width,
        "order": order,
        "lines": [{"bbox": list(bbox), "text": text, "size": 11.0,
                   "bold": False, "italic": False, "color": "#000000", "red": False}],
    }


def table_block(block_id, bbox, cells, rows=2, cols=2, order=99):
    return {
        "id": block_id, "type": "table", "bbox": list(bbox), "order": order,
        "rows": rows, "cols": cols, "header": [cells[0][0], cells[0][1]],
        "cells": [{"row": row, "col": col, "bbox": list(bbox), "text": cells[row][col]}
                  for row in range(rows) for col in range(cols)],
    }


def geometry(blocks, width=960, height=540):
    return {"page": 1, "width": width, "height": height, "blocks": blocks,
            "columns": [], "images": [], "pairs": [], "conflict": {"is_conflict": False}}


def layout(archetype, title=(), body=(), footer=(), order_mode="linear"):
    region_list = []
    for role, ids in (("title", title), ("body", body), ("footer", footer)):
        if ids:
            region_list.append({"role": role, "archetype": role.upper(),
                                "block_ids": list(ids), "bbox": [0, 0, 1, 1]})
    return {"archetype": archetype, "confidence": 0.8, "order_mode": order_mode,
            "regions": region_list, "bands": [], "edges": [], "drawings": {"card_groups": []}}


def test_tokenize_mengabaikan_sintaks_markdown_dan_komentar():
    text = "<!-- halaman 1 -->\n| A | B |\n| --- | --- |\n\n- butir"
    assert bs.tokenize(text) == Counter({"a": 1, "b": 1, "butir": 1})


def test_md_table_meng_escape_pipe():
    markdown = bs.md_table(["A|B", ""], [["C|D", "E"]])
    assert "\\|" in markdown
    assert markdown.splitlines()[1].count("---") == 2


def test_render_page_tabel_verbatim_dan_gate():
    blocks = [
        text_block(1, (40, 20, 900, 60), text="Judul", full_width=True, order=1),
        text_block(2, (40, 100, 900, 130), text="Catatan tabel", order=2),
        table_block(3, (40, 200, 900, 400), [["A", "B"], ["1", "2"]], order=3),
        text_block(4, (40, 450, 900, 480), text="Setelah tabel", order=4),
    ]
    page_geometry = geometry(blocks)
    page_layout = layout("TABLE", title=[1], body=[2, 4])
    markdown, report = bs.render_page("dok", 1, page_layout, page_geometry)
    assert report["gate"]["pass"] is True
    assert report["tables"] == 1
    assert "| A | B |" in markdown
    assert "| 1 | 2 |" in markdown
    assert markdown.index("Catatan tabel") < markdown.index("| A | B |") < markdown.index("Setelah tabel")


def test_render_page_kartu_relasi_memakai_header_dan_baris():
    blocks = [
        text_block(1, (40, 20, 900, 60), text="Judul", full_width=True),
        text_block(2, (40, 90, 300, 120), text="Isu", column=1),
        text_block(3, (500, 90, 800, 120), text="Arah", column=2),
        text_block(4, (40, 160, 300, 240), column=1,
                   text="Uraian isu yang panjang sekali untuk mengisi sel kiri"),
        text_block(5, (500, 160, 800, 240), column=2,
                   text="Uraian arah yang panjang sekali untuk mengisi sel kanan"),
    ]
    page_geometry = geometry(blocks)
    page_layout = layout("RELATION_CARDS", title=[1], body=[2, 3, 4, 5],
                         order_mode="row-major")
    markdown, report = bs.render_page("dok", 1, page_layout, page_geometry)
    assert report["gate"]["pass"] is True
    assert "| Isu | Arah |" in markdown
    assert "| Uraian isu" in markdown


def test_render_page_sidebar_mengubah_urutan():
    blocks = [
        text_block(1, (40, 20, 900, 60), text="Judul", full_width=True, order=1),
        text_block(2, (40, 120, 300, 150), text="Panel A", column=1, order=2),
        text_block(3, (500, 120, 900, 150), text="Butir A", column=2, order=3),
        text_block(4, (40, 200, 300, 230), text="Panel B", column=1, order=4),
        text_block(5, (500, 200, 900, 230), text="Butir B", column=2, order=5),
        text_block(6, (500, 280, 900, 310), text="Butir C", column=2, order=6),
    ]
    page_geometry = geometry(blocks)
    page_layout = layout("SIDEBAR_LIST", title=[1], body=[2, 3, 4, 5, 6],
                         order_mode="column-major")
    markdown, report = bs.render_page("dok", 1, page_layout, page_geometry)
    assert report["gate"]["pass"] is True
    assert report["order_changed"] is True
    assert markdown.index("Panel A") < markdown.index("Panel B") < markdown.index("Butir A")


def test_gate_menandai_teks_hilang():
    blocks = [text_block(1, (40, 20, 900, 60), text="Judul", full_width=True)]
    page_geometry = geometry(blocks)
    used = {"block:1"}
    report = bs.gate_report("<!-- halaman 1 -->\n\n", page_geometry, used)
    assert report["pass"] is False
    assert "judul" in dict(report["missing_tokens"])


def test_compose_document_mempertahankan_frontmatter_dan_lampiran():
    original = (
        "---\njudul: Uji\nvarian: asli\n---\n\n"
        "isi lama\n\n## Lampiran OCR\n\nhasil ocr\n"
    )
    structured = bs.compose_document(
        original, ["<!-- halaman 1 -->\n\nisi baru"],
        {"varian": "terstruktur-b1", "jumlah_halaman": 1},
    )
    assert structured.startswith("---\n")
    assert "varian: terstruktur-b1" in structured
    assert "isi baru" in structured
    assert "isi lama" not in structured
    assert "## Lampiran OCR" in structured
    assert "hasil ocr" in structured


def test_render_page_dengan_pagemodel_v2():
    blocks = [
        text_block(1, (40, 20, 900, 60), text="Judul Paparan", full_width=True, order=1),
        text_block(2, (40, 100, 900, 130), text="• Poin daftar", order=2),
    ]
    page_geometry = geometry(blocks)
    page_layout = layout("BULLET_LIST", title=[1], body=[2])
    pagemodel_page = {
        "page": 1,
        "width": 960.0,
        "height": 540.0,
        "regions": [
            {
                "node_id": "a" * 64,
                "node_type": "region",
                "struct_path": "page/title/0",
                "bbox": [40.0, 20.0, 900.0, 60.0],
                "role": "title",
                "children": [
                    {
                        "node_id": "b" * 64,
                        "node_type": "block",
                        "struct_path": "page/title/0/block/0",
                        "bbox": [40.0, 20.0, 900.0, 60.0],
                        "role": "title",
                        "text": "Judul Paparan",
                        "children": [],
                    }
                ],
            },
            {
                "node_id": "c" * 64,
                "node_type": "region",
                "struct_path": "page/body/0",
                "bbox": [40.0, 100.0, 900.0, 130.0],
                "role": "body",
                "children": [
                    {
                        "node_id": "d" * 64,
                        "node_type": "block",
                        "struct_path": "page/body/0/block/0",
                        "bbox": [40.0, 100.0, 900.0, 130.0],
                        "role": "body",
                        "text": "• Poin daftar",
                        "children": [
                            {
                                "node_id": "e" * 64,
                                "node_type": "list_item",
                                "struct_path": "page/body/0/block/0/list_item/0",
                                "bbox": [40.0, 100.0, 900.0, 130.0],
                                "role": "line",
                                "text": "• Poin daftar",
                            }
                        ],
                    }
                ],
            },
        ],
    }
    markdown, report = bs.render_page("dok", 1, page_layout, page_geometry, pagemodel_page=pagemodel_page)
    assert report["gate"]["pass"] is True
    assert report["order_mode"] == "pagemodel-v2"
    assert "Judul Paparan" in markdown
    assert "* • Poin daftar" in markdown
