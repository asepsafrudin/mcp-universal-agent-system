"""Tes pustaka & CLI PageModel v2 (TASK-283 / P0.1)."""

from __future__ import annotations

import json

import pytest

import build_pagemodel_v2 as bp
import common
import pagemodel_v2 as pm

FP = "a" * 64 + ":node-v2.0.0"
SCHEMA = common.PROJECT / "storage" / "pagemodel-v2" / "schema.json"

GEOMETRY = {
    "page": 1,
    "width": 960.0,
    "height": 540.0,
    "blocks": [
        {"id": 1, "type": "text", "bbox": [100.0, 10.0, 800.0, 50.0],
         "text": "JUDUL PAPARAN subjudul",
         "lines": [{"bbox": [100.0, 10.0, 800.0, 30.0], "text": "JUDUL PAPARAN"},
                   {"bbox": [100.0, 30.0, 800.0, 50.0], "text": "subjudul"}]},
        {"id": 2, "type": "text", "bbox": [100.0, 300.0, 400.0, 360.0],
         "text": "• poin pertama • poin kedua uraian bebas",
         "lines": [{"bbox": [100.0, 300.0, 400.0, 320.0], "text": "• poin pertama"},
                   {"bbox": [100.0, 320.0, 400.0, 340.0], "text": "• poin kedua"},
                   {"bbox": [100.0, 340.0, 400.0, 360.0], "text": "uraian bebas"}]},
        {"id": 3, "type": "table", "bbox": [500.0, 300.0, 900.0, 400.0],
         "rows": 2, "cols": 3, "header": ["Kepala", "Kosong", ""],
         "cells": [{"row": 0, "col": 0, "bbox": [500.0, 300.0, 600.0, 350.0], "text": "Kepala"},
                   {"row": 0, "col": 1, "bbox": [600.0, 300.0, 700.0, 350.0], "text": ""},
                   {"row": 1, "col": 0, "bbox": [500.0, 350.0, 600.0, 400.0], "text": "Nilai 12"},
                   {"row": 1, "col": 1, "bbox": [600.0, 350.0, 700.0, 400.0], "text": "Nilai 13"}]},
    ],
}

LAYOUT = {
    "page": 1,
    "archetype": "MIXED",
    "regions": [{"role": "title", "block_ids": [1], "bbox": [100.0, 10.0, 800.0, 50.0]},
                {"role": "body", "block_ids": [2], "bbox": [100.0, 300.0, 900.0, 400.0]}],
    "bands": [[1], [2]],
    "drawings": {"card_groups": []},
}

ELEMENTS = {"page": 1, "images": [{"bbox": [700.0, 60.0, 900.0, 160.0], "kind": "figure"}],
            "pairs": []}


def build(geometry=None, layout=None, elements=None):
    return pm.build_page("uji", 1, geometry or GEOMETRY, layout or LAYOUT,
                         elements or ELEMENTS, FP)


def flatten_regions(page: dict) -> list[dict]:
    return list(pm.iter_nodes(page))


# ------------------------------------------------------------------ pohon

def test_region_dan_struct_path_mengikuti_kontrak():
    page, _, _ = build()
    roles = [region["role"] for region in page["regions"]]
    assert roles == ["title", "body"]
    assert page["regions"][0]["struct_path"] == "page/title/0"
    paths = {node["struct_path"] for node in flatten_regions(page)}
    assert "page/title/0/block/0/line/0" in paths
    assert "page/body/0/block/0/line/0" in paths
    assert "page/body/0/table/0/row/0/cell/0" in paths


def test_node_id_dapat_dihitung_ulang_dari_jalur():
    page, _, _ = build()
    payload = pm.build_document("uji", FP, None, [page])
    assert pm.recompute_node_id(payload) == []


def test_geser_bbox_setengah_poin_tidak_mengubah_node_id():
    shifted = json.loads(json.dumps(GEOMETRY))
    for block in shifted["blocks"]:
        block["bbox"] = [value + 0.5 for value in block["bbox"]]
        for line in block.get("lines") or []:
            line["bbox"] = [value + 0.5 for value in line["bbox"]]
        for cell in block.get("cells") or []:
            cell["bbox"] = [value + 0.5 for value in cell["bbox"]]
    before, _, _ = build()
    after, _, _ = build(geometry=shifted)
    assert ([node["node_id"] for node in flatten_regions(before)]
            == [node["node_id"] for node in flatten_regions(after)])


def test_baris_berbutir_menjadi_list_item():
    page, units, _ = build()
    types = [child["node_type"] for child in page["regions"][1]["children"] if child["node_type"] == "block"]
    assert types == ["block"]
    body_block = page["regions"][1]["children"][0]
    assert [child["node_type"] for child in body_block["children"]] == ["list_item", "list_item", "line"]
    assert units["block:2"]["nodes"] == [body_block["node_id"]]


def test_tabel_membangun_pohon_row_cell_tanpa_sel_gabungan():
    page, units, diagnostics = build()
    table = next(node for node in flatten_regions(page) if node["node_type"] == "table")
    assert [row["struct_path"] for row in table["children"]] == [
        "page/body/0/table/0/row/0", "page/body/0/table/0/row/1"]
    assert len(table["children"][0]["children"]) == 2
    assert [key for key in units if key.startswith("cell:")] == [
        "cell:3:0:0", "cell:3:1:0", "cell:3:1:1"]
    assert diagnostics["merged_or_missing_cells"] == 2


def test_kartu_memakai_node_type_region_dan_role_card():
    layout = json.loads(json.dumps(LAYOUT))
    layout["drawings"]["card_groups"] = [
        {"width": 350.0, "height": 70.0, "count": 2,
         "bboxes": [[100.0, 295.0, 450.0, 365.0], [460.0, 295.0, 940.0, 405.0]]}]
    page, _, diagnostics = build(layout=layout)
    body = page["regions"][1]
    cards = [child for child in body["children"] if child["role"] == "card"]
    assert len(cards) == 1
    assert cards[0]["node_type"] == "region"
    assert cards[0]["struct_path"] == "page/body/0/card/0"
    assert cards[0]["children"][0]["struct_path"] == "page/body/0/card/0/block/0"
    assert diagnostics["cards"] == 1


def test_figure_dan_caption_dari_pasangan_callout():
    elements = json.loads(json.dumps(ELEMENTS))
    elements["pairs"] = [{"image_bbox": [700.0, 60.0, 900.0, 160.0], "side": "right",
                          "gap": 4.0, "callout_excerpt": "Gambar 1"}]
    page, _, _ = build(elements=elements)
    figure = next(node for node in flatten_regions(page) if node["node_type"] == "figure")
    assert figure["struct_path"] == "page/body/0/figure/0"
    assert figure["children"][0]["node_type"] == "caption"
    assert figure["children"][0]["text"] == "Gambar 1"


def test_sel_gabungan_memiliki_rowspan_dan_colspan():
    page, _, diagnostics = build()
    cells = [node for node in flatten_regions(page) if node["node_type"] == "cell"]
    # In GEOMETRY, row 0 col 1 spans into col 2 (colspan 2)
    spanned = [c for c in cells if c.get("colspan", 1) > 1 or c.get("rowspan", 1) > 1]
    assert len(spanned) == 2
    assert spanned[0]["colspan"] == 2
    assert spanned[1]["colspan"] == 2
    assert diagnostics["recovered_spanned_cells"] == 2


def test_figure_memiliki_vector_density():
    elements = json.loads(json.dumps(ELEMENTS))
    elements["images"][0]["vector_density"] = 12.345
    page, _, _ = build(elements=elements)
    figure = next(node for node in flatten_regions(page) if node["node_type"] == "figure")
    assert figure["vector_density"] == 12.345


def test_blok_kutipan_mendapat_role_kutipan():
    semantic_page = {
        "card": {
            "kutipan": ["poin pertama"]
        }
    }
    page, _, _ = pm.build_page("uji", 1, GEOMETRY, LAYOUT, ELEMENTS, FP, semantic_page=semantic_page)
    blocks = [node for node in flatten_regions(page) if node["node_type"] == "block"]
    kutipan_blocks = [b for b in blocks if b["role"] == "kutipan"]
    assert len(kutipan_blocks) == 1
    assert "poin pertama" in kutipan_blocks[0]["text"]


def test_reading_order_sama_dengan_himpunan_leaf():
    page, _, _ = build()
    order = page["reading_order"]
    leaf_ids = [node["node_id"] for node in flatten_regions(page) if not node.get("children")]
    assert order == leaf_ids
    assert len(set(order)) == len(order) == 10


# ---------------------------------------------------------------- gerbang

def test_gerbang_cakupan_nol_unit_hilang():
    _, units, _ = build()
    gate = pm.coverage_gate(units, GEOMETRY)
    assert gate == {"missing": [], "extra": [], "duplicated": [], "mismatched": [], "expected": 5}


def test_gerbang_cakupan_menangkap_unit_hilang():
    _, units, _ = build()
    del units["block:1"]
    gate = pm.coverage_gate(units, GEOMETRY)
    assert gate["missing"] == ["block:1"]


def test_paritas_expected_units_dengan_render_layout():
    import render_layout

    assert pm.expected_units(GEOMETRY) == render_layout.expected_units(GEOMETRY)
    block = GEOMETRY["blocks"][1]
    assert pm.block_text(block) == render_layout.block_text(block)


# ------------------------------------------------------------------ skema

def test_dokumen_valid_terhadap_skema_asli():
    page, _, _ = build()
    pm.validate_document(pm.build_document("uji", FP, None, [page]), SCHEMA)


def test_dokumen_rusak_ditolak_skema():
    with pytest.raises(SystemExit):
        pm.validate_document({"schema_version": "9.9.9", "doc": "uji",
                              "source_fingerprint": FP, "pages": []}, SCHEMA)


# ------------------------------------------------------------ determinisme

def test_dua_kali_build_menghasilkan_dumps_identik():
    page_a, _, _ = build()
    reversed_geometry = json.loads(json.dumps(GEOMETRY))
    reversed_geometry["blocks"] = list(reversed(reversed_geometry["blocks"]))
    page_b, _, _ = build(geometry=reversed_geometry)
    satu = json.dumps(pm.build_document("uji", FP, None, [page_a]), sort_keys=True, ensure_ascii=False)
    dua = json.dumps(pm.build_document("uji", FP, None, [page_b]), sort_keys=True, ensure_ascii=False)
    assert satu == dua
    assert bp.serialize(pm.build_document("uji", FP, None, [page_a])) == bp.serialize(
        pm.build_document("uji", FP, None, [page_a]))


# -------------------------------------------------------------------- CLI

@pytest.fixture
def proyek(tmp_path, monkeypatch):
    storage = tmp_path / "storage"
    folders = {name: storage / name for name in ("geometry", "layout", "elements")}
    for folder in folders.values():
        folder.mkdir(parents=True)
    meta_dir = storage / "extracted" / "_meta"
    meta_dir.mkdir(parents=True)
    (folders["geometry"] / "uji.json").write_text(
        json.dumps({"slug": "uji", "pages": [GEOMETRY]}), encoding="utf-8")
    (folders["layout"] / "uji.json").write_text(
        json.dumps({"slug": "uji", "pages": [LAYOUT]}), encoding="utf-8")
    (folders["elements"] / "uji.json").write_text(
        json.dumps({"slug": "uji", "pages": [ELEMENTS]}), encoding="utf-8")
    (meta_dir / "uji.meta.json").write_text(
        json.dumps({"slug": "uji", "source": {"sha256": "a" * 64}}), encoding="utf-8")
    for name, attribute in (("geometry", "GEOMETRY_DIR"), ("layout", "LAYOUT_DIR"),
                            ("elements", "ELEMENTS_DIR")):
        monkeypatch.setattr(bp.common, attribute, folders[name])
    monkeypatch.setattr(bp.common, "META_DIR", meta_dir)
    monkeypatch.setattr(bp.common, "PROJECT", tmp_path)
    return {"root": tmp_path, "out": tmp_path / "out", "report": tmp_path / "report"}


def run_cli(monkeypatch, proyek, *extra):
    monkeypatch.setattr("sys.argv", [
        "build_pagemodel_v2.py", "--only", "uji", "--schema", str(SCHEMA),
        "--out-dir", str(proyek["out"]), "--report-dir", str(proyek["report"]), *extra])
    return bp.main()


def test_dry_run_tidak_menulis_berkas(monkeypatch, proyek):
    assert run_cli(monkeypatch, proyek) == 0
    assert not (proyek["out"] / "uji.json").exists()
    assert not (proyek["report"] / bp.MANIFEST_NAME).exists()


def test_apply_menulis_artefak_dan_manifest(monkeypatch, proyek):
    assert run_cli(monkeypatch, proyek, "--apply") == 0
    artefak = proyek["out"] / "uji.json"
    assert artefak.exists()
    manifest = json.loads((proyek["report"] / bp.MANIFEST_NAME).read_text(encoding="utf-8"))
    assert manifest["schema_version"] == pm.SCHEMA_VERSION
    assert manifest["docs"][0]["slug"] == "uji"
    assert manifest["docs"][0]["pages"] == 1
    assert (proyek["report"] / bp.REPORT_NAME).exists()


def test_apply_dua_kali_menghasilkan_sha256_identik(monkeypatch, proyek):
    run_cli(monkeypatch, proyek, "--apply")
    pertama = (proyek["out"] / "uji.json").read_bytes()
    first_manifest = (proyek["report"] / bp.MANIFEST_NAME).read_bytes()
    run_cli(monkeypatch, proyek, "--apply")
    assert (proyek["out"] / "uji.json").read_bytes() == pertama
    assert (proyek["report"] / bp.MANIFEST_NAME).read_bytes() == first_manifest


def test_analyze_moved_page_guardrail():
    import match_pagemodel_v2 as mpm
    # v1_item di halaman 1
    v1_items = [{
        "eval_item_key": "uji:1:poin[0]",
        "doc": "uji", "page": 1, "field_role": "poin",
        "card_path": "poin[0]", "text": "target text",
        "token_hash": "hash_target", "grid": "R1C1",
    }]
    # v2_item di halaman 2 tetapi tanpa bbox konkret
    v2_items_no_bbox = [{
        "eval_item_key": "uji:2:poin[0]",
        "doc": "uji", "page": 2, "field_role": "poin",
        "card_path": "poin[0]", "text": "target text",
        "token_hash": "hash_target", "grid": "R1C1",
        "bbox": None,
    }]
    res = mpm.analyze(v1_items, v2_items_no_bbox)
    statuses = [p["status"] for p in res["pairs"]]
    assert "CARD_PAGE_MISMATCH" in statuses

    # Jika leaf tujuan memiliki bbox konkret, status tetap MOVED_PAGE yang valid
    v2_items_with_bbox = [{
        "eval_item_key": "uji:2:poin[0]",
        "doc": "uji", "page": 2, "field_role": "poin",
        "card_path": "poin[0]", "text": "target text",
        "token_hash": "hash_target", "grid": "R1C1",
        "bbox": [10.0, 10.0, 100.0, 50.0],
    }]
    res_ok = mpm.analyze(v1_items, v2_items_with_bbox)
    statuses_ok = [p["status"] for p in res_ok["pairs"]]
    assert "MOVED_PAGE" in statuses_ok


def test_sel_tabel_memiliki_children_lines_ber_bbox():
    block = {
        "id": 10,
        "type": "table",
        "bbox": [100.0, 100.0, 400.0, 200.0],
        "rows": 1,
        "cols": 1,
        "cells": [
            {
                "row": 0,
                "col": 0,
                "bbox": [100.0, 100.0, 400.0, 200.0],
                "text": "Baris 1\nBaris 2",
                "lines": [
                    {"bbox": [100.0, 100.0, 300.0, 140.0], "text": "Baris 1"},
                    {"bbox": [100.0, 150.0, 320.0, 190.0], "text": "Baris 2"},
                ]
            }
        ]
    }
    node, units, recovered = pm.table_node("fp:test", 1, "page/body/0/table/0", block, "body")
    rows = node.get("children") or []
    assert len(rows) == 1
    cells = rows[0].get("children") or []
    assert len(cells) == 1
    cell = cells[0]
    assert cell["node_type"] == "cell"
    assert cell["text"] == "Baris 1 Baris 2"
    lines = cell.get("children") or []
    assert len(lines) == 2
    assert lines[0]["node_type"] == "line"
    assert lines[0]["text"] == "Baris 1"
    assert lines[0]["bbox"] == [100.0, 100.0, 300.0, 140.0]
    assert lines[1]["node_type"] == "line"
    assert lines[1]["text"] == "Baris 2"
    assert lines[1]["bbox"] == [100.0, 150.0, 320.0, 190.0]


def test_order_key_membedakan_column_rank():
    # Dua blok pada band yang sama (band 1)
    # Blok A di kolom 1 (rank 1), Blok B di kolom 2 (rank 2)
    key_col1 = pm._order_key(band=1, bbox=[50.0, 100.0, 200.0, 150.0], rank=1, ident="A", column_rank=1)
    key_col2 = pm._order_key(band=1, bbox=[500.0, 80.0, 700.0, 150.0], rank=1, ident="B", column_rank=2)
    # Kolom 1 harus mendahului Kolom 2 meski y0 kolom 2 sedikit lebih atas di band yang sama
    assert key_col1 < key_col2


