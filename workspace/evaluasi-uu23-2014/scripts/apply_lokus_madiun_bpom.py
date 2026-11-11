#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_lokus_madiun_bpom.py — pulihkan lokus 25 baris K4 (Madiun 16 + BPOM 9).

Keputusan owner: reklasifikasi mengikuti pipeline, dengan dua pengecualian kualitas:
SARM-DAERAH-11-011/012 berisi "(Tidak diatur)" sehingga tidak layak masuk II;
keduanya tetap di K4 dengan badge "Tidak diatur — bukan usulan".

Hasil: II +17, K2 +1, K4 -18 (dari 124 menjadi 106); total tetap 778.
"""

import json
import re
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
BATCH_DAERAH = JSON_DIR / "batch_daerah_squad5.jsonl"
BATCH_KL = JSON_DIR / "batch_kl_squad2.jsonl"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
STRICT = BASE / "workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl"
BACKUP = BASE / "storage/backups" / f"task-244-lokus-{datetime.now():%Y%m%d_%H%M%S}"

BIDANG_PMD = "Pemberdayaan Masyarakat dan Desa"
BIDANG_KES = "Kesehatan"
BIDANG_DAG = "Perdagangan"
SUB_FARMASI = "Sediaan Farmasi, Alat Kesehatan, dan Makanan Minuman"
SUB_MAKANAN = "Makanan dan Minuman"
SUB_STANDAR = "Standardisasi dan Perlindungan Konsumen"

MADIUN_SUB = {
    "001": "Penataan Desa", "002": "Kerja Sama Desa",
    "003": "Administrasi Pemerintahan Desa",
    "004": "Lembaga Kemasyarakatan, Lembaga Adat, dan Masyarakat Hukum Adat",
    "005": "Penataan Desa",
    "006": "Lembaga Kemasyarakatan, Lembaga Adat, dan Masyarakat Hukum Adat",
    "007": "Penataan Desa", "008": "Kerja Sama Desa", "009": "Kerja Sama Desa",
    "010": "Kerja Sama Desa", "011": "Kerja Sama Desa", "012": "Kerja Sama Desa",
    "013": "Administrasi Pemerintahan Desa",
    "014": "Lembaga Kemasyarakatan, Lembaga Adat, dan Masyarakat Hukum Adat",
    "015": "Lembaga Kemasyarakatan, Lembaga Adat, dan Masyarakat Hukum Adat",
    "016": "Lembaga Kemasyarakatan, Lembaga Adat, dan Masyarakat Hukum Adat",
}
MADIUN_INFERENSI = {"011", "012"}
MADIUN_K4 = {"011", "012"}

BPOM = {
    "001": (BIDANG_KES, SUB_FARMASI, "K4", "TETAP_DIPERTAHANKAN"),
    "002": (BIDANG_KES, SUB_FARMASI, "K2", "PERLU_KOREKSI_LAMPIRAN"),
    "003": (BIDANG_KES, SUB_FARMASI, "K4", "RELOKASI"),
    "004": (BIDANG_KES, SUB_MAKANAN, "K4", "RESTRUKTURISASI_SUBBIDANG"),
    "005": (BIDANG_KES, SUB_MAKANAN, "II", "REDLINE_LAMPIRAN"),
    "006": (BIDANG_KES, SUB_MAKANAN, "II", "REDLINE_LAMPIRAN"),
    "007": (BIDANG_DAG, SUB_STANDAR, "K4", "TETAP_DIPERTAHANKAN"),
    "008": (BIDANG_DAG, SUB_STANDAR, "K4", "TETAP_DIPERTAHANKAN"),
    "009": (BIDANG_DAG, SUB_STANDAR, "II", "REDLINE_LAMPIRAN"),
}
SECTION = {"II": "II_REDLINE_LAMPIRAN", "K2": "K2_KAJIAN_PERMASALAHAN",
           "K4": "K4_STATUS_TINDAK_LANJUT"}
MARKERS = (
    "*TIDAK ADA USULAN* (Tetap)", "**DIHILANGKAN**", "*(Usulan Baru)*", "*(Tetap)*",
    "*(Semula)*", "*(Dipindahkan ke Sub Urusan Makanan dan Minuman)*",
)


def clean_norma(text):
    s = str(text or "")
    for marker in MARKERS:
        s = s.replace(marker, "")
    s = re.sub(r"\s*<br>\s*", "<br>", s)
    s = re.sub(r"^(?:<br>)+|(?:<br>)+$", "", s)
    s = re.sub(r"(<br>){3,}", "<br><br>", s)
    return s.strip()


def plan():
    out = {}
    for suffix, sub in MADIUN_SUB.items():
        rid = f"SARM-DAERAH-11-{suffix}"
        if suffix in MADIUN_K4:
            out[rid] = dict(bidang=BIDANG_PMD, sub=sub, section="K4",
                            reason="TANPA_USULAN", badge="Tidak diatur — bukan usulan",
                            lokus_status="LOKUS_INFERENSI")
        else:
            out[rid] = dict(bidang=BIDANG_PMD, sub=sub, section="II",
                            reason="REDLINE_LAMPIRAN", badge=None, lokus_status=None)
    for suffix, (bidang, sub, section, reason) in BPOM.items():
        out[f"SARM-KL-31-{suffix}"] = dict(bidang=bidang, sub=sub, section=section,
                                           reason=reason, badge=None, lokus_status=None)
    return out


def patch_records(records, plan_map):
    changed = 0
    for rec in records:
        p = plan_map.get(rec.get("id_usulan"))
        if not p:
            continue
        rec["bidang_urusan"] = p["bidang"]
        rec["sub_bidang_urusan"] = p["sub"]
        rec["target_uu23"] = "LAMPIRAN_URUSAN"
        changed += 1
    return changed


def patch_jsonl(path, plan_map):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = patch_records(rows, plan_map)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return n


def patch_master_json(path, plan_map):
    rows = json.loads(path.read_text(encoding="utf-8"))
    n = patch_records(rows, plan_map)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return n


def patch_strict(path, plan_map):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    by_id = {r.get("id_usulan"): r for r in rows}
    changed = 0
    for rid, p in plan_map.items():
        row = by_id.get(rid)
        if not row:
            continue
        row["section"] = SECTION[p["section"]]
        row["presentasi"] = SECTION[p["section"]]
        row["reason"] = p["reason"]
        row["alasan"] = p["reason"]
        row["badge"] = p["badge"]
        row["lokus_status"] = p["lokus_status"]
        row["level"] = "LAMPIRAN"
        row["lokus"] = f'{p["bidang"]} / {p["sub"]}'
        changed += 1
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return changed


def fill_teks_bersih(plan_map):
    strict_rows = [json.loads(line) for line in STRICT.read_text(encoding="utf-8").splitlines() if line.strip()]
    master = {r["id_usulan"]: r for r in json.loads(MASTER_JSON.read_text(encoding="utf-8"))}
    filled = 0
    for row in strict_rows:
        p = plan_map.get(row.get("id_usulan"))
        if not p or p["section"] != "II":
            continue
        teks = clean_norma(master[row["id_usulan"]].get("usulan_norma_baru"))
        if not teks:
            raise ValueError(f"{row['id_usulan']}: teks normatif kosong setelah pembersihan")
        row["teks_bersih"] = teks
        filled += 1
    STRICT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in strict_rows), encoding="utf-8")
    return filled


def main():
    BACKUP.mkdir(parents=True, exist_ok=True)
    for path in (BATCH_DAERAH, BATCH_KL, MASTER_JSON, MASTER_JSONL, STRICT):
        shutil.copy2(path, BACKUP / path.name)
    plan_map = plan()
    result = {
        "batch_daerah": patch_jsonl(BATCH_DAERAH, plan_map),
        "batch_kl": patch_jsonl(BATCH_KL, plan_map),
        "master_json": patch_master_json(MASTER_JSON, plan_map),
        "master_jsonl": patch_jsonl(MASTER_JSONL, plan_map),
        "strict": patch_strict(STRICT, plan_map),
        "teks_bersih_II": fill_teks_bersih(plan_map),
    }
    rows = [json.loads(line) for line in STRICT.read_text(encoding="utf-8").splitlines() if line.strip()]
    from collections import Counter
    counts = Counter(r["section"] for r in rows)
    print("Backup:", BACKUP)
    print("Perubahan:", json.dumps(result, ensure_ascii=False))
    print("Seksi:", dict(counts), "| total:", len(rows))
    report = BASE / "storage/reports/task-244-apply-lokus.md"
    report.write_text(
        "# Penerapan Lokus Madiun + BPOM\n\n"
        f"**Backup:** `{BACKUP}`\n\n"
        f"**Perubahan:** `{json.dumps(result, ensure_ascii=False)}`\n\n"
        f"**Seksi:** `{json.dumps(dict(counts), ensure_ascii=False)}` · total {len(rows)}\n\n"
        "- 14 Madiun + 3 BPOM → II (teks_bersih dibersihkan dari penanda).\n"
        "- SARM-KL-31-002 → K2 (penghapusan UKOT).\n"
        "- 5 BPOM (001/003/004/007/008) + 2 Madiun tidak-diatur (011/012) tetap K4.\n",
        encoding="utf-8")
    print("Laporan:", report)


if __name__ == "__main__":
    main()
