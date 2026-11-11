#!/usr/bin/env python3
"""Bangun indeks identitas v1 (eval_item_key) dari pointer L4 — TASK-282 C3.

Input  : storage/pointers/*.jsonl, storage/geometry/*.json, storage/extracted/_meta/*.meta.json
Output : storage/reports/identity-v1.json (hanya dengan --apply; default --dry-run).
Read-only terhadap kanonik. Deterministik: tanpa timestamp; urutan & JSON stabil.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict

import common
import identity

POINTER_DIR = common.PROJECT / "storage" / "pointers"
OUTPUT = common.REPORT_DIR / "identity-v1.json"


def load_page_sizes() -> dict[str, dict[int, tuple[float, float]]]:
    sizes: dict[str, dict[int, tuple[float, float]]] = {}
    for path in sorted(common.GEOMETRY_DIR.glob("*.json")):
        data = common.read_json(path)
        sizes[data["slug"]] = {p["page"]: (p["width"], p["height"]) for p in data.get("pages", [])}
    return sizes


def load_raw_items(sizes: dict) -> list[dict]:
    items = []
    for path in sorted(POINTER_DIR.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            bbox = (row.get("sumber") or {}).get("bbox")
            items.append({
                "doc": row["doc"],
                "page": row["page"],
                "card_path": row["card_path"],
                "text": row["teks"],
                "bbox": bbox,
                "page_size": sizes.get(row["doc"], {}).get(row["page"]),
                "status_v1": row["status"],
            })
    return items


def build() -> dict:
    sizes = load_page_sizes()
    items, escalations = identity.group_occurrences(load_raw_items(sizes))
    fingerprints = {}
    for path in sorted(common.META_DIR.glob("*.meta.json")):
        meta = common.read_json(path)
        fingerprints[meta["slug"]] = {
            "source_fingerprint": identity.source_fingerprint(meta),
            "source_parent": identity.source_parent(meta),
        }

    keys = Counter(m["eval_item_key"] for m in items)
    groups = Counter((m["doc"], m["page"], m["field_role"], m["token_hash"]) for m in items)
    per_doc_total: dict[str, int] = defaultdict(int)
    per_doc_escalated: dict[str, int] = defaultdict(int)
    escalated_groups = {(e["doc"], e["page"], e["field_role"], e["token_hash"]): e for e in escalations}
    for m in items:
        per_doc_total[m["doc"]] += 1
        if (m["doc"], m["page"], m["field_role"], m["token_hash"]) in escalated_groups:
            per_doc_escalated[m["doc"]] += 1

    return {
        "schema_version": "identity-v1.0.0",
        "id_version": identity.ID_VERSION,
        "eval_version": identity.EVAL_VERSION,
        "generated_from": ["storage/pointers/*.jsonl", "storage/geometry/*.json",
                           "storage/extracted/_meta/*.meta.json"],
        "aggregate": {
            "total": len(items),
            "unique_keys": len(keys),
            "duplicate_keys": sum(1 for c in keys.values() if c > 1),
            "duplicate_groups": sum(1 for c in groups.values() if c > 1),
            "grid_na": sum(1 for m in items if m["grid"] == identity.GRID_NA),
            "collision_rate_by_doc": {
                doc: round(per_doc_escalated[doc] / per_doc_total[doc], 4) for doc in sorted(per_doc_total)
            },
            "grid_escalations": {
                "count": len(escalations),
                "resolved": sum(1 for e in escalations if e["resolved"]),
                "unresolved": sum(1 for e in escalations if not e["resolved"]),
                "groups": escalations,
            },
        },
        "documents": fingerprints,
        "items": [
            {
                "doc": m["doc"], "page": m["page"], "card_path": m["card_path"],
                "field_role": m["field_role"], "field_role_fine": m["field_role_fine"],
                "eval_item_key": m["eval_item_key"], "grid": m["grid"],
                "occurrence": m["occurrence"], "token_hash": m["token_hash"],
                "status_v1": m["status_v1"],
            }
            for m in items
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun indeks identitas v1 (eval_item_key)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="default: hitung tanpa menulis")
    mode.add_argument("--apply", action="store_true", help="tulis storage/reports/identity-v1.json")
    args = parser.parse_args()

    payload = build()
    agg = payload["aggregate"]
    esc = agg["grid_escalations"]
    print(f"total={agg['total']} unique_keys={agg['unique_keys']} duplicate_keys={agg['duplicate_keys']} "
          f"duplicate_groups={agg['duplicate_groups']} grid_na={agg['grid_na']} "
          f"eskalasi={esc['count']} (resolved={esc['resolved']}, unresolved={esc['unresolved']})")
    if not args.apply:
        print("dry-run: tidak menulis berkas")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print(f"ditulis: {OUTPUT.relative_to(common.PROJECT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
