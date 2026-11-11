"""Tes modul resolver semantik berjenjang (TASK-286 / P0.3)."""

from __future__ import annotations

import identity
import semantic_resolver as sr

PAGE_SIZE = (960.0, 540.0)


def _item(
    doc: str,
    page: int,
    card_path: str,
    text: str,
    bbox: list[float] | None = None,
    grid: str = identity.GRID_NA,
    role: str = "butir",
) -> dict:
    return {
        "doc": doc,
        "page": page,
        "card_path": card_path,
        "field_role": role,
        "field_role_fine": card_path.split("[")[0],
        "text": text,
        "bbox": bbox,
        "page_size": PAGE_SIZE,
        "grid": grid,
        "occurrence": 0,
        "token_hash": identity.norm_tokens_hash(text),
        "eval_item_key": identity.eval_item_key(
            doc, page, role, text, bbox, PAGE_SIZE, 0
        ),
    }


def test_calculate_overlap():
    n = ["otonomi", "daerah", "fiskal"]
    c = ["otonomi", "daerah", "fiskal", "nasional", "kemendagri"]
    rec, prec, ilen = sr.calculate_overlap(n, c)
    assert rec == 1.0
    assert prec == 0.6
    assert ilen == 3

    assert sr.calculate_overlap([], ["a"]) == (0.0, 0.0, 0)
    assert sr.calculate_overlap(["a"], []) == (0.0, 0.0, 0)


def test_is_semantic_match_beda_dokumen_atau_halaman():
    v1 = _item("doc1", 1, "data[0]", "Pemerintahan Daerah")
    v2_beda_doc = _item("doc2", 1, "poin[0]", "Pemerintahan Daerah", role="narasi")
    v2_beda_hlm = _item("doc1", 2, "poin[0]", "Pemerintahan Daerah", role="narasi")

    ok, reason, _ = sr.is_semantic_match(v1, v2_beda_doc)
    assert not ok and reason == "beda_halaman"

    ok, reason, _ = sr.is_semantic_match(v1, v2_beda_hlm)
    assert not ok and reason == "beda_halaman"


def test_is_semantic_match_exact_token_cross_role():
    # Teks identik pada halaman yang sama tetapi beda peran (v1 butir vs v2 narasi)
    v1 = _item("doc1", 3, "data[0]", "Propemperda", role="butir")
    v2 = _item("doc1", 3, "poin[0]", "Propemperda", role="narasi")
    ok, reason, score = sr.is_semantic_match(v1, v2)
    assert ok
    assert reason == "exact_token_cross_role"
    assert score == (1.0, 1.0, 999)


def test_is_semantic_match_overlap_ge_3():
    v1 = _item("doc1", 5, "kutipan[0]", "Revisi UU 23 Tahun 2014 tentang Pemda", role="kutipan")
    v2 = _item(
        "doc1",
        5,
        "poin[0]",
        "Rakor Revisi UU 23 Tahun 2014 tentang Pemerintahan Daerah dan Keuangan",
        role="narasi",
    )
    ok, reason, (rec, prec, ilen) = sr.is_semantic_match(v1, v2)
    assert ok
    assert reason == "overlap_ge_3"
    assert rec >= 0.60
    assert ilen >= 3


def test_is_semantic_match_prec_ge_06():
    # 2 token dengan recall 1.0 dan prec 2/3 = 0.667 >= 0.60
    v1 = _item("doc1", 2, "data[0]", "Asimetri fiskal", role="butir")
    v2 = _item("doc1", 2, "poin[0]", "Asimetri fiskal daerah", role="narasi")
    ok, reason, (rec, prec, ilen) = sr.is_semantic_match(v1, v2)
    assert ok
    assert rec == 1.0
    assert prec >= 0.60


def test_is_semantic_match_single_token():
    # Angka tunggal atau kata kunci tunggal
    v1 = _item("doc1", 7, "data[0]", "141", role="butir")
    v2_ada = _item("doc1", 7, "poin[0]", "Berdasarkan Perpres No. 141 Tahun 2024", role="narasi")
    v2_tidak_ada = _item("doc1", 7, "poin[1]", "Berdasarkan Perpres No. 68 Tahun 2024", role="narasi")

    ok1, reason1, _ = sr.is_semantic_match(v1, v2_ada)
    assert ok1
    assert "single_token" in reason1

    ok2, reason2, _ = sr.is_semantic_match(v1, v2_tidak_ada)
    assert not ok2


def test_is_semantic_match_tolak_recall_rendah():
    v1 = _item("doc1", 1, "poin[0]", "Satu Dua Tiga Empat Lima Enam Tujuh Delapan Sembilan Sepuluh")
    v2 = _item("doc1", 1, "poin[1]", "Satu Dua Sepuluh Lainnya Beda Total")
    ok, reason, _ = sr.is_semantic_match(v1, v2)
    assert not ok
    assert reason == "recall_rendah"


def test_resolve_same_page_semantic_promoted():
    # v1 memiliki grid NA, v2 memiliki bbox spasial valid
    v1 = [_item("doc1", 1, "data[0]", "25", grid=identity.GRID_NA)]
    v2 = [
        _item(
            "doc1",
            1,
            "poin[0]",
            "Terdapat 25 urusan konkuren",
            bbox=[100.0, 50.0, 300.0, 80.0],
            grid="4x4:r0c1",
            role="narasi",
        )
    ]
    used_l: set[int] = set()
    used_r: set[int] = set()
    pairs = sr.resolve_same_page_semantic(v1, v2, used_l, used_r)

    assert len(pairs) == 1
    assert pairs[0]["status"] == "PROMOTED"
    assert pairs[0]["v1"] == v1[0]["eval_item_key"]
    assert pairs[0]["v2"] == v2[0]["eval_item_key"]
    assert 0 in used_l and 0 in used_r


def test_resolve_same_page_semantic_deterministik():
    v1_a = _item("doc1", 1, "data[0]", "10", grid=identity.GRID_NA)
    v1_b = _item("doc1", 1, "data[1]", "20", grid=identity.GRID_NA)
    v2_a = _item(
        "doc1", 1, "poin[0]", "Nilai 10", bbox=[10, 10, 50, 20], grid="4x4:r0c0", role="narasi"
    )
    v2_b = _item(
        "doc1", 1, "poin[1]", "Nilai 20", bbox=[10, 30, 50, 40], grid="4x4:r0c0", role="narasi"
    )

    left1 = [v1_a, v1_b]
    right1 = [v2_a, v2_b]
    used_l1, used_r1 = set(), set()
    pairs1 = sr.resolve_same_page_semantic(left1, right1, used_l1, used_r1)

    left2 = [v1_b, v1_a]
    right2 = [v2_b, v2_a]
    used_l2, used_r2 = set(), set()
    pairs2 = sr.resolve_same_page_semantic(left2, right2, used_l2, used_r2)

    # Urutkan berdasarkan v1 untuk perbandingan
    p1_sorted = sorted(pairs1, key=lambda p: p["v1"])
    p2_sorted = sorted(pairs2, key=lambda p: p["v1"])
    assert p1_sorted == p2_sorted
