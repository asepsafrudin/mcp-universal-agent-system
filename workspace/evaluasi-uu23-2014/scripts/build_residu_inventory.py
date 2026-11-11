#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Inventaris read-only 242 record Bagian III (residu) matriks redline UU 23/2014.

Sumber: storage/reports/matriks_komparasi_residu_v4.json
Output: storage/reports/task-218-inventaris-residu.{csv,json}

Skrip ini TIDAK menentukan pemetaan final dan TIDAK memutasi master/matriks.
Ia hanya mengklasifikasikan indikasi lokus awal agar sesi analisis berikutnya
bisa bekerja per prioritas.
"""

import csv
import json
import re
from collections import Counter
from pathlib import Path

BASE = Path("/home/aseps/MCP")
RESIDU = BASE / "storage/reports/matriks_komparasi_residu_v4.json"
OUT_CSV = BASE / "workspace/evaluasi-uu23-2014/storage/reports/task-218-inventaris-residu.csv"
OUT_JSON = BASE / "workspace/evaluasi-uu23-2014/storage/reports/task-218-inventaris-residu.json"

PASAL_RE = re.compile(r"\bPasal\s+(\d+[A-Za-z]?)", re.I)
BAB_RE = re.compile(r"\bBAB\s+([IVXLCDM]+)\b(?:\s+([^\n<]{0,120}))?", re.I)
TAG_RE = re.compile(r"<[^>]+>")


def clean(value, limit=None):
    text = TAG_RE.sub(" ", value or "")
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def collect_text(rec):
    fields = (
        "rujukan_pasal", "pokok_masalah", "bunyi_rekomendasi_saran",
        "usulan_norma_baru", "keterangan", "substansi_sumber",
    )
    return " ".join(clean(rec.get(f)) for f in fields if rec.get(f))


def pasal_numbers(text):
    found = []
    for match in PASAL_RE.finditer(text):
        value = match.group(1)
        if value not in found:
            found.append(value)
    return sorted(found, key=lambda x: (int(re.match(r"\d+", x).group()), x))


def bab_label(rec, text):
    raw = clean(rec.get("rujukan_pasal"))
    if "BAB" in raw.upper():
        return raw[:160]
    match = BAB_RE.search(text)
    if match:
        title = clean(match.group(2) or "")
        return f"BAB {match.group(1).upper()}" + (f" {title}" if title else "")
    return ""


def is_noop(rec, text):
    if (rec.get("tipe_perubahan") or "").upper() == "TETAP_DIPERTAHANKAN":
        return True
    return "[Tidak ada usulan perubahan]" in text and "[Tidak ada catatan permasalahan]" in text


def classify(rec):
    text = collect_text(rec)
    pasals = pasal_numbers(text)
    bab = bab_label(rec, text)
    noop = is_noop(rec, text)
    if noop:
        cls = "NO_OP"
    elif pasals:
        cls = "EXPLICIT_PASAL"
    elif bab:
        cls = "BAB_ONLY"
    else:
        cls = "NO_LOCUS"
    priority = {
        "EXPLICIT_PASAL": "P1",
        "BAB_ONLY": "P2",
        "NO_LOCUS": "P3",
        "NO_OP": "P4",
    }[cls]
    summary = clean(
        rec.get("usulan_norma_baru") or rec.get("bunyi_rekomendasi_saran")
        or rec.get("pokok_masalah") or rec.get("keterangan") or "",
        280,
    )
    return {
        "id_usulan": rec.get("id_usulan"),
        "kategori_sumber": rec.get("kategori_sumber"),
        "asal_instansi": rec.get("asal_instansi"),
        "dokumen_sumber": rec.get("dokumen_sumber"),
        "halaman_sumber": rec.get("halaman_sumber"),
        "target_uu23": rec.get("target_uu23"),
        "tipe_perubahan": rec.get("tipe_perubahan"),
        "rujukan_pasal": rec.get("rujukan_pasal"),
        "bab_label": bab,
        "pasal_dalam_teks": ";".join(pasals),
        "klasifikasi_awal": cls,
        "prioritas": priority,
        "ringkas_usulan": summary,
        "status_triage": "BELUM",
        "catatan": "",
    }


def main():
    records = json.loads(RESIDU.read_text(encoding="utf-8"))
    rows = [classify(rec) for rec in records]
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    cls_counts = Counter(r["klasifikasi_awal"] for r in rows)
    pr_counts = Counter(r["prioritas"] for r in rows)
    tipe_counts = Counter(r["tipe_perubahan"] for r in rows)
    doc_counts = Counter(r["dokumen_sumber"] for r in rows)
    pasal_all = Counter()
    for r in rows:
        for p in filter(None, r["pasal_dalam_teks"].split(";")):
            pasal_all[p] += 1
    summary = {
        "sumber": str(RESIDU),
        "sifat": "read-only; pemetaan belum ditentukan",
        "total": len(rows),
        "klasifikasi_awal": dict(cls_counts),
        "prioritas": dict(pr_counts),
        "tipe_perubahan": dict(tipe_counts),
        "dokumen_top": doc_counts.most_common(20),
        "pasal_disebut_top": pasal_all.most_common(30),
        "tanpa_rujukan_pasal": sum(1 for r in rows if not (r["rujukan_pasal"] or "").strip()),
    }
    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"✅ CSV : {OUT_CSV} ({len(rows)} baris)")
    print(f"✅ JSON: {OUT_JSON}")
    print(f"   klasifikasi: {dict(cls_counts)}")
    print(f"   prioritas  : {dict(pr_counts)}")
    print(f"   tanpa rujukan pasal: {summary['tanpa_rujukan_pasal']}")
    print(f"   dokumen top: {doc_counts.most_common(5)}")


if __name__ == "__main__":
    main()
