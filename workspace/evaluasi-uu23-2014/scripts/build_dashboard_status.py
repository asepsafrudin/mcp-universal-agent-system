#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_dashboard_status.py — cache metrik untuk dashboard landing /.

Membaca manifest, master, atestasi, kanal HTML, dan artifact terbaru; menulis
`storage/reports/dashboard_status.json`. Jalankan setelah perubahan data/kanal.

Pemakaian:
    .venv/bin/python workspace/evaluasi-uu23-2014/scripts/build_dashboard_status.py
"""

import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
PROJECT = BASE / "workspace/evaluasi-uu23-2014"
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"
MASTER = PROJECT / "inputs/master/sarmak_master_atomik.json"
MASTER_JSONL = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl"
BATCH_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
ATTEST_DIR = PROJECT / "storage/attestations"
REVIEW_OUT = PROJECT / "review/out"
REVIEW_ARSIP = PROJECT / "review/arsip"
DOC_HTML = BASE / "storage/reports/saran_masukan_html_publik"
ARSIP_HTML = BASE / "storage/reports/arsip_html_publik"
REVIEW_HTML = BASE / "storage/reports/review_html_publik"
REVIEW_ARSIP_HTML = BASE / "storage/reports/review_html_arsip"
PUBLIC_MANIFEST = BASE / "public/manifest.json"
OUT = PROJECT / "storage/reports/dashboard_status.json"
LINT = BASE / "scripts/lint_sarmak_atomik.py"

PII_PATTERNS = {
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "telepon": re.compile(r"\(\d{3,4}\)\s*\d{3,6}(?:[-\s]?\d{3,4})?(?!\d)"),
    "nip": re.compile(r"\b\d{8}[\s.]?\d{6}[\s.]?\d[\s.]?\d{3}\b"),
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def n_html(path: Path) -> int:
    return len([p for p in path.glob("*.html") if p.name != "index.html"]) if path.is_dir() else 0


def pii_scan(dirs):
    total = {k: 0 for k in PII_PATTERNS}
    for d in dirs:
        if not d.is_dir():
            continue
        for p in d.glob("*.html"):
            text = p.read_text(encoding="utf-8", errors="ignore")
            for key, pat in PII_PATTERNS.items():
                total[key] += len(pat.findall(text))
    return total


def lint(path: Path):
    if not path.exists():
        return {"ok": None, "pesan": "berkas tidak ada"}
    proc = subprocess.run([sys.executable, str(LINT), str(path)],
                          capture_output=True, text=True)
    last = (proc.stdout or proc.stderr).strip().splitlines()
    return {"ok": proc.returncode == 0, "pesan": last[-1][:220] if last else ""}


def recent(limit=6):
    rows = []
    for root in (BASE / "storage/reports", PROJECT / "storage/reports"):
        if not root.is_dir():
            continue
        for p in root.iterdir():
            if not p.is_file() or p.suffix.lower() not in (".html", ".md", ".json"):
                continue
            rows.append({
                "nama": p.name,
                "path": str(p.relative_to(BASE)),
                "mtime": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds"),
            })
    rows.sort(key=lambda r: r["mtime"], reverse=True)
    return rows[:limit]


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    summary = manifest["summary"]
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    master_hash = sha256(MASTER)

    doc_hash = {d["dokumen_sumber"]: d.get("sha256_bersih") for d in manifest["dokumen"]}
    att_total = att_valid = att_stale = att_flag = 0
    att_files = sorted(ATTEST_DIR.glob("*.jsonl")) if ATTEST_DIR.is_dir() else []
    for p in att_files:
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            att_total += 1
            try:
                row = json.loads(line)
            except Exception:
                att_stale += 1
                continue
            if row.get("sha256_master") != master_hash:
                att_stale += 1
                continue
            doc = next((d for d in manifest["dokumen"]
                        if any(r["id_usulan"] == row.get("id_usulan") and r["dokumen_sumber"] == d["dokumen_sumber"]
                               for r in master)), None)
            if doc and row.get("sha256_sumber") != doc_hash.get(doc["dokumen_sumber"]):
                att_stale += 1
                continue
            att_valid += 1
            if row.get("verdict") == "FLAG":
                att_flag += 1

    kat = Counter(r.get("kategori_sumber") for r in master)
    target = Counter(r.get("target_uu23") for r in master)
    status = Counter((r.get("status_record") or "AKTIF") for r in master)
    doc_kat = Counter(d.get("kategori") for d in manifest["dokumen"])

    batches = sorted(BATCH_DIR.glob("batch_*.jsonl"))
    batch_lint = [{"berkas": p.name, **lint(p)} for p in batches]

    data = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "manifest_timestamp": summary.get("timestamp"),
        "master_sha256": master_hash,
        "summary": {
            "dokumen": summary["n_dokumen"],
            "dokumen_daerah": doc_kat.get("DAERAH", 0),
            "dokumen_kl": doc_kat.get("KL", 0),
            "record": summary["n_record"],
            "record_aktif": summary["n_record_aktif"],
            "digabung": summary["n_digabung"],
            "fragmen": summary["n_fragmen"],
            "lampiran": summary["n_lampiran"],
            "lampiran_aktif": summary["n_lampiran_aktif"],
            "terverifikasi": summary.get("n_terverifikasi", 0),
            "belum_diverifikasi": summary.get("n_belum_diverifikasi", 0),
            "tak_terpetakan": len(summary.get("dokumen_tak_terpetakan", [])),
            "nol_butir": summary.get("n_dokumen_nol_butir", 0),
            "dikonolidasi": len(summary.get("dikonolidasi", {})),
        },
        "kategori_record": dict(kat),
        "target_record": dict(target),
        "status_record": dict(status),
        "artefak": summary.get("per_artefak", {}),
        "hitl": {
            "terverifikasi": summary.get("n_terverifikasi", 0),
            "belum": summary.get("n_belum_diverifikasi", 0),
            "progress_pct": round(100 * summary.get("n_terverifikasi", 0) / max(summary["n_dokumen"], 1), 1),
            "attestasi_total": att_total,
            "attestasi_valid": att_valid,
            "attestasi_stale": att_stale,
            "flag": att_flag,
            "antrean": n_html(REVIEW_OUT),
            "riwayat": n_html(REVIEW_ARSIP),
            "files": [p.name for p in att_files],
        },
        "kanal": {
            "dokumen": n_html(DOC_HTML),
            "arsip": n_html(ARSIP_HTML),
            "review": n_html(REVIEW_HTML),
            "riwayat": n_html(REVIEW_ARSIP_HTML),
            "public_items": len(json.loads(PUBLIC_MANIFEST.read_text(encoding="utf-8"))["items"])
            if PUBLIC_MANIFEST.exists() else 0,
        },
        "kualitas": {
            "pii": pii_scan((DOC_HTML, ARSIP_HTML, REVIEW_HTML, REVIEW_ARSIP_HTML)),
            "lint_master": lint(MASTER_JSONL),
            "lint_batch_lolos": sum(1 for b in batch_lint if b["ok"]),
            "lint_batch_total": len(batch_lint),
        },
        "recent": recent(),
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Ditulis: {OUT} ({OUT.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
