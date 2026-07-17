#!/usr/bin/env python3
"""
index_local_dokumentasi.py

Skrip ini mensinkronisasi dan membuat indeks dari folder lokal (Dokumentasi PUU 2025)
ke dalam tabel arsip.dokumentasi_bagian_puu.
Pemindaian dibatasi hanya untuk file PDF secara rekursif, dengan struktur direktori.
"""

import os
import sys
import hashlib
import psycopg
from datetime import datetime

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = os.getenv("PG_PORT", "5433")
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASSWORD = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

ROOT_DIR = "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2025/Dokumentasi"

def get_file_md5(file_path):
    hash_md5 = hashlib.md5()
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    except Exception as e:
        print(f"Error reading file {file_path}: {e}")
        return None

def main():
    print(f"🔍 Mulai pemindaian rekursif di: {ROOT_DIR}")
    
    if not os.path.exists(ROOT_DIR):
        print(f"❌ Direktori {ROOT_DIR} tidak ditemukan!")
        sys.exit(1)

    try:
        conn = psycopg.connect(
            host=DB_HOST, port=int(DB_PORT),
            dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD
        )
        cur = conn.cursor()
    except Exception as e:
        print(f"❌ Gagal koneksi database: {e}")
        sys.exit(1)

    stats = {'found': 0, 'inserted': 0, 'updated': 0, 'errors': 0}

    for root, dirs, files in os.walk(ROOT_DIR):
        for file in files:
            if not file.lower().endswith(".pdf"):
                continue  # Skip non-PDF files for now

            stats['found'] += 1
            file_path = os.path.join(root, file)
            
            # Tentukan parent_folder (jika di root_dir maka "Root", jika subfolder ambil nama relativenya)
            rel_path = os.path.relpath(root, ROOT_DIR)
            parent_folder = "Root" if rel_path == "." else rel_path

            file_size = os.path.getsize(file_path)
            file_hash = get_file_md5(file_path)

            if not file_hash:
                stats['errors'] += 1
                continue

            # Cek apakah sudah ada di DB berdasarkan file_path
            cur.execute("SELECT id, file_hash FROM arsip.dokumentasi_bagian_puu WHERE file_path = %s", (file_path,))
            existing = cur.fetchone()

            if existing:
                if existing[1] != file_hash:
                    # Update jika isi file berubah (hash berubah)
            ***REMOVED***
                        cur.execute("""
                            UPDATE arsip.dokumentasi_bagian_puu 
                            SET file_size_bytes = %s, file_hash = %s, last_indexed_at = CURRENT_TIMESTAMP
                            WHERE id = %s
                    ***REMOVED***, (file_size, file_hash, existing[0]))
                        conn.commit()
                        stats['updated'] += 1
                        print(f"   🔄 Updated: {file} ({parent_folder})")
                    except Exception as e:
                        print(f"   ❌ Gagal update: {e}")
                        conn.rollback()
                        stats['errors'] += 1
                else:
                    # Sudah ada dan hash sama, abaikan
                    pass
            else:
                # Insert data baru
        ***REMOVED***
                    cur.execute("""
                        INSERT INTO arsip.dokumentasi_bagian_puu 
                        (file_name, parent_folder, file_path, file_size_bytes, file_type, file_hash)
                        VALUES (%s, %s, %s, %s, %s, %s)
                ***REMOVED***, (file, parent_folder, file_path, file_size, 'pdf', file_hash))
                    conn.commit()
                    stats['inserted'] += 1
                    print(f"   ✅ Inserted: {file} ({parent_folder})")
                except Exception as e:
                    print(f"   ❌ Gagal insert: {e}")
                    conn.rollback()
                    stats['errors'] += 1

    cur.close()
    conn.close()

    print(f"\n✨ Selesai. Statistik Indexing:")
    print(f"   - PDF Ditemukan : {stats['found']}")
    print(f"   - Baru Diinsert : {stats['inserted']}")
    print(f"   - Di-update     : {stats['updated']}")
    print(f"   - Error         : {stats['errors']}")

if __name__ == "__main__":
    main()
