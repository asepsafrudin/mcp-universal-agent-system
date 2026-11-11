#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""status_sub_urusan.py — Fase 2 TASK-220 (read-only).

Menetapkan status 164/164 sub-urusan baseline:
  - ADA_MASUKAN     : ada record master yang terpetakan, atau bukti hulu spesifik
  - TANPA_MASUKAN   : tidak ada record dan pencarian hulu tidak menemukan bukti
  - TIDAK_RELEVAN   : tidak dipakai bila tidak ada bukti ketidakrelevanan

Setiap status wajib punya bukti: daftar record, atau dokumen+baris+kutipan
verbatim, atau daftar kueri yang menghasilkan nol bukti.

Pemakaian:
    .venv/bin/python workspace/evaluasi-uu23-2014/scripts/status_sub_urusan.py
Output:
    storage/reports/status_sub_urusan_uu23.json
    storage/reports/status_sub_urusan_uu23.csv
    storage/reports/status_sub_urusan_uu23.md
"""

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
BASELINE = ROOT / "storage/reports/matriks_komparasi_lampiran_uu23.json"
REKONSILIASI = ROOT / "storage/reports/rekonsiliasi_gap_lampiran_uu23.json"
BUKTI_HULU = ROOT / "storage/reports/gap_lampiran_uu23_bukti_hulu.json"
DAERAH_DIR = ROOT / "storage/reports/saran_masukan_daerah_extracted"
KL_DIR = ROOT / "storage/reports/saran_masukan_kl_extracted"
OUT_JSON = ROOT / "storage/reports/status_sub_urusan_uu23.json"
OUT_CSV = ROOT / "storage/reports/status_sub_urusan_uu23.csv"
OUT_MD = ROOT / "storage/reports/status_sub_urusan_uu23.md"

ALLOWED = {"ADA_MASUKAN", "TANPA_MASUKAN", "TIDAK_RELEVAN"}


def clean(text):
    text = re.sub(r"<br\s*/?>", " ", text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def find_doc(name):
    for base in (DAERAH_DIR, KL_DIR):
        p = base / name
        if p.exists():
            return p
    return None


def read_line(name, lineno):
    p = find_doc(name)
    if p is None:
        return None
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    if lineno < 1 or lineno > len(lines):
        return None
    return lines[lineno - 1]


def main():
    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    rek = json.loads(REKONSILIASI.read_text(encoding="utf-8"))
    bukti = json.loads(BUKTI_HULU.read_text(encoding="utf-8"))

    # Peta record -> sub final (satu record satu sub) dari Fase 1.
    record_hits = defaultdict(list)
    for r in rek["record"]:
        if r.get("final_kode") and r.get("final_sub"):
            record_hits[(r["final_kode"], r["final_sub"])].append(r["id_usulan"])

    # Coverage multi-sub eksplisit (satu record mencakup beberapa sub).
    for rid, keys in bukti.get("multi_sub_record", {}).items():
        for key in keys:
            kode, sub = key.split("||", 1)
            if rid not in record_hits[(kode, sub)]:
                record_hits[(kode, sub)].append(rid)

    rows = []
    errors = []
    for b in baseline["data_komparasi"]:
        kode = (b.get("kode") or "").upper().strip()
        bids = b.get("nama_bidang")
        for s in (b.get("sub_urusan_list") or []):
            sub = s.get("nama_sub_urusan")
            key = f"{kode}||{sub}"
            ids = record_hits.get((kode, sub), [])
            if ids:
                rows.append({
                    "kode_bidang": kode, "bidang": bids, "sub_urusan": sub,
                    "status": "ADA_MASUKAN", "cakupan": "SPESIFIK",
                    "jenis_bukti": "RECORD", "record": sorted(set(ids)),
                    "dokumen": None, "baris": None, "kutipan_verbatim": None,
                    "kutipan_teks": None, "kueri_nol": None, "catatan": None,
                })
                continue
            ev = bukti["sub"].get(key)
            if ev is None:
                errors.append(f"{key}: tidak ada record dan tidak ada entri bukti hulu")
                continue
            status = ev.get("status")
            if status not in ALLOWED:
                errors.append(f"{key}: status bukti tidak dikenal {status!r}")
                continue
            row = {
                "kode_bidang": kode, "bidang": bids, "sub_urusan": sub,
                "status": status, "cakupan": ev.get("cakupan", "NONE"),
                "jenis_bukti": ev.get("jenis") or ("HULU" if ev.get("dokumen") else "PENCARIAN_NOL"),
                "record": ev.get("record", []),
                "dokumen": ev.get("dokumen"), "baris": ev.get("baris"),
                "kutipan_verbatim": None, "kutipan_teks": None,
                "kueri_nol": ev.get("kueri"), "catatan": ev.get("catatan"),
            }
            if status == "ADA_MASUKAN":
                if ev.get("jenis") == "RECORD_MULTI_SUB":
                    row["jenis_bukti"] = "RECORD_MULTI_SUB"
                elif ev.get("dokumen") and ev.get("baris"):
                    line = read_line(ev["dokumen"], ev["baris"])
                    if line is None:
                        errors.append(f"{key}: dokumen/baris bukti tidak ditemukan ({ev['dokumen']}:{ev['baris']})")
                        continue
                    row["kutipan_verbatim"] = line[:2000]
                    row["kutipan_teks"] = clean(line)[:800]
                    if row["cakupan"] == "KOLEKTIF":
                        cat = bukti.get("bidang_kolektif", {}).get(kode, {}).get("catatan")
                        row["catatan"] = cat
                else:
                    errors.append(f"{key}: ADA_MASUKAN tanpa record/dokumen-baris")
                    continue
            elif status == "TANPA_MASUKAN":
                if not ev.get("kueri"):
                    errors.append(f"{key}: TANPA_MASUKAN tanpa daftar kueri")
                    continue
            rows.append(row)

    if errors:
        print("STATUS TIDAK VALID:", *errors, sep="\n  ")
        return 2

    total = len(rows)
    if total != 164:
        print(f"JUMLAH SUB TIDAK 164: {total}")
        return 2

    by_status = Counter(r["status"] for r in rows)
    by_cakupan = Counter(r["cakupan"] for r in rows if r["status"] == "ADA_MASUKAN")
    tanpa = [r for r in rows if r["status"] == "TANPA_MASUKAN"]
    ada_hulu = [r for r in rows if r["status"] == "ADA_MASUKAN" and r["jenis_bukti"] != "RECORD"]
    ada_record = [r for r in rows if r["jenis_bukti"] in {"RECORD", "RECORD_MULTI_SUB"}]

    # Verifikasi bidang kosong total.
    bidang_rows = []
    for b in baseline["data_komparasi"]:
        kode = (b.get("kode") or "").upper().strip()
        subs = [r for r in rows if r["kode_bidang"] == kode]
        if not subs:
            continue
        bidang_rows.append({
            "kode": kode, "bidang": b.get("nama_bidang"),
            "n_sub": len(subs),
            "n_ada": sum(1 for r in subs if r["status"] == "ADA_MASUKAN"),
            "n_tanpa": sum(1 for r in subs if r["status"] == "TANPA_MASUKAN"),
            "n_relevan": sum(1 for r in subs if r["status"] == "TIDAK_RELEVAN"),
            "tanpa_sub": [r["sub_urusan"] for r in subs if r["status"] == "TANPA_MASUKAN"],
        })

    payload = {
        "sumber_baseline": str(BASELINE),
        "sumber_rekonsiliasi": str(REKONSILIASI),
        "sumber_bukti": str(BUKTI_HULU),
        "ringkasan": {
            "n_sub": total,
            "n_status": dict(sorted(by_status.items())),
            "n_ada_record": len(ada_record),
            "n_ada_hulu": len(ada_hulu),
            "n_cakupan": dict(sorted(by_cakupan.items())),
            "n_tanpa": len(tanpa),
            "n_tidak_relevan": by_status.get("TIDAK_RELEVAN", 0),
            "n_bidang": len(bidang_rows),
        },
        "sub": rows,
        "bidang": bidang_rows,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    with OUT_CSV.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["kode_bidang", "bidang", "sub_urusan", "status", "cakupan",
                    "jenis_bukti", "record", "dokumen", "baris"])
        for r in rows:
            w.writerow([r["kode_bidang"], r["bidang"], r["sub_urusan"], r["status"],
                        r["cakupan"], r["jenis_bukti"], ";".join(r["record"] or []),
                        r["dokumen"] or "", r["baris"] or ""])

    lines = ["# Status 164 Sub-Urusan Lampiran UU 23/2014 (Fase 2 TASK-220)", "",
             f"**Baseline:** `{BASELINE}`  ",
             f"**Rekonsiliasi:** `{REKONSILIASI}`  ",
             f"**Bukti hulu:** `{BUKTI_HULU}`", "",
             "> Read-only. Status `TIDAK_RELEVAN` hanya dipakai bila ada bukti ketidakrelevanan; "
             "bila tidak ada, sub tetap `TANPA_MASUKAN`.", "",
             "## 1. Ringkasan", "",
             "| Status | Jumlah |", "| :--- | ---: |"]
    for k, v in payload["ringkasan"]["n_status"].items():
        lines.append(f"| `{k}` | {v} |")
    lines += ["", "| Bukti | Jumlah |", "| :--- | ---: |",
              f"| Record master (termasuk multi-sub) | {len(ada_record)} |",
              f"| Bukti hulu (belum teratomisasi) | {len(ada_hulu)} |",
              f"| Tanpa bukti | {len(tanpa)} |", "",
              "## 2. Bidang kosong total", "",
              "| Kode | Bidang | Sub | Ada | Tanpa | Kosong |", "| :--- | :--- | ---: | ---: | ---: | :--- |"]
    for b in bidang_rows:
        if b["n_ada"] == 0:
            lines.append(f"| {b['kode']} | {b['bidang']} | {b['n_sub']} | {b['n_ada']} | {b['n_tanpa']} | {', '.join(b['tanpa_sub'])} |")

    lines += ["", "## 3. Sub-urusan ADA_MASUKAN dari bukti hulu", "",
              "| Kode | Sub-urusan | Cakupan | Dokumen | Baris |", "| :--- | :--- | :--- | :--- | ---: |"]
    for r in ada_hulu:
        lines.append(f"| {r['kode_bidang']} | {r['sub_urusan']} | {r['cakupan']} | `{r['dokumen']}` | {r['baris']} |")

    lines += ["", "## 4. Sub-urusan TANPA_MASUKAN", "",
              "| Kode | Sub-urusan | Kueri yang diuji |", "| :--- | :--- | :--- |"]
    for r in tanpa:
        lines.append(f"| {r['kode_bidang']} | {r['sub_urusan']} | {', '.join(r['kueri_nol'] or [])} |")

    lines += ["", "## 5. Catatan telaah", "",
              "- `ADA_MASUKAN / SPESIFIK / HULU` berarti sumber hulu membahas sub tersebut "
              "secara eksplisit, tetapi belum ada record master yang teratomisasi.",
              "- `ADA_MASUKAN / KOLEKTIF` berarti sumber hanya membahas tingkat bidang atau "
              "menggabungkan beberapa sub; bukan bukti rinci per sub.",
              "- `TANPA_MASUKAN` berarti pencarian frasa dan kombinasi kata kunci pada 60 dokumen "
              "hulu tidak menemukan pembahasan substantif setelah baris daftar tabel baseline disaring.",
              "- `TIDAK_RELEVAN` tidak dipakai: tidak ada sub yang terbukti tidak relevan untuk direvisi.",
              ""]

    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    s = payload["ringkasan"]
    print(f"sub-urusan: {s['n_sub']}")
    print(f"status: {s['n_status']}")
    print(f"cakupan ADA: {s['n_cakupan']}")
    print(f"record: {s['n_ada_record']} | hulu: {s['n_ada_hulu']} | tanpa: {s['n_tanpa']} | tidak relevan: {s['n_tidak_relevan']}")
    print(f"bidang kosong total: {[b['kode'] for b in bidang_rows if b['n_ada'] == 0]}")
    print(f"artefak: {OUT_JSON} · {OUT_CSV} · {OUT_MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
