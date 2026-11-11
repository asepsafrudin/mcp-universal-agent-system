#!/usr/bin/env python3
"""Resolver semantik berjenjang lintas versi (TASK-286 / P0.3).

Spesifikasi mengikat: docs/spec-kontrak-identitas-v2.md §4.
Pustaka murni: tanpa I/O, tanpa dependensi LLM/vektor eksternal, deterministik 100%.

Menjembatani butir residual v1 (khususnya NO_REGION / grid == "NA") dengan leaf PageModel v2
pada halaman yang sama berdasarkan teori himpunan token, recall, dan presisi:
1. Tahap A: Pencocokan token eksak lintas-peran pada halaman yang sama (doc, page, token_hash sama).
2. Tahap B: Pencocokan kandungan token / fragmen semantik pada halaman yang sama (recall >= 0.60
   dengan kondisi penguat: inter_len >= 3, precision >= 0.60, atau token tunggal angka/mandiri).
"""

from __future__ import annotations

import re
from collections import defaultdict

import identity

RECALL_THRESHOLD_DEFAULT = 0.60
PRECISION_THRESHOLD_DEFAULT = 0.60
MIN_INTERSECTION_DEFAULT = 3

_WORD_BOUNDARY_CACHE: dict[str, re.Pattern] = {}


def _get_boundary_re(word: str) -> re.Pattern:
    if word not in _WORD_BOUNDARY_CACHE:
        _WORD_BOUNDARY_CACHE[word] = re.compile(
            r"(?:\b|\A)" + re.escape(word) + r"(?:\b|\Z)", re.IGNORECASE
        )
    return _WORD_BOUNDARY_CACHE[word]


def calculate_overlap(
    needle_tokens: list[str], candidate_tokens: list[str]
) -> tuple[float, float, int]:
    """Hitung recall, precision, dan panjang interseksi token.

    recall    = |needle ∩ candidate| / |needle|
    precision = |needle ∩ candidate| / |candidate|
    """
    if not needle_tokens or not candidate_tokens:
        return 0.0, 0.0, 0
    n_set = set(needle_tokens)
    c_set = set(candidate_tokens)
    inter = n_set.intersection(c_set)
    inter_len = len(inter)
    recall = inter_len / len(n_set)
    precision = inter_len / len(c_set)
    return recall, precision, inter_len


def is_semantic_match(
    needle: dict,
    candidate: dict,
    recall_threshold: float = RECALL_THRESHOLD_DEFAULT,
    precision_threshold: float = PRECISION_THRESHOLD_DEFAULT,
    min_intersection: int = MIN_INTERSECTION_DEFAULT,
) -> tuple[bool, str, tuple]:
    """Evaluasi apakah kandidat v2 adalah padanan semantik sah bagi needle v1 (spec §4).

    Kriteria:
    1. Lingkup wajib sama: doc dan page harus identik.
    2. Jika token_hash identik: pencocokan eksak lintas-peran (skor tertinggi).
    3. Jika recall >= recall_threshold (default 0.60), memenuhi salah satu penguat:
       - inter_len >= min_intersection (default 3)
       - precision >= precision_threshold (default 0.60)
       - token tunggal (len(needle_tokens) == 1) yang hadir mandiri di kandidat.
    """
    if needle.get("doc") != candidate.get("doc") or needle.get("page") != candidate.get("page"):
        return False, "beda_halaman", ()

    # Kasus eksak token_hash (tapi peran beda)
    n_hash = needle.get("token_hash")
    c_hash = candidate.get("token_hash")
    if n_hash and c_hash and n_hash == c_hash:
        return True, "exact_token_cross_role", (1.0, 1.0, 999)

    n_toks = identity.norm_tokens(needle.get("text") or "")
    c_toks = identity.norm_tokens(candidate.get("text") or "")
    if not n_toks or not c_toks:
        return False, "tanpa_token", ()

    recall, prec, inter_len = calculate_overlap(n_toks, c_toks)
    if recall < recall_threshold:
        return False, "recall_rendah", ()

    # Kondisi penguat:
    if inter_len >= min_intersection:
        return True, "overlap_ge_3", (recall, prec, inter_len)
    if prec >= precision_threshold:
        return True, "prec_ge_06", (recall, prec, inter_len)

    if len(n_toks) == 1:
        tok = n_toks[0]
        c_text = candidate.get("text") or ""
        if tok in c_toks:
            pattern = _get_boundary_re(tok)
            if pattern.search(c_text):
                return True, "single_token_contained", (recall, prec, inter_len)
            return True, "single_token_matched", (recall, prec, inter_len)

    return False, "tanpa_penguat", ()


def status_of_pair(v1_item: dict, v2_item: dict) -> str:
    """Tentukan status evolusi butir (PROMOTED / DEMOTED / MOVED / SAME)."""
    v1_grid = v1_item.get("grid") or identity.GRID_NA
    v2_grid = v2_item.get("grid") or identity.GRID_NA
    if v1_grid == identity.GRID_NA and v2_grid != identity.GRID_NA:
        return "PROMOTED"
    if v1_grid != identity.GRID_NA and v2_grid == identity.GRID_NA:
        return "DEMOTED"
    if v1_grid != v2_grid:
        return "MOVED"
    return "SAME"


def resolve_same_page_semantic(
    left: list[dict],
    right: list[dict],
    used_l: set[int],
    used_r: set[int],
) -> list[dict]:
    """Pencocokan semantik berjenjang pada halaman yang sama (Pass 3.5).

    left   : seluruh item v1 terurut eval_item_key.
    right  : seluruh item v2 terurut eval_item_key.
    used_l : indeks left yang sudah berpasangan (dimutasi in-place).
    used_r : indeks right yang sudah berpasangan (dimutasi in-place).
    Return : daftar pasangan {"status", "v1", "v2", "match_mode", "semantic_score"}.
    """
    out: list[dict] = []

    # Indeks v2 per (doc, page)
    by_doc_page: dict[tuple, list[int]] = defaultdict(list)
    for j, r in enumerate(right):
        if j not in used_r:
            by_doc_page[(r["doc"], r["page"])].append(j)

    # -------------------------------------------------------------
    # Sub-tahap A: Cross-role exact token match pada halaman yang sama
    # -------------------------------------------------------------
    by_dp_thash: dict[tuple, list[int]] = defaultdict(list)
    for j, r in enumerate(right):
        if j not in used_r:
            by_dp_thash[(r["doc"], r["page"], r["token_hash"])].append(j)

    for i, m in enumerate(left):
        if i in used_l:
            continue
        cands = by_dp_thash.get((m["doc"], m["page"], m["token_hash"]), [])
        for j in cands:
            if j in used_r:
                continue
            used_l.add(i)
            used_r.add(j)
            r = right[j]
            out.append({
                "status": status_of_pair(m, r),
                "v1": m["eval_item_key"],
                "v2": r["eval_item_key"],
                "match_mode": "exact_cross_role",
                "semantic_score": (1.0, 1.0, 999),
            })
            break

    # -------------------------------------------------------------
    # Sub-tahap B: Token containment / Semantic overlap pada halaman sama
    # -------------------------------------------------------------
    matches: list[tuple[tuple, int, int, str]] = []
    for i, m in enumerate(left):
        if i in used_l:
            continue
        cands = by_doc_page.get((m["doc"], m["page"]), [])
        for j in cands:
            if j in used_r:
                continue
            ok, reason, score = is_semantic_match(m, right[j])
            if ok:
                matches.append((score, i, j, reason))

    # Pengurutan deterministik murni:
    # 1. skor tertinggi: recall desc, inter_len desc, prec desc
    # 2. tie-breaker: eval_item_key left asc, eval_item_key right asc
    matches.sort(
        key=lambda t: (
            -t[0][0],
            -t[0][2],
            -t[0][1],
            left[t[1]]["eval_item_key"],
            right[t[2]]["eval_item_key"],
        )
    )

    for score, i, j, reason in matches:
        if i in used_l or j in used_r:
            continue
        m = left[i]
        r = right[j]
        used_l.add(i)
        used_r.add(j)
        out.append({
            "status": status_of_pair(m, r),
            "v1": m["eval_item_key"],
            "v2": r["eval_item_key"],
            "match_mode": f"semantic_{reason}",
            "semantic_score": score,
        })

    return out
