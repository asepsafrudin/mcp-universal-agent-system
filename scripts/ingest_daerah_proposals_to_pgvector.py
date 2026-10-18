#!/usr/bin/env python3
"""
scripts/ingest_daerah_proposals_to_pgvector.py
----------------------------------------------
Ingesti & Vektorisasi Berkas Saran/Masukan Pemerintah Daerah (UU 23/2014)
ke PostgreSQL 16 + pgvector (Database: mcp_knowledge, Table: knowledge_documents).

Fitur & Protokol:
1. Namespace Resmi (Zero-Leakage): 'puu:regulasi:pencari' (Protokol AGENTS.md §5).
2. Structure-Aware Chunking: Ringkasan naskah pemda, butir usulan per topik/sub-bab, dan baris matriks kewenangan per sub-urusan.
3. Metadata Diperkaya: tingkat_daerah (Provinsi/Kota/Kabupaten), asal_daerah, jenis_naskah, dsb.
4. Embedding Model: Ollama 'nomic-embed-text' (768 dimensi).
5. Idempotent Upsert: Menggunakan ON CONFLICT (id) DO UPDATE.
"""

import os
import re
import sys
import json
import glob
import time
import urllib.request
import psycopg2
import yaml
from dotenv import load_dotenv

WORKSPACE_DIR = "/home/aseps/MCP"
ENV_CORE_PATH = os.path.join(WORKSPACE_DIR, "config/env/.env.core")
ENV_WORKSPACE_PATH = os.path.join(WORKSPACE_DIR, "config/env/.env.workspace")
TARGET_DIR = os.path.join(WORKSPACE_DIR, "storage/reports/saran_masukan_daerah_extracted")

load_dotenv(ENV_CORE_PATH)
load_dotenv(ENV_WORKSPACE_PATH)

DB_URL = os.getenv("DATABASE_URL")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
TARGET_NAMESPACE = "puu:regulasi:pencari"
EMBEDDING_MODEL = "nomic-embed-text"

def get_embedding(text: str, retries: int = 3) -> list:
    sanitized = " ".join(text.split())[:2000]
    payload = json.dumps({"model": EMBEDDING_MODEL, "prompt": sanitized}).encode("utf-8")
    
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                f"{OLLAMA_URL}/api/embeddings",
                data=payload,
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data.get("embedding", [])
        except Exception as e:
            if attempt < retries - 1:
                time.sleep(1)
            else:
                print(f"    [!] Error embedding: {e}")
                return None

def parse_daerah_markdown(fpath: str) -> list:
    with open(fpath, 'r', encoding='utf-8') as f:
        text = f.read()
        
    fm_match = re.match(r'^---\s*\n(.*?)\n---\s*\n(.*)$', text, re.DOTALL)
    if not fm_match:
        return []
        
    fm_raw, body = fm_match.group(1), fm_match.group(2)
    try:
        meta = yaml.safe_load(fm_raw) or {}
    except Exception:
        meta = {}
        
    try:
        doc_index = int(meta.get('nomor_dokumen') or meta.get('index') or os.path.basename(fpath)[:2])
    except (ValueError, TypeError):
        doc_index = 0
    daerah = meta.get('asal_daerah', 'Pemerintah Daerah')
    tingkat = meta.get('tingkat_daerah', 'Daerah')
    jenis = meta.get('jenis_naskah', 'Usulan Daerah')
    no_surat = meta.get('nomor_surat', '-')
    tgl_surat = meta.get('tanggal_surat', '-')
    perihal = meta.get('perihal', '-')
    penandatangan = meta.get('penandatangan', '-')
    fname = os.path.basename(fpath)
    
    chunks = []
    
    # 1. Overview Chunk
    overview_text = f"DOKUMEN SARAN MASUKAN PEMERINTAH DAERAH (REVISI UU 23/2014) - BERKAS {doc_index:02d}\n"
    overview_text += f"Pemerintah Daerah: {daerah}\n"
    overview_text += f"Tingkat: {tingkat}\n"
    overview_text += f"Jenis Naskah: {jenis}\n"
    overview_text += f"Nomor Surat: {no_surat}\n"
    overview_text += f"Tanggal: {tgl_surat}\n"
    overview_text += f"Perihal: {perihal}\n"
    overview_text += f"Penandatangan: {penandatangan}\n"
    
    chunks.append({
        "id": f"daerah_sarmak_{doc_index:02d}_overview",
        "content": overview_text,
        "metadata": {
            "kategori": "saran_masukan_daerah",
            "doc_type": "overview",
            "index": doc_index,
            "daerah": daerah,
            "tingkat_daerah": tingkat,
            "jenis_naskah": jenis,
            "nomor_surat": no_surat,
            "tanggal_surat": str(tgl_surat),
            "perihal": perihal,
            "source_file": fname
        }
    })
    
    # 2. Extract Table Rows (Matriks Usulan)
    table_pattern = re.compile(r'(\|.+?\|\n\|(?:\s*:?-+:?\s*\|)+\n(?:\|.+?\|\n?)+)', re.DOTALL)
    for t_idx, t_match in enumerate(table_pattern.finditer(body)):
        t_block = t_match.group(1)
        t_lines = [ln.strip() for ln in t_block.splitlines() if ln.strip()]
        if len(t_lines) < 3:
            continue
            
        header_cells = [c.strip() for c in t_lines[0].split('|')[1:-1]]
        
        for r_idx, row_line in enumerate(t_lines[2:]):
            row_cells = [c.strip() for c in row_line.split('|')[1:-1]]
            if len(row_cells) < 2:
                continue
                
            sub_urusan_name = row_cells[1] if len(row_cells) > 1 else row_cells[0]
            sub_urusan_clean = re.sub(r'[*_#]', '', sub_urusan_name).strip()
            
            row_str = f"MATRIKS USULAN REVISI UU 23/2014 - PEMDA\n"
            row_str += f"Pemerintah Daerah: {daerah} ({tingkat}) | Berkas {doc_index:02d}\n"
            
            for h_cell, r_cell in zip(header_cells, row_cells):
                clean_r = r_cell.replace('<br>', '\n  - ').replace('**', '')
                row_str += f"{h_cell}: {clean_r}\n"
                
            chunk_id = f"daerah_sarmak_{doc_index:02d}_tab_{t_idx+1}_row_{r_idx+1}"
            chunks.append({
                "id": chunk_id,
                "content": row_str,
                "metadata": {
                    "kategori": "saran_masukan_daerah",
                    "doc_type": "matriks_kewenangan",
                    "index": doc_index,
                    "daerah": daerah,
                    "tingkat_daerah": tingkat,
                    "nomor_surat": no_surat,
                    "sub_urusan": sub_urusan_clean[:100],
                    "source_file": fname
                }
            })
            
    # 3. Extract Section Blocks (Heading-based chunks)
    body_no_tables = table_pattern.sub('\n[TABEL_MATRIKS_DIEKSTRAK]\n', body)
    sections = re.split(r'\n(?=#{1,4}\s+)', body_no_tables)
    for s_idx, sec in enumerate(sections):
        sec_clean = sec.strip()
        if len(sec_clean) < 100 or sec_clean.startswith('---'):
            continue
        lines_sec = sec_clean.splitlines()
        first_line = lines_sec[0] if lines_sec else f"Bagian {s_idx+1}"
        heading_title = re.sub(r'^[#\s]+', '', first_line).strip()
        
        # Saring header halaman mentah jika tidak memuat info substansi
        if heading_title.startswith('📄 Halaman') and len(sec_clean) < 150:
            continue
            
        chunk_content = f"POKOK ASPIRASI & USULAN SUBSTANSI HUKUM DAERAH (REVISI UU 23/2014)\n"
        chunk_content += f"Pemerintah Daerah: {daerah} ({tingkat}) | Berkas {doc_index:02d}\n"
        chunk_content += f"Topik/Sub-Bab: {heading_title}\n\n"
        chunk_content += sec_clean[:1800]
        
        chunk_id = f"daerah_sarmak_{doc_index:02d}_sec_{s_idx+1}"
        chunks.append({
            "id": chunk_id,
            "content": chunk_content,
            "metadata": {
                "kategori": "saran_masukan_daerah",
                "doc_type": "usulan_substansi",
                "index": doc_index,
                "daerah": daerah,
                "tingkat_daerah": tingkat,
                "nomor_surat": no_surat,
                "topik": heading_title[:100],
                "source_file": fname
            }
        })
        
    return chunks

def main():
    print("=" * 70)
    print("INGESTI SARAN/MASUKAN PEMDA (UU 23/2014) KE PGVECTOR (mcp_knowledge)")
    print(f"Target Namespace : {TARGET_NAMESPACE}")
    print(f"Embedding Model  : {EMBEDDING_MODEL} (768 dimensi)")
    print("=" * 70)
    
    if not DB_URL:
        print("[ERROR] DATABASE_URL tidak ditemukan di config/env/.env.core")
        sys.exit(1)
        
    md_files = sorted(glob.glob(os.path.join(TARGET_DIR, "*.md")))
    md_files = [f for f in md_files if not os.path.basename(f).startswith(("INDEX", "AUDIT", "manifest"))]
    print(f"Ditemukan {len(md_files)} berkas masukan Pemerintah Daerah untuk dianalisis.\n")
    
    all_chunks = []
    for fpath in md_files:
        chunks = parse_daerah_markdown(fpath)
        all_chunks.extend(chunks)
        
    print(f"Total Unit Pengetahuan (Chunks) yang Dihasilkan: {len(all_chunks)} chunks.\n")
    
    # Ingest ke PostgreSQL
    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor()
    
    # 1. Bersihkan chunk daerah lama untuk mencegah orphan/stale chunks
    print("Membersihkan rekaman 'daerah_sarmak_%' lama sebelum sinkronisasi bersih...", flush=True)
    cur.execute("DELETE FROM knowledge_documents WHERE id LIKE 'daerah_sarmak_%';")
    deleted_count = cur.rowcount
    conn.commit()
    print(f"  --> {deleted_count} rekaman lama berhasil dibersihkan.\n", flush=True)
    
    success = 0
    start_time = time.time()
    
    for idx, c in enumerate(all_chunks, 1):
        emb = get_embedding(c["content"])
        if not emb:
            print(f"[{idx}/{len(all_chunks)}] [FAIL] Gagal embedding: {c['id']}")
            continue
            
        emb_str = "[" + ",".join(str(x) for x in emb) + "]"
        
        cur.execute("""
            INSERT INTO knowledge_documents (id, content, embedding, metadata, namespace, created_at)
            VALUES (%s, %s, %s::vector, %s::jsonb, %s, NOW())
            ON CONFLICT (id) DO UPDATE SET
                content = EXCLUDED.content,
                embedding = EXCLUDED.embedding,
                metadata = EXCLUDED.metadata,
                namespace = EXCLUDED.namespace,
                created_at = NOW();
        """, (
            c["id"],
            c["content"],
            emb_str,
            json.dumps(c["metadata"]),
            TARGET_NAMESPACE
        ))
        success += 1
        
        if idx % 20 == 0 or idx == len(all_chunks):
            conn.commit()
            elapsed = time.time() - start_time
            rate = idx / elapsed if elapsed > 0 else 0
            print(f"  --> Progress: {idx}/{len(all_chunks)} ({idx/len(all_chunks)*100:.1f}%) | Speed: {rate:.1f} chunks/detik", flush=True)
            
    conn.commit()
    cur.close()
    conn.close()
    
    total_time = time.time() - start_time
    print("\n" + "=" * 70, flush=True)
    print(f"SELESAI! {success} dari {len(all_chunks)} chunks berhasil diindeks ke pgvector.", flush=True)
    print(f"Namespace: {TARGET_NAMESPACE} | Total Waktu: {total_time:.1f} detik", flush=True)
    print("=" * 70, flush=True)

if __name__ == "__main__":
    main()
