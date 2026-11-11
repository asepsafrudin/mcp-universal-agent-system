#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""validate_dokumen_metadata.py — validasi sidecar metadata Zona I.

Memeriksa:
  1. kepatuhan skema `sarmak_dokumen_metadata.schema.json`;
  2. setiap objek `provenance` punya `mode` + `sumber`, dan `inferred` punya `catatan`;
  3. `id_usulan_terkait` dan `usulan_atomik.id_usulan` ada di master;
  4. hash `berkas_bersih` cocok dengan manifest;
  5. field PII yang diklaim benar-benar ada.

Read-only. Keluaran: storage/reports/task-236-sidecar-validasi.{json,md}
"""

import argparse
import hashlib
import json
from pathlib import Path

PROJECT = Path("/home/aseps/MCP/workspace/evaluasi-uu23-2014")
DEFAULT_PATH = PROJECT / "inputs/metadata/sarmak_dokumen_metadata.jsonl"
SCHEMA = PROJECT / "inputs/schema/sarmak_dokumen_metadata.schema.json"
MASTER = PROJECT / "inputs/master/sarmak_master_atomik.json"
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"
OUT_JSON = PROJECT / "storage/reports/task-236-sidecar-validasi.json"
OUT_MD = PROJECT / "storage/reports/task-236-sidecar-validasi.md"

PII_EXCEPTIONS = set()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk_provenance(obj, path="$"):
    found = []
    if isinstance(obj, dict):
        prov = obj.get("provenance")
        if isinstance(prov, dict):
            found.append((f"{path}.provenance", prov))
        for k, v in obj.items():
            if k == "provenance":
                continue
            found.extend(walk_provenance(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            found.extend(walk_provenance(v, f"{path}[{i}]"))
    return found


def get_path(obj, dotted):
    cur = obj
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None, False
        cur = cur[part]
    return cur, True


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--path", default=str(DEFAULT_PATH))
    args = ap.parse_args()

    import jsonschema

    path = Path(args.path)
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    master = json.loads(MASTER.read_text(encoding="utf-8"))
    known_ids = {r["id_usulan"] for r in master}
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    by_doc = {d["dokumen_sumber"]: d for d in manifest["dokumen"]}

    rows, errors = [], []
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except Exception as e:
            errors.append(f"{path.name}:{lineno}: JSON rusak ({e})")
            continue
        rows.append(row)
        try:
            jsonschema.validate(row, schema)
        except Exception as e:
            errors.append(f"{path.name}:{lineno}: skema: {e.message}")

        for prov_path, prov in walk_provenance(row):
            mode = prov.get("mode")
            if not mode:
                errors.append(f"{path.name}:{lineno}: {prov_path} tanpa mode")
            if not (prov.get("sumber") or "").strip():
                errors.append(f"{path.name}:{lineno}: {prov_path} tanpa sumber")
            if mode == "inferred" and not (prov.get("catatan") or "").strip():
                errors.append(f"{path.name}:{lineno}: {prov_path} inferred tanpa catatan")

        related = row.get("id_usulan_terkait") or []
        for rid in related:
            if rid not in known_ids:
                errors.append(f"{path.name}:{lineno}: id_usulan_terkait tak dikenal: {rid}")
        uid = (row.get("usulan_atomik") or {}).get("id_usulan")
        if uid and uid not in known_ids:
            errors.append(f"{path.name}:{lineno}: usulan_atomik.id_usulan tak dikenal: {uid}")
        if uid and related and uid not in related:
            errors.append(f"{path.name}:{lineno}: usulan_atomik.id_usulan tidak ada di id_usulan_terkait")

        doc = row.get("dokumen_sumber")
        mentry = by_doc.get(doc)
        if not mentry:
            errors.append(f"{path.name}:{lineno}: dokumen_sumber tidak ada di manifest: {doc}")
        else:
            clean = PROJECT / row["berkas_bersih"]
            if not clean.exists():
                errors.append(f"{path.name}:{lineno}: berkas_bersih tidak ada: {clean}")
            elif sha256(clean) != mentry.get("sha256_bersih"):
                errors.append(f"{path.name}:{lineno}: hash berkas_bersih != manifest")

        pii = row.get("pii") or {}
        if pii.get("mengandung_pii"):
            fields = pii.get("field_pii") or []
            if not fields:
                errors.append(f"{path.name}:{lineno}: PII true tetapi field_pii kosong")
            for f in fields:
                _, ok = get_path(row, f)
                if not ok:
                    errors.append(f"{path.name}:{lineno}: field_pii tidak ditemukan: {f}")

    inferred = 0
    for row in rows:
        inferred += sum(1 for _, p in walk_provenance(row) if p.get("mode") == "inferred")

    payload = {
        "task": "TASK-236",
        "path": str(path),
        "baris": len(rows),
        "inferred": inferred,
        "errors": errors,
        "gate": "LULUS" if not errors else "GAGAL",
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# TASK-236 — Validasi Sidecar Metadata",
        "",
        f"> **Gate:** **{payload['gate']}** · baris {len(rows)} · inferred {inferred} · error {len(errors)}",
        "",
        f"> Path: `{path}`",
        "",
    ]
    if errors:
        lines += ["## Error", ""] + [f"- {e}" for e in errors]
    else:
        lines += ["Tidak ada error."]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Gate: {payload['gate']} | baris {len(rows)} | inferred {inferred} | error {len(errors)}")
    for e in errors[:20]:
        print("  -", e)
    print("Artefak:", OUT_JSON)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
