#!/usr/bin/env python3
"""
ETL Pipeline Runner — Matriks Komparasi Lampiran UU 23/2014 (F-7).

Menjalankan tahapan pipeline dengan urutan deterministik:
  1. generate   : scripts/build_matriks_komparasi_uu23.py (eksisting DB + K/L GDrive + Daerah)
  2. injects    : inject natuna -> inject kalbar (payload dari configs/inject_payloads/)
  3. enrich     : enrich bpom -> enrich ocr metadata -> update perumahan kl
  4. validate   : audit sampling ocr (read-only) -> dedup/check
  5. recount    : recount_metadata.py (sinkron counter metadata — remediasi audit §4c)

Semua tahapan bertahap dan idempoten sebisa mungkin; setiap tahap mencetak ringkasan.
Payload data ad-hoc WAJIB di configs/inject_payloads/, bukan literal dalam kode.
"""
import os
import subprocess
import sys

WORKSPACE_DIR = os.environ.get("MCP_WORKSPACE_DIR", "/home/aseps/MCP")
SCRIPTS_DIR = os.path.join(WORKSPACE_DIR, "scripts")
PIPELINE_DIR = os.path.join(SCRIPTS_DIR, "matriks_pipeline")
VENV_PY = os.path.join(WORKSPACE_DIR, ".venv", "bin", "python")

STAGES = [
    ("generate", os.path.join(SCRIPTS_DIR, "build_matriks_komparasi_uu23.py")),
    ("inject_natuna", os.path.join(PIPELINE_DIR, "inject_natuna.py")),
    ("inject_kalbar", os.path.join(PIPELINE_DIR, "inject_kalbar_perumahan.py")),
    ("enrich_bpom", os.path.join(PIPELINE_DIR, "enrich_bpom_matriks.py")),
    ("enrich_ocr", os.path.join(PIPELINE_DIR, "enrich_ocr_metadata.py")),
    ("update_perumahan_kl", os.path.join(PIPELINE_DIR, "update_perumahan_kl.py")),
    ("audit_sampling", os.path.join(PIPELINE_DIR, "audit_sampling_ocr.py")),
    ("recount", os.path.join(PIPELINE_DIR, "recount_metadata.py")),
]


def main(dry_run=False, stages=None):
    selected = [s for s in STAGES if stages is None or s[0] in stages]
    print("=" * 80)
    print("MATRIKS KOMPARASI UU23 — ETL PIPELINE RUNNER")
    print("Mode:", "DRY-RUN" if dry_run else "EXECUTE")
    print("Tahapan:", ", ".join(s[0] for s in selected))
    print("=" * 80)
    for name, path in selected:
        if not os.path.exists(path):
            print(f"  ⏭️  [{name}] SKIPPED — file tidak ada: {path}")
            continue
        if dry_run:
            print(f"  🧪 [{name}] DRY-RUN — {path}")
            continue
        print(f"  ▶️  [{name}] running: {path}")
        r = subprocess.run([VENV_PY, path], capture_output=True, text=True, timeout=1800)
        print((r.stdout or "")[-1500:])
        if r.returncode != 0:
            print(f"  ❌ [{name}] FAILED (exit {r.returncode}):")
            print((r.stderr or "")[-1500:])
            sys.exit(r.returncode)
        print(f"  ✅ [{name}] selesai")
    print("=" * 80)
    print("Pipeline selesai.")


if __name__ == "__main__":
    args = set(sys.argv[1:])
    dry = "--dry-run" in args
    only = [a for a in args if a != "--dry-run"]
    main(dry_run=dry, stages=only or None)
