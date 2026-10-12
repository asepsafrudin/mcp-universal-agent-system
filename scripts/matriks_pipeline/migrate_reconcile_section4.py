#!/usr/bin/env python3
"""Migrasi rekonsiliasi audit §4b & §4c — SATU KALI, idempoten.

Konteks: clean re-run `run_pipeline.py` sanggup memperbaiki drift ini dari sumber,
tetapi re-run juga mengembalikan `usulan_daerah` mentah (318) yang sebelumnya
di-dedup out-of-band menjadi 240 — regresi di luar scope. Maka dua temuan target
diperbaiki secara bedah (surgical), tanpa menyentuh `usulan_daerah`.

Yang dikerjakan (sumber otoritatif = DB `static.uu23_lampiran_*` + JSON kompilasi):
1. §4b — Bidang B Sub-Urusan 3 ("Sediaan Farmasi…"): reset `kewenangan_eksisting`
   pusat dari DB (buang 3 butir fiktif d/e/f).
2. §4b — Bidang D Sub-Urusan 2 ("Kawasan Permukiman"): reset `kewenangan_eksisting`
   penuh dari DB (koreksi relokasi provinsi<->kab_kota oleh patch lama).
3. §4c — Bidang N: 2 entri usulan K/L yang salah tempat (substansi "Penyusunan
   desain program…" & "Pengembangan desain program…") dikembalikan ke Bidang B,
   dengan `bidang_nama_asli` dikoreksi ke "Keluarga Berencana dan Kesehatan".

Idempoten: dijalankan ulang tidak mengubah apa pun bila sudah konsisten.
Setelahnya jalankan `recount_metadata.py` untuk sinkronisasi counter.

Catatan: script ini BUKAN tahap pipeline rutin (tidak masuk `STAGES`); ia
merekonsiliasi drift historis sekali. Clean re-run tetap jalur reprodusibilitas
masa depan (lihat README: tindak lanjut dedup `usulan_daerah` ke dalam pipeline).
"""
import json
import os

import psycopg
from dotenv import load_dotenv

WORKSPACE_DIR = os.environ.get("MCP_WORKSPACE_DIR", "/home/aseps/MCP")
MASTER_PATH = os.path.join(WORKSPACE_DIR, "storage", "reports", "matriks_komparasi_lampiran_uu23.json")

load_dotenv(os.path.join(WORKSPACE_DIR, "config/env/.env.core"))
DB = dict(
    host=os.getenv("PG_HOST", "localhost"),
    port=int(os.getenv("PG_PORT", "5433")),
    dbname=os.getenv("PG_DATABASE", "mcp_knowledge"),
    user=os.getenv("PG_USER", "mcp_user"),
    password=os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD"),
)
if not DB["password"]:
    raise RuntimeError("DB credential missing: set PG_PASSWORD/POSTGRES_PASSWORD (config/env/.env.core).")

LOK = {"pemerintah_pusat": "pusat", "daerah_provinsi": "provinsi", "daerah_kabupaten_kota": "kab_kota"}
N_SUBSTANSI = [
    "Penyusunan desain program dan pengelolaan advokasi, komunikasi, informasi dan edukasi (KIE) pengendalian penduduk.",
    "Pengembangan desain program pembangunan keluarga melalui pembinaan ketahanan dan kesejahteraan keluarga.",
]


def kewenangan_from_db(cur, kode, nomor):
    cur.execute(
        """SELECT k.lingkup_kewenangan, k.teks_umum
           FROM static.uu23_lampiran_bidang b
           JOIN static.uu23_lampiran_sub_urusan s ON s.bidang_id=b.id
           JOIN static.uu23_lampiran_kewenangan k ON k.sub_urusan_id=s.id
           WHERE b.kode=%s AND s.nomor=%s""",
        (kode, nomor),
    )
    ke = {v: {"teks_umum": "", "butir": []} for v in LOK.values()}
    for lingkup, teks_umum in cur.fetchall():
        ke[LOK[lingkup]]["teks_umum"] = teks_umum or ""
    cur.execute(
        """SELECT k.lingkup_kewenangan, bt.huruf, bt.teks
           FROM static.uu23_lampiran_bidang b
           JOIN static.uu23_lampiran_sub_urusan s ON s.bidang_id=b.id
           JOIN static.uu23_lampiran_kewenangan k ON k.sub_urusan_id=s.id
           JOIN static.uu23_lampiran_kewenangan_butir bt ON bt.kewenangan_id=k.id
           WHERE b.kode=%s AND s.nomor=%s
           ORDER BY bt.huruf""",
        (kode, nomor),
    )
    for lingkup, huruf, teks in cur.fetchall():
        ke[LOK[lingkup]]["butir"].append({"huruf": huruf, "teks": teks})
    return ke


def main():
    with open(MASTER_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    bidang = {b["kode"]: b for b in data.get("data_komparasi", [])}
    changes = []

    with psycopg.connect(**DB) as conn:
        cur = conn.cursor()

        # §4b-1: B3 reset dari DB
        for s in bidang["B"].get("sub_urusan_list", []):
            if str(s.get("nomor")) == "3":
                new_ke = kewenangan_from_db(cur, "B", 3)
                if new_ke != s.get("kewenangan_eksisting"):
                    before = sum(len(s["kewenangan_eksisting"][l]["butir"]) for l in LOK.values())
                    after = sum(len(new_ke[l]["butir"]) for l in LOK.values())
                    s["kewenangan_eksisting"] = new_ke
                    changes.append(f"B3 butir: {before} -> {after}")

        # §4b-2: D2 reset dari DB
        for s in bidang["D"].get("sub_urusan_list", []):
            if str(s.get("nomor")) == "2":
                new_ke = kewenangan_from_db(cur, "D", 2)
                if new_ke != s.get("kewenangan_eksisting"):
                    s["kewenangan_eksisting"] = new_ke
                    changes.append("D2 kewenangan_eksisting reset dari DB")

        cur.close()

    # §4c: kembalikan 2 entri N -> B
    n_list = bidang["N"].get("usulan_kl_bidang", [])
    moved = [u for u in n_list if u.get("substansi") in N_SUBSTANSI]
    if moved:
        bidang["N"]["usulan_kl_bidang"] = [u for u in n_list if u.get("substansi") not in N_SUBSTANSI]
        for u in moved:
            u["bidang_nama_asli"] = "Keluarga Berencana dan Kesehatan"
            u["bidang_kode"] = "B"
        bidang["B"].setdefault("usulan_kl_bidang", []).extend(moved)
        changes.append(f"N->B dipindah {len(moved)} entri usulan K/L")

    if not changes:
        print("[migrate] tidak ada perubahan (sudah konsisten).")
        return

    with open(MASTER_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print("[migrate] perubahan diterapkan:")
    for c in changes:
        print("  -", c)
    print("[SUCCESS] rekonsiliasi §4b/§4c selesai. Jalankan recount_metadata.py untuk sinkron counter.")


if __name__ == "__main__":
    main()
