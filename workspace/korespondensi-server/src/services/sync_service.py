import os
import subprocess
import logging
from ..database import get_db_connection, execute_query
from ..logging_config import setup_logging
from .posisi_mapping import build_posisi_timeline_view, determine_refined_status
from .personnel import get_unit_mapping

import sys
import re
from datetime import datetime, date

_DARI_FALLBACK = {
    "BU": "Bagian Umum", "UM": "Bagian Umum", "TU": "Tata Usaha",
    "KEU": "Bagian Keuangan", "PRC": "Bagian Perencanaan",
}

def map_dari_full(dari_code: str) -> str:
    """Helper to map DARI code to full name."""
    if not dari_code: return ""
    norm = re.sub(r'[\s\.]+', ' ', dari_code.strip().upper()).strip()
    # Handle combined strings like "KEU - SEKRETARIAT"
    parts = norm.split('-')
    core_code = parts[0].strip()
    source_sheet = parts[1].strip() if len(parts) > 1 else ""
    
    full_name = get_unit_mapping().get(core_code)
    if not full_name:
        full_name = _DARI_FALLBACK.get(core_code, core_code)
    return f"{full_name} - {source_sheet}" if source_sheet else full_name

logger = setup_logging("sync_service")

# Constants from environment
SCRIPTS_DIR = os.getenv("PROJECT_SCRIPTS_DIR", "/home/aseps/MCP/scripts")
PYTHON_BIN = sys.executable or os.getenv("PYTHON_EXECUTABLE", "/home/aseps/MCP/.venv/bin/python3")
GDRIVE_FOLDER_ID = os.getenv("GDRIVE_FOLDER_ID")
GDRIVE_TOKEN_PATH = os.getenv("GDRIVE_TOKEN_PATH") or os.getenv("GDRIVE_TOKEN")

def sync_internal_from_pool() -> int:
    """
    Ingest data from korespondensi_raw_pool to surat_masuk_puu_internal.
    Uses precise filters (keywords in posisi, disposisi, hal) and avoids duplicates via unique_id.
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # Deduplication Strategy: 'INT-' + id + '-' + sanitized agenda
                # Synchronize data and log initial timeline events via CTE
                cur.execute("""
                    WITH inserted_letters AS (
                        INSERT INTO surat_masuk_puu_internal 
                            (unique_id, tanggal_surat, nomor_nd, dari, hal, no_agenda_dispo, raw_pool_id, status_pengiriman, is_puu, agenda_puu, tanggal_diterima_puu, posisi)
                        SELECT 
                            'INT-' || id || '-' || COALESCE(REGEXP_REPLACE(no_agenda, '[^a-zA-Z0-9]', '', 'g'), 'NA'), 
                            tanggal, 
                            COALESCE(nomor_nd, 'NO-NUM'), 
                            COALESCE(dari, 'Unknown') || ' - ' || source_sheet_name, 
                            hal, 
                            COALESCE(SUBSTRING(disposisi FROM '(?i)\d{3,4}/.+/\d{4}'), no_agenda), 
                            id, 
                            'Belum Diproses', 
                            true,
                            LPAD((COALESCE((SELECT MAX(SPLIT_PART(agenda_puu, '-', 1)::INT) FROM surat_masuk_puu_internal), 0) + ROW_NUMBER() OVER(ORDER BY COALESCE(
                                CASE WHEN SUBSTRING(posisi FROM '(?i)(?:puu|hukum).*?(\d{1,2}/\d{1,2})') IS NOT NULL 
                                     THEN TO_DATE(SUBSTRING(posisi FROM '(?i)(?:puu|hukum).*?(\d{1,2}/\d{1,2})') || '/' || CASE WHEN SPLIT_PART(SUBSTRING(posisi FROM '(?i)(?:puu|hukum).*?(\d{1,2}/\d{1,2})'), '/', 2) = '12' THEN '2025' ELSE '2026' END, 'DD/MM/YYYY')
                                     ELSE NULL END,
                                tanggal) ASC, id ASC))::TEXT, 3, '0') || '-I',
                            CASE 
                                WHEN SUBSTRING(posisi FROM '(?i)(?:puu|hukum).*?(\d{1,2}/\d{1,2})') IS NOT NULL 
                                THEN TO_DATE(SUBSTRING(posisi FROM '(?i)(?:puu|hukum).*?(\d{1,2}/\d{1,2})') || '/' || CASE WHEN SPLIT_PART(SUBSTRING(posisi FROM '(?i)(?:puu|hukum).*?(\d{1,2}/\d{1,2})'), '/', 2) = '12' THEN '2025' ELSE '2026' END, 'DD/MM/YYYY')
                                ELSE NULL 
                            END,
                            posisi
                        FROM korespondensi_raw_pool 
                        WHERE (
                            disposisi ~ '(?i)\d{3,4}/.+/\d{4}' AND 
                            posisi ~ '(?i)PUU.*?\d{1,2}/\d{1,2}'
                        )
                        AND id NOT IN (SELECT raw_pool_id FROM surat_masuk_puu_internal WHERE raw_pool_id IS NOT NULL)
                        ON CONFLICT (unique_id) DO NOTHING
                        RETURNING id, posisi, tanggal_diterima_puu
                    )
                    INSERT INTO correspondence_events (letter_id, event_type, event_value, event_at)
                    SELECT id, 'posisi_change', posisi, COALESCE(tanggal_diterima_puu, NOW())
                    FROM inserted_letters;
                """)
                rows_inserted = cur.rowcount
                
                # Post-sync: Update dari_full and normalize dari combination + Refined Status
                if rows_inserted > 0:
                    cur.execute("SELECT id, dari, posisi FROM surat_masuk_puu_internal WHERE dari_full IS NULL OR dari_full = '' OR status_pengiriman = 'Belum Diproses'")
                    new_rows = cur.fetchall()
                    for r in new_rows:
                        # 1. Update DARI Full
                        full_name = map_dari_full(r[1])
                        if full_name != r[1]:
                            cur.execute("UPDATE surat_masuk_puu_internal SET dari_full = %s WHERE id = %s", [full_name, r[0]])
                        
                        # 2. Update Refined Status from POSISI
                        refined_status = determine_refined_status(r[2])
                        cur.execute("UPDATE surat_masuk_puu_internal SET status_pengiriman = %s WHERE id = %s", [refined_status, r[0]])
                
                conn.commit()
                return rows_inserted
    except Exception as e:
        logger.error(f"Sync internal failed: {e}")
        return -1

def sync_eksternal_from_pool() -> int:
    """
    Ingest data from korespondensi_raw_pool to surat_masuk_puu_eksternal.
    Murni hanya memasukkan Surat Masuk Eksternal dari K/L luar yang didisposisikan ke PUU.
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # 1. Sync Surat Masuk Eksternal
                cur.execute("""
                    INSERT INTO surat_masuk_puu_eksternal (
                        raw_pool_id, unique_id, tanggal_surat, nomor_nd, 
                        dari, hal, no_agenda_dispo, drive_file_url, posisi,
                        diteruskan_kepada, is_puu, filter_reason, tanggal_diterima_ula, tanggal_disposisi_ses
                    )
                    SELECT 
                        id, unique_id, tanggal, nomor_nd, 
                        dari, hal, COALESCE(NULLIF(no_agenda_ses, ''), no_agenda), link_file, posisi,
                        diteruskan_kepada, TRUE, 'Diteruskan ke PUU', 
                        COALESCE(tanggal_diterima_ula, tanggal_diterima),
                        tanggal_disposisi_ses
                    FROM korespondensi_raw_pool
                    WHERE (
                        (diteruskan_kepada ILIKE '%PUU%' OR diteruskan_kepada ILIKE '%HUKUM%')
                        AND source_sheet_name = 'Surat Masuk'
                    )
                    ON CONFLICT (unique_id) DO UPDATE SET
                        nomor_nd = EXCLUDED.nomor_nd,
                        no_agenda_dispo = COALESCE(NULLIF(EXCLUDED.no_agenda_dispo, ''), surat_masuk_puu_eksternal.no_agenda_dispo),
                        diteruskan_kepada = COALESCE(EXCLUDED.diteruskan_kepada, surat_masuk_puu_eksternal.diteruskan_kepada),
                        drive_file_url = COALESCE(EXCLUDED.drive_file_url, surat_masuk_puu_eksternal.drive_file_url),
                        posisi = COALESCE(EXCLUDED.posisi, surat_masuk_puu_eksternal.posisi),
                        tanggal_diterima_ula = COALESCE(EXCLUDED.tanggal_diterima_ula, surat_masuk_puu_eksternal.tanggal_diterima_ula),
                        tanggal_disposisi_ses = COALESCE(EXCLUDED.tanggal_disposisi_ses, surat_masuk_puu_eksternal.tanggal_disposisi_ses),
                        updated_at = NOW();
                """)
                rows_synced = cur.rowcount

                # 2. Sync Surat Keluar yang Diterbitkan PUU (Sheet SEKRETARIAT)
                cur.execute("""
                    INSERT INTO surat_keluar_puu (
                        raw_pool_id, unique_id, tanggal_surat, nomor_nd,
                        dari, hal, tujuan, filter_reason, posisi
                    )
                    SELECT 
                        id, unique_id, tanggal, COALESCE(nomor_nd, 'NO-NUM'),
                        dari, hal, COALESCE(NULLIF(diteruskan_kepada, ''), 'Eksternal PUU / Sesba'), 
                        'Diterbitkan oleh PUU', posisi
                    FROM korespondensi_raw_pool
                    WHERE source_sheet_name = 'SEKRETARIAT' AND (dari ILIKE '%PUU%' OR dari ILIKE '%HUKUM%')
                    ON CONFLICT (unique_id) DO UPDATE SET
                        nomor_nd = EXCLUDED.nomor_nd,
                        hal = EXCLUDED.hal,
                        tujuan = EXCLUDED.tujuan,
                        posisi = EXCLUDED.posisi,
                        updated_at = NOW();
                """)

                conn.commit()
                
                # 3. Event-Driven Auto-Hook: Otomatis picu background thread untuk proses AI PDF dokumen baru
                if rows_synced > 0:
                    trigger_background_pdf_worker(batch_limit=10)

                return rows_synced
    except Exception as e:
        logger.error(f"Sync eksternal failed: {e}")
        return -1


def trigger_background_pdf_worker(batch_limit: int = 10):
    """
    Menjalankan worker pemrosesan PDF & Analisis Yuridis AI di background thread (non-blocking).
    """
    import threading
    
    def _worker():
        try:
            logger.info("[Event-Driven AI Worker] Memulai pemrosesan antrean PDF di latar belakang...")
            res = auto_process_pending_gdrive_pdfs(limit=batch_limit)
            logger.info(f"[Event-Driven AI Worker] Selesai: {res.get('processed', 0)} dokumen diproses.")
        except Exception as e:
            logger.error(f"[Event-Driven AI Worker] Error: {e}")

    thread = threading.Thread(target=_worker, daemon=True, name="EventDrivenPDFWorker")
    thread.start()
    return True

def trigger_etl_korespondensi() -> bool:
    """Trigger the main ETL script for pusat synchronization and ULA Surat Luar synchronization."""
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    
    script_path = os.path.join(BASE_DIR, "scripts", "etl_korespondensi_db_centric.py")
    script_ula_path = os.path.join(BASE_DIR, "scripts", "etl_surat_luar_2026.py")
    
    # Fallback checking if the user explicitly provided a working SCRIPTS_DIR env
    env_scripts_dir = os.getenv("PROJECT_SCRIPTS_DIR")
    if env_scripts_dir and os.path.exists(os.path.join(env_scripts_dir, "etl_korespondensi_db_centric.py")):
        script_path = os.path.join(env_scripts_dir, "etl_korespondensi_db_centric.py")
        script_ula_path = os.path.join(env_scripts_dir, "etl_surat_luar_2026.py")
        
    try:
        env = os.environ.copy()
        python_bin = sys.executable or "/home/aseps/MCP/.venv/bin/python3"
        env["PYTHONPATH"] = f"/home/aseps/MCP:{BASE_DIR}:{env.get('PYTHONPATH', '')}"
        env["GOOGLE_WORKSPACE_CREDENTIALS_PATH"] = "/home/aseps/MCP/config/credentials/google"
        env["GOOGLE_WORKSPACE_TOKEN_FILE"] = "puubangda/token.json"
        
        # Ensure log directory exists
        log_dir = os.path.join(BASE_DIR, "logs")
        os.makedirs(log_dir, exist_ok=True)
        
        # 1. Trigger general correspondence ETL (tutup FD di parent setelah Popen)
        with open(os.path.join(log_dir, 'etl_background.log'), 'w') as log_file:
            subprocess.Popen(
                [python_bin, script_path],
                stdout=log_file,
                stderr=subprocess.STDOUT,
                cwd=BASE_DIR,
                env=env,
                start_new_session=True,
            )
        
        # 2. Trigger dedicated ULA Surat Luar ETL hanya jika skrip tersedia
        if os.path.exists(script_ula_path):
            with open(os.path.join(log_dir, 'etl_surat_luar_background.log'), 'w') as log_ula_file:
                subprocess.Popen(
                    [PYTHON_BIN, script_ula_path],
                    stdout=log_ula_file,
                    stderr=subprocess.STDOUT,
                    cwd=BASE_DIR,
                    env=env,
                    start_new_session=True,
                )
        else:
            logger.info("Skip ETL surat luar: %s tidak ditemukan", script_ula_path)
        
        return True
    except Exception as e:
        logger.error(f"Trigger ETL failed: {e}")
        return False

def auto_process_pending_gdrive_pdfs(limit: int = 5) -> dict:
    """Otomatis memproses antrean PDF Google Drive yang belum terekstrak AI."""
    from .gdrive_pdf_service import GDrivePDFService
    try:
        sql = """
            SELECT id, nomor_nd 
            FROM surat_masuk_puu_eksternal 
            WHERE drive_file_url IS NOT NULL AND pdf_processed_at IS NULL 
            ORDER BY id DESC 
            LIMIT %s;
        """
        rows = execute_query(sql, (limit,))
        if not rows:
            return {"status": "idle", "message": "Tidak ada antrean PDF baru.", "processed": 0}
            
        success = 0
        results = []
        for r in rows:
            res = GDrivePDFService.process_letter(r["id"])
            if res.get("ok"):
                success += 1
                results.append({"id": r["id"], "nomor": r.get("nomor_nd"), "status": "success"})
            else:
                results.append({"id": r["id"], "nomor": r.get("nomor_nd"), "status": "failed", "error": res.get("error")})
                
        return {
            "status": "completed",
            "total_pending": len(rows),
            "processed": success,
            "details": results
        }
    except Exception as e:
        logger.error(f"Auto-process PDF failed: {e}")
        return {"status": "error", "error": str(e), "processed": 0}

def get_etl_sync_metrics() -> dict:
    """Mengambil metrik komprehensif sinkronisasi database dan ekstraksi AI PDF."""
    try:
        pool_res = execute_query("SELECT COUNT(*) as c FROM korespondensi_raw_pool")
        pool_count = pool_res[0]['c'] if pool_res else 0
        
        internal_res = execute_query("SELECT COUNT(*) as c FROM surat_masuk_puu_internal")
        internal_count = internal_res[0]['c'] if internal_res else 0
        
        eksternal_res = execute_query("SELECT COUNT(*) as c FROM surat_masuk_puu_eksternal")
        eksternal_count = eksternal_res[0]['c'] if eksternal_res else 0

        luar_res = execute_query("SELECT COUNT(*) as c FROM surat_dari_luar_bangda")
        luar_count = luar_res[0]['c'] if luar_res else 0
        
        # PDF metrics
        pdf_total_res = execute_query("SELECT COUNT(*) as c FROM surat_masuk_puu_eksternal WHERE drive_file_url IS NOT NULL")
        pdf_total = pdf_total_res[0]['c'] if pdf_total_res else 0

        pdf_done_res = execute_query("SELECT COUNT(*) as c FROM surat_masuk_puu_eksternal WHERE pdf_processed_at IS NOT NULL")
        pdf_done = pdf_done_res[0]['c'] if pdf_done_res else 0

        verified_res = execute_query("SELECT COUNT(*) as c FROM surat_masuk_puu_eksternal WHERE is_verified_puu = true")
        verified_count = verified_res[0]['c'] if verified_res else 0

        last_sync_res = execute_query("SELECT MAX(created_at) as last_created, MAX(updated_at) as last_updated FROM surat_masuk_puu_eksternal")
        last_sync = last_sync_res[0]['last_updated'] or last_sync_res[0]['last_created'] if last_sync_res else None
        
        return {
            "database_status": "connected",
            "counts": {
                "raw_pool_total": pool_count,
                "surat_luar_total": luar_count,
                "puu_internal_total": internal_count,
                "puu_eksternal_total": eksternal_count
            },
            "pdf_ai_metrics": {
                "total_gdrive_links": pdf_total,
                "ai_processed_total": pdf_done,
                "pending_queue": max(0, pdf_total - pdf_done),
                "verified_matches": verified_count,
                "completion_rate_pct": round((pdf_done / max(1, pdf_total)) * 100, 1)
            },
            "last_sync_timestamp": str(last_sync) if last_sync else "-"
        }
    except Exception as e:
        logger.error(f"Failed to get sync metrics: {e}")
        return {"database_status": "error", "error": str(e)}

def get_stats():
    """Get dashboard summary statistics."""
    try:
        pool_res = execute_query("SELECT COUNT(*) as c FROM korespondensi_raw_pool")
        pool_count = pool_res[0]['c'] if pool_res else 0
        
        internal_res = execute_query("SELECT COUNT(*) as c FROM surat_masuk_puu_internal")
        internal_count = internal_res[0]['c'] if internal_res else 0
        
        substansi_res = execute_query("SELECT COUNT(*) as c FROM surat_untuk_substansi_puu")
        substansi_count = substansi_res[0]['c'] if substansi_res else 0
        
        staff_res = execute_query("SELECT COUNT(*) as c FROM staff_details")
        staff_count = staff_res[0]['c'] if staff_res else 0
        
        return {
            "pool": pool_count,
            "internal": internal_count,
            "substansi": substansi_count,
            "staff": staff_count
        }
    except Exception as e:
        logger.error(f"Failed to get stats: {e}")
        return {"pool": 0, "internal": 0, "substansi": 0}

def upload_to_gdrive(file_path: str, unique_id: str):
    """Unggah file .docx hasil generate ke Google Drive di belakang layar dan simpan URL-nya."""
    from googleapiclient.http import MediaFileUpload
    from google.oauth2 import service_account
    from googleapiclient.discovery import build
    import os
    import json
    import logging

    try:
        token_path = GDRIVE_TOKEN_PATH
        if not token_path or not os.path.exists(token_path):
            logger.error(f"[Google Drive Auto-Sync] Kredential tidak ditemukan.")
            return None
            
        # Detect credential type
        with open(token_path, 'r') as f:
            creds_data = json.load(f)
            
        if creds_data.get('type') == 'service_account':
            creds = service_account.Credentials.from_service_account_file(
                token_path, 
                scopes=["https://www.googleapis.com/auth/drive.file"]
            )
        else:
            from google.oauth2.credentials import Credentials
            creds = Credentials.from_authorized_user_file(token_path)
            
        svc = build("drive", "v3", credentials=creds)
        
        filename = os.path.basename(file_path)
        # Folder ID dari environment
        folder_id = os.getenv("GDRIVE_FOLDER_ID")
        
        file_metadata = {
            'name': filename,
            'parents': [folder_id]
        }
        media = MediaFileUpload(
            file_path, 
            mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document', 
            resumable=True
        )
        
        # Minta 'id' dan 'webViewLink'
        result = svc.files().create(
            body=file_metadata, 
            media_body=media, 
            fields='id, webViewLink'
        ).execute()
        
        drive_id = result.get('id')
        drive_url = result.get('webViewLink')
        
        if drive_url and unique_id:
            execute_query(
                "UPDATE surat_masuk_puu_internal SET drive_file_url = %s WHERE unique_id = %s", 
                [drive_url, unique_id], 
                fetch=False
            )
            logger.info(f"[Google Drive Auto-Sync] Berhasil mengunggah dokumen: {filename} (Link: {drive_url})")
            return drive_url
        
        return None
        
    except Exception as e:
        logger.error(f"[Google Drive Auto-Sync] Gagal mengunggah {file_path}: {e}")
        return None

def get_personnel_stats():
    """Menghitung jumlah dokumen per PIC dari tabel internal."""
    try:
        sql = """
            SELECT pic_name, COUNT(*) as count 
            FROM surat_masuk_puu_internal 
            WHERE pic_name IS NOT NULL AND pic_name != ''
            GROUP BY pic_name 
            ORDER BY count DESC 
            LIMIT 5
        """
        res = execute_query(sql)
        return res if res else []
    except Exception as e:
        logger.error(f"Failed to get personnel stats: {e}")
        return []

def get_letter_timeline(unique_id: str):
    """Mengambil riwayat perjalanan (timeline) posisi surat."""
    try:
        sql = """
            SELECT ce.event_value as posisi, ce.event_at, ce.created_at 
            FROM correspondence_events ce
            JOIN surat_masuk_puu_internal s ON s.id = ce.letter_id
            WHERE s.unique_id = %s
            ORDER BY ce.event_at ASC
        """
        rows = execute_query(sql, [unique_id])
        events = []
        for row in (rows or []):
            posisi = row.get("posisi") or ""
            timeline_view = build_posisi_timeline_view(posisi)
            if timeline_view:
                for idx, item in enumerate(timeline_view):
                    events.append({
                        "posisi": item.get("label") or posisi,
                        "posisi_raw": posisi,
                        "label": item.get("label") or posisi,
                        "event_at": row.get("event_at"),
                        "created_at": row.get("created_at"),
                        "timeline_unit": item.get("unit"),
                        "unit_info": item.get("unit_info"),
                        "timeline_date": item.get("date"),
                        "timeline_action": item.get("action"),
                        "timeline_notes": item.get("notes"),
                        "timeline_index": idx,
                    })
            else:
                events.append({
                    "posisi": posisi,
                    "posisi_raw": posisi,
                    "label": posisi,
                    "event_at": row.get("event_at"),
                    "created_at": row.get("created_at"),
                    "timeline_unit": None,
                    "timeline_date": None,
                    "timeline_action": None,
                    "timeline_notes": None,
                    "timeline_index": 0,
                })
        return events
    except Exception as e:
        logger.error(f"Failed to get timeline for {unique_id}: {e}")
        return []

def get_vault_timeline(unique_id: str):
    """Mengambil riwayat perjalanan (timeline) posisi surat dari Vault."""
    try:
        sql = """
            SELECT ve.event_value as posisi, ve.event_at, ve.created_at 
            FROM vault_events ve
            JOIN surat_keluar_puu s ON s.id = ve.letter_id
            WHERE s.unique_id = %s
            ORDER BY ve.event_at ASC
        """
        rows = execute_query(sql, [unique_id])
        events = []
        for row in (rows or []):
            posisi = row.get("posisi") or ""
            timeline_view = build_posisi_timeline_view(posisi)
            if timeline_view:
                for idx, item in enumerate(timeline_view):
                    events.append({
                        "posisi": item.get("label") or posisi,
                        "posisi_raw": posisi,
                        "label": item.get("label") or posisi,
                        "event_at": row.get("event_at"),
                        "created_at": row.get("created_at"),
                        "timeline_unit": item.get("unit"),
                        "unit_info": item.get("unit_info"),
                        "timeline_date": item.get("date"),
                        "timeline_action": item.get("action"),
                        "timeline_notes": item.get("notes"),
                        "timeline_index": idx,
                    })
            else:
                events.append({
                    "posisi": posisi,
                    "posisi_raw": posisi,
                    "label": posisi,
                    "event_at": row.get("event_at"),
                    "created_at": row.get("created_at"),
                    "timeline_unit": None,
                    "timeline_date": None,
                    "timeline_action": None,
                    "timeline_notes": None,
                    "timeline_index": 0,
                })
        return events
    except Exception as e:
        logger.error(f"Failed to get vault timeline for {unique_id}: {e}")
        return []

