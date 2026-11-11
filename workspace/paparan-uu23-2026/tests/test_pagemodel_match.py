"""Tes matcher identitas v1 ↔ v2 (TASK-283 / P0.1)."""

from __future__ import annotations

import json
from collections import Counter

import identity
import match_pagemodel_v2 as mm

PAGE_SIZE = (960.0, 540.0)


def node(node_type, role, bbox, text=None, children=None):
    node = {"node_type": node_type, "role": role, "bbox": bbox}
    if text:
        node["text"] = text
    if children:
        node["children"] = children
    return node


def pagemodel():
    cell = node("cell", "cell", [500.0, 300.0, 600.0, 350.0], "Nilai 12")
    row = node("row", "row", [500.0, 300.0, 600.0, 350.0], children=[cell])
    table = node("table", "body", [500.0, 300.0, 600.0, 350.0], children=[row])
    return {"doc": "uji", "pages": [{
        "page": 1, "width": PAGE_SIZE[0], "height": PAGE_SIZE[1],
        "regions": [
            node("region", "title", [100.0, 10.0, 800.0, 50.0],
                 children=[node("block", "title", [100.0, 10.0, 800.0, 50.0], "Judul Halaman")]),
            node("region", "body", [100.0, 60.0, 900.0, 400.0],
                 children=[node("block", "body", [100.0, 60.0, 400.0, 120.0], "Uraian narasi"),
                           table,
                           node("figure", "figure", [700.0, 200.0, 900.0, 300.0])]),
        ]}]}


def v1_item(text, role="narasi", fine="poin", grid=identity.GRID_NA, key="k1", status="NO_REGION"):
    return {"doc": "uji", "page": 1, "card_path": f"{fine}[0]", "field_role": role,
            "field_role_fine": fine, "eval_item_key": key, "grid": grid, "occurrence": 0,
            "token_hash": identity.norm_tokens_hash(text), "status_v1": status, "text": text}


def v2_items(*texts):
    raw = [{"doc": "uji", "page": 1, "card_path": f"poin[{index}]", "text": text,
            "bbox": [10.0, 10.0 + index, 200.0, 40.0 + index], "page_size": PAGE_SIZE}
           for index, text in enumerate(texts)]
    return identity.group_occurrences(raw)[0]


# --------------------------------------------------------------- derivasi

def test_derive_items_memetakan_peran_dari_pohon():
    items = mm.derive_items(pagemodel())
    fine = {item["card_path"]: identity.field_roles(item["card_path"]) for item in items}
    assert fine["judul[0]"] == ("narasi", "judul")
    assert fine["poin[0]"] == ("narasi", "poin")
    assert fine["data[0]"] == ("butir", "data")
    assert "figure" not in " ".join(fine)


def test_derive_items_melewati_node_tanpa_teks():
    counter = Counter()
    items = mm.derive_items(pagemodel(), counter)
    assert len(items) == 3
    assert counter["nonteks"] == 1


def test_derive_items_memakai_warna_peran_title_untuk_halaman_judul():
    model = pagemodel()
    body = model["pages"][0]["regions"][1]["children"][0]
    body["bbox"] = [100.0, 60.0, 400.0, 120.0]
    model["pages"][0]["regions"][1]["role"] = "title"
    items = mm.derive_items(model)
    assert any(item["card_path"].startswith("judul[") for item in items)


# --------------------------------------------------------------- analisis

def test_analyze_promoted_untuk_butir_tanpa_region():
    payload = mm.analyze([v1_item("Uraian narasi")], v2_items("Uraian narasi"))
    assert payload["grid_na_outcomes"]["PROMOTED"] == 1
    assert payload["double_counted"] == []
    assert payload["pass"] is True
    assert payload["grid_na_promoted_ratio"] == 1.0


def test_analyze_menandai_pasangan_palsu(monkeypatch):
    monkeypatch.setattr(mm.identity, "match_items",
                        lambda v1, v2: [{"status": "MISSING", "v1": "k1", "v2": None}])
    payload = mm.analyze([v1_item("Uraian narasi")], v2_items("Uraian narasi"))
    assert payload["double_counted"][0]["eval_item_key"] == "k1"
    assert payload["pass"] is False


def test_analyze_menghitung_fragmen_dan_teks_yang_tidak_ada():
    payload = mm.analyze([v1_item("2014", role="butir", fine="data")], v2_items("Uraian narasi"))
    assert payload["v1"]["single_token"] == 1
    assert payload["v1"]["absent_from_document"] == 1
    assert payload["status_counts"]["MISSING"] == 1


def test_analyze_mencatat_sebab_residual():
    payload = mm.analyze([v1_item("Uraian narasi", role="butir", fine="data"),
                          v1_item("Hilang sama sekali", key="k2")],
                         v2_items("Uraian narasi"))
    causes = payload["residual_causes"]
    # Pada P0.3: teks identik di halaman yang sama meski beda peran berhasil direkonsiliasi menjadi PROMOTED
    assert causes["PROMOTED:cocok_peran_dan_halaman"] == 1
    assert causes["MISSING:teks_identik_tidak_ada_di_halaman"] == 1
    assert payload["semantic_matches"]["total"] == 1


def test_analyze_deterministik():
    v1 = [v1_item("Uraian narasi"), v1_item("Nilai 12", role="butir", fine="data", key="k2")]
    v2 = v2_items("Uraian narasi", "Nilai 12")
    satu = json.dumps(mm.analyze(v1, v2), sort_keys=True, ensure_ascii=False)
    dua = json.dumps(mm.analyze(list(reversed(v1)), list(reversed(v2))), sort_keys=True,
                     ensure_ascii=False)
    assert satu == dua


def test_markdown_memuat_keputusan_dan_sebab():
    text = mm.markdown(mm.analyze([v1_item("Uraian narasi")], v2_items("Uraian narasi")))
    assert "Keputusan invarian P0.1" in text
    assert "Sebab residual per butir v1" in text
    assert "Cakupan `PROMOTED`" in text
