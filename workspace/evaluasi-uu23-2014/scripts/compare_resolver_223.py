#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Klasifikasi diff resolver pra/pasca-patch (TASK-223 Fase 2).

Membaca baseline dan snapshot pasca-patch, menandai setiap perubahan sebagai
BERUBAH_DISENGAJA / BERUBAH_TAK_DISENGAJA, lalu menyimpan klasifikasi ke
task-223_resolver_regression.json.
"""

import json

BASE = "/home/aseps/MCP"
BASELINE = f"{BASE}/storage/reports/task-223_resolver_baseline.json"
REGRESSION = f"{BASE}/storage/reports/task-223_resolver_regression.json"

FIX1_IDS = {
    "SARM-DAERAH-06-120": "Bidang record K kini dipertahankan; sub-global E/Kebakaran tidak lagi dipakai.",
    "SARM-DAERAH-08-148": "Bidang record D kini dipertahankan; sub-global C/Permukiman tidak lagi dipakai.",
    "SARM-DAERAH-08-149": "Bidang record D kini dipertahankan; sub-global C/Permukiman tidak lagi dipakai.",
    "SARM-DAERAH-08-152": "Bidang record D kini dipertahankan; sub-global C/Permukiman tidak lagi dipakai.",
    "SARM-KL-11-007": "Bidang record AA kini dipertahankan; sub-global Y/Pengolahan dan Pemasaran tidak lagi dipakai.",
}
FIX3_IDS = {
    "SARM-DAERAH-10-018": "Representasi multi-sub O: LLAJ, Pelayaran, Penerbangan.",
    "SARM-DAERAH-10-020": "Representasi multi-bidang AA + Y (Pertanian dan Perikanan).",
    "SARM-DAERAH-14-033": "Representasi multi-sub CC: Mineral dan Batubara, EBT.",
}
FIX4_IDS = {
    "SARM-KL-18-007": "Fallback global lookup_sub dihapus saat bidang G sudah diketahui; sub F/Pemberdayaan Sosial tidak lagi dipinjam.",
}
CONFLICT_IDS = [
    "SARM-DAERAH-04-027",
    "SARM-DAERAH-06-123",
    "SARM-DAERAH-10-017",
    "SARM-KL-01-020",
    "SARM-KL-01-021",
    "SARM-KL-05-005",
    "SARM-KL-05-006",
]
FIELDS = ("resolver_kode", "resolver_metode", "sub_kode", "sub_nama", "sub_norm", "pair_valid", "multi_sub")


def load(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def diff_rows(before, after):
    return {f: {"sebelum": before.get(f), "sesudah": after.get(f)}
            for f in FIELDS if before.get(f) != after.get(f)}


def main():
    base = load(BASELINE)
    reg = load(REGRESSION)
    before = {r["id_usulan"]: r for r in base["record"]}
    after = {r["id_usulan"]: r for r in reg["record"]}
    if set(before) != set(after):
        raise SystemExit("Himpunan ID baseline dan regression berbeda")

    details = []
    counts = {"TIDAK_BERUBAH": 0, "BERUBAH_DISENGAJA": 0, "BERUBAH_TAK_DISENGAJA": 0, "VIOLASI_KLASIFIKASI": 0}
    for rid in sorted(before):
        d = diff_rows(before[rid], after[rid])
        if not d:
            status, alasan = "TIDAK_BERUBAH", None
        elif rid in FIX1_IDS:
            status, alasan = "BERUBAH_DISENGAJA", FIX1_IDS[rid]
            allowed = {"resolver_kode", "resolver_metode", "sub_kode", "sub_nama", "sub_norm", "pair_valid"}
            if (not set(d) <= allowed or before[rid]["resolver_metode"] != "sub-global"
                    or after[rid]["resolver_metode"] != "bidang"):
                status = "VIOLASI_KLASIFIKASI"
        elif rid in FIX3_IDS:
            status, alasan = "BERUBAH_DISENGAJA", FIX3_IDS[rid]
            if set(d) != {"multi_sub"}:
                status = "VIOLASI_KLASIFIKASI"
        elif rid in FIX4_IDS:
            status, alasan = "BERUBAH_DISENGAJA", FIX4_IDS[rid]
            if not set(d) <= {"sub_nama", "sub_norm", "pair_valid"}:
                status = "VIOLASI_KLASIFIKASI"
        else:
            status, alasan = "BERUBAH_TAK_DISENGAJA", "Perubahan di luar kasus yang didaftarkan/disetujui."
        counts[status] += 1
        if status != "TIDAK_BERUBAH":
            details.append({"id_usulan": rid, "status": status, "alasan": alasan, "field": d})

    conflict_check = []
    for rid in CONFLICT_IDS:
        changed = bool(diff_rows(before[rid], after[rid]))
        conflict_check.append({"id_usulan": rid, "stabil": not changed,
                               "status": "BERUBAH" if changed else "TIDAK_BERUBAH"})
    n_conflict_stabil = sum(1 for c in conflict_check if c["stabil"])

    reg["klasifikasi"] = {
        "tanggal": "2026-10-18",
        "n_rows": len(after),
        "n_master": reg.get("n_master"),
        "n_pair_valid_sebelum": base.get("n_pair_valid"),
        "n_pair_valid_sesudah": reg.get("n_pair_valid"),
        "metode_sebelum": base.get("metode"),
        "metode_sesudah": reg.get("metode"),
        "n_tidak_berubah": counts["TIDAK_BERUBAH"],
        "n_berubah_disengaja": counts["BERUBAH_DISENGAJA"],
        "n_berubah_tak_disengaja": counts["BERUBAH_TAK_DISENGAJA"],
        "n_violasi_klasifikasi": counts["VIOLASI_KLASIFIKASI"],
        "n_kasus_konflik_stabil": f"{n_conflict_stabil}/{len(CONFLICT_IDS)}",
        "gate_lulus": (counts["BERUBAH_TAK_DISENGAJA"] == 0
                       and counts["VIOLASI_KLASIFIKASI"] == 0
                       and n_conflict_stabil == len(CONFLICT_IDS)),
    }
    reg["diff"] = details
    reg["kasus_konflik"] = conflict_check

    with open(REGRESSION, "w", encoding="utf-8") as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)
    print(f"✅ {REGRESSION}")
    print(json.dumps(reg["klasifikasi"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
