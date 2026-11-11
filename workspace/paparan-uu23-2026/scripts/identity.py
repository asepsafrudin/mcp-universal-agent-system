#!/usr/bin/env python3
"""Kontrak identitas v2 — pustaka murni (TASK-282 P0.0c).

Spesifikasi mengikat: docs/spec-kontrak-identitas-v2.md.
- node_id       : identitas node PageModel v2 (struktural; bbox TIDAK masuk hash).
- eval_item_key : identitas butir evaluasi lintas versi (v1 pointer → v2 PageModel).
- match_items   : matcher berjenjang SAME/PROMOTED/DEMOTED/MOVED/MOVED_PAGE/NEW/MISSING.

Deterministik: tanpa waktu, acak, atau uuid; tanpa I/O.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import defaultdict

import common

ID_VERSION = "node-v2.0.0"
EVAL_VERSION = "eval-v1.0.0"
GRID_DEFAULT = 4
GRID_ESCALATED = 6
GRID_NA = "NA"

NODE_TYPES = frozenset(
    {"region", "block", "line", "table", "row", "cell", "figure", "caption", "list_item"}
)
FIELD_ROLES = frozenset({"butir", "narasi", "kutipan"})
_FINE_TO_COARSE = {
    "data": "butir",
    "cell": "butir",
    "kutipan": "kutipan",
    "poin": "narasi",
    "inti_pesan": "narasi",
    "judul": "narasi",
    "anomali": "narasi",
}
_TOKEN_RE = re.compile(r"[0-9a-zA-Z\u00c0-\u024f]+")


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------- node_id

def source_fingerprint(meta: dict) -> str:
    """sha artefak yang benar-benar diparse + sufiks versi builder.

    PDF asli → meta.source.sha256; PPTX → meta.converted.pdf_sha256 (PDF turunan).
    """
    converted = meta.get("converted") or {}
    sha = converted.get("pdf_sha256") if converted else None
    if converted and not sha:
        raise ValueError(f"meta.converted tanpa pdf_sha256: {meta.get('slug')}")
    sha = sha or (meta.get("source") or {}).get("sha256")
    if not sha:
        raise ValueError(f"meta tanpa source.sha256: {meta.get('slug')}")
    return f"{sha}:{ID_VERSION}"


def source_parent(meta: dict) -> str | None:
    """sha sumber asli (PPTX) bila artefak terparse adalah PDF turunan; None untuk PDF asli."""
    if meta.get("converted"):
        return (meta.get("source") or {}).get("sha256")
    return None


def node_id(fp: str, page: int, node_type: str, struct_path: str) -> str:
    if node_type not in NODE_TYPES:
        raise ValueError(f"node_type tidak dikenal: {node_type}")
    if not struct_path.startswith("page/"):
        raise ValueError(f"struct_path harus diawali 'page/': {struct_path}")
    return _sha256(f"{fp}|{int(page)}|{node_type}|{struct_path}")


# ---------------------------------------------------------- eval_item_key

def field_roles(card_path: str) -> tuple[str, str]:
    """(field_role kasar, field_role_fine) dari card_path v1 (mis. 'data[3]') atau 'cell'."""
    fine = card_path.split("[", 1)[0].split(".", 1)[0]
    if fine not in _FINE_TO_COARSE:
        raise ValueError(f"field_role tidak dikenal: {card_path}")
    return _FINE_TO_COARSE[fine], fine


def norm_tokens(text: str) -> list[str]:
    """NFKC → lowercase → token alfanumerik (DIGIT DIPERTAHANKAN) → buang stopwords → urut."""
    folded = unicodedata.normalize("NFKC", text or "").lower()
    return sorted(t for t in _TOKEN_RE.findall(folded) if t not in common.STOPWORDS)


def norm_tokens_hash(text: str) -> str:
    return _sha256("\x1f".join(norm_tokens(text)))[:16]


def coarse_grid_cell(bbox, width, height, grid: int = GRID_DEFAULT) -> str:
    """Sel grid kasar dari pusat bbox: '4x4:r{row}c{col}'; 'NA' bila bbox/ukuran tidak ada."""
    if not bbox or not width or not height:
        return GRID_NA
    x0, y0, x1, y1 = bbox
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    col = min(grid - 1, max(0, int(cx / width * grid)))
    row = min(grid - 1, max(0, int(cy / height * grid)))
    return f"{grid}x{grid}:r{row}c{col}"


def eval_item_key(doc, page, field_role, text, bbox, page_size, occurrence, grid: int = GRID_DEFAULT) -> str:
    if field_role not in FIELD_ROLES:
        raise ValueError(f"field_role kasar tidak dikenal: {field_role}")
    width, height = page_size or (None, None)
    parts = [
        EVAL_VERSION, str(doc), str(int(page)), field_role, norm_tokens_hash(text),
        coarse_grid_cell(bbox, width, height, grid), str(int(occurrence)),
    ]
    return _sha256("|".join(parts))


def _order(item: dict, grid_cell: str) -> tuple:
    bbox = item.get("bbox")
    y0, x0 = (bbox[1], bbox[0]) if bbox else (-1, -1)
    return (grid_cell, y0, x0, item.get("card_path") or "")


def group_occurrences(items: list[dict]) -> tuple[list[dict], list[dict]]:
    """Beri grid, occurrence, dan eval_item_key ke setiap item.

    Input item: {doc, page, card_path, text, bbox|None, page_size|None}.
    Grup = (doc, page, field_role, token_hash). occurrence = ordinal di dalam (grup, sel grid),
    urut (grid, y0, x0, card_path); bbox None → (-1, -1). Tabrakan = ≥2 anggota grup di sel
    4x4 yang sama → grup itu saja dieskalasi ke 6x6; resolusinya dicatat.
    Return: (item terurut, daftar eskalasi).
    """
    enriched = []
    for item in items:
        role, fine = field_roles(item["card_path"])
        enriched.append(item | {"field_role": role, "field_role_fine": fine,
                                "token_hash": norm_tokens_hash(item["text"])})
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for item in enriched:
        groups[(item["doc"], item["page"], item["field_role"], item["token_hash"])].append(item)

    escalations = []
    for gkey in sorted(groups):
        members = groups[gkey]
        grid = GRID_DEFAULT
        cells = [_cell(m, grid) for m in members]
        collided = any(c != GRID_NA and cells.count(c) > 1 for c in cells)
        if collided:
            grid = GRID_ESCALATED
            cells6 = [_cell(m, grid) for m in members]
            resolved = not any(c != GRID_NA and cells6.count(c) > 1 for c in cells6)
            escalations.append({"doc": gkey[0], "page": gkey[1], "field_role": gkey[2],
                                "token_hash": gkey[3], "members": len(members), "resolved": resolved})
        for m in members:
            m["grid_size"] = grid
            m["grid"] = _cell(m, grid)
        counters: dict[str, int] = defaultdict(int)
        for m in sorted(members, key=lambda m: _order(m, m["grid"])):
            m["occurrence"] = counters[m["grid"]]
            counters[m["grid"]] += 1
            m["eval_item_key"] = eval_item_key(m["doc"], m["page"], m["field_role"], m["text"],
                                               m.get("bbox"), m.get("page_size"), m["occurrence"], grid)
    enriched.sort(key=lambda m: (m["doc"], m["page"], m["card_path"], m["eval_item_key"]))
    return enriched, escalations


def _cell(item: dict, grid: int) -> str:
    width, height = item.get("page_size") or (None, None)
    return coarse_grid_cell(item.get("bbox"), width, height, grid)


# ---------------------------------------------------------------- matcher

def match_items(v1_items: list[dict], v2_items: list[dict], semantic: bool = True) -> list[dict]:
    """Matcher berjenjang (lapisan matcher, bukan rumus kunci). Item = keluaran group_occurrences."""
    left = sorted(v1_items, key=lambda m: m["eval_item_key"])
    right = sorted(v2_items, key=lambda m: m["eval_item_key"])
    used_l: set[int] = set()
    used_r: set[int] = set()
    out: list[dict] = []

    def run(keyfn, status_fn):
        index: dict = defaultdict(list)
        for j, m in enumerate(right):
            if j not in used_r:
                index[keyfn(m)].append(j)
        for i, m in enumerate(left):
            if i in used_l:
                continue
            for j in index.get(keyfn(m), []):
                if j in used_r:
                    continue
                status = status_fn(m, right[j])
                if status is None:
                    continue
                used_l.add(i)
                used_r.add(j)
                out.append({"status": status, "v1": m["eval_item_key"], "v2": right[j]["eval_item_key"]})
                break

    run(lambda m: m["eval_item_key"], lambda a, b: "SAME")

    def promo(a, b):
        if a["grid"] == GRID_NA and b["grid"] != GRID_NA:
            return "PROMOTED"
        if a["grid"] != GRID_NA and b["grid"] == GRID_NA:
            return "DEMOTED"
        return None

    base = lambda m: (m["doc"], m["page"], m["field_role"], m["token_hash"])  # noqa: E731
    run(base, promo)
    run(base, lambda a, b: "MOVED")

    if semantic:
        import semantic_resolver as sr

        sem_pairs = sr.resolve_same_page_semantic(left, right, used_l, used_r)
        for p in sem_pairs:
            out.append({
                "status": p["status"],
                "v1": p["v1"],
                "v2": p["v2"],
                "match_mode": p.get("match_mode"),
                "semantic_score": p.get("semantic_score"),
            })

    run(lambda m: (m["doc"], m["token_hash"]), lambda a, b: "MOVED_PAGE")
    out += [{"status": "MISSING", "v1": m["eval_item_key"], "v2": None}
            for i, m in enumerate(left) if i not in used_l]
    out += [{"status": "NEW", "v1": None, "v2": m["eval_item_key"]}
            for j, m in enumerate(right) if j not in used_r]
    return sorted(out, key=lambda r: (r["status"], r["v1"] or "", r["v2"] or ""))
