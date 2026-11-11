import jinja2
import pytest

import render_layout as rl


def text_block(block_id, bbox, text="isi", column=None, full_width=False):
    return {
        "id": block_id, "type": "text", "bbox": list(bbox), "column": column,
        "full_width": full_width, "unassigned": column is None and not full_width,
        "lines": [{"bbox": list(bbox), "text": text, "size": 11.0,
                   "bold": False, "italic": False, "color": "#000000", "red": False}],
    }


def table_block(block_id, bbox, cells, rows=2, cols=2):
    return {
        "id": block_id, "type": "table", "bbox": list(bbox), "rows": rows, "cols": cols,
        "header": ["A", "B"],
        "cells": [{"row": row, "col": col, "bbox": list(bbox), "text": cells[row][col]}
                  for row in range(rows) for col in range(cols)],
    }


def geometry(blocks, width=960, height=540):
    return {"page": 1, "width": width, "height": height, "blocks": blocks,
            "columns": [], "images": [], "pairs": []}


def layout(archetype, regions, bands=None, edges=None, drawings=None, order_mode="linear"):
    return {
        "archetype": archetype, "confidence": 0.8, "order_mode": order_mode,
        "regions": regions, "bands": bands or [], "edges": edges or [],
        "drawings": drawings or {"card_groups": []},
    }


def regions(title=(), body=(), footer=()):
    out = []
    for role, ids in (("title", title), ("body", body), ("footer", footer)):
        if ids:
            out.append({"role": role, "archetype": role.upper(), "block_ids": list(ids),
                        "bbox": [0, 0, 1, 1]})
    return out


@pytest.fixture()
def env():
    return jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(rl.TEMPLATE_DIR)),
        autoescape=jinja2.select_autoescape(["html", "j2"]),
        trim_blocks=True, lstrip_blocks=True,
    )


def base_case():
    blocks = [
        text_block(1, (40, 20, 900, 60), text="Judul", full_width=True),
        text_block(2, (40, 100, 400, 140), text="Isi pertama"),
        text_block(3, (40, 500, 200, 520), text="Sumber"),
        table_block(4, (40, 200, 900, 400), [["A", "B"], ["1", "2"]]),
        text_block(5, (40, 420, 400, 460), text="Isi kedua"),
    ]
    page_layout = layout("MIXED", regions(title=[1], body=[2, 5], footer=[3]))
    page_geometry = geometry(blocks)
    return blocks, page_layout, page_geometry


def test_build_context_membagi_semua_blok_dan_tabel():
    blocks, page_layout, page_geometry = base_case()
    context = rl.build_context("dok", 1, page_layout, page_geometry)
    assert [block["id"] for block in context["title"]] == [1]
    assert [block["id"] for block in context["body"]] == [2, 5]
    assert [block["id"] for block in context["footer"]] == [3]
    assert context["tables"][0]["has_header"] is True
    assert context["tables"][0]["header_cells"] == [
        {"col": 0, "text": "A"}, {"col": 1, "text": "B"}]
    assert [[cell["text"] for cell in row] for row in context["tables"][0]["body_rows"]] == [["1", "2"]]
    assert {block["id"] for block in context["title"] + context["body"] + context["footer"]} == {
        1, 2, 3, 5}


def test_blok_yang_tidak_masuk_region_tetap_dirender():
    blocks, page_layout, page_geometry = base_case()
    page_layout["regions"] = regions(title=[1], body=[2], footer=[3])
    context = rl.build_context("dok", 1, page_layout, page_geometry)
    assert 5 in [block["id"] for block in context["body"]]


def test_choose_template_dan_kontrak_slot():
    context = {"tables": [{}], "cards": [{}], "sidebar": {"left": [{}], "right": [{}]},
               "levels": [[{}], [{}]], "steps": [{}]}
    assert rl.choose_template("TABLE", context)[0] == "table.html.j2"
    assert rl.choose_template("SIDEBAR_LIST", context)[0] == "sidebar.html.j2"
    assert rl.choose_template("COVER", context)[0] == "centered.html.j2"
    relation_context = dict(context, relation_rows=[[{}, {}]])
    assert rl.choose_template("RELATION_CARDS", relation_context)[0] == "relation_cards.html.j2"
    assert rl.choose_template("UNKNOWN", context)[0] == "text.html.j2"

    empty = {"tables": [], "cards": [], "sidebar": {"left": [], "right": []},
             "levels": [[{}]], "steps": [{}]}
    template, reason = rl.choose_template("TABLE", empty)
    assert template == "text.html.j2" and "TABLE" in reason
    template, reason = rl.choose_template("HIERARCHY", empty)
    assert template == "text.html.j2" and "hierarki" in reason


def test_render_text_dan_tabel_verbatim(env):
    blocks, page_layout, page_geometry = base_case()
    context = rl.build_context("dok", 1, page_layout, page_geometry)
    context["template"] = "text.html.j2"
    html_text = env.get_template("text.html.j2").render(**context)
    report = rl.verbatim_report(rl.expected_units(page_geometry), rl.parsed_units(html_text))
    assert report["score"] == 1.0
    assert report["missing"] == [] and report["extra"] == []
    assert "Isi kedua" in html_text
    assert html_text.count('data-block-id="2"') == 1


def test_semua_template_merender_verbatim(env):
    blocks = [
        text_block(1, (40, 20, 900, 60), text="Judul", full_width=True),
        text_block(2, (40, 100, 260, 160), text="Kiri A", column=1),
        text_block(3, (40, 200, 260, 260), text="Kiri B", column=1),
        text_block(4, (500, 100, 900, 160), text="Kanan A", column=2),
        text_block(5, (500, 200, 900, 260), text="Kanan B", column=2),
    ]
    page_geometry = geometry(blocks)
    expected = rl.expected_units(page_geometry)
    page_layout = layout("PROCESS_FLOW", regions(body=[2, 3, 4, 5]),
                         edges=[{"from": 2, "to": 3}, {"from": 3, "to": 4}],
                         order_mode="flow")
    page_layout["archetype"] = "PROCESS_FLOW"
    context = rl.build_context("dok", 1, page_layout, page_geometry)
    context["template"] = "flow.html.j2"
    for template in ("text.html.j2", "cards.html.j2", "relation_cards.html.j2",
                     "sidebar.html.j2", "hierarchy.html.j2", "flow.html.j2",
                     "centered.html.j2", "table.html.j2", "poster.html.j2"):
        html_text = env.get_template(template).render(**context)
        report = rl.verbatim_report(expected, rl.parsed_units(html_text))
        assert report["score"] == 1.0, (template, report)


def test_relation_grid_memisahkan_header_dan_baris(env):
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
    page_layout = layout("RELATION_CARDS", regions(title=[1], body=[2, 3, 4, 5]),
                         order_mode="row-major")
    context = rl.build_context("dok", 1, page_layout, page_geometry)
    assert [[block["id"] for block in cell] for cell in context["relation_headers"]] == [[2], [3]]
    assert len(context["relation_rows"]) == 1
    assert [[block["id"] for block in cell] for cell in context["relation_rows"][0]] == [[4], [5]]
    context["template"] = "relation_cards.html.j2"
    html_text = env.get_template("relation_cards.html.j2").render(**context)
    report = rl.verbatim_report(rl.expected_units(page_geometry), rl.parsed_units(html_text))
    assert report["score"] == 1.0


def test_crop_box_skala_dan_clip():
    assert rl.crop_box([0, 0, 100, 50], 100, 50, 200, 100) == (0, 0, 200, 100)
    assert rl.crop_box([-10, -10, 20, 20], 100, 50, 200, 100) == (0, 0, 40, 40)
    assert rl.crop_box([0, 0, 1, 1], 100, 50, 200, 100) is None


def test_generate_poster_images_membuat_aset(tmp_path):
    from PIL import Image

    page_png = tmp_path / "p001.png"
    Image.new("RGB", (200, 100), "white").save(page_png)
    page_geometry = {
        "width": 100, "height": 50,
        "images": [
            {"bbox": [10, 10, 60, 40], "kind": "figure", "area_ratio": 0.3},
            {"bbox": [0, 0, 100, 50], "kind": "background", "area_ratio": 1.0},
        ],
    }
    images = rl.generate_poster_images("dok", 1, page_geometry, tmp_path / "assets", page_png)
    assert len(images) == 1
    assert images[0]["kind"] == "figure"
    assert (tmp_path / "assets" / "p001-img00.jpg").exists()
    assert (tmp_path / "assets" / "p001-images.json").exists()


def test_poster_menampilkan_aset_gambar(env):
    blocks, page_layout, page_geometry = base_case()
    context = rl.build_context("dok", 1, page_layout, page_geometry)
    context["poster_images"] = [
        {"path": "assets/x.jpg", "bbox": [0, 0, 100, 50], "kind": "figure"},
    ]
    html_text = env.get_template("poster.html.j2").render(**context)
    assert "assets/x.jpg" in html_text
    assert 'data-source-image="figure"' in html_text
    report = rl.verbatim_report(rl.expected_units(page_geometry), rl.parsed_units(html_text))
    assert report["score"] == 1.0


def test_poster_memakai_posisi_sumber(env):
    blocks, page_layout, page_geometry = base_case()
    context = rl.build_context("dok", 1, page_layout, page_geometry)
    html_text = env.get_template("poster.html.j2").render(**context)
    assert "left:" in html_text and "top:" in html_text
    assert "font-size:" in html_text
    assert html_text.count("data-block-id=") == 4  # 4 blok teks, tabel via data-cell
    assert "data-template=\"poster.html.j2\"" in html_text


def test_parsed_units_memakai_atribut_bukan_label_template():
    html_text = (
        "<div class='slide'><div class='title'>Label template</div>"
        "<div data-block-id='1'>Satu  dua</div>"
        "<div data-table-id='7'><table><tr><th data-cell='0,0'>A</th></tr>"
        "<tr><td data-cell='1,0'>B</td></tr></table></div></div>"
    )
    units = rl.parsed_units(html_text)
    assert units["block:1"] == ["Satu dua"]
    assert units["cell:7:0:0"] == ["A"]
    assert units["cell:7:1:0"] == ["B"]
    assert all("Label" not in texts[0] for texts in units.values())


def test_verbatim_report_menandai_missing_mismatch_dan_ekstra():
    expected = {"block:1": {"text": "A"}, "block:2": {"text": "B"}}
    rendered = {"block:1": ["A lain"], "block:3": ["C"]}
    report = rl.verbatim_report(expected, rendered)
    assert report["score"] == 0.0
    assert report["mismatch"] == ["block:1"]
    assert report["missing"] == ["block:2"]
    assert report["extra"] == ["block:3"]


def test_similarity_report_identik_dan_bergeser():
    source = {"block:1": {"x": 0.1, "y": 0.1, "w": 0.4, "h": 0.1},
              "block:2": {"x": 0.1, "y": 0.3, "w": 0.4, "h": 0.1}}
    identical = rl.similarity_report(source, source)
    assert identical["similarity"] == 1.0
    assert identical["coverage"] == 1.0

    shifted = {"block:1": {"x": 0.5, "y": 0.5, "w": 0.4, "h": 0.1},
               "block:2": {"x": 0.5, "y": 0.7, "w": 0.4, "h": 0.1}}
    result = rl.similarity_report(source, shifted)
    assert result["similarity"] < 0.6
    assert result["order"] == 1.0


def test_order_score_mendeteksi_urutan_terbalik():
    source = {"a": {"x": 0.1, "y": 0.1, "w": 0.1, "h": 0.1},
              "b": {"x": 0.1, "y": 0.4, "w": 0.1, "h": 0.1}}
    rendered = {"a": {"x": 0.1, "y": 0.4, "w": 0.1, "h": 0.1},
                "b": {"x": 0.1, "y": 0.1, "w": 0.1, "h": 0.1}}
    result = rl.similarity_report(source, rendered)
    assert result["order"] == 0.0


def test_page_verdict():
    assert rl.page_verdict(1.0, 0.9) == "PASS"
    assert rl.page_verdict(1.0, 0.5) == "WARN"
    assert rl.page_verdict(1.0, 0.2) == "FAIL"
    assert rl.page_verdict(0.9, 0.9) == "FAIL"
    assert rl.page_verdict(1.0, None) == "UNMEASURED"
