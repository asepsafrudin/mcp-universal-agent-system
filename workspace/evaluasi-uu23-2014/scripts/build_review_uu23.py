#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_review_uu23.py — pisahkan antrean review dari riwayat terverifikasi.

Aturan:
  - review/out/*.html   -> dokumen BELUM_DIVERIFIKASI (antrean aktif)
  - review/arsip/*.html -> dokumen TERVERIFIKASI (jejak audit)

Status dibaca dari manifests/dokumen_sumber.json; pemetaan record -> dokumen dari
inputs/master/sarmak_master_atomik.json. Halaman dipindah dua arah bila status berubah.

Keluaran:
  - storage/reports/review_html_publik/  (antrean aktif, teredaksi + sidebar)
  - storage/reports/review_html_arsip/   (riwayat teredaksi + sidebar, tidak di-mount)

Pemakaian:
    .venv/bin/python workspace/evaluasi-uu23-2014/scripts/build_review_uu23.py
"""

import json
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
PROJECT = BASE / "workspace/evaluasi-uu23-2014"
OUT_SRC = PROJECT / "review/out"
ARSIP_SRC = PROJECT / "review/arsip"
OUT_HTML = BASE / "storage/reports/review_html_publik"
ARSIP_HTML = BASE / "storage/reports/review_html_arsip"
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"
MASTER = PROJECT / "inputs/master/sarmak_master_atomik.json"
REDACT = BASE / "scripts/redact_html_dir.py"
BACKUP_ROOT = BASE / "storage/backups"
PY = BASE / ".venv/bin/python"

PREVIEWS = (
    "modifikasi-preview.html",
    "strict-matrix-preview.html",
    "lokus-preview.html",
    "salvage-preview.html",
    "strict-final-preview.html",
    "decision-sheet.html",
)

VERIFIED = {"TERVERIFIKASI", "TERVERIFIKASI_NOL_BUTIR"}
ID_RE = re.compile(r'data-id="(SARM-(?:DAERAH|KL)-\d{2}-\d{3})"')


def page_status(path, id2doc, doc_status):
    ids = set(ID_RE.findall(path.read_text(encoding="utf-8", errors="replace")))
    docs = {id2doc.get(i) for i in ids if id2doc.get(i)}
    if not docs:
        return "UNKNOWN", docs
    statuses = {doc_status.get(d, "BELUM_DIVERIFIKASI") for d in docs}
    if statuses <= VERIFIED:
        return "TERVERIFIKASI", docs
    return "BELUM_DIVERIFIKASI", docs


def clean_html_dir(path):
    if not path.is_dir():
        return
    for p in path.glob("*.html"):
        if p.name != "index.html":
            p.unlink()


def sync_pdf_sources():
    """Salin bukti PDF dari review/out|arsip/sumber ke kanal yang disajikan."""
    for src_dir in (OUT_SRC / "sumber", ARSIP_SRC / "sumber"):
        if not src_dir.is_dir():
            continue
        for dst_dir in (OUT_HTML / "sumber", ARSIP_HTML / "sumber"):
            dst_dir.mkdir(parents=True, exist_ok=True)
            for pdf in src_dir.glob("*.pdf"):
                target = dst_dir / pdf.name
                if not target.exists() or target.stat().st_size != pdf.stat().st_size:
                    shutil.copy2(pdf, target)


def sync_previews():
    """Kembalikan halaman preview/decision sheet yang terhapus oleh clean_html_dir."""
    for name in PREVIEWS:
        src = PROJECT / "storage/reports" / name
        if src.exists():
            shutil.copy2(src, OUT_HTML / name)


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    doc_status = {d["dokumen_sumber"]: d.get("status_triase", "BELUM_DIVERIFIKASI")
                  for d in manifest["dokumen"]}
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    id2doc = {r["id_usulan"]: r.get("dokumen_sumber") for r in master}

    OUT_SRC.mkdir(parents=True, exist_ok=True)
    ARSIP_SRC.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_ROOT / f"task-236-review-{ts}"
    backup.mkdir(parents=True, exist_ok=True)
    for name, src in (("out", OUT_SRC), ("arsip", ARSIP_SRC),
                      ("review_html_publik", OUT_HTML), ("review_html_arsip", ARSIP_HTML)):
        if src.is_dir():
            shutil.copytree(src, backup / name)

    moves = []
    for src_dir, target_dir, wanted in ((OUT_SRC, ARSIP_SRC, "TERVERIFIKASI"),
                                        (ARSIP_SRC, OUT_SRC, "BELUM_DIVERIFIKASI")):
        for page in sorted(src_dir.glob("*.html")):
            status, docs = page_status(page, id2doc, doc_status)
            if status == wanted:
                target_dir.mkdir(parents=True, exist_ok=True)
                shutil.move(str(page), str(target_dir / page.name))
                moves.append((page.name, src_dir.name, target_dir.name, status, sorted(docs)))

    clean_html_dir(OUT_HTML)
    clean_html_dir(ARSIP_HTML)
    common = ["--section", "review",
              "--arsip-dir", str(BASE / "storage/reports/arsip_html_publik"),
              "--review-dir", str(OUT_HTML)]
    subprocess.run([str(PY), str(REDACT), "--src", str(OUT_SRC), "--dst", str(OUT_HTML),
                    *common, "--title", "Antrean Review HITL (teredaksi PII)"], check=True)
    if any(ARSIP_SRC.glob("*.html")):
        subprocess.run([str(PY), str(REDACT), "--src", str(ARSIP_SRC), "--dst", str(ARSIP_HTML),
                        *common, "--title", "Riwayat Review HITL (teredaksi PII)"], check=True)

    sync_pdf_sources()
    sync_previews()

    print(f"Backup : {backup}")
    print(f"Antrean: {len(list(OUT_SRC.glob('*.html')))} · Riwayat: {len(list(ARSIP_SRC.glob('*.html')))}")
    for name, a, b, status, docs in moves:
        print(f"  {name}: {a} -> {b} ({status}; {', '.join(docs)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
