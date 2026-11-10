#!/usr/bin/env python3
"""
workspace/nspk-registry/cli.py
Antarmuka Baris Perintah (CLI) Mandiri untuk NSPK Living Registry & Harvester Engine.

Contoh Penggunaan:
  python cli.py status
  python cli.py gap-audit
  python cli.py harvest A --max 5
  python cli.py query --keyword "pendidikan" --bidang A
  python cli.py ingest-baseline
"""

import sys
import argparse
import asyncio
from pathlib import Path

# Setup Path
REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(MODULE_ROOT))
sys.path.insert(0, str(REPO_ROOT / "core" / "mcp-unified"))

from nspk_core.harvester.harvest_service import NspkHarvestService
from connectors.evaluasi_uu23_enricher import EvaluasiUu23NspkEnricher
from connectors.korespondensi_enricher import fetch_nspk_inventory_from_db
from nspk_core.importer.baseline_importer import ingest_baseline
from nspk_core.extractor.legal_pdf_extractor import LegalPdfExtractor
import psycopg
import os
from dotenv import load_dotenv

def cmd_status(args):
    """Menampilkan ringkasan status basis data NSPK."""
    print("=" * 65)
    print("🏛️  STATUS BASIS DATA NSPK LIVING REGISTRY (UU 23/2014)")
    print("=" * 65)
    data = fetch_nspk_inventory_from_db(limit=5)
    print(f"📊 Total Regulasi Terindeks: {data['total']} dokumen")
    print("\n🔍 5 Regulasi Terbaru:")
    for idx, item in enumerate(data['data'], 1):
        pdf_tag = "📄 [PDF ADA]" if item.get("file_url") and item["file_url"].endswith(".pdf") else "🔗 [LINK]"
        print(f"  {idx}. [{item['bidang_kode']}] {item['judul_regulasi']} ({item['tahun']})")
        print(f"     Status: {item['status_keberlakuan']} | {pdf_tag}")

def cmd_gap_audit(args):
    """Melakukan audit kelengkapan regulasi NSPK pada 32 urusan konkuren."""
    print("=" * 75)
    print("⚖️  AUDIT GAP & VACUUM REGULASI NSPK 32 URUSAN PEMERINTAHAN KONKUREN")
    print("=" * 75)
    enricher = EvaluasiUu23NspkEnricher()
    gaps = enricher.audit_nspk_gap()

    vacuum_count = sum(1 for g in gaps if g['status_gap'] == 'RAWAN_VACUUM')
    parsial_count = sum(1 for g in gaps if g['status_gap'] == 'PARSIAL')
    lengkap_count = sum(1 for g in gaps if g['status_gap'] == 'LENGKAP')

    print(f"{'Kode':<6} | {'Nama Urusan Pemerintahan':<42} | {'Regulasi':<8} | {'Status Gap'}")
    print("-" * 75)
    for g in gaps:
        badge = "🟢 LENGKAP" if g['status_gap'] == 'LENGKAP' else ("🟡 PARSIAL" if g['status_gap'] == 'PARSIAL' else "🔴 RAWAN VACUUM")
        print(f"[{g['kode']:<4}] | {g['nama_bidang'][:40]:<42} | {g['total_regulasi']:<8} | {badge}")

    print("-" * 75)
    print(f"Ringkasan: 🟢 Lengkap: {lengkap_count} | 🟡 Parsial: {parsial_count} | 🔴 Rawan Vacuum: {vacuum_count}")

def cmd_harvest(args):
    """Memanen regulasi baru untuk suatu bidang via Lightpanda."""
    bidang = args.bidang.upper()
    max_items = args.max
    print(f"🚀 Memulai pemanenan regulasi Bidang [{bidang}] via Lightpanda Harvester...")
    res = asyncio.run(NspkHarvestService.harvest_bidang(bidang, max_items=max_items))
    if res.get("success"):
        print(f"✅ Sukses! {res['total_saved']} regulasi tersimpan/terbarui untuk {res['nama_bidang']}.")
        for item in res.get("items", []):
            print(f"   - {item['jenis']} {item['nomor']}/{item['tahun']}: {item['judul']}")
            if item.get("url_pdf"):
                print(f"     PDF: {item['url_pdf']}")
    else:
        print(f"❌ Gagal: {res.get('error')}")

def cmd_query(args):
    """Mencari regulasi dalam basis data."""
    res = fetch_nspk_inventory_from_db(
        bidang=args.bidang, search=args.keyword, limit=args.limit
    )
    print(f"Ditemukan {res['total']} regulasi cocok:")
    for idx, item in enumerate(res['data'], 1):
        print(f"{idx}. [{item['bidang_kode']}] {item['judul_regulasi']}")
        print(f"   Instansi: {item['instansi']} | Status: {item['status_keberlakuan']}")
        if item.get("file_url"):
            print(f"   File: {item['file_url']}")

def cmd_ingest_baseline(args):
    """Mengimpor ulang data baseline JSON."""
    ingest_baseline()

def cmd_extract_pdf(args):
    """Mengunduh dan mengekstrak isi PDF suatu regulasi ke pasal-pasal & lampiran."""
    regulasi_id = args.id
    print(f"📥 Memproses ekstraksi PDF untuk Regulasi ID: {regulasi_id}...")
    res = LegalPdfExtractor.process_pdf(regulasi_id)
    if res.get("success"):
        print("=" * 65)
        print("✅ EKSTRAKSI PDF HUKUM BERHASIL!")
        print("=" * 65)
        print(f"📄 Total Halaman    : {res['total_pages']} halaman")
        print(f"📜 Klausul Terekstrak : {res['total_klausul']} klausul (Konsiderans & Batang Tubuh)")
        print(f"📊 Tabel Lampiran   : {res['total_tabel']} matriks tabel SPM")
        if res.get("contoh_klausul"):
            print("\n🔍 Cuplikan Klausul:")
            for idx, c in enumerate(res["contoh_klausul"][:3], 1):
                print(f"  {idx}. [{c['bagian_tipe']} - {c['klasifikasi_nspk']} ({c['entitas_kewenangan']})]")
                print(f"     {c['teks_klausul'][:180]}...")
    else:
        print(f"❌ Gagal ekstraksi: {res.get('error')}")

def cmd_extract_all(args):
    """Mengekstrak seluruh regulasi yang memiliki URL PDF."""
    load_dotenv(REPO_ROOT / "config" / "env" / ".env.core")
    load_dotenv(REPO_ROOT / ".env")
    db_pass = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")
    with psycopg.connect(host="localhost", port=5433, dbname="mcp_knowledge", user="mcp_user", password=db_pass) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id, nomor, tahun, judul FROM nspk_regulasi_master WHERE url_pdf IS NOT NULL ORDER BY id DESC LIMIT %s;", (args.limit,))
            rows = cur.fetchall()

    print(f"🚀 Memulai ekstraksi massal {len(rows)} regulasi ber-PDF...")
    for idx, (reg_id, nomor, tahun, judul) in enumerate(rows, 1):
        print(f"\n[{idx}/{len(rows)}] ID {reg_id}: {judul[:60]} ({nomor}/{tahun})")
        res = LegalPdfExtractor.process_pdf(reg_id)
        if res.get("success"):
            print(f"    ✅ Halaman: {res['total_pages']} | Klausul: {res['total_klausul']} | Tabel: {res['total_tabel']}")
        else:
            print(f"    ⚠️ {res.get('error')}")

def cmd_query_pasal(args):
    """Mencari klausul pasal spesifik berdasarkan kata kunci dan kewenangan."""
    load_dotenv(REPO_ROOT / "config" / "env" / ".env.core")
    load_dotenv(REPO_ROOT / ".env")
    db_pass = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")
    with psycopg.connect(host="localhost", port=5433, dbname="mcp_knowledge", user="mcp_user", password=db_pass) as conn:
        with conn.cursor() as cur:
            query = """
                SELECT k.id, r.nomor, r.tahun, r.judul, k.bagian_tipe, k.nomor_pasal,
                       k.nomor_ayat, k.klasifikasi_nspk, k.entitas_kewenangan, k.teks_klausul
                FROM nspk_klausul_pasal k
                JOIN nspk_regulasi_master r ON k.regulasi_id = r.id
                WHERE 1=1
            """
            params = []
            if args.keyword:
                query += " AND (k.tsv_search @@ plainto_tsquery('indonesian', %s) OR k.teks_klausul ILIKE %s)"
                params.extend([args.keyword, f"%{args.keyword}%"])
            if args.kewenangan:
                query += " AND k.entitas_kewenangan = %s"
                params.append(args.kewenangan.upper())
            if args.regulasi_id:
                query += " AND k.regulasi_id = %s"
                params.append(args.regulasi_id)

            query += " ORDER BY k.nomor_pasal ASC LIMIT %s;"
            params.append(args.limit)

            cur.execute(query, params)
            rows = cur.fetchall()

    print(f"🔍 Ditemukan {len(rows)} klausul pasal cocok:")
    for idx, r in enumerate(rows, 1):
        print(f"\n[{idx}] {r[3]} ({r[1]}/{r[2]})")
        print(f"    Tipe: {r[4]} | Kategori: {r[7]} | Kewenangan: {r[8]}")
        print(f"    Isi: {r[9]}")

def main():
    parser = argparse.ArgumentParser(description="NSPK Living Registry & Harvester CLI")
    subparsers = parser.add_subparsers(dest="command", help="Perintah yang tersedia")

    # Status
    subparsers.add_parser("status", help="Menampilkan ringkasan status basis data NSPK")

    # Gap Audit
    subparsers.add_parser("gap-audit", help="Audit kelengkapan regulasi pada 32 urusan")

    # Harvest
    harvest_p = subparsers.add_parser("harvest", help="Memanen regulasi via Lightpanda")
    harvest_p.add_argument("bidang", help="Kode bidang (A s.d. FF)")
    harvest_p.add_argument("--max", type=int, default=5, help="Jumlah maksimal regulasi diambil")

    # Query
    query_p = subparsers.add_parser("query", help="Mencari regulasi di database")
    query_p.add_argument("--keyword", default=None, help="Kata kunci pencarian")
    query_p.add_argument("--bidang", default=None, help="Kode bidang (misal: A)")
    query_p.add_argument("--limit", type=int, default=10, help="Batas hasil ditampilkan")

    # Ingest baseline
    subparsers.add_parser("ingest-baseline", help="Impor data awal dari JSON eksisting")

    # Extract PDF
    ext_p = subparsers.add_parser("extract-pdf", help="Ekstraksi PDF hukum ke pasal & lampiran")
    ext_p.add_argument("id", type=int, help="ID regulasi dari database")

    # Extract All PDFs
    ext_all_p = subparsers.add_parser("extract-all", help="Ekstraksi massal seluruh PDF yang tersedia")
    ext_all_p.add_argument("--limit", type=int, default=10, help="Jumlah maksimal regulasi yang diproses")

    # Query Pasal
    qp_p = subparsers.add_parser("query-pasal", help="Pencarian pasal spesifik berdasarkan kata kunci")
    qp_p.add_argument("--keyword", default=None, help="Kata kunci pencarian klausul")
    qp_p.add_argument("--kewenangan", default=None, help="Filter kewenangan: PUSAT, PROVINSI, KABUPATEN_KOTA, BERSAMA")
    qp_p.add_argument("--regulasi-id", type=int, default=None, help="Filter ke regulasi tertentu")
    qp_p.add_argument("--limit", type=int, default=5, help="Batas hasil ditampilkan")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(0)

    if args.command == "status":
        cmd_status(args)
    elif args.command == "gap-audit":
        cmd_gap_audit(args)
    elif args.command == "harvest":
        cmd_harvest(args)
    elif args.command == "query":
        cmd_query(args)
    elif args.command == "ingest-baseline":
        cmd_ingest_baseline(args)
    elif args.command == "extract-pdf":
        cmd_extract_pdf(args)
    elif args.command == "extract-all":
        cmd_extract_all(args)
    elif args.command == "query-pasal":
        cmd_query_pasal(args)

if __name__ == "__main__":
    main()
