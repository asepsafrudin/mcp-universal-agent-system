#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TASK-218 — segarkan checklist html_line Jatim terhadap HTML internal baru.

Input : workspace/evaluasi-uu23-2014/storage/reports/verifikasi_jatim_matriks.csv
        storage/reports/matriks-komparasi-perubahan-uu23-redline.html
Output: workspace/evaluasi-uu23-2014/storage/reports/task-218-verifikasi-jatim-refresh.csv
        workspace/evaluasi-uu23-2014/storage/reports/task-218-verifikasi-jatim-refresh.json

Tidak menimpa checklist lama; tidak menyentuh public/.
"""

import csv
import hashlib
import json
from pathlib import Path

BASE = Path("/home/aseps/MCP")
OLD_CSV = BASE / "workspace/evaluasi-uu23-2014/storage/reports/verifikasi_jatim_matriks.csv"
HTML = BASE / "storage/reports/matriks-komparasi-perubahan-uu23-redline.html"
OUT_CSV = BASE / "workspace/evaluasi-uu23-2014/storage/reports/task-219-verifikasi-jatim-refresh.csv"
OUT_JSON = BASE / "workspace/evaluasi-uu23-2014/storage/reports/task-219-verifikasi-jatim-refresh.json"

SECTIONS = [
    ("BAGIAN I", "bagian-i-matriks-komparasi-perubahan-batang-tubuh-pasal-per-pasal"),
    ("BAGIAN II", "bagian-ii-matriks-komparasi-perubahan-lampiran-pembagian-urusan-konkuren"),
    ("BAGIAN II-C", "bagian-ii-c-kajian-permasalahan-lampiran-bukan-usulan-sub-urusan"),
    ("BAGIAN III", "bagian-iii-apendiks-residu-usulan-terkait-bab-belum-terpetakan-ke-pasal"),
]


def section_of(line_no):
    for ln in range(line_no, 0, -1):
        text = HTML_LINES[ln - 1]
        for label, anchor in SECTIONS:
            if f'id="{anchor}"' in text:
                return label
    return "?"


def main():
    global HTML_LINES
    HTML_LINES = HTML.read_text(encoding="utf-8").splitlines()
    rows = list(csv.DictReader(OLD_CSV.open(encoding="utf-8")))
    ids = [r["id"] for r in rows]
    assert len(rows) == len(set(ids)) == 99, "checklist lama bukan 99 unik"

    positions = {i: [] for i in ids}
    for ln, line in enumerate(HTML_LINES, 1):
        for i in ids:
            if i in line:
                positions[i].append(ln)

    out, shifts, removed = [], [], []
    for r in rows:
        new_lines = positions[r["id"]]
        if not new_lines:
            removed.append(r["id"])
            continue
        new_line = new_lines[0]
        old_line = int(r["html_line"])
        shift = new_line - old_line
        shifts.append(shift)
        out.append({
            "id": r["id"],
            "target": r["target"],
            "tipe": r["tipe"],
            "rujukan_pasal": r["rujukan_pasal"],
            "bagian": section_of(new_line),
            "pasal_sub": r["pasal_sub"],
            "html_line": new_line,
            "html_line_lama": old_line,
            "shift": shift,
            "occurrences": len(new_lines),
            "bidang": r["bidang"],
            "sub_urusan": r["sub_urusan"],
            "status_verifikasi": "LOKASI_DISEGARKAN",
            "catatan": "html_line diperbarui pasca-TASK-219 (merge record lanjutan)",
        })

    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(out)

    payload = {
        "task": "TASK-219",
        "sumber_html": str(HTML),
        "sha256_html": hashlib.sha256(HTML.read_bytes()).hexdigest(),
        "checklist_lama": str(OLD_CSV),
        "jumlah_id": len(out),
        "id_unik": len({r["id"] for r in out}),
        "id_dihapus": removed,
        "total_occurrences": sum(r["occurrences"] for r in out),
        "occurrences_lama": sum(int(r["occurrences"] or 0) for r in rows),
        "html_line_berubah": sum(1 for s in shifts if s != 0),
        "shift_min": min(shifts),
        "shift_max": max(shifts),
        "bagian": {},
    }
    for r in out:
        payload["bagian"][r["bagian"]] = payload["bagian"].get(r["bagian"], 0) + 1
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"✅ {OUT_CSV} ({len(out)} baris)")
    print(f"✅ {OUT_JSON}")
    print(f"   ID: {payload['id_unik']}/{len(rows)} | dihapus: {removed or '-'} | "
          f"occurrences: {payload['total_occurrences']} (lama {payload['occurrences_lama']})")
    print(f"   shift: {payload['shift_min']}..{payload['shift_max']} | bagian: {payload['bagian']}")


if __name__ == "__main__":
    main()
