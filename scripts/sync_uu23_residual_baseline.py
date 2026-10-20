#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
sync_uu23_residual_baseline.py — Loader Normalisasi 16 Residual Baseline Relasional UU 23/2014 (TASK-235).

Menangani 16 atom residual:
  1. 8 flag kosong=True stale di DB -> update kosong=False
  2. 1 D/4 pusat tertumpuk 3 kalimat -> update teks_umum kalimat 1
  3. 2 D/4 provinsi & kab/kota teks hilang -> update teks_umum kalimat 2 & 3
  4. 2 D/3 placeholder dash '---' di JSON -> normalisasi ke ''
  5. 3 order-only butir (O/1, Y/2, FF/3) -> NO_OP (multiset equality)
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
INVENTORY_PATH = REPO_ROOT / "storage" / "reports" / "task-235_inventory.json"
BACKUP_BASE_DIR = REPO_ROOT / "storage" / "backups"

EXPECTED_JSON_ORIG_SHA256 = "3276e03c96594e39d0cdbd22e2176af0d656c46d75de6a12abd058222272d1fe"

# Target 11 kewenangan updates di DB
DB_UPDATES = {
    # 8 stale kosong=True
    427: {"atom": "BB/sub_1/pemerintah_pusat", "kosong": False},
    437: {"atom": "BB/sub_4/daerah_provinsi", "kosong": False},
    211: {"atom": "L/sub_1/pemerintah_pusat", "kosong": False},
    214: {"atom": "L/sub_2/pemerintah_pusat", "kosong": False},
    289: {"atom": "R/sub_2/pemerintah_pusat", "kosong": False},
    322: {"atom": "U/sub_2/pemerintah_pusat", "kosong": False},
    385: {"atom": "Y/sub_5/pemerintah_pusat", "kosong": False},
    391: {"atom": "Y/sub_7/pemerintah_pusat", "kosong": False},
    # 3 D/4 split & missing text
    73: {
        "atom": "D/sub_4/pemerintah_pusat",
        "teks_umum": "Penyelenggaraan PSU di lingkungan hunian dan kawasan permukiman.",
        "kosong": False
    },
    74: {
        "atom": "D/sub_4/daerah_provinsi",
        "teks_umum": "Penyelenggaraan PSU permukiman.",
        "kosong": False
    },
    75: {
        "atom": "D/sub_4/daerah_kabupaten_kota",
        "teks_umum": "Penyelenggaraan PSU perumahan.",
        "kosong": False
    }
}

# 2 D/3 JSON normalization
JSON_D3_NORMALIZATION = [
    ("D", 3, "pusat"),
    ("D", 3, "provinsi")
]

# 3 order-only NO_OP
ORDER_ONLY_NOOP = [
    (243, "O/sub_1/daerah_kabupaten_kota"),
    (378, "Y/sub_2/daerah_kabupaten_kota"),
    (492, "FF/sub_3/daerah_kabupaten_kota")
]


def load_env_db():
    load_dotenv(REPO_ROOT / "config" / "env" / ".env.core")
    load_dotenv(REPO_ROOT / ".env")
    host = os.getenv("PG_HOST", "127.0.0.1")
    if host == "localhost":
        host = "127.0.0.1"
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


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def execute_backup(conn, backup_dir: Path):
    backup_dir.mkdir(parents=True, exist_ok=True)

    # Backup JSON kanonik
    json_backup_path = backup_dir / "matriks_komparasi_lampiran_uu23.json.bak"
    with open(JSON_PATH, "rb") as src, open(json_backup_path, "wb") as dst:
        dst.write(src.read())

    # Snapshot baris database target (11 kewenangan)
    ids = list(DB_UPDATES.keys())
    with conn.cursor() as cur:
        cur.execute("""
            SELECT id, sub_urusan_id, lingkup_kewenangan, teks_umum, kosong
            FROM uu23_lampiran_kewenangan
            WHERE id = ANY(%s)
            ORDER BY id;
        """, (ids,))
        rows = cur.fetchall()

    db_snapshot = []
    for r in rows:
        db_snapshot.append({
            "id": r[0],
            "sub_urusan_id": r[1],
            "lingkup_kewenangan": r[2],
            "teks_umum": r[3],
            "kosong": r[4]
        })

    db_backup_path = backup_dir / "kewenangan_snapshot_11_records.json"
    with open(db_backup_path, "w", encoding="utf-8") as f:
        json.dump(db_snapshot, f, indent=2, ensure_ascii=False)

    print(f"[BACKUP] Snapshot tersimpan di: {backup_dir}")
    print(f"  - JSON backup SHA256: {compute_sha256(json_backup_path)}")
    print(f"  - DB records backed up: {len(db_snapshot)}")
    return backup_dir


def normalize_json_kanonik(dry_run: bool = True) -> dict:
    with open(JSON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    changes = []
    for bidang in data.get("data_komparasi", []):
        if bidang.get("kode") == "D":
            for sub in bidang.get("sub_urusan_list", []):
                if sub.get("nomor") == 3:
                    kew = sub.get("kewenangan_eksisting", {})
                    for lvl in ["pusat", "provinsi"]:
                        curr_tu = kew.get(lvl, {}).get("teks_umum")
                        if curr_tu == "---":
                            changes.append({
                                "atom": f"D/sub_3/{lvl}",
                                "field": "teks_umum",
                                "old": curr_tu,
                                "new": ""
                            })
                            if not dry_run:
                                kew[lvl]["teks_umum"] = ""

    if not dry_run and changes:
        with open(JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    return {"changes": changes, "new_sha256": compute_sha256(JSON_PATH) if not dry_run else None}


def fetch_pending_db(conn):
    ids = list(DB_UPDATES.keys())
    with conn.cursor() as cur:
        cur.execute("""
            SELECT id, teks_umum, kosong
            FROM uu23_lampiran_kewenangan
            WHERE id = ANY(%s)
            ORDER BY id;
        """, (ids,))
        rows = {r[0]: {"teks_umum": r[1], "kosong": r[2]} for r in cur.fetchall()}

    pending = {}
    for k_id, expected in DB_UPDATES.items():
        actual = rows.get(k_id)
        if actual is None:
            raise RuntimeError(f"Kewenangan ID {k_id} tidak ditemukan")
        changed = actual["kosong"] != expected["kosong"]
        if "teks_umum" in expected:
            changed = changed or actual["teks_umum"] != expected["teks_umum"]
        if changed:
            pending[k_id] = expected
    return pending


def print_plan(pending_db, json_changes):
    print("=" * 80)
    print("RENCANA NORMALISASI 16 ATOM RESIDUAL (TASK-235)")
    print("=" * 80)
    print(f"A. MUTASI DATABASE POSTGRESQL ({len(pending_db)} PENDING DARI 11 TARGET):")
    if not pending_db:
        print("  - 0 pending (sudah diterapkan)")
    for k_id, upd in pending_db.items():
        atom = upd["atom"]
        if "teks_umum" in upd:
            print(f"  - ID {k_id:3d} [{atom}]: teks_umum -> \"{upd['teks_umum']}\", kosong -> False")
        else:
            print(f"  - ID {k_id:3d} [{atom}]: kosong -> False (memulihkan flag stale)")

    print(f"\nB. NORMALISASI JSON KANONIK ({len(json_changes)} PENDING):")
    if not json_changes:
        print("  - 0 pending (sudah diterapkan)")
    for change in json_changes:
        print(f"  - {change['atom']}: teks_umum \"{change['old']}\" -> \"{change['new']}\"")

    print("\nC. ORDER-ONLY NO_OP (3 ATOM):")
    for k_id, atom in ORDER_ONLY_NOOP:
        print(f"  - ID {k_id:3d} [{atom}]: multiset butir identik, NO_OP (urutan query saja)")

    print("\nD. GUARDRAILS:")
    print("  - Total atom target: tepat 16 atom")
    print("  - Mutasi DB: maksimal 11 baris (0 ins, 0 del)")
    print("  - Tabel butir: 0 mutasi (579 butir tetap utuh)")
    print("  - 162 flag kosong lain: TIDAK DISENTUH (sesuai arahan D3)")
    print("=" * 80)


def execute_apply(conn, token: str, backup_dir: Path):
    print("\n[APPLY] Memulai transaksi database...")
    now_ts = datetime.now()
    pending_db = fetch_pending_db(conn)
    json_changes = normalize_json_kanonik(dry_run=True)["changes"]

    if not pending_db and not json_changes:
        print("[APPLY] Tidak ada perubahan pending; sudah idempoten.")
        return {
            "task": "TASK-235",
            "timestamp": now_ts.isoformat(),
            "token": token,
            "token_sha256": hashlib.sha256(token.encode("utf-8")).hexdigest(),
            "backup_dir": str(backup_dir),
            "db_updates_count": 0,
            "db_updates": {},
            "json_normalization": [],
            "json_new_sha256": compute_sha256(JSON_PATH),
            "order_only_noop": ORDER_ONLY_NOOP,
        }

    with conn.transaction():
        with conn.cursor() as cur:
            for k_id, upd in pending_db.items():
                if "teks_umum" in upd:
                    cur.execute("""
                        UPDATE uu23_lampiran_kewenangan
                        SET teks_umum = %s,
                            kosong = %s
                        WHERE id = %s;
                    """, (upd["teks_umum"], upd["kosong"], k_id))
                else:
                    cur.execute("""
                        UPDATE uu23_lampiran_kewenangan
                        SET kosong = %s
                        WHERE id = %s;
                    """, (upd["kosong"], k_id))
                print(f"  [DB] Updated kewenangan ID {k_id} ({upd['atom']})")

    conn.commit()
    print("[APPLY] Transaksi DB selesai dan berhasil di-commit!")

    # Normalisasi JSON kanonik
    print("[APPLY] Menjalankan normalisasi pada JSON kanonik...")
    json_res = normalize_json_kanonik(dry_run=False)
    print(f"  [JSON] {len(json_res['changes'])} placeholder dash '---' dinormalisasi ke ''")
    print(f"  [JSON] New SHA256: {json_res['new_sha256']}")

    # Simpan apply manifest
    manifest_data = {
        "task": "TASK-235",
        "timestamp": now_ts.isoformat(),
        "token": token,
        "token_sha256": hashlib.sha256(token.encode("utf-8")).hexdigest(),
        "backup_dir": str(backup_dir),
        "db_updates_count": len(pending_db),
        "db_updates": pending_db,
        "json_normalization": json_res["changes"],
        "json_new_sha256": json_res["new_sha256"],
        "order_only_noop": ORDER_ONLY_NOOP
    }

    out_manifest = REPO_ROOT / "storage" / "reports" / "task-235_apply_manifest.json"
    with open(out_manifest, "w", encoding="utf-8") as f:
        json.dump(manifest_data, f, indent=2, ensure_ascii=False)

    print(f"[APPLY] Manifest mutasi disimpan di: {out_manifest}")
    return manifest_data


def verify_post_apply(conn):
    print("\n" + "=" * 80)
    print("VERIFIKASI PASCA-APPLY (TASK-235)")
    print("=" * 80)
    with conn.cursor() as cur:
        # 1. Verifikasi count tabel
        cur.execute("SELECT count(*) FROM uu23_lampiran_bidang;")
        c_bidang = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM uu23_lampiran_sub_urusan;")
        c_sub = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM uu23_lampiran_kewenangan;")
        c_kew = cur.fetchone()[0]
        cur.execute("SELECT count(*) FROM uu23_lampiran_kewenangan_butir;")
        c_butir = cur.fetchone()[0]

        print("Tabel Count Verification:")
        print(f"  - Bidang: {c_bidang} (target: 32)")
        print(f"  - Sub-Urusan: {c_sub} (target: 164)")
        print(f"  - Kewenangan: {c_kew} (target: 492)")
        print(f"  - Butir: {c_butir} (target: 579)")

        assert (c_bidang, c_sub, c_kew, c_butir) == (32, 164, 492, 579), "Count tabel berubah tidak terduga!"

        # 2. Verifikasi 11 kewenangan
        ids = list(DB_UPDATES.keys())
        cur.execute("""
            SELECT id, teks_umum, kosong
            FROM uu23_lampiran_kewenangan
            WHERE id = ANY(%s)
            ORDER BY id;
        """, (ids,))
        rows = {r[0]: {"teks_umum": r[1], "kosong": r[2]} for r in cur.fetchall()}

        for k_id, exp in DB_UPDATES.items():
            act = rows[k_id]
            assert act["kosong"] == exp["kosong"], f"ID {k_id} kosong mismatch: {act['kosong']} != {exp['kosong']}"
            if "teks_umum" in exp:
                assert act["teks_umum"] == exp["teks_umum"], f"ID {k_id} teks_umum mismatch!"
        print("  - Seluruh 11 update database terverifikasi 100% cocok dengan target!")

    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(description="Loader Normalisasi Residual Relasional UU 23/2014.")
    parser.add_argument("--dry-run", action="store_true", help="Mode dry-run default (tanpa mutasi)")
    parser.add_argument("--backup", action="store_true", help="Jalankan backup snapshot saja")
    parser.add_argument("--apply", action="store_true", help="Jalankan mutasi setelah persetujuan")
    parser.add_argument("--token", type=str, default="", help="Token persetujuan owner")
    parser.add_argument("--check-idempotence", action="store_true", help="Pastikan 0 perubahan pending")

    args = parser.parse_args()

    # Default ke dry-run jika tidak ada flag mutasi
    if not args.apply and not args.backup and not args.check_idempotence:
        args.dry_run = True

    db_params = load_env_db()
    conn = psycopg.connect(**db_params)
    pending_db = fetch_pending_db(conn)
    json_changes = normalize_json_kanonik(dry_run=True)["changes"]

    if args.check_idempotence:
        ok = not pending_db and not json_changes
        out = REPO_ROOT / "storage" / "reports" / "task-235_idempotence.json"
        with open(out, "w", encoding="utf-8") as f:
            json.dump({
                "task": "TASK-235",
                "timestamp": datetime.now().isoformat(timespec="seconds"),
                "is_idempotent": ok,
                "db_updates_pending": len(pending_db),
                "json_changes_pending": len(json_changes),
            }, f, indent=2, ensure_ascii=False)
        print(f"[IDEMPOTENCE] pending_db={len(pending_db)} pending_json={len(json_changes)} -> {'OK' if ok else 'BELUM'}")
        conn.close()
        sys.exit(0 if ok else 1)

    if args.dry_run:
        print_plan(pending_db, json_changes)
        print("\n[DRY-RUN] Selesai tanpa ada mutasi DB maupun JSON.")
        conn.close()
        return

    if args.backup:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        bdir = BACKUP_BASE_DIR / f"task-235-relational-{ts}"
        execute_backup(conn, bdir)
        conn.close()
        return

    if args.apply:
        if not args.token:
            print("[ERROR] --apply membutuhkan --token <token_owner>!", file=sys.stderr)
            conn.close()
            sys.exit(1)

        print_plan(pending_db, json_changes)
        if not pending_db and not json_changes:
            print("[APPLY] Tidak ada perubahan pending; sudah idempoten.")
            conn.close()
            return
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        bdir = BACKUP_BASE_DIR / f"task-235-relational-{ts}"
        execute_backup(conn, bdir)
        execute_apply(conn, args.token, bdir)
        verify_post_apply(conn)
        conn.close()


if __name__ == "__main__":
    main()
