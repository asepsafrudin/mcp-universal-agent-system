#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_lokus_usulan.py — validasi sidecar usulan lokus HITL.

Memeriksa:
  1. kepatuhan skema `lokus_usulan.schema.json`;
  2. `id_usulan` ada di master;
  3. hash master & berkas bersih masih cocok (menolak usulan basi);
  4. level PASAL/BAB/PENJELASAN benar-benar ada di naskah asli UU 23/2014;
  5. label LAMPIRAN memakai prefiks LAMPIRAN.

Read-only. Keluaran: storage/reports/lokus-usulan-validasi.{json,md}
"""

import argparse
import glob
import hashlib
import json
import re
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
ROOT = PROJECT.parents[1]
MASTER = PROJECT / "inputs/master/sarmak_master_atomik.json"
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"
SCHEMA = PROJECT / "review/lokus_usulan.schema.json"
NASKAH = ROOT / "storage/reports/uu23_2014_naskah_asli.json"
OUT_JSON = PROJECT / "storage/reports/lokus-usulan-validasi.json"
OUT_MD = PROJECT / "storage/reports/lokus-usulan-validasi.md"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_official():
    data = json.loads(NASKAH.read_text(encoding="utf-8"))
    pasal, bab = set(), set()
    for entry in data.get("bab_list", []):
        m = re.search(r"BAB\s+([IVXLCDM]+[A-Z]?)", entry.get("nomor") or "", re.I)
        if m:
            bab.add(m.group(1).upper())
        for p in entry.get("pasal_list", []):
            if isinstance(p.get("nomor"), int):
                pasal.add(p["nomor"])
    return pasal, bab


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("path", nargs="?", default=str(ROOT / "storage/attestations/*.lokus.jsonl"),
                    help="Glob berkas lokus JSONL (default storage/attestations/*.lokus.jsonl)")
    args = ap.parse_args()

    import jsonschema

    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    by_id = {r["id_usulan"]: r for r in master}
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    by_doc = {d["dokumen_sumber"]: d for d in manifest["dokumen"]}
    pasal_set, bab_set = load_official()
    master_hash = sha256(MASTER)

    files = sorted(glob.glob(args.path))
    rows, errors = [], []
    for path in files:
        for lineno, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except Exception as exc:
                errors.append(f"{Path(path).name}:{lineno}: JSON rusak ({exc})")
                continue
            rows.append(row)
            where = f"{Path(path).name}:{lineno}"
            try:
                jsonschema.validate(row, schema)
            except Exception as exc:
                errors.append(f"{where}: skema: {exc.message}")
                continue

            rid = row["id_usulan"]
            rec = by_id.get(rid)
            if not rec:
                errors.append(f"{where}: id_usulan tidak ada di master: {rid}")
                continue
            if row["sha256_master"] != master_hash:
                errors.append(f"{where}: sha256_master basi")
            doc = rec.get("dokumen_sumber")
            entry = by_doc.get(doc)
            if not entry:
                errors.append(f"{where}: dokumen_sumber tidak ada di manifest: {doc}")
            else:
                clean = PROJECT / entry["berkas_bersih"]
                if clean.exists() and row["sha256_sumber"] != sha256(clean):
                    errors.append(f"{where}: sha256_sumber tidak cocok dengan berkas bersih")

            lok = row["lokus_usulan"]
            level, label = lok["level"], lok["label"]
            if level in ("PASAL", "PENJELASAN"):
                m = re.search(r"Pasal\s+(\d+)", label, re.I)
                if not m:
                    errors.append(f"{where}: label {level} tanpa nomor pasal")
                elif int(m.group(1)) not in pasal_set:
                    errors.append(f"{where}: Pasal {m.group(1)} tidak ada di naskah asli")
            elif level == "BAB":
                m = re.search(r"BAB\s+([IVXLCDM]+[A-Z]?)", label, re.I)
                if not m:
                    errors.append(f"{where}: label BAB tanpa nomor bab")
                elif m.group(1).upper() not in bab_set:
                    errors.append(f"{where}: BAB {m.group(1)} tidak ada di naskah asli")
            elif level == "LAMPIRAN" and not label.upper().startswith("LAMPIRAN"):
                errors.append(f"{where}: label LAMPIRAN harus dimulai 'LAMPIRAN'")
            elif level in ("AYAT", "HURUF"):
                if not re.search(r"\bayat\b|\bhuruf\b", label, re.I):
                    errors.append(f"{where}: label {level} tidak menyebut ayat/huruf")

    payload = {
        "path": args.path,
        "file": len(files),
        "baris": len(rows),
        "pasal_resmi": len(pasal_set),
        "bab_resmi": len(bab_set),
        "errors": errors,
        "gate": "LULUS" if not errors else "GAGAL",
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# Validasi Usulan Lokus HITL",
        "",
        f"> **Gate:** **{payload['gate']}** · {payload['file']} berkas · {payload['baris']} baris · "
        f"{len(errors)} error",
        "",
        f"> Pasal resmi: {len(pasal_set)} · BAB resmi: {len(bab_set)}",
        "",
    ]
    if errors:
        lines += ["## Error", ""] + [f"- {e}" for e in errors]
    else:
        lines += ["Tidak ada error."]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Gate: {payload['gate']} | berkas {payload['file']} | baris {payload['baris']} | "
          f"error {len(errors)}")
    for e in errors[:20]:
        print("  -", e)
    print("Artefak:", OUT_JSON)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
