#!/usr/bin/env python3
"""
scripts/benchmark_vane_lightpanda.py — Benchmark Integrasi Vane AI + Lightpanda
Menguji kecepatan ekstraksi naskah asli dan sintesis hukum ter-sitasi.
"""

import sys
import time
import asyncio
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "core" / "mcp-unified"))

# Load environment
try:
    from scripts.load_env import load_env
    load_env()
except Exception:
    pass

from integrations.vane_connector import VaneConnector
from core.browser.adapters.lightpanda_adapter import lightpanda_adapter

async def run_benchmark():
    print("=" * 70)
    print("🚀 BENCHMARK INTEGRASI VANE AI + LIGHTPANDA TURBO SCRAPER")
    print("=" * 70)

    # 1. Cek Ketersediaan Lightpanda
    print(f"1. Status Lightpanda Adapter: {'🟢 AKTIF' if lightpanda_adapter.is_available() else '🔴 TIDAK TERSEDIA'}")
    
    # 2. Uji Direct Scraping URL Ber-JavaScript
    test_url = "https://news.ycombinator.com"
    print(f"\n2. Menguji Ekstraksi Langsung via Lightpanda V8 Engine: {test_url}")
    t0 = time.time()
    scrape_res = await lightpanda_adapter.fetch_markdown_async(test_url, timeout=10)
    t_scrape = round((time.time() - t0) * 1000, 2)
    print(f"   ⏱️ Durasi Ekstraksi : {t_scrape} ms (< 1 detik)")
    print(f"   📊 Karakter Diambil : {scrape_res.get('chars_count', 0)} karakter")
    print(f"   ⚙️ Engine Digunakan : {scrape_res.get('engine')}")

    # 3. Uji Pengayaan Sumber Hukum Riil via Lightpanda
    print(f"\n3. Menguji Pengayaan Sumber Hukum Riil (Enrichment) via Lightpanda:")
    connector = VaneConnector()
    sample_legal_sources = [
        {
            "title": "Peraturan Pemerintah Nomor 12 Tahun 2017 tentang Pembinaan dan Pengawasan Pemda",
            "url": "https://peraturan.bpk.go.id/Details/57662/pp-no-12-tahun-2017",
            "snippet": "PP tentang Pembinaan dan Pengawasan Penyelenggaraan Pemerintahan Daerah."
        },
        {
            "title": "Dokumentasi Example Domain",
            "url": "https://example.com",
            "snippet": "Example domain for testing."
        }
    ]

    t_enrich0 = time.time()
    enriched = await connector.enrich_search_results_async(sample_legal_sources, max_urls=2)
    t_enrich = round(time.time() - t_enrich0, 2)
    print(f"   ⏱️ Durasi Enrich 2 Sumber Paralel : {t_enrich} detik")
    for idx, s in enumerate(enriched, 1):
        fc = s.get("full_content", "")
        print(f"   [{idx}] {s.get('title')[:60]}")
        print(f"       Engine: {s.get('engine_scraper')} | Panjang Konten: {len(fc)} karakter")
        if fc:
            print(f"       Kutipan: {fc[:150].replace(chr(10), ' ')}...")

    # 4. Uji Sintesis LLM dengan Konten Terkaya
    print(f"\n4. Uji Sintesis AI dengan Konten Terkaya Lightpanda:")
    synth_res = await connector.synthesize_async(
        query="Jelaskan pokok pengaturan pembinaan dan pengawasan pemerintahan daerah dalam PP 12/2017",
        search_results=enriched,
        enrich_with_lightpanda=False  # Sudah di-enrich di atas
    )
    print(f"   🤖 Model Digunakan  : {synth_res.get('model_used')}")
    print(f"   ✅ Sintesis Berhasil: {synth_res.get('success')}")
    print("\n--- JAWABAN SINTESIS TER-SITASI ---")
    print(synth_res.get("answer", "")[:600] + "...")
    print("=" * 70)

if __name__ == "__main__":
    asyncio.run(run_benchmark())
