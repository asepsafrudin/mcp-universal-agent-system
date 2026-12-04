#!/usr/bin/env python3
"""
Test Probe Semantic Retrieval 60 Regulasi Operasional Kemendagri
"""
import asyncio
import json
import sys
from pathlib import Path

MCP_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(MCP_ROOT / "workspace" / "satria-bot" / "src"))
from _bootstrap_path import ensure_paths  # noqa: E402

ensure_paths()

try:
    from core.secrets import load_runtime_secrets  # noqa: E402
except ModuleNotFoundError:  # runtime minimal, mis. saat `pytest scripts`
    def load_runtime_secrets(*_args, **_kwargs):
        return None

try:
    from knowledge.rag_engine import RAGEngine  # noqa: E402
    _RAG_IMPORT_ERROR = None
except ModuleNotFoundError as exc:  # paket `knowledge` hanya tersedia di runtime penuh
    RAGEngine = None
    _RAG_IMPORT_ERROR = exc

# Berkas ini adalah SKRIP PROBE MANUAL, bukan unit test. Namanya cocok dengan
# pola pytest `*_test.py`, sehingga tanpa penanda ini `pytest scripts` akan
# mengoleksinya dan gagal pada impor `knowledge` — menyembunyikan 64 tes yang sehat.
# Rujukan: REKOMENDASI-IMPROVE-BAILEYS-20261201.md R-12.
__test__ = False


async def main():
    load_runtime_secrets()
    if RAGEngine is None:
        print(
            f"[SKIP] RAGEngine tidak tersedia ({_RAG_IMPORT_ERROR}). "
            "Probe retrieval dilewati; jalankan di runtime yang memuat paket `knowledge`."
        )
        return 2

    rag = RAGEngine()
    await rag.initialize()

    # Invalidate cache untuk puu:regulasi:operasional
    try:
        keys = []
        async for k in rag.cache.redis.scan_iter("rag:cache:puu:regulasi:operasional:*"):
            keys.append(k)
        if keys:
            await rag.cache.redis.delete(*keys)
            print(f"[CACHE] Cleared {len(keys)} cached queries for puu:regulasi:operasional")
    except Exception as e:
        print(f"[CACHE WARNING] Could not clear cache: {e}")

    test_cases = [
        ("Sistem Informasi Pemerintahan Daerah SIPD penatausahaan APBD", "SIPD"),
        ("Pengelolaan Keuangan Desa APBDes dan Siskeudes", "Keuangan Desa"),
        ("Identitas Kependudukan Digital IKD dan KTP elektronik", "IKD"),
        ("Pajak Daerah dan Retribusi Daerah PDRB", "Pajak & Retribusi"),
        ("Perangkat Desa pengangkatan dan pemberhentian pamong", "Perangkat Desa")
    ]

    for query, label in test_cases:
        print("\n==========================================")
        print(f"QUERY [{label}]: {query}")
        print("==========================================")
        res = await rag.query(query, namespace="puu:regulasi:operasional", top_k=5)
        for s in res.sources:
            meta = s.get("metadata", {})
            if isinstance(meta, str):
                try:
                    meta = json.loads(meta)
                except Exception:
                    meta = {}
            doc_id = s.get("id")
            sim = s.get("similarity", 0)
            num = meta.get("number")
            raw_num = meta.get("raw_draft_number")
            title = meta.get("title")
            unit = meta.get("unit_otk_2025")
            jdih = meta.get("jdih_url")
            print(f"- Doc ID: {doc_id} | Similarity: {sim:.4f}")
            print(f"  Nomor Terverifikasi: {num} (Draf awal: {raw_num})")
            print(f"  Judul: {title}")
            print(f"  Unit OTK 2025: {unit}")
            print(f"  JDIH: {jdih}")

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
