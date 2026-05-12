#!/usr/bin/env python3
"""
ETL Dedicated: MASTER_BANGDA (ULA)
===================================
Memisahkan proses sinkronisasi MASTER_BANGDA dari ETL umum.
Mengisi tabel `surat_dari_luar_bangda` dengan pemetaan kolom yang sesuai.

Spreadsheet: 1N6K0mXrGU1aWaUAOB0O97n7LdpooKBI27hu3KqqOAYA
Sheet: 'Surat Masuk'
"""
import os
import sys
import json
import logging
from datetime import datetime, date
from typing import Any, Dict, List, Optional

import psycopg

# Add mcp-unified to path
PROJECT_ROOT = "/home/aseps/MCP/mcp-unified"
sys.path.insert(0, PROJECT_ROOT)

from core.secrets import load_runtime_secrets
from integrations.google_workspace.client import get_google_client

load_runtime_secrets()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("etl_bangda_ula")

SPREADSHEET_ID = "1N6K0mXrGU1aWaUAOB0O97n7LdpooKBI27hu3KqqOAYA"
SHEET_NAME = "Surat Masuk"

BULAN_MAP = {
    "JANUARI": 1, "FEBRUARI": 2, "MARET": 3, "APRIL": 4, "MEI": 5, "JUNI": 6,
    "JULI": 7, "AGUSTUS": 8, "SEPTEMBER": 9, "OKTOBER": 10, "NOVEMBER": 11, "DESEMBER": 12,
}

def parse_date(val: Any) -> Optional[date]:
    if not val: return None
    if isinstance(val, (date, datetime)):
        return val.date() if isinstance(val, datetime) else val
    
    s = str(val).strip()
    if not s or s.lower() == "null": return None
    
    # Clean time if any
    s = s.split(' ')[0]
    
    # Handle Indon month
    up = s.upper()
    for m_name, m_num in BULAN_MAP.items():
        if m_name in up:
            up = up.replace(m_name, str(m_num))
            break
            
    import re
    clean = re.sub(r"[^0-9]", "/", up)
    clean = re.sub(r"/+", "/", clean).strip("/")
    
    for fmt in ("%d/%m/%Y", "%d/%m/%y", "%Y/%m/%d"):
***REMOVED***
            dt = datetime.strptime(clean, fmt)
            if dt.year < 100: dt = dt.replace(year=dt.year + 2000)
            return dt.date()
        except ValueError:
            continue
    return None

def run_etl():
    dsn = os.getenv("DATABASE_URL")
    if not dsn:
        raise RuntimeError(" ***REMOVED_DB_URL***belum diset")

    log.info("Fetching data from Spreadsheet %s, Sheet %s", SPREADSHEET_ID, SHEET_NAME)
    try:
        client = get_google_client()
        svc = client.sheets
        result = svc.spreadsheets().values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=f"'{SHEET_NAME}'!A1:Z1000"
        ).execute()
        values = result.get("values", [])
    except Exception as e:
        log.error("Gagal fetch data: %s", e)
        return

    if len(values) <= 1:
        log.warning("Data kosong")
        return

    header = values[0]
    rows = values[1:]
    
    # Map header to indices
    # Expected: ['Column 1', 'Surat Dari', 'Nomor Surat', 'Tgl Surat Masuk', 'Tgl Diterima ULA', 'Perihal', 'Arahan Menteri', 'Arahan Sekjen', 'Agenda ULA', 'Status Mailmerge']
    idx_map = {h.strip().upper(): i for i, h in enumerate(header)}
    
    def get_val(row, key):
        idx = idx_map.get(key, -1)
        if idx < 0 or idx >= len(row): return ""
        return str(row[idx]).strip()

    stats = {"total": 0, "upserted": 0, "skipped": 0}
    
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            for row_num, row in enumerate(rows, start=2):
                agenda_ula = get_val(row, "AGENDA ULA")
                nomor_surat = get_val(row, "NOMOR SURAT")
                
                if not agenda_ula and not nomor_surat:
                    stats["skipped"] += 1
                    continue
                
                # Make unique ID: ULA_{Agenda}
                unique_id = f"ULA_{agenda_ula}" if agenda_ula else f"ULA_NOAGENDA_{hash(nomor_surat)}"
                
                tgl_surat = parse_date(get_val(row, "TGL SURAT MASUK"))
                tgl_diterima = parse_date(get_val(row, "TGL DITERIMA ULA"))
                
                surat_dari = get_val(row, "SURAT DARI")
                perihal = get_val(row, "PERIHAL")
                arahan_menteri = get_val(row, "ARAHAN MENTERI")
                arahan_sekjen = get_val(row, "ARAHAN SEKJEN")
                status_mailmerge = get_val(row, "STATUS MAILMERGE")
                
                # Merge arahan
                arahan = "; ".join(filter(None, [arahan_menteri, arahan_sekjen]))

                cur.execute("""
                    INSERT INTO surat_dari_luar_bangda (
                        unique_id, surat_dari, nomor_surat, tgl_surat, tgl_diterima_ula,
                        perihal, arahan_menteri, arahan_sekjen, arahan, agenda_ula, status_mailmerge,
                        source_sheet, source_row, updated_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                    ON CONFLICT (unique_id) DO UPDATE SET
                        surat_dari = EXCLUDED.surat_dari,
                        nomor_surat = EXCLUDED.nomor_surat,
                        tgl_surat = EXCLUDED.tgl_surat,
                        tgl_diterima_ula = EXCLUDED.tgl_diterima_ula,
                        perihal = EXCLUDED.perihal,
                        arahan_menteri = EXCLUDED.arahan_menteri,
                        arahan_sekjen = EXCLUDED.arahan_sekjen,
                        arahan = EXCLUDED.arahan,
                        agenda_ula = EXCLUDED.agenda_ula,
                        status_mailmerge = EXCLUDED.status_mailmerge,
                        source_row = EXCLUDED.source_row,
                        updated_at = NOW()
            ***REMOVED***, (
                    unique_id, surat_dari, nomor_surat, tgl_surat, tgl_diterima,
                    perihal, arahan_menteri, arahan_sekjen, arahan, agenda_ula, status_mailmerge,
                    SHEET_NAME, row_num
                ))
                stats["upserted"] += 1
                stats["total"] += 1

        conn.commit()
        
        # Disable original source in config to prevent double processing in general ETL
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE korespondensi_source_config 
                SET is_active = FALSE, notes = 'Deactivated - Moved to dedicated ULA ETL'
                WHERE spreadsheet_id = %s AND sheet_name = %s
        ***REMOVED***, (SPREADSHEET_ID, SHEET_NAME))
            if cur.rowcount > 0:
                log.info("Disabled MASTER_BANGDA_2026 in general korespondensi_source_config")
        conn.commit()

    log.info("ETL Selesai: total=%d, upserted=%d, skipped=%d", stats["total"], stats["upserted"], stats["skipped"])
    print(json.dumps(stats))

if __name__ == "__main__":
    run_etl()
