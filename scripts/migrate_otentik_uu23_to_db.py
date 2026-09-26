#!/usr/bin/env python3
"""
Migrasi Data Otentik UU No. 23 Tahun 2014 ke Database PostgreSQL (mcp_knowledge)
Menggantikan data parsial/mock lama dengan 100% Data Otentik BPK RI:
- 27 BAB (uu23_bab)
- 411 Pasal Lengkap (uu23_pasal)
- Ayat-ayat terstruktur (uu23_ayat)
- Butir-butir terstruktur (uu23_butir)
- Metadata Resmi (uu23_metadata)
- Re-linking pasal_id pada uu23_batang_tubuh_komparasi

Dengan protokol DLP: Backup otomatis ke storage/backups/ sebelum eksekusi atomik.
"""

import os
import json
import re
import psycopg
from datetime import datetime
from dotenv import load_dotenv

WORKSPACE_DIR = "/home/aseps/MCP"
JSON_ASLI_PATH = os.path.join(WORKSPACE_DIR, "storage/reports/uu23_2014_naskah_asli.json")
BACKUP_DIR = os.path.join(WORKSPACE_DIR, "storage/backups")
os.makedirs(BACKUP_DIR, exist_ok=True)
BACKUP_FILE = os.path.join(BACKUP_DIR, f"db_uu23_pre_migration_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")

load_dotenv(os.path.join(WORKSPACE_DIR, "config/env/.env.core"))
load_dotenv(os.path.join(WORKSPACE_DIR, ".env"))

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = int(os.getenv("PG_PORT", "5433"))
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASS = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD", "")

def perform_backup(conn):
    print("--- [1/4] Melakukan Backup Data Lama (DLP Protocol) ---")
    backup_data = {}
    with conn.cursor() as cur:
        for t in ["uu23_metadata", "uu23_bab", "uu23_pasal", "uu23_ayat", "uu23_butir"]:
            cur.execute(f"SELECT * FROM {t};")
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall()
            # Convert row to serializable dict
            backup_data[t] = {
                "columns": cols,
                "rows": [[str(v) if isinstance(v, (datetime,)) else v for v in r] for r in rows]
            }
            print(f"  * Backup {t}: {len(rows)} baris")
    
    with open(BACKUP_FILE, "w", encoding="utf-8") as f:
        json.dump(backup_data, f, ensure_ascii=False, indent=2)
    print(f"[OK] File backup berhasil disimpan: {BACKUP_FILE}")

def parse_ayat_and_butir(teks_pasal: str):
    """
    Ekstrak ayat dan butir secara terstruktur.
    Format ayat: (1), (2), dst. Jika tidak ada angka kurung, dianggap 1 ayat tunggal.
    Format butir: a., b., c., d. di dalam ayat/pasal.
    """
    ayat_list = []
    
    # Deteksi pola ayat: \n(1), \n(2) atau dimulai langsung dari awal
    # Pecah berdasarkan nomor ayat (1), (2), dst
    raw_ayats = re.split(r'(?:\n|\A)\s*\((\d+)\)\s+', teks_pasal)
    
    if len(raw_ayats) > 1:
        # Ada penomoran ayat eksplisit
        # raw_ayats[0] adalah teks pengantar (jika ada)
        idx = 1
        while idx < len(raw_ayats):
            no_ayat = int(raw_ayats[idx])
            isi_ayat = raw_ayats[idx+1].strip()
            
            # Parsing butir di dalam ayat
            butir_list = []
            butir_parts = re.split(r'(?:\n|\A)\s*([a-z])\.\s+', isi_ayat)
            if len(butir_parts) > 1:
                b_idx = 1
                while b_idx < len(butir_parts):
                    h_butir = butir_parts[b_idx]
                    t_butir = " ".join(butir_parts[b_idx+1].split()).strip()
                    butir_list.append({"huruf": h_butir, "teks": t_butir})
                    b_idx += 2
            
            ayat_list.append({
                "nomor": no_ayat,
                "teks": " ".join(isi_ayat.split()).strip(),
                "butir": butir_list
            })
            idx += 2
    else:
        # Ayat tunggal tanpa nomor (1)
        isi_tunggal = " ".join(teks_pasal.split()).strip()
        butir_list = []
        butir_parts = re.split(r'(?:\n|\A)\s*([a-z])\.\s+', teks_pasal)
        if len(butir_parts) > 1:
            b_idx = 1
            while b_idx < len(butir_parts):
                h_butir = butir_parts[b_idx]
                t_butir = " ".join(butir_parts[b_idx+1].split()).strip()
                butir_list.append({"huruf": h_butir, "teks": t_butir})
                b_idx += 2
                
        ayat_list.append({
            "nomor": 1,
            "teks": isi_tunggal,
            "butir": butir_list
        })
        
    return ayat_list

def migrate_authentic_data():
    print(f"Membaca dataset naskah asli otentik dari: {JSON_ASLI_PATH}")
    with open(JSON_ASLI_PATH, "r", encoding="utf-8") as f:
        data_asli = json.load(f)
        
    meta = data_asli.get("metadata", {})
    bab_list = data_asli.get("bab_list", [])
    
    print(f"Total Bab otentik: {len(bab_list)}")
    total_pasal = sum(len(b["pasal_list"]) for b in bab_list)
    print(f"Total Pasal otentik: {total_pasal}")
    assert total_pasal == 411, f"Expected 411 pasal, got {total_pasal}"
    assert len(bab_list) == 27, f"Expected 27 bab, got {len(bab_list)}"

    print(f"\nMenghubungkan ke PostgreSQL: {DB_USER}@{DB_HOST}:{DB_PORT}/{DB_NAME}...")
    with psycopg.connect(host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS) as conn:
        perform_backup(conn)
        
        print("\n--- [2/4] Menjalankan Transaksi Penggantian Data Otentik ---")
        with conn.transaction():
            with conn.cursor() as cur:
                # 1. Update/Replace uu23_metadata
                cur.execute("DELETE FROM uu23_metadata;")
                cur.execute("""
                    INSERT INTO uu23_metadata (id, nomor, tahun, tentang, jenis, created_at)
                    VALUES (1, '23', '2014', %s, %s, NOW());
                """, (
                    meta.get("judul_resmi", "PEMERINTAHAN DAERAH"),
                    "UNDANG-UNDANG REPUBLIK INDONESIA NOMOR 23 TAHUN 2014 (OTENTIK BPK RI LNRI 2014 NO. 244)"
                ))
                print("  [OK] uu23_metadata berhasil dimutakhirkan.")

                # 2. Reset child tables: uu23_butir, uu23_ayat, uu23_pasal, uu23_bab
                # Hapus data anak terlebih dahulu untuk menjaga relasi integritas
                cur.execute("DELETE FROM uu23_butir;")
                cur.execute("DELETE FROM uu23_ayat;")
                cur.execute("DELETE FROM uu23_pasal;")
                cur.execute("DELETE FROM uu23_bab;")
                print("  [OK] Data lama uu23_butir, uu23_ayat, uu23_pasal, uu23_bab berhasil dibersihkan.")

                # 3. Insert 27 BAB Otentik
                bab_id_map = {}
                for b_idx, b in enumerate(bab_list, 1):
                    nomor_romawi = b["nomor"].replace("BAB", "").strip()
                    label_str = b["nomor"]
                    judul_str = b["judul"]
                    
                    cur.execute("""
                        INSERT INTO uu23_bab (id, nomor, label, judul)
                        VALUES (%s, %s, %s, %s)
                        RETURNING id;
                    """, (b_idx, nomor_romawi, label_str, judul_str))
                    inserted_bab_id = cur.fetchone()[0]
                    bab_id_map[b["nomor"]] = inserted_bab_id

                print(f"  [OK] {len(bab_id_map)} BAB berhasil dimasukkan ke uu23_bab.")

                # 4. Insert 411 Pasal, Ayat, dan Butir Otentik
                pasal_id_map = {}
                total_ayat_inserted = 0
                total_butir_inserted = 0
                
                for b in bab_list:
                    current_bab_id = bab_id_map[b["nomor"]]
                    for p in b["pasal_list"]:
                        p_nomor = p["nomor"]
                        p_label = f"Pasal {p_nomor}"
                        p_teks = p["teks_lengkap"]
                        
                        cur.execute("""
                            INSERT INTO uu23_pasal (id, bab_id, nomor, label, teks, bagian_urutan, bagian_judul)
                            VALUES (%s, %s, %s, %s, %s, %s, %s)
                            RETURNING id;
                        """, (
                            p_nomor, # Gunakan p_nomor langsung sebagai id (1..411) agar deterministik
                            current_bab_id,
                            p_nomor,
                            p_label,
                            p_teks,
                            None,
                            None
                        ))
                        pasal_db_id = cur.fetchone()[0]
                        pasal_id_map[p_nomor] = pasal_db_id
                        
                        # Parsing dan simpan ayat & butir
                        ayats = parse_ayat_and_butir(p_teks)
                        for a in ayats:
                            cur.execute("""
                                INSERT INTO uu23_ayat (pasal_id, nomor, teks)
                                VALUES (%s, %s, %s)
                                RETURNING id;
                            """, (pasal_db_id, a["nomor"], a["teks"]))
                            ayat_db_id = cur.fetchone()[0]
                            total_ayat_inserted += 1
                            
                            for b_item in a.get("butir", []):
                                cur.execute("""
                                    INSERT INTO uu23_butir (pasal_id, ayat_id, nomor, huruf, teks)
                                    VALUES (%s, %s, %s, %s, %s);
                                """, (pasal_db_id, ayat_db_id, None, b_item["huruf"], b_item["teks"]))
                                total_butir_inserted += 1

                print(f"  [OK] {len(pasal_id_map)} Pasal berhasil dimasukkan ke uu23_pasal.")
                print(f"  [OK] {total_ayat_inserted} Ayat berhasil dimasukkan ke uu23_ayat.")
                print(f"  [OK] {total_butir_inserted} Butir berhasil dimasukkan ke uu23_butir.")

                # 5. Re-link uu23_batang_tubuh_komparasi
                print("\n--- [3/4] Menyelaraskan relasi pasal_id pada uu23_batang_tubuh_komparasi ---")
                cur.execute("SELECT id, pasal_label, bab_nomor FROM uu23_batang_tubuh_komparasi;")
                komparasi_rows = cur.fetchall()
                updated_komparasi = 0
                for row_id, p_label, b_nomor in komparasi_rows:
                    if p_label:
                        m = re.search(r'Pasal\s+(\d+)', p_label, re.I)
                        if m:
                            p_num = int(m.group(1))
                            if p_num in pasal_id_map:
                                cur.execute("""
                                    UPDATE uu23_batang_tubuh_komparasi
                                    SET pasal_id = %s
                                    WHERE id = %s;
                                """, (pasal_id_map[p_num], row_id))
                                updated_komparasi += 1
                                
                print(f"  [OK] {updated_komparasi} baris uu23_batang_tubuh_komparasi berhasil disinkronkan ke pasal_id otentik.")

        print("\n--- [4/4] Verifikasi Hasil Migrasi Database ---")
        with conn.cursor() as cur:
            for t in ["uu23_metadata", "uu23_bab", "uu23_pasal", "uu23_ayat", "uu23_butir", "uu23_batang_tubuh_komparasi"]:
                cur.execute(f"SELECT count(*) FROM {t};")
                cnt = cur.fetchone()[0]
                print(f"  * {t}: {cnt} baris aktif")
                
            # Cek keutuhan pasal 1 s.d. 411
            cur.execute("SELECT count(DISTINCT nomor) FROM uu23_pasal;")
            distinct_pasal = cur.fetchone()[0]
            print(f"  * Total Pasal Unik di DB: {distinct_pasal} / 411")
            
            # Cek pasal 107, 108, 161 yang sebelumnya hilang
            cur.execute("SELECT nomor, label, substring(teks, 1, 80) FROM uu23_pasal WHERE nomor IN (107, 108, 161) ORDER BY nomor;")
            print("  * Sampel pasal yang sebelumnya hilang (107, 108, 161):")
            for r in cur.fetchall():
                print(f"    - Pasal {r[0]}: {r[2]}...")

    print("\n[SELESAI] Migrasi Database UU 23/2014 Otentik BPK RI Berhasil 100%!")

if __name__ == "__main__":
    migrate_authentic_data()
