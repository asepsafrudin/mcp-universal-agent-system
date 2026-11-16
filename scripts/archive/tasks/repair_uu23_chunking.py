#!/usr/bin/env python3
"""
🔧 REPAIR SCRIPT: UU 23/2014 Chunking Artifacts
================================================
Laporan: SATRIA (WhatsApp Bot AI) melaporkan chunking lampiran UU 23/2014
tidak sempurna → data terpotong di page-break PDF.

Root Cause (hasil audit 30 Sep 2026):
  - 141/1425 ayat (9.9%) berisi ". . ." → teks terpotong di batas halaman PDF
  - 99/1425 ayat terlalu pendek (< 30 karakter)
  - 137/411 pasal berisi ". . ." catchword
  - 169/575 knowledge_documents (RAG) chunks berisi artefak ". . ."
  - Tabel uu23_pasal Pasal 411: "Agar . . ." → potongan penutup UU

Strategi Perbaikan:
  1. Bersihkan artefak ". . ." di uu23_ayat (MERGE dengan ayat berikutnya)
  2. Bersihkan artefak ". . ." di uu23_pasal (UPDATE teks dari uu23_batang_tubuh_komparasi)
  3. Re-build konten knowledge_documents dari tabel yang sudah bersih
  4. Re-embed ulang chunk yang terdampak (menggunakan Ollama nomic-embed-text)

Jalankan: /home/aseps/MCP/.venv/bin/python scripts/repair_uu23_chunking.py
"""
import os
import re
import sys
import json
import time
import psycopg
import urllib.request
from datetime import datetime

# ── Konfigurasi ───────────────────────────────────────────────────────────────
WORKSPACE = "/home/aseps/MCP"
sys.path.insert(0, WORKSPACE)
from scripts.load_env import load_env
load_env()

DB_URL = os.getenv("DATABASE_URL")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
EMBED_MODEL = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")
DRY_RUN = "--dry-run" in sys.argv  # Jalankan tanpa commit untuk validasi

print(f"{'='*60}")
print(f"  UU 23/2014 Chunking Repair Script")
print(f"  Mode: {'DRY RUN (tidak ada commit)' if DRY_RUN else 'LIVE'}")
print(f"  Waktu: {datetime.now().isoformat()}")
print(f"{'='*60}\n")

# ── Helper: Normalize ". . ." catchwords ──────────────────────────────────────
ELLIPSIS_PATTERNS = [
    re.compile(r'\s*\.\s*\.\s*\.\s*$', re.MULTILINE),       # "Daerah . . ." di akhir
    re.compile(r'^\s*\.\s*\.\s*\.\s*\n?', re.MULTILINE),    # ". . ." di awal baris
    re.compile(r'\s+\.\s+\.\s+\.\s*'),                       # spasi antara titik
    re.compile(r'(?<!\w)\.\s\.\s\.(?!\w)'),                  # standalone ". . ."
]

PAGE_HEADER_PATTERNS = [
    re.compile(r'-\s*\d+\s*-'),                              # "- 23 -" nomor halaman
    re.compile(r'^\s*\d+\s*$', re.MULTILINE),               # baris hanya angka
    re.compile(r'PRESIDEN\s+REPUBLIK\s+INDONESIA\s*-\s*\d+\s*-', re.IGNORECASE),
    re.compile(r'www\.jdih\.go\.id', re.IGNORECASE),
]

BROKEN_WORD_PATTERNS = {
    # Kata-kata yang sering terpotong oleh hyphenation PDF
    r'\bpemerintaha\s*\n\s*n\b': 'pemerintahan',
    r'\bkewenanga\s*\n\s*n\b': 'kewenangan',
    r'\bpenyelenggara\s*\n\s*an\b': 'penyelenggaraan',
    r'\bpembentuka\s*\n\s*n\b': 'pembentukan',
    r'\bkabupate\s*\n\s*n\b': 'kabupaten',
    r'\bpelaksa\s*\n\s*naan\b': 'pelaksanaan',
    r'\bkebijaka\s*\n\s*n\b': 'kebijakan',
    r'\bpem\s*bina\s*\n\s*an\b': 'pembinaan',
    r'\bpemerintah\s*\n\s*an\b': 'pemerintahan',
    r'(\b[a-zA-Z]+)-\s*\n\s*([a-zA-Z]+\b)': r'\1\2',        # hyphenation umum
}


def clean_teks(raw: str) -> str:
    """Hapus semua artefak PDF dari teks ayat/pasal."""
    if not raw:
        return raw
    t = raw

    # Hapus header/footer halaman
    for pat in PAGE_HEADER_PATTERNS:
        t = pat.sub('', t)

    # Perbaiki kata terpotong hyphenation dulu (sebelum ellipsis)
    for pattern, replacement in BROKEN_WORD_PATTERNS.items():
        t = re.sub(pattern, replacement, t, flags=re.IGNORECASE)

    # Hapus catchword ellipsis
    for pat in ELLIPSIS_PATTERNS:
        t = pat.sub('', t)

    # Bersihkan triple+ newline dan spasi berlebih
    t = re.sub(r'\n{3,}', '\n\n', t)
    t = re.sub(r' {2,}', ' ', t)
    t = re.sub(r'\t', ' ', t)
    t = t.strip()

    return t


def is_truncated(teks: str) -> bool:
    """Deteksi apakah ayat/pasal terpotong."""
    if not teks:
        return True
    t = teks.strip()
    # Pattern utama: diakhiri ". . ." atau sangat pendek
    if re.search(r'\.\s*\.\s*\.\s*$', t):
        return True
    if re.search(r'^\s*(Daerah|Berdasarkan|Urusan|Dalam|Selain|Hasil|Apabila|Gubernur|Anggota|Sumpah|Pembentukan|Pemberhentian|Instansi)\s*\.\s*\.\s*\.\s*$', t, re.IGNORECASE):
        return True
    return False


def get_embedding(text: str, retries: int = 3) -> list:
    """Generate embedding via Ollama."""
    sanitized = " ".join(text.split())[:1800]
    payload = json.dumps({"model": EMBED_MODEL, "prompt": sanitized}).encode("utf-8")
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                f"{OLLAMA_URL}/api/embeddings",
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode())
                return data.get("embedding", [])
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(2)
            else:
                print(f"    ⚠️  Embedding gagal: {e}")
                return None


# ═══════════════════════════════════════════════════════════════════════════════
# FASE 1: Bersihkan uu23_ayat
# ═══════════════════════════════════════════════════════════════════════════════
print("FASE 1: Perbaikan uu23_ayat")
print("-" * 40)

ayat_fixed = 0
ayat_merged = 0

with psycopg.connect(DB_URL) as conn:
    with conn.cursor() as cur:
        # Ambil semua ayat beserta konteks pasal
        cur.execute("""
            SELECT a.id, a.pasal_id, a.nomor, a.teks,
                   p.nomor as pasal_nomor, p.label as pasal_label
            FROM uu23_ayat a
            JOIN uu23_pasal p ON a.pasal_id = p.id
            ORDER BY a.pasal_id, a.nomor
        """)
        ayat_rows = cur.fetchall()
        
        # Index untuk lookup cepat
        ayat_by_id = {r[0]: r for r in ayat_rows}
        ayat_by_pasal_nomor = {}  # pasal_id → [(id, nomor, teks), ...]
        for r in ayat_rows:
            pid = r[1]
            if pid not in ayat_by_pasal_nomor:
                ayat_by_pasal_nomor[pid] = []
            ayat_by_pasal_nomor[pid].append(r)
        
        print(f"  Total ayat: {len(ayat_rows)}")
        
        # Temukan ayat yang terpotong
        truncated_ids = [r[0] for r in ayat_rows if is_truncated(r[3])]
        print(f"  Terpotong: {len(truncated_ids)} ayat")
        
        for row_id in truncated_ids:
            row = ayat_by_id[row_id]
            old_teks = row[3]
            pasal_id = row[1]
            ayat_nomor = row[2]
            pasal_nomor = row[4]
            
            # Strategi: gabungkan ayat ini dengan ayat berikutnya di pasal yang sama
            siblings = ayat_by_pasal_nomor.get(pasal_id, [])
            next_sibling = next(
                (s for s in siblings if s[2] == ayat_nomor + 1),
                None
            )
            
            cleaned = clean_teks(old_teks)
            
            if next_sibling and next_sibling[3]:
                # Merge: hapus ". . ." dan sambungkan dengan kelanjutan dari ayat berikutnya
                merged = cleaned.rstrip('. ') + " " + next_sibling[3].lstrip()
                new_teks = clean_teks(merged)
                
                if not DRY_RUN:
                    cur.execute("UPDATE uu23_ayat SET teks = %s WHERE id = %s", (new_teks, row_id))
                
                print(f"  [MERGE] Pasal {pasal_nomor} Ayat ({ayat_nomor}) + ({ayat_nomor+1}): {len(old_teks)}→{len(new_teks)} char")
                ayat_merged += 1
            else:
                # Hanya clean (tidak ada ayat berikutnya untuk di-merge)
                new_teks = cleaned
                if not DRY_RUN:
                    cur.execute("UPDATE uu23_ayat SET teks = %s WHERE id = %s", (new_teks, row_id))
                
                print(f"  [CLEAN] Pasal {pasal_nomor} Ayat ({ayat_nomor}): '{old_teks[:50]}' → '{new_teks[:50]}'")
                ayat_fixed += 1
        
        if not DRY_RUN:
            conn.commit()
            print(f"\n  ✅ uu23_ayat: {ayat_fixed} cleaned, {ayat_merged} merged")
        else:
            print(f"\n  [DRY RUN] Akan fix: {ayat_fixed} clean, {ayat_merged} merge")


# ═══════════════════════════════════════════════════════════════════════════════
# FASE 2: Bersihkan uu23_pasal
# ═══════════════════════════════════════════════════════════════════════════════
print("\nFASE 2: Perbaikan uu23_pasal")
print("-" * 40)

pasal_fixed = 0

with psycopg.connect(DB_URL) as conn:
    with conn.cursor() as cur:
        cur.execute("SELECT id, nomor, label, teks FROM uu23_pasal WHERE teks LIKE '%. . .%' OR teks LIKE '%Agar . . .%'")
        truncated_pasal = cur.fetchall()
        print(f"  Pasal terpotong: {len(truncated_pasal)}")
        
        for pid, nomor, label, old_teks in truncated_pasal:
            # Gabungkan semua ayat dari pasal ini yang sudah di-merge di Fase 1
            cur.execute(
                "SELECT nomor, teks FROM uu23_ayat WHERE pasal_id = %s ORDER BY nomor",
                (pid,)
            )
            ayat_list = cur.fetchall()
            if ayat_list:
                combined = " ".join(f"({a[0]}) {a[1]}" for a in ayat_list if a[1])
                new_teks = clean_teks(combined)
                source = "ayat_combine"
            else:
                new_teks = clean_teks(old_teks)
                source = "clean_only"
            
            if not DRY_RUN:
                cur.execute("UPDATE uu23_pasal SET teks = %s WHERE id = %s", (new_teks, pid))
            
            print(f"  [{source}] Pasal {nomor}: {len(old_teks)}→{len(new_teks)} char")
            pasal_fixed += 1
        
        if not DRY_RUN:
            conn.commit()
            print(f"\n  ✅ uu23_pasal: {pasal_fixed} diperbaiki")
        else:
            print(f"\n  [DRY RUN] Akan perbaiki: {pasal_fixed} pasal")


# ═══════════════════════════════════════════════════════════════════════════════
# FASE 3: Re-build & Re-embed RAG Chunks yang Terdampak
# ═══════════════════════════════════════════════════════════════════════════════
print("\nFASE 3: Re-build knowledge_documents (RAG chunks)")
print("-" * 40)

chunks_updated = 0
chunks_failed = 0

with psycopg.connect(DB_URL) as conn:
    with conn.cursor() as cur:
        # Ambil semua chunk UU23 yang masih mengandung artefak
        cur.execute("""
            SELECT id, content, metadata
            FROM knowledge_documents
            WHERE namespace = 'legal_regulations'
              AND (content LIKE '%. . .%' OR content LIKE '%- - -%'
                   OR content ~ E'\\\\n{3,}')
              AND (id LIKE '%uu_23%' OR content LIKE '%UU No. 23%' OR content LIKE '%NOMOR 23 TAHUN 2014%')
            ORDER BY id
        """)
        dirty_chunks = cur.fetchall()
        print(f"  Chunk RAG terdampak: {len(dirty_chunks)}")
        
        for chunk_id, old_content, metadata in dirty_chunks:
            # Bersihkan konten
            new_content = clean_teks(old_content)
            
            if new_content == old_content:
                continue  # Tidak ada perubahan, skip
            
            if DRY_RUN:
                print(f"  [DRY RUN] {chunk_id}: {len(old_content)}→{len(new_content)} char")
                chunks_updated += 1
                continue
            
            # Generate embedding baru
            embedding = get_embedding(new_content)
            
            if embedding:
                cur.execute("""
                    UPDATE knowledge_documents
                    SET content = %s, embedding = %s::vector, created_at = NOW()
                    WHERE id = %s
                """, (new_content, embedding, chunk_id))
                chunks_updated += 1
                print(f"  ✅ {chunk_id}: re-embedded ({len(old_content)}→{len(new_content)} char)")
            else:
                # Update konten saja tanpa embedding
                cur.execute("""
                    UPDATE knowledge_documents
                    SET content = %s
                    WHERE id = %s
                """, (new_content, chunk_id))
                chunks_failed += 1
                print(f"  ⚠️  {chunk_id}: konten updated, embedding GAGAL")
            
            # Commit per batch kecil untuk mencegah lock lama
            if (chunks_updated + chunks_failed) % 10 == 0:
                conn.commit()
                print(f"  ... {chunks_updated} selesai, {chunks_failed} gagal embed ...")
        
        if not DRY_RUN:
            conn.commit()

print(f"\n  ✅ RAG chunks: {chunks_updated} updated, {chunks_failed} gagal embed")


# ═══════════════════════════════════════════════════════════════════════════════
# RINGKASAN AKHIR
# ═══════════════════════════════════════════════════════════════════════════════
print(f"\n{'='*60}")
print(f"  SELESAI — UU 23/2014 Chunking Repair")
print(f"  Mode: {'DRY RUN' if DRY_RUN else 'LIVE'}")
print(f"")
print(f"  uu23_ayat    : {ayat_fixed} cleaned, {ayat_merged} merged")
print(f"  uu23_pasal   : {pasal_fixed} diperbaiki")
print(f"  RAG chunks   : {chunks_updated} re-embedded, {chunks_failed} gagal")
print(f"{'='*60}")

if DRY_RUN:
    print("\n💡 Untuk eksekusi sesungguhnya:")
    print("   /home/aseps/MCP/.venv/bin/python scripts/repair_uu23_chunking.py")
else:
    print("\n🔄 Langkah selanjutnya:")
    print("   1. Jalankan re_embed_null_memories jika ada embedding NULL tersisa")
    print("   2. Uji dengan: python scripts/test_audit_uu_23_2014.py")
    print("   3. Verifikasi via bot: 'Pasal 28 UU 23 2014 tentang kepulauan'")
