"""
load_test_satria_adapter.py — High-Concurrency Benchmark for SATRIA MCP Adapter.
Simulates 100+ concurrent users with realistic query distributions to measure
throughput, latency percentiles (P50, P90, P95, P99), and Circuit Breaker resilience.
"""

import sys
import time
import asyncio
import statistics
from pathlib import Path
from typing import List, Dict, Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "core" / "mcp-unified"))

from scripts.load_env import load_env
load_env()

from integrations.whatsapp.legal_madya_handler import legal_madya_handler
from integrations.whatsapp.timeout_guard import satria_timeout_guard, CircuitState
from integrations.whatsapp.tool_selector import satria_tool_selector

# Konfigurasi Pengujian Beban
TOTAL_REQUESTS = 120
CONCURRENCY_LIMIT = 100
TEST_PHONE = "+6285717223889"  # Asep Safrudin (Whitelisted)

BENCHMARK_SCENARIOS = [
    # 40% Kepegawaian Ditjen Bangda (Fast-Path Staff Lookup)
    {"type": "staff_lookup", "weight": 4, "text": "Siapa koordinator dan Ahli Madya bidang PUU di Ditjen Bangda?"},
    # 30% Regulasi 2026 (RAG & Knowledge Base)
    {"type": "regulation_query", "weight": 3, "text": "Jelaskan substansi PP No. 1 Tahun 2026 tentang pelayanan dasar daerah"},
    # 20% Konsultasi Doktrin & Urusan Konkuren (UU 23/2014)
    {"type": "doctrine_query", "weight": 2, "text": "Bagaimana pembagian urusan konkuren daerah berdasarkan UU 23/2014?"},
    # 10% Uji Doktrin BPHN
    {"type": "bphn_doctrine", "weight": 1, "text": "Lakukan uji 6 dimensi BPHN terhadap materi muatan pajak daerah"}
]


def generate_workload(total: int) -> List[Dict[str, Any]]:
    """Menghasilkan daftar beban kueri berdasarkan bobot skenario."""
    pool = []
    for sc in BENCHMARK_SCENARIOS:
        pool.extend([sc] * sc["weight"])
    
    workload = []
    for i in range(total):
        item = pool[i % len(pool)]
        workload.append({
            "id": i + 1,
            "type": item["type"],
            "text": item["text"]
        })
    return workload


async def worker_task(
    sem: asyncio.Semaphore,
    req_item: Dict[str, Any],
    results: List[Dict[str, Any]]
):
    """Pekerja asinkron yang mengeksekusi satu permintaan."""
    async with sem:
        start_ts = time.time()
        success = False
        error_msg = None
        reply_len = 0
        try:
            reply = await legal_madya_handler.handle_incoming_message(
                sender_phone=TEST_PHONE,
                message_text=req_item["text"]
            )
            success = bool(reply and len(reply) > 50)
            reply_len = len(reply) if reply else 0
        except Exception as e:
            error_msg = str(e)
            success = False

        duration = time.time() - start_ts
        results.append({
            "id": req_item["id"],
            "type": req_item["type"],
            "duration": duration,
            "success": success,
            "error": error_msg,
            "reply_length": reply_len
        })


async def run_load_test():
    print("=" * 75)
    print(f"🚀 MEMULAI BENCHMARK LOAD TEST SATRIA MCP ADAPTER")
    print(f"• Total Requests   : {TOTAL_REQUESTS}")
    print(f"• Concurrency Limit: {CONCURRENCY_LIMIT} concurrent tasks")
    print(f"• Whitelist User   : {TEST_PHONE}")
    print("=" * 75)

    workload = generate_workload(TOTAL_REQUESTS)
    sem = asyncio.Semaphore(CONCURRENCY_LIMIT)
    results: List[Dict[str, Any]] = []

    print("\n⏳ Mengeksekusi 120 permintaan secara konkuren...")
    test_start = time.time()
    
    tasks = [worker_task(sem, item, results) for item in workload]
    await asyncio.gather(*tasks)

    total_test_duration = time.time() - test_start
    print(f"✅ Seluruh {len(results)} permintaan selesai dalam {total_test_duration:.2f} detik!\n")

    # Analisis Statistik
    durations = [r["duration"] for r in results]
    success_count = sum(1 for r in results if r["success"])
    fail_count = len(results) - success_count
    
    durations_sorted = sorted(durations)
    mean_lat = statistics.mean(durations)
    median_lat = statistics.median(durations)
    p90 = durations_sorted[int(len(durations_sorted) * 0.90)]
    p95 = durations_sorted[int(len(durations_sorted) * 0.95)]
    p99 = durations_sorted[int(len(durations_sorted) * 0.99)]
    min_lat = min(durations)
    max_lat = max(durations)
    rps = len(results) / total_test_duration

    print("=" * 75)
    print("📊 HASIL PENGUJIAN BEBAN KONKURENSI TINGGI")
    print("=" * 75)
    print(f"• Total Sukses           : {success_count}/{len(results)} ({success_count/len(results)*100:.1f}%)")
    print(f"• Total Gagal            : {fail_count}")
    print(f"• Total Waktu Pengujian  : {total_test_duration:.2f} detik")
    print(f"• Throughput (RPS)       : {rps:.2f} req/detik")
    print("-" * 75)
    print("⏱️ Distribusi Latensi Permintaan:")
    print(f"  - Min Latensi          : {min_lat*1000:.1f} ms")
    print(f"  - Rata-rata (Mean)     : {mean_lat*1000:.1f} ms")
    print(f"  - P50 (Median)         : {median_lat*1000:.1f} ms")
    print(f"  - P90                  : {p90*1000:.1f} ms")
    print(f"  - P95                  : {p95*1000:.1f} ms")
    print(f"  - P99                  : {p99*1000:.1f} ms")
    print(f"  - Max Latensi          : {max_lat*1000:.1f} ms")
    print("=" * 75)

    # Verifikasi Status Circuit Breaker & Prometheus Metrics
    print("\n🔍 STATUS TELEMETRI CIRCUIT BREAKER PASCA PENGUJIAN:")
    metrics = satria_timeout_guard.export_prometheus_metrics()
    for line in metrics.splitlines():
        if line and not line.startswith("#"):
            print(f"  {line}")

    # Uji Alert Check
    print("\n🛡️ MEMERIKSA TRIGGER ALERT CIRUIT BREAKER:")
    alerts = satria_timeout_guard.check_circuit_alerts(open_threshold_seconds=300.0)
    if alerts:
        print(f"  ⚠️ Terdeteksi {len(alerts)} Alert Aktif: {alerts}")
    else:
        print("  ✅ Tidak ada sirkuit yang OPEN > 5 menit (Sistem 100% Healthy).")

    print("\n" + "=" * 75)
    print("🎉 LOAD TEST BENCHMARK SELESAI & TERCATAT!")
    print("=" * 75)


if __name__ == "__main__":
    asyncio.run(run_load_test())
