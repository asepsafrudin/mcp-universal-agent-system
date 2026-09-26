#!/usr/bin/env python3
"""
ingest_tier2_legal_precedents.py — Batch Ingestion & Vectorization Script for Tier 2 Precedents (TASK-130).
Memasukkan dataset putusan yudisial terstruktur ke dalam Tier 2 Vector RAG namespace 'putusan_pengadilan'.
"""

import sys
import os
import json
import asyncio
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "core" / "mcp-unified"))

from agents.profiles.legal.processors.tier2_precedent_vector_ingestor import (
    PrecedentDocItem,
    register_tier2_precedent,
    search_tier2_precedents,
    get_all_tier2_precedents,
    format_precedent_for_embedding
)
from memory.working import working_memory


async def ingest_precedents():
    print("======================================================================")
    print("⚡ BATCH INGESTION TIER 2 PRECEDENTS (VECTOR RAG & KNOWLEDGE PIPELINE)")
    print("======================================================================")

    data_file = PROJECT_ROOT / "storage" / "raw_documents" / "data" / "curated_judicial_precedents.json"
    if not data_file.exists():
        print(f"❌ File dataset tidak ditemukan: {data_file}")
        return False

    with open(data_file, "r", encoding="utf-8") as f:
        raw_items = json.load(f)

    print(f"📂 Memuat {len(raw_items)} putusan terstruktur dari {data_file.name}...")

    # Connect to working memory / Redis if available
    try:
        await working_memory.connect()
        print("  ✓ Connected to Working Memory (Redis/In-Memory)")
    except Exception as e:
        print(f"  ℹ️ Working memory fallback: {e}")

    ingested_count = 0
    for raw in raw_items:
        item = PrecedentDocItem(**raw)
        register_tier2_precedent(item)
        
        # Cache text in working memory for ultra-fast lookup
        key = f"precedent:tier2:{item.case_id}"
        payload = item.model_dump()
        try:
            await working_memory.set(key, payload, expire=86400 * 30)
        except Exception:
            pass
            
        ingested_count += 1
        print(f"  + [{item.case_id}] {item.nomor_perkara} ➔ {item.judul_kasus[:55]} ({item.status_norma})")

    print(f"\n✅ Berhasil mengindeks {ingested_count} putusan ke Tier 2 Precedent Store.")

    # Benchmark Test Semantic Retrieval
    print("\n🔍 MELAKUKAN UJI RETRIEVAL TIER 2 DENGAN SAMPLE KUERI...")
    test_queries = [
        ("retribusi menara telekomunikasi", "Pajak Daerah"),
        ("perizinan oss kesesuaian ruang rdtr", "Tata Ruang"),
        ("pemberhentian perangkat desa rekomendasi camat", "Pemerintahan Desa"),
        ("pengelolaan bumn bumd air minum pdam", "BUMD"),
    ]

    for q, bidang in test_queries:
        results = search_tier2_precedents(query=q, top_k=2, bidang_filter=bidang)
        print(f"\n  Query: '{q}' [Filter: {bidang}]")
        if results:
            top = results[0]
            print(f"    ➔ Match: [{top['case_id']}] {top['nomor_perkara']}")
            print(f"      Skor: {top['relevance_score']} | Status: {top['status_norma']}")
            print(f"      Ratio Decidendi: {top['ratio_decidendi'][:90]}...")
        else:
            print("    ❌ Tidak ada match ditemukan")

    try:
        await working_memory.disconnect()
    except Exception:
        pass

    print("\n======================================================================")
    print("🎉 INGESTION & UJI TIER 2 VECTOR RAG SELESAI (STATUS: SUCCESS)")
    print("======================================================================")
    return True


if __name__ == "__main__":
    asyncio.run(ingest_precedents())
