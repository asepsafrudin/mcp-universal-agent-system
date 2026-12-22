import asyncio
import os
import json
from typing import Optional, List, Dict, Any
from datetime import datetime, date
from fastapi import APIRouter, HTTPException, Query, Request, BackgroundTasks
from fastapi.responses import FileResponse
from pydantic import BaseModel
from src.database import execute_query
from src.services.mailmerge import generate_disposisi_docx, generate_disposisi_pdf
from src.security import scrub_sensitive
from src.logging_config import setup_logging

logger = setup_logging("disposisi_router")

router = APIRouter(prefix="/api/disposisi", tags=["disposisi"])

# Master choices based on Disposisi Master document & PUU organization
MASTER_KETUA_TIM = [
    "FAISAL BAHARUDDIN, SH",
    "SUKMA ADI NUGROHO, SH",
    "LUCIA HAPSARI ASRINING RINI, SH., MH",
]

MASTER_ANGGOTA_TIM = [
    "ROMI NUGRAHA, ST., MA",
    "DENNIS RAHMAT HIMAWAN, S.H",
    "DEDI KRISTI S. SIMATUPANG, SH",
    "YONATAN MARYON SISCO, SH",
    "ASEP SAFRUDIN, S.Kom",
    "FANIA, Amd",
    "AMIR SALIM, SE",
    "SUBARDJO",
]

MASTER_TINDAKAN = [
    "Proses",
    "Dikoordinasikan",
    "Kaji dan Telaah",
    "Cermati/Tanggapan/Saran",
    "Hadiri dan Laporkan",
    "File",
]

class UpdateDisposisiRequest(BaseModel):
    tindakan: Optional[List[str]] = None
    ketua_tim: Optional[List[str]] = None
    anggota_tim: Optional[List[str]] = None
    catatan_disposisi: Optional[str] = None
    tanggal_disposisi_puu: Optional[str] = None
    status: Optional[str] = None
    agenda_puu: Optional[str] = None
    penanggung_jawab: Optional[str] = None
    notes: Optional[str] = None

@router.get("/options")
async def get_disposisi_options():
    """Get master options for ketua tim, anggota, and tindakan dynamically from DB."""
    try:
        rows = execute_query("""
            SELECT nama_gelar, peran_organisasi 
            FROM v_master_puu_organisasi 
            ORDER BY peran_organisasi, pegawai_id;
        """)
        if rows:
            db_ketua = [r["nama_gelar"] for r in rows if r["peran_organisasi"] == "KETUA_TIM"]
            db_anggota = [r["nama_gelar"] for r in rows if r["peran_organisasi"] == "ANGGOTA"]
            db_pj = next((r["nama_gelar"] for r in rows if r["peran_organisasi"] == "PENANGGUNG_JAWAB"), "LADY DIANA HANDAYANI, MH")
            return {
                "ketua_tim": db_ketua if db_ketua else MASTER_KETUA_TIM,
                "anggota_tim": db_anggota if db_anggota else MASTER_ANGGOTA_TIM,
                "tindakan": MASTER_TINDAKAN,
                "penanggung_jawab_default": db_pj,
            }
    except Exception as e:
        logger.warning("Failed to fetch dynamic options from master_puu tables: %s", e)

    return {
        "ketua_tim": MASTER_KETUA_TIM,
        "anggota_tim": MASTER_ANGGOTA_TIM,
        "tindakan": MASTER_TINDAKAN,
        "penanggung_jawab_default": "LADY DIANA HANDAYANI, MH",
    }

@router.get("/master/organisasi")
async def get_master_organisasi_puu():
    """
    Get full structural data and ERD relations for Substansi PUU based on Surat Tugas.
    """
    try:
        st_rows = execute_query("SELECT * FROM master_puu_surat_tugas WHERE is_active = TRUE ORDER BY id DESC LIMIT 1")
        tim_rows = execute_query("SELECT * FROM master_puu_tim_kerja WHERE is_active = TRUE ORDER BY urutan ASC")
        pegawai_rows = execute_query("SELECT * FROM v_master_puu_organisasi")

        return {
            "status": "success",
            "surat_tugas": st_rows[0] if st_rows else None,
            "tim_kerja": tim_rows or [],
            "pegawai": pegawai_rows or [],
        }
    except Exception as e:
        logger.error("Error get_master_organisasi: %s", scrub_sensitive(e))
        raise HTTPException(status_code=500, detail="Gagal mengambil master organisasi")

@router.get("")
async def get_all_disposisi(
    q: Optional[str] = None,
    status: Optional[str] = "all",
    sumber: Optional[str] = "all",
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """
    Get all lembar disposisi records with search, filter, and pagination.
    """
    sql = """
        SELECT 
            id,
            surat_id,
            unique_id,
            agenda_puu,
            direktorat,
            nomor_surat,
            tanggal_surat,
            tgl_diterima,
            no_agenda_ses,
            perihal,
            tindakan,
            ketua_tim,
            anggota_tim,
            catatan_disposisi,
            penanggung_jawab,
            tanggal_disposisi_puu,
            status,
            notes,
            sumber_surat,
            file_scan_url,
            created_at,
            updated_at
        FROM lembar_disposisi
        WHERE 1=1
    """
    params: List[Any] = []

    if status and status != "all":
        sql += " AND status = %s"
        params.append(status)

    if sumber and sumber != "all":
        sql += " AND sumber_surat = %s"
        params.append(sumber)

    if q:
        robust_q = q.replace(".", "%").replace(" ", "%")
        sql += """ AND (
            nomor_surat ILIKE %s OR 
            direktorat ILIKE %s OR 
            perihal ILIKE %s OR 
            agenda_puu ILIKE %s OR 
            no_agenda_ses ILIKE %s OR
            catatan_disposisi ILIKE %s
        )"""
        p = f"%{robust_q}%"
        params.extend([p, p, p, p, p, p])

    sql += " ORDER BY COALESCE(tgl_diterima, tanggal_surat) DESC NULLS LAST, id DESC LIMIT %s OFFSET %s"
    params.extend([limit, offset])

    rows = execute_query(sql, params) or []

    # Get summary counts
    stats_rows = execute_query("""
        SELECT 
            COUNT(*) as total,
            COUNT(*) FILTER (WHERE status = 'belum_proses' OR status IS NULL) as belum_proses,
            COUNT(*) FILTER (WHERE status = 'proses') as proses,
            COUNT(*) FILTER (WHERE status = 'selesai') as selesai
        FROM lembar_disposisi
    """)
    stats = stats_rows[0] if stats_rows else {"total": 0, "belum_proses": 0, "proses": 0, "selesai": 0}

    return {
        "status": "success",
        "data": rows,
        "count": len(rows),
        "stats": stats,
    }

@router.get("/{disposisi_id}")
async def get_disposisi_detail(disposisi_id: int):
    """Get single lembar disposisi by ID."""
    rows = execute_query("SELECT * FROM lembar_disposisi WHERE id = %s", [disposisi_id])
    if not rows:
        raise HTTPException(status_code=404, detail="Lembar disposisi tidak ditemukan")
    return {"status": "success", "data": rows[0]}

@router.put("/{disposisi_id}")
async def update_disposisi(disposisi_id: int, payload: UpdateDisposisiRequest):
    """
    Update manual disposition inputs filled by Penanggung Jawab PUU:
    - Tindakan (Checklist)
    - Ketua Tim
    - Anggota Tim / PIC
    - Catatan Disposisi
    - Tanggal Disposisi PUU
    - Status & Notes
    """
    rows = execute_query("SELECT * FROM lembar_disposisi WHERE id = %s", [disposisi_id])
    if not rows:
        raise HTTPException(status_code=404, detail="Lembar disposisi tidak ditemukan")
    
    current = rows[0]

    tindakan_json = json.dumps(payload.tindakan) if payload.tindakan is not None else (
        json.dumps(current.get("tindakan")) if current.get("tindakan") is not None else "[]"
    )
    ketua_tim_json = json.dumps(payload.ketua_tim) if payload.ketua_tim is not None else (
        json.dumps(current.get("ketua_tim")) if current.get("ketua_tim") is not None else "[]"
    )
    anggota_tim_json = json.dumps(payload.anggota_tim) if payload.anggota_tim is not None else (
        json.dumps(current.get("anggota_tim")) if current.get("anggota_tim") is not None else "[]"
    )

    tgl_dispo = payload.tanggal_disposisi_puu if payload.tanggal_disposisi_puu else current.get("tanggal_disposisi_puu")
    catatan = payload.catatan_disposisi if payload.catatan_disposisi is not None else current.get("catatan_disposisi")
    agenda_puu_val = payload.agenda_puu if payload.agenda_puu is not None else current.get("agenda_puu")
    status_val = payload.status if payload.status is not None else current.get("status", "proses")
    penanggung_jawab_val = payload.penanggung_jawab if payload.penanggung_jawab is not None else current.get("penanggung_jawab", "LADY DIANA HANDAYANI, MH")
    notes_val = payload.notes if payload.notes is not None else current.get("notes")

    sql = """
        UPDATE lembar_disposisi
        SET 
            tindakan = %s::jsonb,
            ketua_tim = %s::jsonb,
            anggota_tim = %s::jsonb,
            catatan_disposisi = %s,
            tanggal_disposisi_puu = %s,
            agenda_puu = %s,
            status = %s,
            penanggung_jawab = %s,
            notes = %s,
            updated_at = NOW()
        WHERE id = %s
        RETURNING *;
    """
    params = [
        tindakan_json,
        ketua_tim_json,
        anggota_tim_json,
        catatan,
        tgl_dispo,
        agenda_puu_val,
        status_val,
        penanggung_jawab_val,
        notes_val,
        disposisi_id,
    ]

    updated_rows = execute_query(sql, params)
    
    # If there is an assigned member, optionally sync PIC name to internal/external table
    if payload.anggota_tim and len(payload.anggota_tim) > 0:
        primary_pic = payload.anggota_tim[0]
        uid = current.get("unique_id")
        if uid:
            execute_query(
                "UPDATE surat_masuk_puu_internal SET pic_name = %s, updated_at = NOW() WHERE unique_id = %s",
                [primary_pic, uid],
                fetch=False
            )
            execute_query(
                "UPDATE surat_masuk_puu_eksternal SET pic_name = %s, updated_at = NOW() WHERE unique_id = %s",
                [primary_pic, uid],
                fetch=False
            )

    return {
        "status": "success",
        "message": "Lembar disposisi berhasil diperbarui",
        "data": updated_rows[0] if updated_rows else None,
    }

def _cleanup_temp_file(path: str) -> None:
    try:
        if path and os.path.exists(path):
            os.unlink(path)
    except OSError:
        pass


@router.get("/{disposisi_id}/download")
async def download_disposisi_docx(disposisi_id: int, background_tasks: BackgroundTasks):
    """
    Generate and stream rendered DOCX for direct printing / mailmerge.
    """
    try:
        file_path = await asyncio.to_thread(generate_disposisi_docx, disposisi_id)
        background_tasks.add_task(_cleanup_temp_file, file_path)
        return FileResponse(
            path=file_path,
            filename=os.path.basename(file_path),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    except Exception as e:
        logger.error("Failed to generate docx for disposisi %s: %s", disposisi_id, scrub_sensitive(e))
        raise HTTPException(status_code=500, detail="Gagal membuat dokumen disposisi")


@router.get("/{disposisi_id}/preview-pdf")
async def preview_disposisi_pdf(disposisi_id: int, background_tasks: BackgroundTasks):
    """
    Generate and stream inline A5 PDF for browser print preview & native printer dialog.
    """
    try:
        pdf_path = await asyncio.to_thread(generate_disposisi_pdf, disposisi_id)
        background_tasks.add_task(_cleanup_temp_file, pdf_path)
        return FileResponse(
            path=pdf_path,
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'inline; filename="{os.path.basename(pdf_path)}"',
                "Cache-Control": "no-store",
            },
        )
    except Exception as e:
        logger.error("Failed to generate pdf preview for disposisi %s: %s", disposisi_id, scrub_sensitive(e))
        raise HTTPException(status_code=500, detail="Gagal membuat pratinjau cetak PDF disposisi")

@router.post("/sync")
async def sync_lembar_disposisi():
    """
    Synchronize verified letters (both external & internal) into lembar_disposisi.
    Auto-assigns agenda_puu sequences (XXX-L for external, XXX-I for internal) if missing.
    """
    # 1. Sync from surat_masuk_puu_eksternal where is_verified_puu = true
    sync_sql_eksternal = """
        INSERT INTO lembar_disposisi (
            surat_id, 
            unique_id, 
            agenda_puu, 
            direktorat, 
            nomor_surat, 
            tanggal_surat, 
            tgl_diterima, 
            no_agenda_ses, 
            perihal, 
            sumber_surat,
            status
        )
        SELECT 
            e.id,
            e.unique_id,
            COALESCE(
                e.agenda_puu, 
                LPAD((
                    COALESCE((
                        SELECT MAX(NULLIF(SPLIT_PART(SPLIT_PART(agenda_puu, '-', 1), '/', 1), '')::INT)
                        FROM lembar_disposisi 
                        WHERE sumber_surat = 'eksternal' AND agenda_puu ~ '^\\d+'
                    ), 0) + ROW_NUMBER() OVER (ORDER BY COALESCE(e.tanggal_diterima_puu, e.tanggal_surat) ASC, e.id ASC)
                )::TEXT, 3, '0') || '-L'
            ),
            COALESCE(e.dari_full, e.dari, 'Luar Bangda'),
            e.nomor_nd,
            e.tanggal_surat,
            e.tanggal_diterima_puu,
            e.no_agenda_dispo,
            e.hal,
            'eksternal',
            'belum_proses'
        FROM surat_masuk_puu_eksternal e
        WHERE e.is_verified_puu = TRUE
          AND e.unique_id NOT IN (SELECT unique_id FROM lembar_disposisi WHERE unique_id IS NOT NULL)
        ON CONFLICT DO NOTHING
        RETURNING id;
    """
    synced_eksternal = execute_query(sync_sql_eksternal) or []

    # Update mirrored agenda_puu in surat_masuk_puu_eksternal & ensure no_agenda_ses is populated
    execute_query("""
        UPDATE surat_masuk_puu_eksternal e
        SET agenda_puu = ld.agenda_puu
        FROM lembar_disposisi ld
        WHERE ld.unique_id = e.unique_id
          AND (e.agenda_puu IS NULL OR e.agenda_puu = '')
          AND ld.agenda_puu IS NOT NULL;
    """, fetch=False)

    execute_query("""
        UPDATE lembar_disposisi ld
        SET no_agenda_ses = COALESCE(NULLIF(e.no_agenda_dispo, ''), ld.no_agenda_ses),
            nomor_surat = e.nomor_nd
        FROM surat_masuk_puu_eksternal e
        WHERE ld.unique_id = e.unique_id;
    """, fetch=False)

    # 2. Sync from surat_masuk_puu_internal
    sync_sql_internal = """
        INSERT INTO lembar_disposisi (
            surat_id, 
            unique_id, 
            agenda_puu, 
            direktorat, 
            nomor_surat, 
            tanggal_surat, 
            tgl_diterima, 
            no_agenda_ses, 
            perihal, 
            sumber_surat,
            status
        )
        SELECT 
            i.id,
            i.unique_id,
            COALESCE(
                i.agenda_puu, 
                LPAD((
                    COALESCE((
                        SELECT MAX(NULLIF(SPLIT_PART(SPLIT_PART(agenda_puu, '-', 1), '/', 1), '')::INT)
                        FROM lembar_disposisi 
                        WHERE sumber_surat = 'internal' AND agenda_puu ~ '^\\d+'
                    ), 0) + ROW_NUMBER() OVER (ORDER BY COALESCE(i.tanggal_diterima_puu, i.tanggal_surat) ASC, i.id ASC)
                )::TEXT, 3, '0') || '-I'
            ),
            COALESCE(i.dari_full, i.dari, 'Internal Bangda'),
            i.nomor_nd,
            i.tanggal_surat,
            i.tanggal_diterima_puu,
            i.no_agenda_dispo,
            i.hal,
            'internal',
            'belum_proses'
        FROM surat_masuk_puu_internal i
        WHERE i.unique_id NOT IN (SELECT unique_id FROM lembar_disposisi WHERE unique_id IS NOT NULL)
        ON CONFLICT DO NOTHING
        RETURNING id;
    """
    synced_internal = execute_query(sync_sql_internal) or []

    # Update mirrored agenda_puu in surat_masuk_puu_internal & ensure no_agenda_ses is populated
    execute_query("""
        UPDATE surat_masuk_puu_internal i
        SET agenda_puu = ld.agenda_puu
        FROM lembar_disposisi ld
        WHERE ld.unique_id = i.unique_id
          AND (i.agenda_puu IS NULL OR i.agenda_puu = '')
          AND ld.agenda_puu IS NOT NULL;
    """, fetch=False)

    execute_query("""
        UPDATE lembar_disposisi ld
        SET nomor_surat   = i.nomor_nd,
            tanggal_surat = i.tanggal_surat,
            tgl_diterima  = COALESCE(i.tanggal_diterima_puu, i.tanggal_surat),
            no_agenda_ses = COALESCE(NULLIF(i.no_agenda_dispo, ''), ld.no_agenda_ses),
            perihal       = i.hal,
            sumber_surat  = 'internal',
            updated_at    = NOW()
        FROM surat_masuk_puu_internal i
        WHERE ld.unique_id = i.unique_id;
    """, fetch=False)

    total_synced = len(synced_eksternal) + len(synced_internal)
    return {
        "status": "success",
        "message": f"Sinkronisasi selesai: {total_synced} lembar disposisi baru diselaraskan.",
        "synced_eksternal": len(synced_eksternal),
        "synced_internal": len(synced_internal),
        "total_synced": total_synced,
    }
