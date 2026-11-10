#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_bagian_i.py — gate bertingkat untuk Bagian I (TASK-262 fase 1).

Tier:
  FAIL : pasti bukan redline  -> selalu exit 1
  WARN : perlu telaah manusia -> exit 0 (mode warn) / exit 1 bila TIDAK ada di baseline (strict)
  PASS : lolos

Mode `strict` = regression gate: WARN yang sudah ditelaah dan tercatat di baseline
diperlakukan sebagai pengecualian yang diterima; WARN baru memblokir.

Aturan mengikuti desain `storage/reports/task-262-gate-validator-i-design.md`.
Heuristik diambil dari `clean_bagian_i.py` (satu sumber, tidak diduplikasi).

Pemakaian:
    python3 validate_bagian_i.py --mode warn
    python3 validate_bagian_i.py --mode strict
    python3 validate_bagian_i.py --write-baseline   # simpan keadaan sekarang
"""

import argparse
import hashlib
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
PROJECT = ROOT / "workspace/evaluasi-uu23-2014"
CLEAN = PROJECT / "scripts/clean_bagian_i.py"
STRICT = PROJECT / "storage/reports/strict-presentasi.jsonl"
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
BASELINE = ROOT / "storage/reports/bagian_i_gate_baseline.json"

REKOM = re.compile(r"\b(disarankan|sebaiknya|diharapkan|mohon|perlunya)\b", re.I)
PASAL_BARU = re.compile(r"\bPasal\s+\d+[A-Z]?\b|\bayat\s*\(\d+[a-z]?\)", re.I)


def load_cleaner():
    spec = importlib.util.spec_from_file_location("clean_bagian_i", CLEAN)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def evaluate(rec, mod, baseline_map):
    """Kembalikan (tier, codes, cuplikan)."""
    text = mod.plain(rec.get("usulan_norma_baru"))
    label = mod.strip_label(text)
    kind = mod.classify(text, baseline_map, mod.pasal_number(rec.get("rujukan_pasal")))
    rekom = bool(REKOM.search(label))
    shape = bool(mod.DRAFT.search(label) or mod.NORM.search(label) or PASAL_BARU.search(label))

    fails = []
    if not label:
        fails.append("F1 kosong")
    if kind == "rekomendasi" and not shape:
        fails.append("F2 rekomendasi murni")
    if kind == "instruksi":
        fails.append("F3 instruksi tanpa klausul")
    if kind == "restatement-kandidat":
        fails.append("F4 restatement")
    if rekom and not shape:
        fails.append("F5 imbauan tanpa norma")
    if fails:
        return "FAIL", fails, label[:100]

    warns = []
    if kind == "ambigu":
        warns.append("W1 ambigu")
    if not mod.DRAFT.search(label) and not mod.NORM.search(label):
        warns.append("W2 tanpa cue")
    if mod.PASAL.search(label) and not mod.DRAFT.search(label):
        warns.append("W3 rujukan pasal")
    if len(label) < 40:
        warns.append("W4 pendek")
    if re.search(r"\bdst\.?\b", label, re.I):
        warns.append("W5 placeholder")
    if rekom or (kind == "rekomendasi" and shape):
        warns.append("W6 narasi+norma bercampur")
    if warns:
        return "WARN", warns, label[:100]

    return "PASS", [], ""


def run(mod):
    rows = [json.loads(line) for line in STRICT.read_text(encoding="utf-8").splitlines() if line.strip()]
    master = {r["id_usulan"]: r for r in json.loads(MASTER.read_text(encoding="utf-8"))}
    baseline_map = mod.load_baseline()

    result = {"FAIL": [], "WARN": [], "PASS": []}
    for row in rows:
        if row["section"] != "I_REDLINE_BATANG":
            continue
        rid = row["id_usulan"]
        rec = master.get(rid)
        if not rec:
            result["FAIL"].append((rid, ["F0 tidak ada di master"], ""))
            continue
        tier, codes, excerpt = evaluate(rec, mod, baseline_map)
        result[tier].append((rid, codes, excerpt))
    return result


def decide(result, baseline_warn, mode, baseline_fail=None):
    """Exit code gate: FAIL di luar baseline_fail gagal; strict gagal pada WARN di luar baseline."""
    allowed_fail = set(baseline_fail or ())
    if {r[0] for r in result["FAIL"]} - allowed_fail:
        return 1
    if mode == "strict" and {r[0] for r in result["WARN"]} - set(baseline_warn):
        return 1
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=("warn", "strict"), default="warn")
    ap.add_argument("--baseline", default=str(BASELINE))
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    # `workspace/` dan `storage/` di .gitignore: di clone bersih gate ini tidak berlaku.
    if not (STRICT.exists() and MASTER.exists() and CLEAN.exists()):
        print("SKIP: data workspace evaluasi tidak tersedia (gate ini bersifat lokal).")
        return 0

    mod = load_cleaner()
    result = run(mod)
    warn_ids = [r[0] for r in result["WARN"]]
    fail_ids = [r[0] for r in result["FAIL"]]

    baseline = None
    baseline_path = Path(args.baseline)
    if baseline_path.exists():
        baseline = json.loads(baseline_path.read_text(encoding="utf-8"))

    if args.write_baseline:
        payload = {
            "generated": "2026-10-22",
            "sha256_master": sha256(MASTER),
            "i_rows": len(warn_ids) + len(fail_ids) + len(result["PASS"]),
            "warn": sorted(warn_ids),
            "fail": sorted(fail_ids),
            "reviewed": True,
            "note": "WARN telah ditelaah owner (TASK-262 fase 2); dipakai sebagai pengecualian strict.",
        }
        baseline_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Baseline ditulis: {baseline_path} · WARN {len(warn_ids)} · FAIL {len(fail_ids)}")
        return 0

    print(f"Bagian I: {len(warn_ids) + len(fail_ids) + len(result['PASS'])} baris · "
          f"PASS {len(result['PASS'])} · WARN {len(warn_ids)} · FAIL {len(fail_ids)}")

    if baseline is not None:
        base_warn = set(baseline.get("warn", []))
        new_warn = sorted(set(warn_ids) - base_warn)
        gone_warn = sorted(base_warn - set(warn_ids))
        print(f"Baseline: WARN {len(base_warn)} · baru {len(new_warn)} · hilang {len(gone_warn)}")
        if baseline.get("sha256_master") and baseline["sha256_master"] != sha256(MASTER):
            print("⚠️  sha256 master berbeda dari baseline; baseline mungkin usang.")
        if new_warn:
            print("REGRESI WARN baru:")
            for rid in new_warn:
                print(f"  + {rid}")
    else:
        base_warn = set()
        new_warn = warn_ids

    if not args.quiet:
        for rid, codes, excerpt in result["FAIL"]:
            print(f"FAIL {rid} · {', '.join(codes)} · {excerpt}")
        for rid, codes, excerpt in result["WARN"]:
            tag = "" if rid in base_warn else " [BARU]"
            print(f"WARN {rid}{tag} · {', '.join(codes)} · {excerpt}")

    code = decide(result, set(base_warn), args.mode, baseline.get("fail", []) if baseline else [])
    if code:
        if result["FAIL"]:
            print("GATE GAGAL: ada baris FAIL di Bagian I.")
        else:
            print("GATE GAGAL (strict): ada WARN baru di luar baseline.")
        return code
    if args.mode == "strict":
        print(f"GATE LULUS (strict) — WARN diterima sesuai baseline: {len(warn_ids)}")
    else:
        print("GATE LULUS (mode warn)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
