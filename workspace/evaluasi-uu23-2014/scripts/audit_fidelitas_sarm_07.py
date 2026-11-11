#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_fidelitas_sarm_07.py — audit fidelitas ekstraksi atomik SARM-DAERAH-07-001.

Read-only. Membandingkan record master terhadap tabel sumber Pemprov Kalimantan Utara
(5 kolom), memeriksa integritas hash berkas bersih terhadap manifest, dan menilai tiga
cacat field yang tercatat di docs/keputusan.md §B.6:

  1. RUJUKAN_PASAL      field memuat seluruh rumusan masalah, bukan rujukan singkat.
  2. DUPLIKASI_USULAN   usulan_norma_baru identik dengan bunyi_rekomendasi_saran.
  3. KETERANGAN_SEMANTIK  keterangan memuat tujuan kebijakan, bukan dasar regulasi.

Pemakaian:
    .venv/bin/python workspace/evaluasi-uu23-2014/scripts/audit_fidelitas_sarm_07.py
    ... --no-strict   # exit 0 walau ada temuan P1

Keluaran: workspace/evaluasi-uu23-2014/storage/reports/task-236-audit-fidelitas-07.{json,md}
"""

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

BASE = Path("/home/aseps/MCP")
PROJECT = BASE / "workspace/evaluasi-uu23-2014"
MASTER = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
SOURCE = BASE / "storage/reports/saran_masukan_daerah_extracted/07_Prov_Kalimantan_Utara_Usulan_Perubahan_UU_Pemda.md"
CLEAN = PROJECT / "inputs/markdown/daerah/SARM_DAERAH_07_Kaltara_clean.md"
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"
OUT_JSON = PROJECT / "storage/reports/task-236-audit-fidelitas-07.json"
OUT_MD = PROJECT / "storage/reports/task-236-audit-fidelitas-07.md"

RECORD_ID = "SARM-DAERAH-07-001"
DOC_NAME = "07_Prov_Kalimantan_Utara_Usulan_Perubahan_UU_Pemda.md"

sys.path.insert(0, str(BASE / "scripts"))
from lint_sarmak_atomik import _is_separator, _split_row  # noqa: E402

RE_CITATION = re.compile(
    r"\b(?:UU|Undang-Undang|PP|Perpres|Perda|Perkada|Permendagri|Peraturan Menteri|Pasal)\b",
    re.IGNORECASE,
)


def demark(text):
    text = re.sub(r"<br\s*/?>", " ", text or "", flags=re.IGNORECASE)
    text = re.sub(r"[*_#>`]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_source_row(path: Path):
    lines = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").split("\n")
    header, rows, i = None, [], 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|") and i + 1 < len(lines) and _is_separator(lines[i + 1]):
            cand = _split_row(lines[i])
            if any("permasalahan" in demark(c).lower() for c in cand):
                header = cand
                i += 2
                while i < len(lines) and lines[i].lstrip().startswith("|"):
                    if not _is_separator(lines[i]):
                        rows.append(_split_row(lines[i]))
                    i += 1
                break
        i += 1
    if not header or not rows:
        raise SystemExit(f"Tabel sumber tidak ditemukan: {path}")
    if len(header) != 5 or len(rows) != 1:
        raise SystemExit(f"Bentuk tabel tak terduga: {len(header)} kolom, {len(rows)} baris")
    no, substansi, masalah, saran, ket = rows[0]
    if not re.fullmatch(r"\*\*1\*\*", no.strip()):
        raise SystemExit(f"Baris pertama bukan butir 1: {no!r}")
    return {"header": header, "substansi": substansi, "masalah": masalah,
            "saran": saran, "keterangan": ket}


def expected_short_reference(substansi: str) -> str:
    bab = re.findall(r"\bBAB\s+[IVXLC]+\b", demark(substansi), flags=re.IGNORECASE)
    seen, ordered = set(), []
    for b in bab:
        key = b.upper()
        if key not in seen:
            seen.add(key)
            ordered.append(key)
    return " jo. ".join(ordered)


def check(checks, kode, field, status, nilai, harapan, catatan, severity):
    checks.append({
        "kode": kode,
        "field": field,
        "status": status,
        "nilai": nilai,
        "harapan": harapan,
        "catatan": catatan,
        "severity": severity,
    })


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--no-strict", action="store_true", help="exit 0 walau ada P1")
    args = ap.parse_args()

    master = json.loads(MASTER.read_text(encoding="utf-8"))
    recs = [r for r in master if r.get("dokumen_sumber") == DOC_NAME]
    if len(recs) != 1:
        raise SystemExit(f"Harap 1 record untuk {DOC_NAME}, ditemukan {len(recs)}")
    rec = recs[0]
    if rec.get("id_usulan") != RECORD_ID:
        raise SystemExit(f"ID tak terduga: {rec.get('id_usulan')}")

    src = parse_source_row(SOURCE)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    mentry = next((d for d in manifest["dokumen"] if d["dokumen_sumber"] == DOC_NAME), None)
    if mentry is None:
        raise SystemExit(f"{DOC_NAME} tidak ada di manifest")

    checks = []

    # Integritas bahan
    actual_hash = sha256(CLEAN)
    check(checks, "MANIFEST_HASH", "berkas_bersih", "PASS" if actual_hash == mentry["sha256_bersih"] else "FAIL",
          actual_hash, mentry["sha256_bersih"],
          "sha256 berkas bersih vs manifest", "P0")
    check(checks, "RECORD_COUNT", "n_record", "PASS" if len(recs) == mentry["n_record"] else "FAIL",
          len(recs), mentry["n_record"], "jumlah record dokumen vs manifest", "P0")

    # Fidelitas verbatim per kolom
    pairs = (
        ("FIELD_SUBSTANSI", "substansi_sumber", src["substansi"]),
        ("FIELD_POKOK", "pokok_masalah", src["masalah"]),
        ("FIELD_BUNYI", "bunyi_rekomendasi_saran", src["saran"]),
        ("FIELD_KETERANGAN", "keterangan", src["keterangan"]),
    )
    for kode, field, expected in pairs:
        actual = rec.get(field)
        same = (actual or "").strip() == expected.strip()
        check(checks, kode, field, "PASS" if same else "FAIL", actual, expected,
              "kesamaan verbatim terhadap kolom sumber", "P1")

    # Cacat 1: rujukan_pasal
    expected_ref = expected_short_reference(src["substansi"])
    rujukan = (rec.get("rujukan_pasal") or "").strip()
    check(checks, "RUJUKAN_PASAL", "rujukan_pasal", "PASS" if rujukan == expected_ref else "FAIL",
          rujukan, expected_ref,
          f"rujukan singkat dari kolom substansi; panjang aktual {len(rujukan)} char", "P1")

    # Cacat 2: duplikasi bunyi == usulan
    bunyi = (rec.get("bunyi_rekomendasi_saran") or "").strip()
    usulan = (rec.get("usulan_norma_baru") or "").strip()
    dup = bool(bunyi and usulan and bunyi == usulan)
    check(checks, "DUPLIKASI_USULAN", "usulan_norma_baru", "FAIL" if dup else "PASS",
          usulan or None, None,
          "sumber hanya punya satu kolom gabungan 'Rekomendasi & Usul Rumusan Perubahan'; "
          "tidak ada rumusan norma terpisah yang bisa dikutip", "P1")
    check(checks, "USULAN_PROVENANCE", "usulan_norma_baru", "FAIL" if dup else "PASS",
          usulan or None, None,
          "usulan_norma_baru harus kosong bila tidak ada teks norma mandiri di sumber", "P1")

    # Cacat 3: semantik keterangan
    ket = rec.get("keterangan") or ""
    if ket.strip() and not RE_CITATION.search(ket):
        check(checks, "KETERANGAN_SEMANTIK", "keterangan", "WARN", ket, None,
              "keterangan berisi tujuan kebijakan, bukan dasar regulasi sektoral; "
              "namun kolom sumber memang berjudul 'Keterangan & Tujuan Kebijakan'", "P2")
    else:
        check(checks, "KETERANGAN_SEMANTIK", "keterangan", "PASS", ket, None,
              "keterangan memuat rujukan regulasi atau kosong", "P2")

    # Metadata
    check(checks, "INSTANSI", "asal_instansi", "PASS" if rec.get("asal_instansi") == mentry["asal_instansi"] else "FAIL",
          rec.get("asal_instansi"), mentry["asal_instansi"], "instansi vs manifest", "P1")
    check(checks, "TARGET", "target_uu23",
          "PASS" if rec.get("target_uu23") == "BATANG_TUBUH" else "FAIL",
          rec.get("target_uu23"), "BATANG_TUBUH",
          "rujukan BAB II/VI menunjuk batang tubuh", "P1")

    p1 = [c for c in checks if c["status"] == "FAIL" and c["severity"] == "P1"]
    p2 = [c for c in checks if c["status"] == "WARN"]
    verdict = "BELUM LOLOS" if p1 else ("LOLOS DENGAN CATATAN" if p2 else "LOLOS")

    payload = {
        "task": "TASK-236",
        "record": RECORD_ID,
        "dokumen_sumber": DOC_NAME,
        "sumber_md": str(SOURCE),
        "berkas_bersih": str(CLEAN),
        "verdict": verdict,
        "jumlah": {"PASS": sum(c["status"] == "PASS" for c in checks),
                   "FAIL_P1": len(p1), "WARN_P2": len(p2)},
        "checks": checks,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# TASK-236 — Audit Fidelitas Ekstraksi `SARM-DAERAH-07-001`",
        "",
        f"> **Vonis:** **{verdict}** · PASS {payload['jumlah']['PASS']} · FAIL(P1) {len(p1)} · WARN(P2) {len(p2)}  ",
        f"> **Sumber:** `{SOURCE.relative_to(BASE)}`  ",
        f"> **Record:** `{RECORD_ID}` ({DOC_NAME})",
        "",
        "| Kode | Field | Status | Severity | Catatan |",
        "| :--- | :--- | :---: | :---: | :--- |",
    ]
    for c in checks:
        lines.append(f"| `{c['kode']}` | `{c['field']}` | {c['status']} | {c['severity']} | {c['catatan']} |")
    lines += ["", "## Bukti nilai", ""]
    for c in checks:
        if c["status"] == "PASS":
            continue
        val = "" if c["nilai"] is None else str(c["nilai"])
        exp = "" if c["harapan"] is None else str(c["harapan"])
        lines += [
            f"### `{c['kode']}` — {c['status']}",
            f"- **Nilai:** {val[:400]}{'…' if len(val) > 400 else ''}",
            f"- **Harapan:** {exp[:200]}{'…' if len(exp) > 200 else ''}",
            f"- **Catatan:** {c['catatan']}",
            "",
        ]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Vonis: {verdict}")
    for c in checks:
        if c["status"] != "PASS":
            print(f"  [{c['status']}/{c['severity']}] {c['kode']} ({c['field']})")
    print(f"Artefak: {OUT_JSON}")
    print(f"         {OUT_MD}")
    if p1 and not args.no_strict:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
