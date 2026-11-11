import layout_model as lm


def text_block(block_id, bbox, column=None, full_width=False, text="isi", size=11.0):
    return {
        "id": block_id, "type": "text", "bbox": list(bbox), "column": column,
        "full_width": full_width, "unassigned": column is None and not full_width,
        "lines": [{"bbox": list(bbox), "text": text, "size": size,
                   "bold": False, "italic": False, "color": "#000000", "red": False}],
    }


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


def test_horizontal_timeline_deteksi_dan_order_mode():
    # Simulasi baris linimasa horizontal: 4 simpul tahun berjejer di Y=440
    blocks = [
        text_block(1, (50, 440, 200, 470), text="UU 1/1945 ttg BKR"),
        text_block(2, (280, 442, 420, 472), text="UU 22/1999 ttg Pemda"),
        text_block(3, (500, 438, 650, 468), text="UU 32/2004 ttg Pilkada"),
        text_block(4, (720, 445, 880, 475), text="UU 23/2014 ttg Urusan"),
    ]
    res = lm.page_layout(geometry(blocks, columns=(50, 500)), drawings())
    assert res["archetype"] == "HORIZONTAL_TIMELINE"
    assert res["order_mode"] == "linear-horizontal"
    assert "simpul sejajar Y horizontal" in res["evidence"]


def test_matrix_2x2_symmetric_deteksi_dan_order_mode():
    # 4 blok seimbang di 4 kuadran tanpa kartu vektor eksplisit
    blocks = [
        text_block(1, (100, 100, 350, 220), text="Kuadran 1 Barat Laut"),
        text_block(2, (550, 100, 800, 220), text="Kuadran 2 Timur Laut"),
        text_block(3, (100, 320, 350, 440), text="Kuadran 3 Barat Daya"),
        text_block(4, (550, 320, 800, 440), text="Kuadran 4 Tenggara"),
    ]
    res = lm.page_layout(geometry(blocks, columns=(100, 550)), drawings())
    assert res["archetype"] == "MATRIX_2X2"
    assert res["order_mode"] == "row-major"
    assert "4 kuadran simetris teks" in res["evidence"]


def test_unknown_infographic_pelindung_false_conflict():
    # Banyak blok tersebar dengan kepadatan visual segmen vektor tinggi tanpa tabel/kartu
    blocks = [
        text_block(index, (100 + 80 * (index % 4), 100 + 70 * (index // 4), 160 + 80 * (index % 4), 140 + 70 * (index // 4)),
                   text=f"Node {index}")
        for index in range(8)
    ]
    res = lm.page_layout(geometry(blocks), drawings(segments=35))
    assert res["archetype"] in ("UNKNOWN_INFOGRAPHIC", "DIAGRAM")
    assert res["order_mode"] in ("row-major", "graph")


def test_synthetic_dataset_manifest_and_annotations():
    import json
    from pathlib import Path
    manifest_path = Path("storage/datasets/synthetic_infographics/manifest.json")
    assert manifest_path.exists(), "Manifest sintetis harus ada"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["total_samples"] >= 100
    assert len(manifest["samples"]) == manifest["total_samples"]

    # Ambil sampel pertama timeline dan evaluasi kecocokan geometris
    tl_meta = next(s for s in manifest["samples"] if s["archetype"] == "HORIZONTAL_TIMELINE")
    ann_path = Path("storage/datasets") / tl_meta["ann_path"]
    assert ann_path.exists()
    ann_data = json.loads(ann_path.read_text(encoding="utf-8"))
    assert ann_data["expected_order_mode"] == "linear-horizontal"
    assert len(ann_data["reading_order"]) == len(ann_data["blocks"])

    # Ambil sampel kuadran
    mat_meta = next(s for s in manifest["samples"] if s["archetype"] == "MATRIX_2X2")
    mat_ann_path = Path("storage/datasets") / mat_meta["ann_path"]
    assert mat_ann_path.exists()
    mat_ann_data = json.loads(mat_ann_path.read_text(encoding="utf-8"))
    assert mat_ann_data["expected_order_mode"] == "row-major"
    assert mat_ann_data["reading_order_flow"] == "z-flow-quadrants"

