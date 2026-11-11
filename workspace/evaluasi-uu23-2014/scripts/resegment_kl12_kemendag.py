#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""resegment_kl12_kemendag.py — TASK-219 Fase 5: re-segmentasi dokumen Kemendag.

Masalah: satu sel tabel pada PDF Kemendag terpecah lintas halaman sehingga atomizer
menghasilkan **23 record** dari **9 baris logis**. Sebagian record hanya berisi potongan
kalimat, `<span>`, atau kosong.

Perbaikan: baca ulang tabel PDF secara *table-aware* (PyMuPDF `find_tables`), gabungkan
baris lanjutan (kolom NO kosong) ke baris induknya, lalu bangun ulang record —
satu record per baris logis. ID kanonik = ID terkecil pada tiap kelompok lama.

Pemakaian:
    .venv/bin/python .../resegment_kl12_kemendag.py            # dry-run
    .venv/bin/python .../resegment_kl12_kemendag.py --apply
"""

import argparse
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

import fitz

ROOT = Path("/home/aseps/MCP")
JSON_DIR = ROOT / "storage/processed/saran_masukan_atomik/json"
MASTER = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
BACKUP_DIR = ROOT / "storage/backups"
PDF = ROOT / "storage/raw_documents/gdrive_data/Kementerian Perdagangan 2024/Copy of Kementerian Perdagangan.pdf"
PREFIX = "SARM-KL-12-"
HEADER = ["NO.", "SUB URUSAN", "PEMERINTAH PUSAT", "DAERAH PROVINSI",
          "DAERAH KABUPATEN/KOTA", "EVALUASI/KENDALA"]
MIN_MAP_SCORE = 0.75


def clean(x):
    return re.sub(r"\s+", " ", (x or "").replace("\n", " ")).strip()


def tokens(x):
    x = re.sub(r"<br\s*/?>", " ", x or "")
    x = re.sub(r"[*_#>`]+", " ", x)
    return {w for w in re.findall(r"[a-z0-9]+", x.lower()) if len(w) >= 4}


def read_rows():
    """Rekonstruksi baris logis: gabungkan baris lanjutan (kolom NO kosong)."""
    rows, current = [], None
    with fitz.open(PDF) as doc:
        for page_index in range(1, doc.page_count):
            for table in doc[page_index].find_tables().tables:
                for raw in table.extract():
                    cells = [clean(c) for c in raw][:6]
                    if len(cells) < 6:
                        cells += [""] * (6 - len(cells))
                    if [c.upper() for c in cells] == [h.upper() for h in HEADER]:
                        continue
                    if cells[0]:
                        rows.append({"cells": cells, "pages": [page_index + 1]})
                        current = rows[-1]
                    elif current and any(cells):
                        current["pages"].append(page_index + 1)
                        for i in range(6):
                            if cells[i]:
                                current["cells"][i] = f"{current['cells'][i]} {cells[i]}".strip()
    return rows


def build_record(row, template):
    cells = row["cells"]
    levels = []
    for label, idx in (("Pusat", 2), ("Provinsi", 3), ("Kabupaten/Kota", 4)):
        if cells[idx]:
            levels.append(f"{label}: {cells[idx]}")
    record = dict(template)
    record.update({
        "id_usulan": template["id_usulan"],
        "target_uu23": "LAMPIRAN_URUSAN",
        "rujukan_pasal": None,
        "halaman_sumber": f"Hal. {row['pages'][0]}",
        "bidang_urusan": template.get("bidang_urusan") or "Perdagangan",
        "sub_bidang_urusan": cells[1] or None,
        "substansi_sumber": None,
        "pokok_masalah": None,
        "bunyi_rekomendasi_saran": cells[5] or None,
        "usulan_norma_baru": "<br>".join(levels) or None,
        "kewenangan_pusat": cells[2] or None,
        "kewenangan_provinsi": cells[3] or None,
        "kewenangan_kab_kota": cells[4] or None,
        "keterangan": None,
        "isu_strategis": [cells[1]] if cells[1] else [],
        "kolom_tambahan": cells[5] or None,
    })
    return record


def regroup(records, rows):
    """Kelompokkan record lama per baris logis; ID kanonik = ID terkecil."""
    row_tokens = [tokens(" ".join(r["cells"])) for r in rows]
    groups = {}
    for rec in records:
        if not rec["id_usulan"].startswith(PREFIX):
            continue
        blob = tokens((rec.get("bunyi_rekomendasi_saran") or "") + " " +
                      (rec.get("usulan_norma_baru") or ""))
        if not blob:
            continue
        scores = [len(blob & rt) / len(blob) for rt in row_tokens]
        best = max(range(len(rows)), key=lambda i: scores[i])
        if scores[best] < MIN_MAP_SCORE:
            raise SystemExit(
                f"{rec['id_usulan']} tidak dapat dipetakan ke baris mana pun "
                f"(skor terbaik {scores[best]:.2f})")
        groups.setdefault(best, []).append(rec)

    missing = [i + 1 for i in range(len(rows)) if i not in groups]
    if missing:
        raise SystemExit(f"baris tanpa record lama: {missing}")
    return groups


def process(records, rows):
    groups = regroup(records, rows)
    new_records, mapping = [], []
    for row_index in sorted(groups):
        old = sorted(groups[row_index], key=lambda r: r["id_usulan"])
        template = dict(old[0])
        template["id_usulan"] = min(r["id_usulan"] for r in old)
        new_records.append(build_record(rows[row_index], template))
        mapping.append({
            "baris": row_index + 1,
            "halaman": f"{rows[row_index]['pages'][0]}-{rows[row_index]['pages'][-1]}",
            "sub_urusan": rows[row_index]["cells"][1],
            "id_kanonik": template["id_usulan"],
            "id_lama": [r["id_usulan"] for r in old],
        })

    first = next(i for i, r in enumerate(records) if r["id_usulan"].startswith(PREFIX))
    kept = [r for r in records if not r["id_usulan"].startswith(PREFIX)]
    records[:] = kept[:first] + new_records + kept[first:]
    return new_records, mapping


def target_files():
    return [p for p in [MASTER, MASTER_JSONL, *sorted(JSON_DIR.glob("batch_*.jsonl"))] if p.exists()]


def load(path):
    if path.suffix == ".json":
        return json.loads(path.read_text(encoding="utf-8")), "list"
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()], "jsonl"


def dump(path, records, kind):
    if kind == "list":
        path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        with path.open("w", encoding="utf-8") as fh:
            for rec in records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser(description="TASK-219 Fase 5 — re-segmentasi Kemendag")
    parser.add_argument("--apply", action="store_true", help="tulis perubahan (backup otomatis)")
    args = parser.parse_args()

    rows = read_rows()
    print(f"baris logis dari PDF: {len(rows)}")
    for i, row in enumerate(rows, 1):
        print(f"  {i}. hal {row['pages'][0]:>2}-{row['pages'][-1]:<2} {row['cells'][1][:60]}")

    datasets, report = {}, []
    for path in target_files():
        records, kind = load(path)
        before = sum(1 for r in records if r["id_usulan"].startswith(PREFIX))
        if not before:
            continue
        new_records, mapping = process(records, rows)
        datasets[path] = (records, kind)
        report.append((path.name, before, len(new_records), mapping))

    for name, before, after, mapping in report:
        print(f"\n[{name}] {before} → {after} record")
        for m in mapping:
            print(f"  baris {m['baris']} (hal {m['halaman']}) → {m['id_kanonik']} "
                  f"← {', '.join(m['id_lama'])}")

    if not args.apply:
        print("\n[dry-run] tidak ada file yang ditulis. Jalankan ulang dengan --apply.")
        return 0

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup = BACKUP_DIR / f"task-219-fase5-{stamp}"
    backup.mkdir(parents=True, exist_ok=True)
    for path in datasets:
        shutil.copy2(path, backup / path.name)
    for path, (records, kind) in datasets.items():
        dump(path, records, kind)

    (ROOT / "storage/reports/task-219-resegmentasi-kl12.json").write_text(
        json.dumps({"pdf": str(PDF), "baris": len(rows),
                    "berkas": {name: {"sebelum": b, "sesudah": a, "peta": m}
                               for name, b, a, m in report}},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n✅ diterapkan · backup {backup}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
