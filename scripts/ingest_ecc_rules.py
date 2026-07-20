#!/usr/bin/env python3
"""
Ingest ECC rules ke dalam RAG pgvector dengan namespace shared_tech.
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

DOCS_DIR = Path(f"{MCP_DIR}/.agents/rules/ecc")
NAMESPACE = "shared_tech"

def chunk_markdown(text: str, max_chunk_size: int = 1500) -> list[str]:
    chunks = []
    current_chunk = []
    current_len = 0
    
    paragraphs = text.split("\n\n")
    
    for p in paragraphs:
        p_len = len(p)
        if p_len > max_chunk_size:
            if current_chunk:
                chunks.append("\n\n".join(current_chunk))
                current_chunk = []
                current_len = 0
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
    print(f"=== Memulai Ingesti RAG ECC Rules ke pgvector namespace {NAMESPACE} ===")
    
    vector_store = PGVectorStore()
    success = await vector_store.initialize()
    if not success:
        print("❌ Gagal inisialisasi PGVectorStore.")
        sys.exit(1)

    success_count = 0
    error_count = 0
    
    for root, dirs, files in os.walk(DOCS_DIR):
        for file in files:
            if not file.endswith(".md"):
                continue
                
            filepath = Path(root) / file
            rel_path = filepath.relative_to(DOCS_DIR)
            
            try:
                content = filepath.read_text(encoding="utf-8")
                chunks = chunk_markdown(content)
                
                print(f"⏳ Memproses {rel_path} ({len(chunks)} chunks)...")
                
                for i, chunk in enumerate(chunks):
                    if not chunk.strip():
                        continue
                        
                    metadata = {
                        "source_file": str(rel_path),
                        "chunk_index": i,
                        "type": "rule",
                        "distilled": True
                    }
                    
                    chunk_id = f"rule_ecc_{hashlib.md5(str(rel_path).encode()).hexdigest()}_{i}"
                    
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
