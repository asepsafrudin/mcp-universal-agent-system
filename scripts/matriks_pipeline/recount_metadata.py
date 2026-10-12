#!/usr/bin/env python3
"""Recount counter metadata master JSON (remediasi audit §4c / temuan stale 441).

Latar: `metadata.total_usulan_kl` & `total_usulan_daerah` ditulis SEKALI oleh
generator (`build_matriks_komparasi_uu23.py`) dari panjang flat-list saat build.
Script enrich/inject hilir (enrich_bpom, update_perumahan_kl, inject_*) memutasi
array `usulan_kl_bidang` / `usulan_daerah_bidang` tanpa menulis ulang counter →
metadata jadi stale (mis. 441 vs aktual 436).

Script ini menghitung ulang counter dari isi master JSON yang sebenarnya dan
menuliskannya kembali. Idempoten, read-modify-write, tanpa dependensi eksternal.

Dijalankan sebagai tahap terakhir pipeline (`run_pipeline.py`) — sehingga setiap
run bersih meninggalkan metadata konsisten dengan data.
"""
import json
import os
from datetime import datetime

WORKSPACE_DIR = os.environ.get("MCP_WORKSPACE_DIR", "/home/aseps/MCP")
MATRIKS_PATH = os.path.join(WORKSPACE_DIR, "storage", "reports", "matriks_komparasi_lampiran_uu23.json")


def recount():
    with open(MATRIKS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    bidang_list = data.get("data_komparasi", [])
    total_kl = sum(len(b.get("usulan_kl_bidang", [])) for b in bidang_list)
    total_daerah = sum(len(b.get("usulan_daerah_bidang", [])) for b in bidang_list)

    meta = data.setdefault("metadata", {})
    old_kl = meta.get("total_usulan_kl")
    old_daerah = meta.get("total_usulan_daerah")

    meta["total_usulan_kl"] = total_kl
    meta["total_usulan_daerah"] = total_daerah
    meta["counters_recomputed_at"] = datetime.now().isoformat()
    meta["terakhir_diperbarui"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    with open(MATRIKS_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"[recount] total_usulan_kl: {old_kl} -> {total_kl}")
    print(f"[recount] total_usulan_daerah: {old_daerah} -> {total_daerah}")
    print("[SUCCESS] metadata counters tersinkron dengan data.")


if __name__ == "__main__":
    recount()
