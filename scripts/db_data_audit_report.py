#!/usr/bin/env python3
"""
MCP Data Integrity Audit Report
================================
Melakukan audit mendalam terhadap konsistensi data di korespondensi_raw_pool.
Menghasilkan laporan teknis untuk direview oleh admin data sumber.

Jalankan: python3 scripts/db_data_audit_report.py
"""

import os
import sys
import psycopg
from datetime import datetime

# ── 1. Redirect stdout to stderr defensively during imports ──────
_orig_stdout = sys.stdout
sys.stdout = sys.stderr

# ── 2. Dynamic Path Resolution ─────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'core', 'mcp-unified'))

try:
    from core.secrets import load_runtime_secrets
    load_runtime_secrets()
finally:
    # Restore stdout
    sys.stdout = _orig_stdout

# Import visual elements from Rich after restoring stdout
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

console = Console()

def get_db_url():
    url = os.getenv("DATABASE_URL")
    if not url:
        # Fallback to default
        return f"postgresql://mcp_user:{os.getenv('PG_PASSWORD') or os.getenv('POSTGRES_PASSWORD')}@localhost:5433/mcp_knowledge"
    return url

def run_audit():
    db_url = get_db_url()
    
    with psycopg.connect(db_url) as conn:
        with conn.cursor() as cur:
            
            # --- 1. RINGKASAN POPULASI ---
            console.print(Panel("[bold cyan]1. RINGKASAN POPULASI DATA (SNAPSHOT)[/bold cyan]"))
            summary_table = Table(show_header=True, header_style="bold magenta")
            summary_table.add_column("Tabel Database", style="dim")
            summary_table.add_column("Jumlah Baris", justify="right")
            summary_table.add_column("Keterangan")
            
            cur.execute("""
                SELECT 'raw_pool', count(*) FROM korespondensi_raw_pool
                UNION ALL SELECT 'internal_puu', count(*) FROM surat_masuk_puu_internal
                UNION ALL SELECT 'bangda_ula', count(*) FROM surat_dari_luar_bangda
                UNION ALL SELECT 'unified_ai', count(*) FROM mcp_korespondensi_unified
        ***REMOVED***)
            for row in cur.fetchall():
                note = {
                    "raw_pool": "Staging Mentah (All Units)",
                    "internal_puu": "Data Terfilter & Enriched (PUU)",
                    "bangda_ula": "Dedicated Bangda Source",
                    "unified_ai": "Hasil Integrasi OCR & AI"
                }.get(row[0], "")
                summary_table.add_row(row[0], str(row[1]), note)
            console.print(summary_table)

            # --- 2. TEMUAN: DATA SAMPAH (GARBAGE IN) ---
            console.print(Panel("[bold red]2. TEMUAN: DATA TIDAK VALID (GARBAGE IN)[/bold red]"))
            garbage_table = Table(show_header=True, header_style="bold red")
            garbage_table.add_column("Unit Sumber")
            garbage_table.add_column("Nomor ND/Surat")
            garbage_table.add_column("Perihal")
            
            cur.execute("""
                SELECT owner_unit, nomor_nd, hal 
                FROM korespondensi_raw_pool 
                WHERE length(nomor_nd) < 5 AND nomor_nd != '-' 
                   OR nomor_nd ~* '^[a-z]+$'
                LIMIT 5
        ***REMOVED***)
            for row in cur.fetchall():
                garbage_table.add_row(row[0], row[1], str(row[2])[:50] + "...")
            console.print(garbage_table)

            # --- 3. TEMUAN: DUPLIKASI VERTIKAL (TEMPORAL LOG) ---
            console.print(Panel("[bold yellow]3. TEMUAN: DUPLIKASI VERTIKAL (SNAPSHOT PERUBAHAN STATE)[/bold yellow]"))
            console.print("Pola di bawah menunjukkan satu nomor surat yang memiliki banyak baris karena update status.")
            
            cur.execute("""
                WITH top_dups AS (
                    SELECT nomor_nd FROM korespondensi_raw_pool 
                    WHERE nomor_nd != '-' 
                    GROUP BY nomor_nd HAVING count(*) > 1 LIMIT 3
                )
                SELECT nomor_nd, posisi, ingested_at 
                FROM korespondensi_raw_pool 
                WHERE nomor_nd IN (SELECT nomor_nd FROM top_dups)
                ORDER BY nomor_nd, ingested_at DESC
        ***REMOVED***)
            
            dup_table = Table(show_header=True, header_style="bold yellow")
            dup_table.add_column("Nomor ND")
            dup_table.add_column("Posisi / State Flow")
            dup_table.add_column("Timestamp Ingest")
            
            for row in cur.fetchall():
                dup_table.add_row(row[0], row[1], row[2].strftime("%Y-%m-%d %H:%M"))
            console.print(dup_table)

            # --- 4. TEMUAN: POSISI CHAOS (FORMATTING) ---
            console.print(Panel("[bold blue]4. TEMUAN: INKONSISTENSI FORMAT POSISI (OVERLOADED FIELD)[/bold blue]"))
            pos_table = Table(show_header=True, header_style="bold blue")
            pos_table.add_column("Format Terdeteksi")
            pos_table.add_column("Contoh Baris")
            
            cur.execute("""
                (SELECT 'Campuran Unit & Tgl' as fmt, posisi FROM korespondensi_raw_pool WHERE posisi ~ '[0-9]+/[0-9]+' LIMIT 2)
                UNION ALL 
                (SELECT 'Hanya Lokasi', posisi FROM korespondensi_raw_pool WHERE posisi !~ '[0-9]' AND length(posisi) > 2 LIMIT 2)
                UNION ALL 
                (SELECT 'Hanya Tanggal', posisi FROM korespondensi_raw_pool WHERE posisi ~ '^[0-9./-]+$' LIMIT 2)
        ***REMOVED***)
            for row in cur.fetchall():
                pos_table.add_row(row[0], row[1])
            console.print(pos_table)

            # --- 5. TEMUAN: FLOW GAP (RAW -> INTERNAL) ---
            console.print(Panel("[bold green]5. TEMUAN: SYNC FLOW GAP (PUU DATA TERTINGGAL)[/bold green]"))
            gap_table = Table(show_header=True, header_style="bold green")
            gap_table.add_column("Unique ID")
            gap_table.add_column("Nomor ND")
            gap_table.add_column("Status Flow")
            
            cur.execute("""
                SELECT rp.unique_id, rp.nomor_nd, rp.owner_unit
                FROM korespondensi_raw_pool rp
                LEFT JOIN surat_masuk_puu_internal sp ON rp.nomor_nd = sp.nomor_nd
                LEFT JOIN surat_keluar_puu sk ON rp.nomor_nd = sk.nomor_nd
                WHERE (rp.posisi ILIKE '%PUU%' OR rp.dari ILIKE '%PUU%' OR rp.nomor_nd ILIKE '%/PUU%')
                  AND sp.id IS NULL
                  AND sk.id IS NULL
                  AND rp.ingested_at > NOW() - INTERVAL '60 days'
                LIMIT 5
        ***REMOVED***)
            for row in cur.fetchall():
                gap_table.add_row(row[0], row[1], "[red]Tertahan di Raw Pool[/red]")
            
            if gap_table.row_count == 0:
                console.print("✅ Semua data berlabel PUU telah mengalir ke tabel Internal.")
            else:
                console.print(gap_table)

if __name__ == "__main__":
    console.print("\n[bold]AUDIT INTEGRITAS DATABASE MCP KORESPONDENSI[/bold]", justify="center")
    console.print("Laporan untuk Admin Sumber Data - Tanggal: " + datetime.now().strftime("%Y-%m-%d %H:%M") + "\n")
    run_audit()
    console.print("\n[italic yellow]Catatan: Silakan verifikasi temuan di atas dengan Spreadsheet sumber masing-masing.[/italic yellow]\n")
