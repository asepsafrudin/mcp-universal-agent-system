#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sync_uu23_relational_baseline.py — Sinkronisasi Baseline Relasional 9 Atom Lampiran UU 23/2014.

TASK-233: Sinkronisasi satu arah dari matriks_komparasi_lampiran_uu23.json (kanonik, read-only)
ke tabel PostgreSQL uu23_lampiran_kewenangan dan uu23_lampiran_kewenangan_butir.

Fitur:
  - Default: --dry-run (tanpa mutasi database)
  - --backup: snapshot baris terdampak + manifest sha256
  - --apply: mutasi atomik bertarget hanya dengan token owner eksplisit
  - --check-idempotence: verifikasi bahwa pasca-apply tidak ada drift tersisa pada 9 atom
"""

import os
import sys
import json
import argparse
import hashlib
from datetime import datetime
from pathlib import Path
import psycopg
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
JSON_PATH = REPO_ROOT / "storage" / "reports" / "matriks_komparasi_lampiran_uu23.json"
EXPECTED_SHA256 = "85ca0e867fe1a63146f3966520bbf65e9433fe299ae377df432639c33f2cf703"

TARGET_ATOMS = [
    ("BB", 2, "pemerintah_pusat"),
    ("BB", 2, "daerah_provinsi"),
    ("EE", 1, "pemerintah_pusat"),
    ("EE", 1, "daerah_provinsi"),
    ("EE", 1, "daerah_kabupaten_kota"),
    ("EE", 2, "pemerintah_pusat"),
    ("EE", 3, "pemerintah_pusat"),
    ("EE", 3, "daerah_provinsi"),
    ("EE", 3, "daerah_kabupaten_kota"),
]

LEVEL_TO_LINGKUP = {
    "pusat": "pemerintah_pusat",
    "provinsi": "daerah_provinsi",
    "kab_kota": "daerah_kabupaten_kota"
}


def load_env_db():
    load_dotenv(REPO_ROOT / "config" / "env" / ".env.core")
    load_dotenv(REPO_ROOT / ".env")
    host = os.getenv("PG_HOST", "localhost")
    port = int(os.getenv("PG_PORT", "5433"))
    dbname = os.getenv("PG_DATABASE", "mcp_knowledge")
    user = os.getenv("PG_USER", "mcp_user")
    password = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")
    if not password:
        raise RuntimeError("DB password tidak ditemukan di environment (.env.core / .env)")
    return {
        "host": host,
        "port": port,
        "dbname": dbname,
        "user": user,
        "password": password
    }


def verify_json_hash(json_file: Path) -> str:
    if not json_file.exists():
        raise FileNotFoundError(f"File JSON kanonik tidak ditemukan: {json_file}")
    hasher = hashlib.sha256()
    with open(json_file, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    actual_hash = hasher.hexdigest()
    if actual_hash != EXPECTED_SHA256:
        raise ValueError(
            f"Hash JSON baseline ({actual_hash}) tidak cocok dengan expected hash ({EXPECTED_SHA256})!"
        )
    return actual_hash


def load_json_kanonik(json_file: Path) -> dict:
    with open(json_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    atoms = {}
    for b in data.get("data_komparasi", []):
        b_kode = b.get("kode")
        b_nama = b.get("nama_bidang")
        for s in b.get("sub_urusan_list", []):
            s_no = s.get("nomor")
            s_nama = s.get("nama_sub_urusan")
            kews = s.get("kewenangan_eksisting", {})
            for lvl, k_val in kews.items():
                if lvl in LEVEL_TO_LINGKUP:
                    lingkup = LEVEL_TO_LINGKUP[lvl]
                    key = (b_kode, s_no, lingkup)
                    if isinstance(k_val, dict):
                        teks_umum = (k_val.get("teks_umum") or "").strip()
                        butir = k_val.get("butir") or []
                    else:
                        teks_umum = ""
                        butir = []
                    atoms[key] = {
                        "bidang_kode": b_kode,
                        "bidang_nama": b_nama,
                        "sub_nomor": s_no,
                        "sub_nama": s_nama,
                        "lingkup": lingkup,
                        "teks_umum": teks_umum,
                        "butir": [{"huruf": bt.get("huruf"), "teks": bt.get("teks").strip()} for bt in butir]
                    }
    return atoms


def fetch_db_state(conn):
    cur = conn.cursor()
    # Check general table counts
    cur.execute("SELECT count(*) FROM uu23_lampiran_bidang;")
    c_bidang = cur.fetchone()[0]
    cur.execute("SELECT count(*) FROM uu23_lampiran_sub_urusan;")
    c_sub = cur.fetchone()[0]
    cur.execute("SELECT count(*) FROM uu23_lampiran_kewenangan;")
    c_kew = cur.fetchone()[0]
    cur.execute("SELECT count(*) FROM uu23_lampiran_kewenangan_butir;")
    c_butir = cur.fetchone()[0]

    # Query all target atoms
    q = """
    SELECT
        b.kode AS bidang_kode,
        b.nama_bidang,
        s.nomor AS sub_nomor,
        s.nama AS sub_nama,
        k.id AS kewenangan_id,
        k.sub_urusan_id,
        k.lingkup_kewenangan,
        k.teks_umum,
        k.kosong,
        kb.id AS butir_id,
        kb.huruf,
        kb.teks
    FROM uu23_lampiran_bidang b
    JOIN uu23_lampiran_sub_urusan s ON s.bidang_id = b.id
    JOIN uu23_lampiran_kewenangan k ON k.sub_urusan_id = s.id
    LEFT JOIN uu23_lampiran_kewenangan_butir kb ON kb.kewenangan_id = k.id
    WHERE (b.kode = 'BB' AND s.nomor = 2) OR (b.kode = 'EE' AND s.nomor IN (1, 2, 3))
    ORDER BY b.kode, s.nomor, k.id, kb.huruf, kb.id;
    """
    cur.execute(q)
    rows = cur.fetchall()

    atoms = {}
    for r in rows:
        b_kode, b_nama, s_no, s_nama, k_id, sub_id, lingkup, tu, kosong, kb_id, huruf, teks = r
        key = (b_kode, s_no, lingkup)
        if key not in atoms:
            atoms[key] = {
                "bidang_kode": b_kode,
                "bidang_nama": b_nama,
                "sub_nomor": s_no,
                "sub_nama": s_nama,
                "kewenangan_id": k_id,
                "sub_urusan_id": sub_id,
                "lingkup": lingkup,
                "teks_umum": (tu or "").strip(),
                "kosong": bool(kosong),
                "butir": []
            }
        if kb_id is not None:
            atoms[key]["butir"].append({
                "id": kb_id,
                "huruf": huruf,
                "teks": teks.strip()
            })

    cur.close()
    return {
        "counts": {
            "bidang": c_bidang,
            "sub_urusan": c_sub,
            "kewenangan": c_kew,
            "butir": c_butir
        },
        "atoms": atoms
    }


def compute_plan(json_atoms: dict, db_data: dict) -> dict:
    plan_records = []
    total_new_butir = 0
    kewenangan_updates = []
    butir_inserts = []
    butir_updates = []

    for key in TARGET_ATOMS:
        if key not in json_atoms:
            raise KeyError(f"Target atom {key} tidak ada di JSON kanonik!")
        if key not in db_data["atoms"]:
            raise KeyError(f"Target atom {key} tidak ada di Database!")

        j_a = json_atoms[key]
        db_a = db_data["atoms"][key]

        k_id = db_a["kewenangan_id"]
        tu_db = db_a["teks_umum"]
        tu_j = j_a["teks_umum"]
        kosong_db = db_a["kosong"]

        # Periksa perubahan kewenangan
        tu_changed = tu_db != tu_j
        # Jika ada butir atau teks umum di JSON, kosong_baru = False
        kosong_baru = False if (len(j_a["butir"]) > 0 or tu_j) else kosong_db
        kosong_changed = kosong_db != kosong_baru

        if tu_changed or kosong_changed:
            kewenangan_updates.append({
                "kewenangan_id": k_id,
                "atom_key": f"{key[0]}/sub_{key[1]}/{key[2]}",
                "teks_umum_lama": tu_db,
                "teks_umum_baru": tu_j,
                "kosong_lama": kosong_db,
                "kosong_baru": kosong_baru
            })

        # Periksa perubahan butir
        db_butir = db_a["butir"]
        j_butir = j_a["butir"]
        db_huruf_map = {b["huruf"]: b for b in db_butir}

        # Deteksi butir yang perlu diupdate teksnya
        for b in j_butir:
            if b["huruf"] in db_huruf_map:
                db_b = db_huruf_map[b["huruf"]]
                if db_b["teks"].strip() != b["teks"].strip():
                    butir_updates.append({
                        "butir_id": db_b["id"],
                        "kewenangan_id": k_id,
                        "atom_key": f"{key[0]}/sub_{key[1]}/{key[2]}",
                        "huruf": b["huruf"],
                        "teks_lama": db_b["teks"],
                        "teks_baru": b["teks"]
                    })

        # Deteksi butir baru yang belum ada di DB
        new_butir_for_atom = []
        for b in j_butir:
            if b["huruf"] not in db_huruf_map:
                new_butir_for_atom.append(b)
                butir_inserts.append({
                    "kewenangan_id": k_id,
                    "atom_key": f"{key[0]}/sub_{key[1]}/{key[2]}",
                    "huruf": b["huruf"],
                    "teks": b["teks"]
                })

        # Validasi negatif: cek jika ada butir duplikat di rencana insert
        seen_huruf = set(db_huruf_map.keys())
        for nb in new_butir_for_atom:
            if nb["huruf"] in seen_huruf:
                raise ValueError(f"Deteksi duplikasi butir huruf [{nb['huruf']}] pada kewenangan_id {k_id}!")
            seen_huruf.add(nb["huruf"])

        total_new_butir += len(new_butir_for_atom)

        plan_records.append({
            "atom_key": f"{key[0]}/sub_{key[1]}/{key[2]}",
            "kewenangan_id": k_id,
            "teks_umum_changed": tu_changed,
            "teks_umum_lama": tu_db,
            "teks_umum_baru": tu_j,
            "kosong_changed": kosong_changed,
            "kosong_lama": kosong_db,
            "kosong_baru": kosong_baru,
            "butir_count_db": len(db_butir),
            "butir_count_json": len(j_butir),
            "butir_delta": len(j_butir) - len(db_butir),
            "butir_to_insert": new_butir_for_atom
        })

    return {
        "records": plan_records,
        "kewenangan_updates": kewenangan_updates,
        "butir_updates": butir_updates,
        "butir_inserts": butir_inserts,
        "total_new_butir": total_new_butir,
        "counts_before": db_data["counts"],
        "counts_after": {
            **db_data["counts"],
            "butir": db_data["counts"]["butir"] + total_new_butir
        }
    }


def execute_backup(conn, backup_dir: Path, target_kewenangan_ids: list) -> Path:
    backup_dir.mkdir(parents=True, exist_ok=True)
    cur = conn.cursor()

    # Backup tabel uu23_lampiran_kewenangan baris target
    cur.execute("""
    SELECT id, sub_urusan_id, lingkup_kewenangan, teks_umum, kosong
    FROM uu23_lampiran_kewenangan
    WHERE id = ANY(%s)
    ORDER BY id;
    """, (target_kewenangan_ids,))
    kew_rows = cur.fetchall()
    kew_data = [
        {"id": r[0], "sub_urusan_id": r[1], "lingkup_kewenangan": r[2], "teks_umum": r[3], "kosong": r[4]}
        for r in kew_rows
    ]

    # Backup tabel uu23_lampiran_kewenangan_butir baris target
    cur.execute("""
    SELECT id, kewenangan_id, huruf, teks
    FROM uu23_lampiran_kewenangan_butir
    WHERE kewenangan_id = ANY(%s)
    ORDER BY kewenangan_id, huruf, id;
    """, (target_kewenangan_ids,))
    butir_rows = cur.fetchall()
    butir_data = [
        {"id": r[0], "kewenangan_id": r[1], "huruf": r[2], "teks": r[3]}
        for r in butir_rows
    ]
    cur.close()

    kew_file = backup_dir / "kewenangan_before.json"
    butir_file = backup_dir / "butir_before.json"

    with open(kew_file, "w", encoding="utf-8") as f:
        json.dump(kew_data, f, indent=2, ensure_ascii=False)
    with open(butir_file, "w", encoding="utf-8") as f:
        json.dump(butir_data, f, indent=2, ensure_ascii=False)

    # Compute hashes
    def get_sha256(p):
        h = hashlib.sha256()
        with open(p, "rb") as f:
            while c := f.read(65536):
                h.update(c)
        return h.hexdigest()

    manifest = {
        "timestamp": datetime.now().isoformat(),
        "target_kewenangan_ids": target_kewenangan_ids,
        "kewenangan_rows_count": len(kew_data),
        "butir_rows_count": len(butir_data),
        "files": {
            "kewenangan_before.json": {
                "path": str(kew_file),
                "sha256": get_sha256(kew_file)
            },
            "butir_before.json": {
                "path": str(butir_file),
                "sha256": get_sha256(butir_file)
            }
        }
    }

    manifest_file = backup_dir / "manifest.json"
    with open(manifest_file, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)

    return backup_dir


def execute_apply(conn, plan: dict, token: str, backup_dir: Path) -> dict:
    cur = conn.cursor()

    applied_kewenangan = []
    applied_butir_updates = []
    applied_butir = []

    # Update kewenangan
    for u in plan["kewenangan_updates"]:
        cur.execute("""
        UPDATE uu23_lampiran_kewenangan
        SET teks_umum = %s, kosong = %s
        WHERE id = %s;
        """, (u["teks_umum_baru"], u["kosong_baru"], u["kewenangan_id"]))
        applied_kewenangan.append(u)

    # Update teks butir eksisting yang terpotong/berbeda
    for bu in plan.get("butir_updates", []):
        cur.execute("""
        UPDATE uu23_lampiran_kewenangan_butir
        SET teks = %s
        WHERE id = %s;
        """, (bu["teks_baru"], bu["butir_id"]))
        applied_butir_updates.append(bu)

    # Insert butir baru
    for b in plan["butir_inserts"]:
        cur.execute("""
        INSERT INTO uu23_lampiran_kewenangan_butir (kewenangan_id, huruf, teks)
        VALUES (%s, %s, %s)
        RETURNING id;
        """, (b["kewenangan_id"], b["huruf"], b["teks"]))
        new_id = cur.fetchone()[0]
        applied_butir.append({
            **b,
            "new_butir_id": new_id
        })

    cur.close()

    # Manifest Apply
    apply_manifest = {
        "task": "TASK-233",
        "timestamp": datetime.now().isoformat(),
        "token": token,
        "json_baseline_sha256": EXPECTED_SHA256,
        "backup_dir": str(backup_dir),
        "kewenangan_updated_count": len(applied_kewenangan),
        "butir_updated_count": len(applied_butir_updates),
        "butir_inserted_count": len(applied_butir),
        "counts_before": plan["counts_before"],
        "counts_after_expected": plan["counts_after"],
        "kewenangan_updates": applied_kewenangan,
        "butir_updates": applied_butir_updates,
        "butir_inserts": applied_butir
    }

    out_manifest_path = REPO_ROOT / "storage" / "reports" / "task-233_apply_manifest.json"
    with open(out_manifest_path, "w", encoding="utf-8") as f:
        json.dump(apply_manifest, f, indent=2, ensure_ascii=False)

    return apply_manifest


def main():
    parser = argparse.ArgumentParser(description="Sinkronisasi Baseline Relasional 9 Atom Lampiran UU 23/2014.")
    parser.add_argument("--dry-run", action="store_true", default=False, help="Jalankan simulasi tanpa mutasi DB (default jika tanpa --apply)")
    parser.add_argument("--backup", action="store_true", default=False, help="Ambil snapshot backup sebelum mutasi")
    parser.add_argument("--apply", action="store_true", default=False, help="Terapkan sinkronisasi ke PostgreSQL (wajib menyertakan --token)")
    parser.add_argument("--token", type=str, default="", help="Token persetujuan Owner untuk --apply")
    parser.add_argument("--check-idempotence", action="store_true", default=False, help="Periksa idempotensi (memastikan 0 perubahan lanjutan)")

    args = parser.parse_args()

    # Jalur Negatif 1: Verifikasi File & Hash JSON
    json_hash = verify_json_hash(JSON_PATH)

    # Muat baseline JSON kanonik
    json_atoms = load_json_kanonik(JSON_PATH)

    # Koneksi DB
    db_params = load_env_db()
    conn = psycopg.connect(**db_params)

    try:
        # Ambil state DB
        db_data = fetch_db_state(conn)

        # Hitung rencana kerja
        plan = compute_plan(json_atoms, db_data)

        # Mode Check Idempotence
        if args.check_idempotence:
            print("[IDEMPOTENCE] Memeriksa apakah masih ada drift tersisa pada 9 atom...")
            drift_count = len(plan["kewenangan_updates"]) + len(plan["butir_updates"]) + len(plan["butir_inserts"])
            idempotence_report = {
                "task": "TASK-233",
                "timestamp": datetime.now().isoformat(),
                "is_idempotent": drift_count == 0,
                "kewenangan_updates_pending": len(plan["kewenangan_updates"]),
                "butir_updates_pending": len(plan["butir_updates"]),
                "butir_inserts_pending": len(plan["butir_inserts"]),
                "counts": db_data["counts"]
            }
            out_idem_path = REPO_ROOT / "storage" / "reports" / "task-233_idempotence.json"
            with open(out_idem_path, "w", encoding="utf-8") as f:
                json.dump(idempotence_report, f, indent=2, ensure_ascii=False)
            print(f"[IDEMPOTENCE] Drift tersisa: {drift_count}. Hasil disimpan ke {out_idem_path}")
            if drift_count == 0:
                print("[IDEMPOTENCE] SUKSES: Database sudah 100% sinkron dan idempoten!")
            else:
                print("[IDEMPOTENCE] PERINGATAN: Masih ada perbedaan!")
            return

        # Mode Apply
        if args.apply:
            if not args.token or not args.token.startswith("SETUJU TASK-233"):
                print("[ERROR] --apply membutuhkan token valid berawalan 'SETUJU TASK-233'!")
                sys.exit(1)

            print(f"[APPLY] Persetujuan terverifikasi dengan token: {args.token}")

            # Jalankan backup wajib
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_dir = REPO_ROOT / "storage" / "backups" / f"task-233-relational-{timestamp}"
            target_ids = [r["kewenangan_id"] for r in plan["records"]]
            print(f"[BACKUP] Mengambil snapshot baris terdampak ke: {backup_dir}")
            execute_backup(conn, backup_dir, target_ids)
            print("[BACKUP] Snapshot selesai.")

            # Jalankan Apply dalam transaksi
            print(f"[APPLY] Menjalankan mutasi DB (kewenangan updates: {len(plan['kewenangan_updates'])}, butir inserts: {len(plan['butir_inserts'])})...")
            with conn.transaction():
                execute_apply(conn, plan, args.token, backup_dir)
            conn.commit()

            print("[APPLY] Transaksi DB berhasil di-commit!")
            print("[APPLY] Laporan mutasi disimpan ke storage/reports/task-233_apply_manifest.json")

            # Verifikasi langsung pasca apply
            post_db_data = fetch_db_state(conn)
            print("[VERIFIKASI] Count pasca-apply:")
            print(f"  - Bidang: {post_db_data['counts']['bidang']} (target: 32)")
            print(f"  - Sub-Urusan: {post_db_data['counts']['sub_urusan']} (target: 164)")
            print(f"  - Kewenangan: {post_db_data['counts']['kewenangan']} (target: 492)")
            print(f"  - Butir: {post_db_data['counts']['butir']} (target: 579)")
            return

        # Mode Backup Mandiri
        if args.backup:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_dir = REPO_ROOT / "storage" / "backups" / f"task-233-relational-{timestamp}"
            target_ids = [r["kewenangan_id"] for r in plan["records"]]
            print(f"[BACKUP] Mengambil snapshot ke {backup_dir}...")
            execute_backup(conn, backup_dir, target_ids)
            print("[BACKUP] Selesai.")
            return

        # Default: Mode Dry-Run
        print("=" * 70)
        print("SIMULASI DRY-RUN SINKRONISASI 9 ATOM LAMPIRAN UU 23/2014")
        print("=" * 70)
        print(f"Baseline JSON: {JSON_PATH} (SHA256: {json_hash})")
        print(f"DB State Saat Ini: Bidang={db_data['counts']['bidang']}, Sub={db_data['counts']['sub_urusan']}, Kewenangan={db_data['counts']['kewenangan']}, Butir={db_data['counts']['butir']}")
        print(f"Proyeksi Butir: {db_data['counts']['butir']} -> {plan['counts_after']['butir']} (+{plan['total_new_butir']})")
        print("-" * 70)
        print("Rencana Perubahan Kewenangan (Teks Umum / Status Kosong):")
        for u in plan["kewenangan_updates"]:
            print(f"  - [{u['atom_key']}] ID {u['kewenangan_id']}:")
            if u["teks_umum_lama"] != u["teks_umum_baru"]:
                print(f"      teks_umum: '{u['teks_umum_lama'][:40]}...' -> '{u['teks_umum_baru']}'")
            if u["kosong_lama"] != u["kosong_baru"]:
                print(f"      kosong: {u['kosong_lama']} -> {u['kosong_baru']}")

        print("-" * 70)
        print(f"Rencana Pembaruan Teks Butir Terpotong ({len(plan['butir_updates'])} butir):")
        for bu in plan["butir_updates"]:
            print(f"  ~ [{bu['atom_key']}] ID {bu['butir_id']} [{bu['huruf']}]:")
            print(f"      lama: '{bu['teks_lama'][:50]}...'")
            print(f"      baru: '{bu['teks_baru'][:50]}...'")

        print("-" * 70)
        print(f"Rencana Penambahan Butir (+{len(plan['butir_inserts'])} butir):")
        for b in plan["butir_inserts"]:
            print(f"  + [{b['atom_key']}] kewenangan_id {b['kewenangan_id']}: [{b['huruf']}] {b['teks'][:60]}...")

        # Simpan laporan dry-run
        dryrun_report = {
            "task": "TASK-233",
            "mode": "dry-run",
            "timestamp": datetime.now().isoformat(),
            "json_baseline": {
                "path": str(JSON_PATH),
                "sha256": json_hash
            },
            "counts_before": plan["counts_before"],
            "counts_after": plan["counts_after"],
            "kewenangan_updates": plan["kewenangan_updates"],
            "butir_updates": plan["butir_updates"],
            "butir_inserts": plan["butir_inserts"],
            "records": plan["records"]
        }
        out_dryrun_path = REPO_ROOT / "storage" / "reports" / "task-233_dryrun.json"
        with open(out_dryrun_path, "w", encoding="utf-8") as f:
            json.dump(dryrun_report, f, indent=2, ensure_ascii=False)
        print("-" * 70)
        print(f"Laporan dry-run disimpan ke: {out_dryrun_path}")
        print("Catatan: Database TIDAK dimodifikasi sama sekali (Zero Mutation).")

    finally:
        conn.close()


if __name__ == "__main__":
    main()
