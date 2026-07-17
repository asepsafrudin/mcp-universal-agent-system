#!/usr/bin/env python3
"""
Enhanced PUU Posisi Analysis - Versi 3.0 (Database-Centric)
Fitur baru:
- Mengambil data langsung dari tabel database korespondensi_raw_pool
- Delay calculation (masuk -> PUU) berbasis datetime.date
- Robust date parsing & sorting
- CSV export
- Summary stats JSON
- CLI options
"""

import os
import sys
import json
import re
import csv
import argparse
from datetime import datetime, date
from collections import Counter
from typing import Dict, List, Any

# ── 1. Redirect stdout to stderr defensively during imports ──────
_orig_stdout = sys.stdout
sys.stdout = sys.stderr

# ── 2. Dynamic Path Resolution & Secrets Import ────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, os.path.join(PROJECT_ROOT, 'core', 'mcp-unified'))

STORAGE_DIR = os.path.join(PROJECT_ROOT, "storage")
OUTPUT_FILTERED = os.path.join(STORAGE_DIR, "admin_data/korespondensi/puu_posisi_filtered.json")
OUTPUT_SUMMARY = os.path.join(STORAGE_DIR, "admin_data/korespondensi/puu_analysis_summary.json")
OUTPUT_CSV = os.path.join(STORAGE_DIR, "admin_data/korespondensi/puu_posisi_analysis.csv")

try:
    from core.secrets import load_runtime_secrets
    load_runtime_secrets()
    import psycopg
    import pandas as pd  # Untuk CSV handling & stats
finally:
    # Restore stdout
    sys.stdout = _orig_stdout

def get_db_url() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        return f"postgresql://mcp_user:{os.getenv('PG_PASSWORD') or os.getenv('POSTGRES_PASSWORD')}@localhost:5433/mcp_knowledge"
    return url

def parse_indonesian_date(date_str: str, base_year: int = 2026) -> datetime:
***REMOVED***Parse Indonesian date format with fallback to base_year"""
    if not date_str:
        return datetime(1900, 1, 1)
    
    try:
        val = str(date_str).strip().upper()
        months_map = {
            'JAN':1, 'FEB':2, 'MAR':3, 'APR':4, 'MEI':5, 'JUN':6, 'JUL':7, 'AGU':8,
            'SEP':9, 'OKT':10, 'NOV':11, 'DES':12, 'JANUARI':1, 'FEBRUARI':2, 'MARET':3,
            'APRIL':4, 'JUNI':6, 'JULI':7, 'AGUSTUS':8, 'SEPTEMBER':9, 'OKTOBER':10,
            'NOVEMBER':11, 'DESEMBER':12
        }
        
        for mon_name, mon_num in months_map.items():
            val = val.replace(mon_name, str(mon_num))
        
        # Clean to dd/mm or mm/dd
        clean = re.sub(r'[^\d/]', '/', val)
        clean = re.sub(r'/+', '/', clean).strip('/')
        
        # Try common formats
        for fmt in ("%d/%m/%Y", "%d/%m/%y", "%m/%d/%Y", "%d/%m", "%m/%d"):
    ***REMOVED***
                dt = datetime.strptime(clean, fmt)
                if dt.year == 1900:  # No year
                    dt = dt.replace(year=base_year)
                return dt
            except ValueError:
                continue
                
    except Exception:
        pass
    
    return datetime(1900, 1, 1)

def extract_puu_info(pos_str: str) -> Dict[str, Any]:
***REMOVED***Enhanced PUU extraction: all dates after PUU, latest date, full context"""
    if not pos_str:
        return {
            'puu_codes': [],
            'all_dates': [],
            'latest_puu_date_str': None,
            'latest_puu_date': datetime(1900, 1, 1),
            'puu_count': 0,
            'posisi_raw': ""
        }
        
    pos_upper = pos_str.upper()
    puu_matches = re.finditer(r'PUU\s*[^\d]*(\d{1,2}/\d{1,2})', pos_upper)
    puu_dates = [match.group(1) for match in puu_matches]
    all_dates = re.findall(r'(\d{1,2}/\d{1,2})', pos_str)
    
    latest_puu_date_str = puu_dates[-1] if puu_dates else None
    latest_puu_dt = parse_indonesian_date(latest_puu_date_str) if latest_puu_date_str else datetime(1900, 1, 1)
    
    return {
        'puu_codes': puu_dates,
        'all_dates': all_dates[:5],
        'latest_puu_date_str': latest_puu_date_str,
        'latest_puu_date': latest_puu_dt,
        'puu_count': len(puu_dates),
        'posisi_raw': pos_str.strip()
    }

def analyze_delays(puu_data: List[Dict]) -> Dict[str, Any]:
***REMOVED***Calculate processing delays and stats"""
    delays = []
    
    for row in puu_data:
        # row['tanggal_parsed'] is date object or None
        masuk_dt = row['tanggal_parsed']
        puu_dt = row['puu_info']['latest_puu_date']
        
        # Convert date to datetime if necessary
        if isinstance(masuk_dt, date) and not isinstance(masuk_dt, datetime):
            masuk_dt = datetime.combine(masuk_dt, datetime.min.time())
            
        if masuk_dt and masuk_dt > datetime(2025, 1, 1) and puu_dt > datetime(2025, 1, 1):
            delay = (puu_dt - masuk_dt).days
            delays.append(delay)
    
    if not delays:
        return {'avg_delay_days': 0, 'max_delay_days': 0, 'min_delay_days': 0, 'total_valid_rows': 0}
    
    return {
        'avg_delay_days': round(sum(delays) / len(delays), 1),
        'max_delay_days': max(delays),
        'min_delay_days': min(delays),
        'total_valid_rows': len(delays),
        'delays': delays
    }

def main(args):
    print("🚀 ENHANCED PUU POSISI ANALYSIS v3.0 (Database-Centric)")
    print("=" * 60)
    
    db_url = get_db_url()
    print("📂 Fetching data from database table 'korespondensi_raw_pool'...")
    
    try:
        with psycopg.connect(db_url) as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT unique_id, no_agenda, tanggal, nomor_nd, dari, hal, posisi, disposisi
                    FROM korespondensi_raw_pool
                    WHERE posisi ILIKE '%PUU%'
            ***REMOVED***)
                db_rows = cur.fetchall()
    except Exception as e:
        print(f"❌ Database error: {e}")
        sys.exit(1)
        
    # Process rows
    puu_rows = []
    for row in db_rows:
        unique_id, no_agenda, tanggal_val, nomor_nd, dari, hal, posisi_raw, disposisi = row
        pos_raw_str = posisi_raw or ""
        
        # Parse date
        masuk_dt = datetime.combine(tanggal_val, datetime.min.time()) if tanggal_val else datetime(1900, 1, 1)
        puu_info = extract_puu_info(pos_raw_str)
        
        puu_rows.append({
            'unique_id': unique_id,
            'no_agenda': no_agenda or '',
            'tanggal': tanggal_val.strftime("%d/%m") if tanggal_val else '',
            'tanggal_parsed': tanggal_val, # Keep date object
            'nomor_nd': nomor_nd or '',
            'dari': dari or '',
            'hal': hal or '',
            'posisi_raw': pos_raw_str,
            'disposisi': disposisi or '',
            'puu_info': puu_info
        })
        
    # Sort by latest PUU date DESC
    puu_rows.sort(key=lambda x: x['puu_info']['latest_puu_date'], reverse=True)
    
    print(f"✅ Loaded {len(puu_rows)} PUU rows from database.")
    
    # Analysis
    delay_stats = analyze_delays(puu_rows)
    dari_counter = Counter([r['dari'] for r in puu_rows])
    
    print("\n📊 SUMMARY STATS:")
    print(f"   Total PUU: {len(puu_rows)}")
    print(f"   Avg Delay: {delay_stats['avg_delay_days']} hari")
    print(f"   Max Delay: {delay_stats['max_delay_days']} hari")
    print(f"   Top DARI: {dari_counter.most_common(3)}")
    
    # Save filtered
    # Convert datetime & date to str for JSON serialization
    serializable_rows = []
    for row in puu_rows:
        serial_row = row.copy()
        if serial_row['tanggal_parsed'] and serial_row['tanggal_parsed'] != date(1900, 1, 1):
            serial_row['tanggal_parsed'] = serial_row['tanggal_parsed'].isoformat()
        else:
            serial_row['tanggal_parsed'] = None
            
        # Serialize puu_info latest_puu_date too
        puu_info = serial_row['puu_info'].copy()
        puu_dt = puu_info['latest_puu_date']
        if puu_dt and puu_dt != datetime(1900,1,1):
            puu_info['latest_puu_date'] = puu_dt.isoformat()
        else:
            puu_info['latest_puu_date'] = None
        serial_row['puu_info'] = puu_info
            
        serializable_rows.append(serial_row)
        
    output_data = {
        "metadata": {
            "total_puu_rows": len(puu_rows),
            "avg_delay_days": delay_stats['avg_delay_days'],
            "max_delay_days": delay_stats['max_delay_days'],
            "filter": "posisi ILIKE '%PUU%'",
            "created": datetime.now().isoformat(),
            "sorted_by": "latest_puu_date DESC"
        },
        "puu_posisi_data": serializable_rows
    }
    
    # Ensure parent directory exists
    os.makedirs(os.path.dirname(OUTPUT_FILTERED), exist_ok=True)
    
    with open(OUTPUT_FILTERED, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)
    print(f"\n💾 {OUTPUT_FILTERED} updated")
    
    # Save summary
    summary = {
        "timestamp": str(datetime.now()),
        "total_puu": len(puu_rows),
        "delay_stats": delay_stats,
        "top_dari": dari_counter.most_common(5),
        "top_hal_keywords": Counter(' '.join([r['hal'] for r in puu_rows]).lower().split()).most_common(5)
    }
    with open(OUTPUT_SUMMARY, 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    print(f"💾 {OUTPUT_SUMMARY} generated")
    
    # CSV Export
    if args.csv:
        # Prepare df
        df_rows = []
        for r in puu_rows:
            flat_row = r.copy()
            # Flatten puu_info attributes to make csv cleaner
            flat_row['latest_puu_date_str'] = r['puu_info']['latest_puu_date_str']
            flat_row['puu_count'] = r['puu_info']['puu_count']
            if 'puu_info' in flat_row:
                del flat_row['puu_info']
            # Convert date
            if isinstance(flat_row['tanggal_parsed'], date):
                flat_row['tanggal_parsed'] = flat_row['tanggal_parsed'].isoformat()
            df_rows.append(flat_row)
            
        df = pd.DataFrame(df_rows)
        df.to_csv(OUTPUT_CSV, index=False, encoding='utf-8')
        print(f"📊 {OUTPUT_CSV} exported ({len(puu_rows)} rows)")
        
    # Print top samples
    print("\n🏆 TOP 5 TERBARU (by PUU date):")
    for i, row in enumerate(puu_rows[:5], 1):
        masuk_dt = row['tanggal_parsed']
        if isinstance(masuk_dt, date) and not isinstance(masuk_dt, datetime):
            masuk_dt = datetime.combine(masuk_dt, datetime.min.time())
            
        delay_days = (row['puu_info']['latest_puu_date'] - masuk_dt).days if masuk_dt != datetime(1900,1,1) and row['puu_info']['latest_puu_date'] != datetime(1900,1,1) else 0
        
        print(f"{i}. ID: {row['unique_id']}")
        print(f"   📅 Masuk: {row['tanggal']} → PUU: {row['puu_info']['latest_puu_date_str']}")
        print(f"   ⏱️  Delay: {delay_days} hari")
        print(f"   👤 {row['dari'][:30]}...")
        print(f"   📄 {row['hal'][:60]}...")
        print()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Enhanced PUU Analysis")
    parser.add_argument('--csv', action='store_true', help='Export CSV')
    parser.add_argument('--enhanced', action='store_true', help='Run full analysis (default)')
    args = parser.parse_args()
    
    main(args)
