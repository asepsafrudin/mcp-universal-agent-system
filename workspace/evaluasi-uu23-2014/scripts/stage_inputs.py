#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""stage_inputs.py — pembekuan bahan proyek "Evaluasi UU 23 2014".

Menyalin semua bahan turunan yang dibutuhkan ke `inputs/` (snapshot beku) dan
mencatat SHA-256 + path asal setiap berkas ke `inputs/SOURCES.json`.

Berkas mentah berukuran besar (PDF sumber pemda, PDF BPK RI) TIDAK disalin secara
default — hanya dicatat path + hash. Gunakan `--with-raw` untuk menyalinnya juga.

Idempoten: berkas tujuan yang hash-nya sudah sama akan dilewati (`--force` untuk
menimpa paksa).

Pemakaian:
    .venv/bin/python scripts/stage_inputs.py [--with-raw] [--force]
"""

import argparse
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

PROJECT = Path("/home/aseps/MCP/workspace/evaluasi-uu23-2014")
ROOT = Path("/home/aseps/MCP")

FILES = {
    "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json":
        "inputs/master/sarmak_master_atomik.json",
    "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl":
        "inputs/master/sarmak_master_atomik.jsonl",
    "storage/processed/saran_masukan_atomik/metadata/sarmak_dokumen_metadata.jsonl":
        "inputs/metadata/sarmak_dokumen_metadata.jsonl",
    "storage/reports/matriks_komparasi_lampiran_uu23.json":
        "inputs/baseline/matriks_komparasi_lampiran_uu23.json",
    "storage/reports/matriks_komparasi_batang_tubuh_uu23.json":
        "inputs/baseline/matriks_komparasi_batang_tubuh_uu23.json",
    "storage/reports/uu23_2014_naskah_asli.json":
        "inputs/naskah/uu23_2014_naskah_asli.json",
    "storage/reports/uu23_2014_naskah_resmi_lengkap.md":
        "inputs/naskah/uu23_2014_naskah_resmi_lengkap.md",
    "config/schemas/sarmak_atomik.schema.json":
        "inputs/schema/sarmak_atomik.schema.json",
    "config/schemas/sarmak_dokumen_metadata.schema.json":
        "inputs/schema/sarmak_dokumen_metadata.schema.json",
    "storage/reports/audit_konformansi_atom_lampiran_uu23.md":
        "inputs/referensi/audit_konformansi_atom_lampiran_uu23.md",
    "storage/reports/audit_konformansi_atom_lampiran_uu23.json":
        "inputs/referensi/audit_konformansi_atom_lampiran_uu23.json",
    "storage/reports/klasifikasi_sumber_kewenangan_uu23.md":
        "inputs/referensi/klasifikasi_sumber_kewenangan_uu23.md",
    "storage/reports/klasifikasi_sumber_kewenangan_uu23.json":
        "inputs/referensi/klasifikasi_sumber_kewenangan_uu23.json",
    "storage/reports/laporan_audit_ekstraksi_uu23.md":
        "inputs/referensi/laporan_audit_ekstraksi_uu23.md",
    "docs/04-operations/10-metodologi-evaluasi-sumber-uu23.md":
        "inputs/referensi/10-metodologi-evaluasi-sumber-uu23.md",
}

BATCH_GLOB = "storage/processed/saran_masukan_atomik/json/batch_*.jsonl"

TREES = {
    "storage/processed/saran_masukan_atomik/markdown": "inputs/markdown",
}

# Skrip upstream yang dibekukan apa adanya sebagai bahan (punya path absolut bawaan;
# lihat requires_parameterization pada SOURCES.json).
TOOLS = {
    "scripts/audit_atom_lampiran_uu23.py": "tools/upstream/audit_atom_lampiran_uu23.py",
    "scripts/classify_kewenangan_sources.py": "tools/upstream/classify_kewenangan_sources.py",
    "scripts/lint_sarmak_atomik.py": "tools/upstream/lint_sarmak_atomik.py",
    "scripts/audit_reklasifikasi_lampiran.py": "tools/upstream/audit_reklasifikasi_lampiran.py",
    "scripts/render_matriks_html.py": "tools/upstream/render_matriks_html.py",
}

# Berkas otoritatif yang TIDAK disalin (dipakai bersama / terlalu besar) — dirujuk + di-hash.
REFERENCED = {
    "workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py":
        "resolver join kanonik (resolve_bidang/lookup_sub) — dipakai bersama korespondensi-server",
    "workspace/korespondensi-server/src/routers/evaluasi_uu23.py":
        "router HITL kurasi yang sudah ada — jangan disalin, cukup dilengkapi",
    "config/port-registry.json": "registry alokasi port (wajib dikonsultasi sebelum buka layanan)",
}

RAW_TREES = {
    "storage/reports/gdrive_materi_uu23": "inputs/raw/pemda",
    "storage/raw_documents/uu23_regulasi_pdf": "inputs/raw/uu23_bpk",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def stage_file(src: Path, dst: Path, force: bool):
    if not src.exists():
        return "ABSEN", None
    dst.parent.mkdir(parents=True, exist_ok=True)
    digest = sha256(src)
    if dst.exists() and not force and sha256(dst) == digest:
        return "SKIP", digest
    shutil.copy2(src, dst)
    return "COPY", digest


def main():
    ap = argparse.ArgumentParser(description="Bekukan bahan proyek Evaluasi UU 23 2014.")
    ap.add_argument("--with-raw", action="store_true", help="Salin juga PDF mentah (≈107 MB).")
    ap.add_argument("--force", action="store_true", help="Timpa walau hash sudah sama.")
    args = ap.parse_args()

    entries = []
    stats = {"COPY": 0, "SKIP": 0, "ABSEN": 0, "REF": 0}

    plan = dict(FILES)
    for src in sorted(ROOT.glob(BATCH_GLOB)):
        plan[str(src.relative_to(ROOT))] = f"inputs/master/batches/{src.name}"
    for src_dir, dst_dir in TREES.items():
        base = ROOT / src_dir
        for p in sorted(base.rglob("*")):
            if p.is_file():
                plan[str(p.relative_to(ROOT))] = f"{dst_dir}/{p.relative_to(base)}"

    for src_rel in sorted(plan):
        src, dst = ROOT / src_rel, PROJECT / plan[src_rel]
        status, digest = stage_file(src, dst, args.force)
        stats[status] += 1
        entries.append({
            "kind": "input",
            "source": f"$ROOT/{src_rel}",
            "dest": f"$PROJECT/{plan[src_rel]}",
            "sha256": digest,
            "status": status,
            "bytes": src.stat().st_size if src.exists() else None,
        })

    for src_rel, dst_rel in sorted(TOOLS.items()):
        src, dst = ROOT / src_rel, PROJECT / dst_rel
        status, digest = stage_file(src, dst, args.force)
        stats[status] += 1
        entries.append({
            "kind": "tool",
            "source": f"$ROOT/{src_rel}",
            "dest": f"$PROJECT/{dst_rel}",
            "sha256": digest,
            "status": status,
            "requires_parameterization": True,
            "note": "verbatim dari upstream; path absolut bawaan belum diarahkan ke inputs/",
        })

    for src_rel, note in sorted(REFERENCED.items()):
        src = ROOT / src_rel
        stats["REF"] += 1
        entries.append({
            "kind": "referenced",
            "source": f"$ROOT/{src_rel}",
            "sha256": sha256(src) if src.exists() else None,
            "note": note,
        })

    for src_dir, dst_dir in sorted(RAW_TREES.items()):
        base = ROOT / src_dir
        n = 0
        total = 0
        if base.exists():
            for p in sorted(base.rglob("*")):
                if p.is_file():
                    n += 1
                    total += p.stat().st_size
                    if args.with_raw:
                        status, digest = stage_file(p, PROJECT / dst_dir / p.relative_to(base), args.force)
                        stats[status] += 1
                        entries.append({
                            "kind": "raw", "source": f"$ROOT/{p.relative_to(ROOT)}",
                            "dest": f"$PROJECT/{dst_dir}/{p.relative_to(base)}",
                            "sha256": digest, "status": status,
                        })
        entries.append({
            "kind": "raw_tree",
            "source": f"$ROOT/{src_dir}",
            "dest": f"$PROJECT/{dst_dir}",
            "copied": args.with_raw,
            "files": n,
            "bytes": total,
            "note": "tidak disalin secara default (--with-raw untuk menyalin)",
        })

    out = {
        "project": {"name": "Evaluasi UU 23 2014", "dir": str(PROJECT)},
        "frozen_at": datetime.now().isoformat(timespec="seconds"),
        "with_raw": args.with_raw,
        "stats": stats,
        "entries": entries,
    }
    dest = PROJECT / "inputs/SOURCES.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print("=" * 74)
    print("STAGE INPUTS — Evaluasi UU 23 2014")
    print("=" * 74)
    for k in ("COPY", "SKIP", "ABSEN", "REF"):
        print(f"  • {k:<5}: {stats[k]}")
    print(f"  • manifest      : {dest}")
    return out


if __name__ == "__main__":
    main()
