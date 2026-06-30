#!/usr/bin/env python3
"""
Ingest docs/ ke dalam RAG pgvector dengan HNSW dan Quantization.
Menyaring (exclude) file aturan operasional absolut seperti 02-agent-operational-rules.md
agar agent tetap membacanya secara utuh.
"""

import os
import sys
import asyncio
import json
import hashlib
from pathlib import Path

# Setup paths
MCP_DIR = "/home/aseps/MCP"
sys.path.insert(0, f"{MCP_DIR}/core/mcp-unified")
sys.path.insert(0, MCP_DIR)

from dotenv import load_dotenv
load_dotenv(f"{MCP_DIR}/.env")

from knowledge.stores.pgvector import PGVectorStore
from knowledge.embeddings import get_embeddings
from observability.logger import logger

DOCS_DIR = Path(f"{MCP_DIR}/docs")
NAMESPACE = "docs_rag"

# Aturan Mutlak yang harus dikecualikan dari RAG
EXCLUDE_DIRS = ["00-meta"] # Seluruh direktori 00-meta dikecualikan karena berisi aturan absolut
EXCLUDE_FILES = ["02-agent-operational-rules.md"]

def chunk_markdown(text: str, max_chunk_size: int = 1500) -> list[str]:
***REMOVED***
    Memecah teks markdown berdasarkan header (##) atau paragraf ganda,
    melakukan memory distillation sederhana.
***REMOVED***
    chunks = []
    current_chunk = []
    current_len = 0
    
    # Split by double newline as basic paragraph delimiter
    paragraphs = text.split("\n\n")
    
    for p in paragraphs:
        p_len = len(p)
        # Jika satu paragraf terlalu besar, paksa potong
        if p_len > max_chunk_size:
            if current_chunk:
                chunks.append("\n\n".join(current_chunk))
                current_chunk = []
                current_len = 0
            # Potong manual per max_chunk_size
            for i in range(0, p_len, max_chunk_size):
                chunks.append(p[i:i+max_chunk_size])
            continue
            
        if current_len + p_len > max_chunk_size:
            chunks.append("\n\n".join(current_chunk))
            current_chunk = [p]
            current_len = p_len
        else:
            current_chunk.append(p)
            current_len += p_len
            
    if current_chunk:
        chunks.append("\n\n".join(current_chunk))
        
    return chunks

async def main():
    print("=== Memulai Ingesti RAG docs/ ke pgvector ===")
    
    # Inisialisasi Vector Store
    vector_store = PGVectorStore()
    success = await vector_store.initialize()
    if not success:
        print("❌ Gagal inisialisasi PGVectorStore.")
        sys.exit(1)
        
    # Bersihkan dokumen lama dari namespace docs_rag untuk menghindari duplikasi
    # Alternatif: upsert per document, tp clean slate lbh aman untuk docs
    # Menggunakan direct pool karena tidak ada method clean_namespace
    if vector_store._pool:
        async with vector_store._pool.acquire() as conn:
            await conn.execute("DELETE FROM knowledge_documents WHERE namespace = $1", NAMESPACE)
            print("✅ Membersihkan data RAG lama di namespace docs_rag.")

    success_count = 0
    error_count = 0
    
    # Proses rekursif docs/
    for root, dirs, files in os.walk(DOCS_DIR):
        # Exclude direktori tertentu
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        
        for file in files:
            if not file.endswith(".md"):
                continue
                
            if file in EXCLUDE_FILES:
                print(f"⏭️ Melewati file aturan mutlak: {file}")
                continue
                
            filepath = Path(root) / file
            rel_path = filepath.relative_to(DOCS_DIR)
            
    ***REMOVED***
                content = filepath.read_text(encoding="utf-8")
                chunks = chunk_markdown(content)
                
                print(f"⏳ Memproses {rel_path} ({len(chunks)} chunks)...")
                
                for i, chunk in enumerate(chunks):
                    if not chunk.strip():
                        continue
                        
                    # Metadata Memory Distillation
                    metadata = {
                        "source_file": str(rel_path),
                        "chunk_index": i,
                        "type": "documentation",
                        "distilled": True
                    }
                    
                    # Ciptakan ID unik per chunk
                    chunk_id = f"doc_{hashlib.md5(str(rel_path).encode()).hexdigest()}_{i}"
                    
                    # Generate embedding
                    embedding = await get_embeddings(chunk)
                    if embedding:
                        ok = await vector_store.add_document(
                            doc_id=chunk_id,
                            content=f"[{rel_path} - Part {i+1}]\n{chunk}",
                            embedding=embedding,
                            metadata=metadata,
                            namespace=NAMESPACE
                        )
                        if ok:
                            success_count += 1
                        else:
                            error_count += 1
                    else:
                        print(f"   ⚠️ Gagal generate embedding untuk chunk {i} di {rel_path}")
                        error_count += 1
                        
            except Exception as e:
                print(f"❌ Gagal memproses {rel_path}: {e}")
                error_count += 1

    print("\n=== Ingesti Selesai ===")
    print(f"✅ Berhasil embed chunk: {success_count}")
    print(f"❌ Gagal: {error_count}")
    
    await vector_store.close()

if __name__ == "__main__":
    asyncio.run(main())
