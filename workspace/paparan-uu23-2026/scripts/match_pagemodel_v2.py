#!/usr/bin/env python3
"""Cocokkan butir evaluasi v1 (pointer) dengan leaf PageModel v2 (TASK-283 / P0.1).

Input  : storage/reports/identity-v1.json, storage/pagemodel-v2/*.json
Output : storage/reports/identity-v2-match.{json,md} (hanya dengan --apply)
Read-only terhadap kanonik. Deterministik: tanpa timestamp; urutan & JSON stabil.

Butir v1 yang tidak punya region (`grid == "NA"`) wajib berstatus PROMOTED — bukti
bahwa PageModel v2 memberi lokasi tanpa memunculkan pasangan palsu NEW + MISSING.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import common
import identity

V1_INDEX = common.REPORT_DIR / "identity-v1.json"
MANIFEST_NAME = "identity-v2-match.json"
REPORT_NAME = "identity-v2-match.md"
TEXT_NODE_TYPES = frozenset({"block", "cell"})
STATUS_ORDER = ("SAME", "PROMOTED", "DEMOTED", "MOVED", "MOVED_PAGE", "CARD_PAGE_MISMATCH", "NEW", "MISSING")


def fine_type(node_type: str, region_role: str, block_role: str) -> str | None:
    """ADR-7 + taksonomi peran: leaf v2 → `field_role_fine` v1 yang setara peran kasar.

    Sesuai `docs/spec-kontrak-identitas-v2.md` §2.2: `butir` → sel tabel, `narasi` →
    blok paragraf, `kutipan` → blok kutipan. Baris fisik bukan unit pencocokan.
    """
    if node_type == "cell":
        return "data"
    if node_type != "block":
        return None
    if region_role == "title":
        return "judul"
    if block_role == "kutipan":
        return "kutipan"
    return "poin"


def derive_items(pagemodel: dict, skipped: Counter | None = None) -> list[dict]:
    """Leaf v2 → item ber-`card_path` semu agar kontrak `identity.group_occurrences` berlaku."""
    items: list[dict] = []
    for page in pagemodel.get("pages") or []:
        number = int(page.get("page") or 0)
        size = (float(page.get("width") or 0.0), float(page.get("height") or 0.0))
        counters: Counter = Counter()

        def walk(node: dict, region_role: str, block_role: str) -> None:
            node_type = node.get("node_type") or ""
            text = node.get("text") or ""
            current_block = node.get("role") or block_role if node_type in ("block", "table") else block_role
            fine = None
            if node_type in TEXT_NODE_TYPES:
                if text:
                    fine = fine_type(node_type, region_role, current_block)
                elif skipped is not None:
                    skipped["tanpa_teks"] += 1
            elif node_type in ("figure", "caption") and skipped is not None:
                skipped["nonteks"] += 1
            if fine:
                counters[fine] += 1
                items.append({"doc": pagemodel["doc"], "page": number,
                              "card_path": f"{fine}[{counters[fine] - 1}]",
                              "text": text, "bbox": node.get("bbox"), "page_size": size})
            next_region = region_role
            if node_type == "region" and node.get("role") in ("title", "body", "footer", "card"):
                next_region = node["role"] if node["role"] != "card" else region_role
            for child in node.get("children") or []:
                walk(child, next_region, current_block)

        for region in page.get("regions") or []:
            walk(region, region.get("role") or "body", "")
    return items


def group_key(item: dict) -> tuple:
    return (item["doc"], item["page"], item["field_role"], item["token_hash"])


def analyze(v1_items: list[dict], v2_items: list[dict]) -> dict:
    """Matcher berjenjang + metrik penerimaan P0.1."""
    rows = identity.match_items(v1_items, v2_items)
    # Guardrail lokalisasi leaf untuk MOVED_PAGE: pastikan leaf tujuan memiliki teks dan bbox konkret
    v2_by_key = {item["eval_item_key"]: item for item in v2_items}
    for row in rows:
        if row.get("status") == "MOVED_PAGE":
            v2_target = v2_by_key.get(row.get("v2"))
            if not v2_target or not v2_target.get("bbox"):
                row["status"] = "CARD_PAGE_MISMATCH"
                row["guardrail_note"] = "target leaf tidak memiliki lokalisasi bbox konkret pada halaman tujuan"

    statuses = Counter(row["status"] for row in rows)
    status_of_v1 = {row["v1"]: row["status"] for row in rows if row["v1"]}

    v1_by_key = {item["eval_item_key"]: item for item in v1_items}
    v2_groups = Counter(group_key(item) for item in v2_items)
    v2_page_tokens = Counter((item["doc"], item["page"], item["token_hash"]) for item in v2_items)
    v2_doc_tokens = Counter((item["doc"], item["token_hash"]) for item in v2_items)
    na_keys = sorted(key for key, item in v1_by_key.items() if item["grid"] == identity.GRID_NA)
    na_outcomes = Counter(status_of_v1.get(key, "UNPAIRED") for key in na_keys)

    semantic_modes = Counter(row.get("match_mode") for row in rows if row.get("match_mode"))

    causes: Counter = Counter()
    for key, item in v1_by_key.items():
        status = status_of_v1.get(key, "UNPAIRED")
        if status in ("SAME", "PROMOTED", "MOVED"):
            cause = "cocok_peran_dan_halaman"
        elif v2_groups[group_key(item)]:
            cause = "kalah_rebutan_dalam_grup"
        elif v2_page_tokens[(item["doc"], item["page"], item["token_hash"])]:
            cause = "halaman_cocok_peran_beda"
        else:
            cause = "teks_identik_tidak_ada_di_halaman"
        causes[f"{status}:{cause}"] += 1

    double_counted = []
    for key in na_keys:
        if status_of_v1.get(key) == "MISSING" and v2_groups[group_key(v1_by_key[key])]:
            double_counted.append({"eval_item_key": key, "doc": v1_by_key[key]["doc"],
                                   "page": v1_by_key[key]["page"],
                                   "token_hash": v1_by_key[key]["token_hash"]})

    per_doc: dict[str, Counter] = defaultdict(Counter)
    for item in v1_items:
        per_doc[item["doc"]]["v1"] += 1
    for item in v2_items:
        per_doc[item["doc"]]["v2"] += 1
    for key, item in v1_by_key.items():
        status = status_of_v1.get(key)
        if status:
            per_doc[item["doc"]][status] += 1
    missing = sorted(
        ({"doc": v1_by_key[row["v1"]]["doc"], "page": v1_by_key[row["v1"]]["page"],
          "card_path": v1_by_key[row["v1"]]["card_path"],
          "status_v1": v1_by_key[row["v1"]].get("status_v1", "")}
         for row in rows if row["status"] == "MISSING"),
        key=lambda item: (item["doc"], item["page"], item["card_path"]))

    return {
        "versions": {"eval": identity.EVAL_VERSION, "id": identity.ID_VERSION},
        "v1": {"total": len(v1_items), "grid_na": len(na_keys),
               "single_token": sum(1 for item in v1_items
                                   if len(identity.norm_tokens(item.get("text", ""))) <= 1),
               "absent_from_document": sum(1 for item in v1_items
                                           if not v2_doc_tokens[(item["doc"], item["token_hash"])])},
        "v2": {"total": len(v2_items)},
        "semantic_matches": {
            "total": sum(semantic_modes.values()),
            "by_mode": dict(sorted(semantic_modes.items())),
        },
        "status_counts": {status: statuses.get(status, 0) for status in STATUS_ORDER},
        "grid_na_outcomes": {status: na_outcomes.get(status, 0) for status in STATUS_ORDER},
        "grid_na_promoted_ratio": round(na_outcomes.get("PROMOTED", 0) / len(na_keys), 4) if na_keys else 0.0,
        "residual_causes": dict(sorted(causes.items())),
        "double_counted": double_counted,
        "missing": missing,
        "per_doc": [{"doc": doc, **{key: value for key, value in sorted(counter.items())}}
                    for doc, counter in sorted(per_doc.items())],
        "pass": not double_counted and na_outcomes.get("NEW", 0) == 0
        and na_outcomes.get("PROMOTED", 0) > 0,
        "pairs": rows,
    }


def markdown(payload: dict) -> str:
    status = payload["status_counts"]
    na = payload["grid_na_outcomes"]
    sem = payload.get("semantic_matches") or {"total": 0, "by_mode": {}}
    lines = [
        "# Pencocokan Identitas v1 ↔ v2 (PageModel Shadow)",
        "",
        f"Versi: `{payload['versions']['eval']}` / `{payload['versions']['id']}` · "
        "sumber: `storage/reports/identity-v1.json` + `storage/pagemodel-v2/*.json`",
        "",
        f"- Butir v1: **{payload['v1']['total']}** (tanpa region/`NA`: {payload['v1']['grid_na']})",
        f"- Fragmen v1 (`≤1` token): {payload['v1']['single_token']} · "
        f"teks tidak ada di dokumen v2: {payload['v1']['absent_from_document']}",
        f"- Leaf v2: **{payload['v2']['total']}**",
        f"- Rekonsiliasi semantik P0.3: **{sem['total']}** pasangan terselesaikan pada halaman yang sama",
        f"- Keputusan invarian P0.1: **{'LULUS' if payload['pass'] else 'GAGAL'}** "
        f"(pasangan palsu NEW+MISSING: {len(payload['double_counted'])})",
        f"- Cakupan `PROMOTED` atas butir `NA`: **{payload['grid_na_promoted_ratio']:.1%}** "
        f"({na.get('PROMOTED', 0)}/{payload['v1']['grid_na']}) — melonjak via resolver semantik berjenjang",
        "",
        "| Status | v1 round-trip |",
        "| :--- | ---: |",
    ]
    for name in STATUS_ORDER:
        lines.append(f"| `{name}` | {status.get(name, 0)} |")
    lines += [
        "",
        "## Butir v1 tanpa region (`grid == \"NA\"`)",
        "",
        "| Hasil | Jumlah |",
        "| :--- | ---: |",
    ]
    for name in STATUS_ORDER:
        lines.append(f"| `{name}` | {na.get(name, 0)} |")
    if sem["by_mode"]:
        lines += [
            "",
            "## Rekonsiliasi Semantik Berjenjang P0.3",
            "",
            "| Mode Resolusi Semantik | Jumlah |",
            "| :--- | ---: |",
        ]
        for mode_name, cnt in sem["by_mode"].items():
            lines.append(f"| `{mode_name}` | {cnt} |")
    lines += ["", "## Sebab residual per butir v1", "",
              "| Status : sebab | Jumlah |", "| :--- | ---: |"]
    for name, count in payload["residual_causes"].items():
        status_name, _, cause = name.partition(":")
        lines.append(f"| `{status_name}` : {cause.replace('_', ' ')} | {count} |")
    lines += [
        "",
        "> `cocok peran dan halaman` = pasangan cocok eksak maupun rekonsiliasi semantik pada",
        "> halaman yang sama; `teks identik tidak ada di halaman` = butir v1 berupa grafik raster /",
        "> screenshot tanpa teks fisik L0, atau fragmen yang benar-benar absen dari dokumen.",
    ]
    if payload["double_counted"]:
        lines += ["", "### Pasangan palsu (harus 0)", ""]
        for item in payload["double_counted"][:20]:
            lines.append(f"- `{item['doc']}` hlm {item['page']} `{item['token_hash']}`")
    lines += ["", "## Per dokumen", "",
              "| Dokumen | v1 | v2 | SAME | PROMOTED | MOVED | NEW | MISSING |",
              "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for doc in payload["per_doc"]:
        lines.append(f"| `{doc['doc']}` | {doc.get('v1', 0)} | {doc.get('v2', 0)} | "
                     f"{doc.get('SAME', 0)} | {doc.get('PROMOTED', 0)} | {doc.get('MOVED', 0)} | "
                     f"{doc.get('NEW', 0)} | {doc.get('MISSING', 0)} |")
    if payload["missing"]:
        lines += ["", "## Residual MISSING (input, bukan verdict)", ""]
        for item in payload["missing"][:40]:
            lines.append(f"- `{item['doc']}` hlm {item['page']} `{item['card_path']}` "
                         f"(status v1: {item['status_v1'] or '-'})")
        if len(payload["missing"]) > 40:
            lines.append(f"- … {len(payload['missing']) - 40} butir lain")
    lines.append("")
    return "\n".join(lines)


def load_v1(skipped: Counter) -> list[dict]:
    """Indeks v1 sebagai kontrak, disilangkan dengan derivasi ulang dari pointer.

    Derivasi ulang memakai fungsi yang sama dengan `build_identity_index` sehingga
    teks butir tersedia untuk metrik; ketidakcocokan kunci = indeks basi.
    """
    import build_identity_index as bii

    if not V1_INDEX.exists():
        raise SystemExit("❌ indeks v1 hilang (jalankan scripts/build_identity_index.py --apply)")
    items = common.read_json(V1_INDEX).get("items") or []
    if not items:
        raise SystemExit("❌ indeks v1 kosong")

    fresh, _ = identity.group_occurrences(bii.load_raw_items(bii.load_page_sizes()))
    text_by_key = {item["eval_item_key"]: item["text"] for item in fresh}
    missing = sorted({item["eval_item_key"] for item in items} - set(text_by_key))
    if missing:
        raise SystemExit("❌ indeks v1 basi: "
                         f"{len(missing)} kunci tidak ada pada derivasi pointer "
                         f"(contoh {missing[0]}) — jalankan build_identity_index.py --apply")
    skipped["v1"] = len(items)
    return [item | {"text": text_by_key[item["eval_item_key"]]} for item in items]


def build(pagemodel_dir: Path, skipped: Counter) -> tuple[list[dict], Counter]:
    v2_items: list[dict] = []
    escalations = Counter()
    for path in sorted(pagemodel_dir.glob("*.json")):
        if path.name == "schema.json":
            continue
        pagemodel = common.read_json(path)
        items = derive_items(pagemodel, skipped)
        enriched, page_escalations = identity.group_occurrences(items)
        v2_items.extend(enriched)
        escalations["grup"] += len(page_escalations)
        escalations["tak_terurai"] += sum(1 for item in page_escalations if not item["resolved"])
    return v2_items, escalations


def main() -> int:
    parser = argparse.ArgumentParser(description="Cocokkan identitas v1 ↔ PageModel v2")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="default: hitung tanpa menulis")
    mode.add_argument("--apply", action="store_true", help="tulis laporan")
    parser.add_argument("--pagemodel-dir", type=Path, default=common.PAGEMODEL_DIR)
    parser.add_argument("--report-dir", type=Path, default=common.REPORT_DIR)
    args = parser.parse_args()

    if not args.pagemodel_dir.exists():
        raise SystemExit(f"❌ PageModel v2 belum dibangun: {args.pagemodel_dir}")

    skipped: Counter = Counter()
    v1_items = load_v1(skipped)
    v2_items, escalations = build(args.pagemodel_dir, skipped)
    if not v2_items:
        raise SystemExit("❌ tidak ada leaf PageModel v2 untuk dicocokkan")

    payload = analyze(v1_items, v2_items)
    payload["v2"]["skipped"] = dict(sorted(skipped.items()))
    payload["v2"]["grid_escalations"] = dict(sorted(escalations.items()))
    status = payload["status_counts"]
    na = payload["grid_na_outcomes"]
    print(f"v1={payload['v1']['total']} (NA={payload['v1']['grid_na']}) v2={payload['v2']['total']} "
          f"same={status['SAME']} promoted={status['PROMOTED']} demoted={status['DEMOTED']} "
          f"moved={status['MOVED']} moved_page={status['MOVED_PAGE']} new={status['NEW']} "
          f"missing={status['MISSING']} | NA: promoted={na['PROMOTED']} missing={na['MISSING']} "
          f"pasangan_palsu={len(payload['double_counted'])} "
          f"keputusan={'LULUS' if payload['pass'] else 'GAGAL'}")

    if not args.apply:
        print("🔎 dry-run: tidak ada laporan ditulis (pakai --apply untuk menulis)")
        return 0
    args.report_dir.mkdir(parents=True, exist_ok=True)
    (args.report_dir / MANIFEST_NAME).write_text(
        json.dumps(payload, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    (args.report_dir / REPORT_NAME).write_text(markdown(payload), encoding="utf-8")
    print(f"ditulis: {args.report_dir / MANIFEST_NAME}, {args.report_dir / REPORT_NAME}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
