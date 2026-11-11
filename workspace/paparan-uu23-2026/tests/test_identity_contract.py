"""Tes kontrak identitas v2 (TASK-282 C5)."""

import json
import random

import pytest

import identity as idn

FP = "a" * 64 + ":" + idn.ID_VERSION
SIZE = (720.0, 540.0)


def test_node_id_stabil_dan_peka_struktur():
    base = idn.node_id(FP, 3, "cell", "page/body/1/card/0/table/0/row/3/cell/2")
    assert base == idn.node_id(FP, 3, "cell", "page/body/1/card/0/table/0/row/3/cell/2")
    assert base != idn.node_id(FP, 4, "cell", "page/body/1/card/0/table/0/row/3/cell/2")
    assert base != idn.node_id(FP, 3, "row", "page/body/1/card/0/table/0/row/3/cell/2")
    assert base != idn.node_id(FP, 3, "cell", "page/body/1/card/0/table/0/row/3/cell/1")


def test_node_id_tidak_menerima_bbox_sehingga_geser_bbox_tidak_mengubah_id():
    # bbox bukan argumen node_id; pergeseran 0.5 pt tidak dapat memengaruhi hash.
    node = {"page": 1, "node_type": "figure", "struct_path": "page/figure/0", "bbox": [10, 10, 100, 100]}
    geser = node | {"bbox": [10.5, 10.5, 100.5, 100.5]}
    hitung = lambda n: idn.node_id(FP, n["page"], n["node_type"], n["struct_path"])  # noqa: E731
    assert hitung(node) == hitung(geser)


def test_node_id_menolak_tipe_tak_dikenal():
    with pytest.raises(ValueError):
        idn.node_id(FP, 1, "paragraf", "page/body/0")


def test_source_fingerprint_pdf_dan_pptx():
    pdf = {"slug": "x", "source": {"sha256": "s1"}}
    pptx = {"slug": "y", "source": {"sha256": "s2"}, "converted": {"pdf": "y.pdf", "pdf_sha256": "c2"}}
    assert idn.source_fingerprint(pdf) == "s1:" + idn.ID_VERSION
    assert idn.source_fingerprint(pptx) == "c2:" + idn.ID_VERSION
    assert idn.source_parent(pptx) == "s2" and idn.source_parent(pdf) is None


def _item(card_path, text, bbox, page=1, doc="d"):
    return {"doc": doc, "page": page, "card_path": card_path, "text": text, "bbox": bbox, "page_size": SIZE}


ITEMS = [
    _item("data[0]", "25", [10, 10, 30, 20]),
    _item("data[1]", "25", [600, 500, 620, 510]),
    _item("data[2]", "Kewenangan provinsi", [100, 200, 300, 220]),
    _item("kutipan[0]", "Otonomi daerah diperluas", None),
    _item("data[3]", "25", [12, 40, 30, 50]),
]


def test_eval_item_key_invarian_urutan_input():
    keys = [m["eval_item_key"] for m in idn.group_occurrences(ITEMS)[0]]
    acak = ITEMS[:]
    random.Random(7).shuffle(acak)
    assert keys == [m["eval_item_key"] for m in idn.group_occurrences(acak)[0]]


def test_token_pendek_sama_di_grid_berbeda_berkunci_beda():
    a = idn.eval_item_key("d", 1, "butir", "25", [10, 10, 30, 20], SIZE, 0)
    b = idn.eval_item_key("d", 1, "butir", "25", [600, 500, 620, 510], SIZE, 0)
    assert a != b


def test_eval_item_key_sama_setelah_normalisasi_spasi_dan_nfkc():
    a = idn.eval_item_key("d", 1, "narasi", "Kewenangan  Provinsi", None, SIZE, 0)
    b = idn.eval_item_key("d", 1, "narasi", "kewenangan\u00a0provinsi", None, SIZE, 0)
    assert a == b
    assert idn.norm_tokens_hash("ｋｅｗｅｎａｎｇａｎ") == idn.norm_tokens_hash("kewenangan")


def test_digit_dipertahankan_dalam_token_hash():
    assert idn.norm_tokens_hash("25") != idn.norm_tokens_hash("26")


def test_tabrakan_grid_dieskalasi_ke_6x6():
    items, esc = idn.group_occurrences(ITEMS)
    # data[0] dan data[3] ("25") jatuh di sel 4x4 yang sama → grup dieskalasi.
    assert len(esc) == 1 and esc[0]["members"] == 3
    grids = {m["card_path"]: m["grid"] for m in items}
    assert grids["data[0]"].startswith("6x6") and grids["data[2]"].startswith("4x4")
    assert grids["kutipan[0]"] == idn.GRID_NA


def test_matcher_no_region_v1_menjadi_promoted_di_v2():
    v1, _ = idn.group_occurrences([_item("data[0]", "Kewenangan provinsi", None)])
    v2, _ = idn.group_occurrences([_item("data[0]", "Kewenangan provinsi", [100, 200, 300, 220])])
    hasil = idn.match_items(v1, v2)
    assert [r["status"] for r in hasil] == ["PROMOTED"]


def test_matcher_same_moved_page_new_missing():
    v1, _ = idn.group_occurrences([_item("data[0]", "Fiskal daerah", None),
                                   _item("data[1]", "Hilang", None)])
    v2, _ = idn.group_occurrences([_item("data[0]", "Fiskal daerah", None, page=2),
                                   _item("data[1]", "Baru", None)])
    status = sorted(r["status"] for r in idn.match_items(v1, v2))
    assert status == ["MISSING", "MOVED_PAGE", "NEW"]
    assert [r["status"] for r in idn.match_items(v1, v1)] == ["SAME", "SAME"]


def test_determinisme_byte_identik():
    satu = json.dumps(idn.group_occurrences(ITEMS), sort_keys=True, ensure_ascii=False)
    dua = json.dumps(idn.group_occurrences(list(reversed(ITEMS))), sort_keys=True, ensure_ascii=False)
    assert satu == dua
