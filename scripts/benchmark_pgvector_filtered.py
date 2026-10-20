#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
benchmark_pgvector_filtered.py — Benchmark Retrieval HNSW vs Exact Scan pada Filter Namespace (TASK-234).

Mengukur secara empiris:
  - Zero-result rate pada planner default (HNSW post-filter ef_search=40)
  - Recall@10 vs exact scan (ground truth)
  - Latensi (min, mean, median, p95, max)
  - Dampak tuning ef_search (misal: 100, 200, 400)
"""

import os
import json
import time
import argparse
import urllib.request
from pathlib import Path
import psycopg
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = REPO_ROOT / "storage" / "reports"
QUERY_SET_PATH = DEFAULT_OUT_DIR / "task-234_query_set.json"

STANDARD_QUERIES = {
    "legal_regulations": [
        "kewenangan urusan konkuren kehutanan",
        "pembagian urusan pemerintahan perindustrian",
        "kewenangan pengelolaan kawasan hutan dengan tujuan khusus",
        "standar pelayanan minimal pendidikan daerah",
        "pengelolaan terminal penumpang tipe A dan tipe C",
        "pemberdayaan nelayan kecil daerah kabupaten kota",
        "penerbitan izin usaha industri kecil menengah",
        "penyelenggaraan rencana pengelolaan hutan lindung",
        "tata kelola urusan pemerintahan bidang energi dan sumber daya mineral",
        "kewenangan daerah provinsi urusan kelautan dan perikanan",
        "pembagian urusan bidang perdagangan dan ekspor",
        "kewenangan pemerintah pusat bidang ketenagakerjaan",
        "pengelolaan daerah aliran sungai lintas daerah",
        "sistem informasi industri nasional SIINas",
        "perizinan industri yang berdampak besar lingkungan",
        "pelaksanaan rehabilitasi di luar kawasan hutan negara",
        "penetapan rencana induk pembangunan industri provinsi",
        "pembinaan bahasa dan sastra daerah",
        "penyelenggaraan prasarana dan sarana utilitas umum perumahan",
        "kewenangan urusan pariwisata daerah kabupaten kota"
    ],
    "puu:regulasi:pencari": [
        "usulan Sulawesi Selatan pembagian urusan perindustrian",
        "usulan Kalimantan Selatan urusan kehutanan KHDTK",
        "masukan pemda urusan perumahan dan kawasan permukiman",
        "revisi UU 23 urusan kelautan 12 mil laut",
        "usulan daerah urusan perhubungan pengelolaan terminal",
        "masukan kementerian urusan ketenagakerjaan pelatihan kerja",
        "usulan revisi izin usaha pertambangan galian C",
        "usulan pemda Jawa Timur urusan pendidikan vokasi",
        "usulan pembagian kewenangan pengelolaan sampah TPA regional",
        "usulan daerah urusan pariwisata destinasi prioritas",
        "masukan daerah terkait perizinan berusaha OSS terintegrasi",
        "usulan Sulawesi Selatan urusan lingkungan hidup amdal",
        "usulan daerah urusan pangan dan pertanian irigasi",
        "masukan Kemenperin terkait SIINas dan izin industri",
        "usulan pemda Kalimantan Timur ibu kota nusantara",
        "usulan urusan kesehatan rumah sakit rujukan provinsi",
        "masukan kementerian perhubungan alur pelayaran sungai",
        "usulan daerah urusan pekerjaan umum jalan provinsi",
        "masukan kementerian ESDM ketenagalistrikan pedesaan",
        "usulan revisi pembagian urusan konkuren dinas daerah"
    ],
    "shared_legal": [
        "doktrin uji kewenangan ultra vires perundang-undangan",
        "analisis 6 dimensi BPHN kesesuaian asas pembentukan",
        "prinsip otonomi daerah desentralisasi tugas pembantuan",
        "harmonisasi peraturan daerah rancangan perda perkada",
        "evaluasi hukum pembagian urusan konkuren UU pemda",
        "kriteria regulatory impact assessment beban kepatuhan pemda",
        "standar pembentukan naskah akademik rancangan undang-undang",
        "uji formal asas kepastian hukum dan keterbukaan",
        "hierarki peraturan perundang-undangan UU 12 tahun 2011",
        "pembatalan peraturan daerah melalui judicial review Mahkamah Agung",
        "kewenangan diskresi kepala daerah administrasi pemerintahan",
        "sanksi administratif bertahap pelanggaran perizinan",
        "tata kelola urusan konkuren pengawasan inspektorat daerah",
        "penyusunan daftar inventarisasi masalah legislatif",
        "analisis kesesuaian norma kewenangan atribusi dan delegasi",
        "pedoman penyusunan nota dinas telaahan hukum",
        "analisis dampak fiskal peraturan daerah terhadap APBD",
        "standar kompetensi analis hukum madya kementerian",
        "uji sosiologis hukum kepatuhan aparatur pelaksana",
        "protokol legal audit kepatuhan regulasi daerah"
    ]
}


def load_env_db():
    load_dotenv(REPO_ROOT / "config" / "env" / ".env.core")
    load_dotenv(REPO_ROOT / ".env")
    host = os.getenv("PG_HOST", "127.0.0.1")
    if host == "localhost":
        host = "127.0.0.1"
    port = int(os.getenv("PG_PORT", "5433"))
    dbname = os.getenv("PG_DATABASE", "mcp_knowledge")
    user = os.getenv("PG_USER", "mcp_user")
    password = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")
    if not password:
        raise RuntimeError("Kredensial database tidak lengkap di environment.")
    return {
        "host": host,
        "port": port,
        "dbname": dbname,
        "user": user,
        "password": password
    }


def get_embedding(text: str) -> list:
    url = "http://localhost:11434/api/embeddings"
    req_data = json.dumps({"model": "nomic-embed-text", "prompt": text}).encode("utf-8")
    req = urllib.request.Request(url, data=req_data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))["embedding"]


def ensure_query_set():
    if not QUERY_SET_PATH.exists():
        DEFAULT_OUT_DIR.mkdir(parents=True, exist_ok=True)
        with open(QUERY_SET_PATH, "w", encoding="utf-8") as f:
            json.dump({
                "task": "TASK-234",
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                "total_queries": sum(len(q) for q in STANDARD_QUERIES.values()),
                "namespaces": STANDARD_QUERIES
            }, f, indent=2, ensure_ascii=False)
        print(f"[QUERY SET] Disimpan ke {QUERY_SET_PATH}")
    else:
        print(f"[QUERY SET] Ditemukan di {QUERY_SET_PATH}")


def run_benchmark(ef_search: int = 40, top_k: int = 10, min_similarity: float = 0.5):
    db_params = load_env_db()
    with open(QUERY_SET_PATH, "r", encoding="utf-8") as f:
        query_set = json.load(f)["namespaces"]

    conn = psycopg.connect(**db_params)
    results_by_ns = {}
    overall_total = 0
    overall_zero_default = 0
    overall_zero_exact = 0
    all_recalls = []
    all_latencies_default = []

    print(f"\nMenjalankan Pengukuran (ef_search={ef_search}, top_k={top_k}, min_sim={min_similarity})...\n")

    for ns, queries in query_set.items():
        print(f"--- Namespace: {ns} ({len(queries)} queries) ---")
        ns_results = []
        zero_default = 0
        zero_exact = 0
        recalls = []
        latencies_default = []
        latencies_exact = []

        for q_idx, q_text in enumerate(queries, 1):
            emb = get_embedding(q_text)
            emb_str = "[" + ",".join(str(x) for x in emb) + "]"

            # 1. Jalur Exact Scan (Ground Truth)
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute("SET LOCAL enable_indexscan=off; SET LOCAL enable_bitmapscan=off; SET LOCAL enable_seqscan=on;")
                    t0 = time.perf_counter()
                    cur.execute("""
                    SELECT id, 1 - (embedding <=> %s::vector) AS sim
                    FROM knowledge_documents
                    WHERE namespace = %s
                      AND 1 - (embedding <=> %s::vector) >= %s
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s;
                    """, (emb_str, ns, emb_str, min_similarity, emb_str, top_k))
                    exact_rows = cur.fetchall()
                    t1 = time.perf_counter()
                    lat_exact = (t1 - t0) * 1000
                    latencies_exact.append(lat_exact)

            exact_ids = [r[0] for r in exact_rows]
            if len(exact_ids) == 0:
                zero_exact += 1

            # 2. Jalur Default / HNSW Terfilter (Consumer Pattern)
            with conn.transaction():
                with conn.cursor() as cur:
                    cur.execute("SET LOCAL enable_indexscan=on; SET LOCAL enable_bitmapscan=on;")
                    if ef_search is not None:
                        cur.execute(f"SET LOCAL hnsw.ef_search = {ef_search};")
                    t0 = time.perf_counter()
                    cur.execute("""
                    SELECT id, 1 - (embedding <=> %s::vector) AS sim
                    FROM knowledge_documents
                    WHERE namespace = %s
                      AND 1 - (embedding <=> %s::vector) >= %s
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s;
                    """, (emb_str, ns, emb_str, min_similarity, emb_str, top_k))
                    hnsw_rows = cur.fetchall()
                    t1 = time.perf_counter()
                    lat_default = (t1 - t0) * 1000
                    latencies_default.append(lat_default)

            hnsw_ids = [r[0] for r in hnsw_rows]
            if len(hnsw_ids) == 0:
                zero_default += 1

            # Hitung Recall@10 terhadap Exact Ground Truth
            if len(exact_ids) > 0:
                overlap = len(set(hnsw_ids) & set(exact_ids))
                recall = overlap / len(exact_ids)
            else:
                recall = 1.0 if len(hnsw_ids) == 0 else 0.0

            recalls.append(recall)

            ns_results.append({
                "query": q_text,
                "exact_count": len(exact_ids),
                "hnsw_count": len(hnsw_ids),
                "recall_at_k": round(recall, 4),
                "latency_exact_ms": round(lat_exact, 2),
                "latency_hnsw_ms": round(lat_default, 2),
                "exact_top1": exact_ids[0] if exact_ids else None,
                "hnsw_top1": hnsw_ids[0] if hnsw_ids else None
            })

            status_str = f"Recall={recall*100:5.1f}% | HNSW={len(hnsw_ids):2d}/{len(exact_ids):2d} | Lat={lat_default:5.2f}ms"
            if len(hnsw_ids) == 0 and len(exact_ids) > 0:
                status_str += " ⚠️ [ZERO RESULT]"
            print(f"  [{q_idx:02d}] {q_text[:40]:<40} : {status_str}")

        # Agregasi per namespace
        avg_recall = sum(recalls) / len(recalls) if recalls else 0.0
        latencies_default.sort()
        p95_lat = latencies_default[int(len(latencies_default) * 0.95)] if latencies_default else 0.0
        avg_lat = sum(latencies_default) / len(latencies_default) if latencies_default else 0.0

        results_by_ns[ns] = {
            "total_queries": len(queries),
            "zero_result_hnsw": zero_default,
            "zero_result_exact": zero_exact,
            "zero_result_rate_hnsw": round(zero_default / len(queries), 4),
            "avg_recall_at_10": round(avg_recall, 4),
            "latency_p95_ms": round(p95_lat, 2),
            "latency_avg_ms": round(avg_lat, 2),
            "queries_detail": ns_results
        }

        overall_total += len(queries)
        overall_zero_default += zero_default
        overall_zero_exact += zero_exact
        all_recalls.extend(recalls)
        all_latencies_default.extend(latencies_default)

    conn.close()

    all_latencies_default.sort()
    overall_p95 = all_latencies_default[int(len(all_latencies_default) * 0.95)] if all_latencies_default else 0.0
    overall_avg_lat = sum(all_latencies_default) / len(all_latencies_default) if all_latencies_default else 0.0
    overall_avg_recall = sum(all_recalls) / len(all_recalls) if all_recalls else 0.0

    summary = {
        "task": "TASK-234",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "config": {
            "ef_search": ef_search,
            "top_k": top_k
        },
        "overall": {
            "total_queries": overall_total,
            "zero_result_count_hnsw": overall_zero_default,
            "zero_result_count_exact": overall_zero_exact,
            "zero_result_rate_hnsw": round(overall_zero_default / overall_total, 4),
            "avg_recall_at_10": round(overall_avg_recall, 4),
            "latency_p95_ms": round(overall_p95, 2),
            "latency_avg_ms": round(overall_avg_lat, 2)
        },
        "per_namespace": results_by_ns
    }

    return summary


def main():
    parser = argparse.ArgumentParser(description="Benchmark HNSW vs Exact Scan pada pgvector.")
    parser.add_argument("--dry-run", action="store_true", help="Cek koneksi dan query set")
    parser.add_argument("--generate-queries", action="store_true", help="Buat query set jika belum ada")
    parser.add_argument("--measure", action="store_true", help="Jalankan pengukuran benchmark")
    parser.add_argument("--ef-search", type=int, default=40, help="Nilai hnsw.ef_search (default: 40)")
    parser.add_argument("--top-k", type=int, default=10, help="Jumlah top-k (default: 10)")
    parser.add_argument("--out", type=str, default="", help="Path file output JSON")

    args = parser.parse_args()

    ensure_query_set()

    if args.dry_run:
        print("[DRY-RUN] Verifikasi DB connection...")
        db_params = load_env_db()
        with psycopg.connect(**db_params) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT count(*) FROM knowledge_documents;")
                print(f"[DRY-RUN] Total knowledge_documents: {cur.fetchone()[0]}")
        print("[DRY-RUN] Verifikasi selesai.")
        return

    if args.measure:
        summary = run_benchmark(ef_search=args.ef_search, top_k=args.top_k)

        out_path = Path(args.out) if args.out else (DEFAULT_OUT_DIR / f"task-234_measure_ef{args.ef_search}.json")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)

        print("\n" + "=" * 70)
        print("HASIL BENCHMARK RETRIEVAL PGVECTOR")
        print("=" * 70)
        print(f"ef_search: {args.ef_search} | top_k: {args.top_k}")
        print(f"Total Queries: {summary['overall']['total_queries']}")
        print(f"Zero-Result Rate (HNSW): {summary['overall']['zero_result_rate_hnsw']*100:.2f}% ({summary['overall']['zero_result_count_hnsw']}/{summary['overall']['total_queries']})")
        print(f"Recall@10 vs Exact Scan: {summary['overall']['avg_recall_at_10']*100:.2f}%")
        print(f"Latency Avg: {summary['overall']['latency_avg_ms']:.2f} ms | p95: {summary['overall']['latency_p95_ms']:.2f} ms")
        print("-" * 70)
        for ns, ns_res in summary["per_namespace"].items():
            print(f"[{ns}] Zero-Rate: {ns_res['zero_result_rate_hnsw']*100:5.1f}% | Recall@10: {ns_res['avg_recall_at_10']*100:5.1f}% | p95 Lat: {ns_res['latency_p95_ms']:5.2f} ms")
        print("=" * 70)
        print(f"Laporan lengkap disimpan ke: {out_path}")


if __name__ == "__main__":
    main()
