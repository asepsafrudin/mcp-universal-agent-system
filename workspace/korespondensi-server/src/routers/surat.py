from fastapi import APIRouter, Request, BackgroundTasks
from typing import Optional
from src.database import execute_query
from src.services.sync_service import get_letter_timeline, sync_internal_from_pool
from src.services.personnel import search_staff_pppk
from src.services.mailmerge import generate_disposisi_docx
from src.services.sync_service import upload_to_gdrive
import asyncio
import os
import logging
from fastapi.responses import FileResponse, RedirectResponse
from src.security import scrub_sensitive

logger = logging.getLogger("surat_router")

router = APIRouter(prefix="/api", tags=["surat"])

from pydantic import BaseModel

class TerimaPUURequest(BaseModel):
    tanggal_diterima_puu: Optional[str] = None

class UpdateInternalSuratRequest(BaseModel):
    tanggal_diterima_puu: Optional[str] = None
    pic_name: Optional[str] = None
    agenda_puu: Optional[str] = None
    status_pengiriman: Optional[str] = None
    catatan: Optional[str] = None

@router.get("/surat-eksternal")
async def get_surat_eksternal(q: str = ""):
    sql = """
        SELECT 
            id,
            nomor_nd AS nomor_surat,
            dari AS surat_dari,
            hal AS perihal,
            tanggal_surat,
            tanggal_diterima_ula AS tgl_diterima_ula,
            tanggal_disposisi_ses AS tgl_disposisi_ses,
            tanggal_diterima_puu AS tgl_diterima_puu,
            is_verified_puu,
            verified_at,
            drive_file_url,
            diteruskan_kepada,
            ai_summary_points,
            extracted_metadata,
            pdf_processed_at,
            created_at
        FROM surat_masuk_puu_eksternal 
        WHERE 1=1
    """
    params = []
    
    if q:
        robust_q = q.replace(".", "%").replace(" ", "%")
        sql += " AND (nomor_nd ILIKE %s OR dari ILIKE %s OR hal ILIKE %s)"
        params.extend([f"%{robust_q}%", f"%{robust_q}%", f"%{robust_q}%"])
        
    sql += " ORDER BY COALESCE(tanggal_disposisi_ses, tanggal_diterima_ula) DESC NULLS LAST, tanggal_surat DESC NULLS LAST, id DESC LIMIT 100"
    
    rows = execute_query(sql, params)
    return {"status": "success", "data": rows}

@router.post("/surat-eksternal/{letter_id}/process-pdf")
async def trigger_process_pdf(letter_id: int):
    from src.services.gdrive_pdf_service import GDrivePDFService
    res = await asyncio.to_thread(GDrivePDFService.process_letter, letter_id)
    if res.get("ok"):
        return {"status": "success", "result": res}
    return {"status": "error", "message": res.get("error")}


def _cleanup_file_silent(path: str) -> None:
    try:
        if path and os.path.exists(path):
            os.unlink(path)
    except OSError:
        pass


@router.get("/surat-eksternal/{letter_id}/disposisi/download")
async def download_disposisi_surat_eksternal(letter_id: int, background_tasks: BackgroundTasks):
    """Unduh lembar disposisi DOCX yang terikat ke surat_masuk_puu_eksternal.id tertentu."""
    try:
        rows = execute_query(
            """
            SELECT ld.id AS disposisi_id, e.unique_id
            FROM surat_masuk_puu_eksternal e
            LEFT JOIN lembar_disposisi ld
              ON (ld.surat_id = e.id OR (e.unique_id IS NOT NULL AND ld.unique_id = e.unique_id))
            WHERE e.id = %s
            ORDER BY ld.id DESC NULLS LAST
            LIMIT 1
            """,
            [letter_id],
        )
        if not rows:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Surat eksternal tidak ditemukan")

        target_id = rows[0].get("disposisi_id") or rows[0].get("unique_id") or letter_id
        file_path = await asyncio.to_thread(generate_disposisi_docx, target_id)
        background_tasks.add_task(_cleanup_file_silent, file_path)
        return FileResponse(
            path=file_path,
            filename=os.path.basename(file_path),
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Gagal mengunduh disposisi surat eksternal %s: %s", letter_id, scrub_sensitive(e))
        return {"status": "error", "message": "Gagal mengunduh lembar disposisi"}

@router.patch("/surat-eksternal/{letter_id}/terima-puu")
async def update_terima_puu(letter_id: int, payload: TerimaPUURequest):
    tgl = payload.tanggal_diterima_puu if payload.tanggal_diterima_puu else None
    if tgl:
        execute_query(
            "UPDATE surat_masuk_puu_eksternal SET tanggal_diterima_puu = %s, is_verified_puu = TRUE, verified_at = NOW(), updated_at = NOW() WHERE id = %s",
            [tgl, letter_id],
            fetch=False
        )
    else:
        execute_query(
            "UPDATE surat_masuk_puu_eksternal SET tanggal_diterima_puu = NULL, is_verified_puu = FALSE, verified_at = NULL, updated_at = NOW() WHERE id = %s",
            [letter_id],
            fetch=False
        )
    return {
        "status": "success",
        "message": "Tanggal diterima PUU berhasil diverifikasi/diperbarui",
        "tanggal_diterima_puu": tgl,
        "is_verified_puu": bool(tgl)
    }

@router.get("/surat-eksternal/{letter_id}/distributions")
async def get_distributions(letter_id: int):
    sql = """
        SELECT source_tab, nomor_disposisi, no_agenda_ses, tanggal_disposisi, dari, kepada, isi_disposisi, batas_waktu, unggahan
        FROM disposisi_distributions
        WHERE surat_keluar_id = %s
        ORDER BY tanggal_disposisi ASC, id ASC
    """
    rows = execute_query(sql, [letter_id])
    return rows or []

@router.get("/surat-internal")
@router.get("/internal/search")
async def get_surat_internal(q: str = ""):
    sql = """
        SELECT 
            s.id,
            s.unique_id,
            s.nomor_nd,
            s.dari,
            s.dari_full,
            s.hal,
            s.tanggal_surat,
            s.no_agenda_dispo,
            COALESCE(ld.agenda_puu, s.agenda_puu) AS agenda_puu,
            s.is_puu,
            s.tanggal_diterima_puu,
            COALESCE(
                (
                    SELECT string_agg(x, ', ')
                    FROM (
                        SELECT elem AS x FROM jsonb_array_elements_text(
                            CASE WHEN jsonb_typeof(ld.ketua_tim) = 'array' THEN ld.ketua_tim ELSE '[]'::jsonb END
                        ) elem
                        UNION ALL
                        SELECT elem AS x FROM jsonb_array_elements_text(
                            CASE WHEN jsonb_typeof(ld.anggota_tim) = 'array' THEN ld.anggota_tim ELSE '[]'::jsonb END
                        ) elem
                    ) combined
                ),
                s.pic_name
            ) AS pic_name,
            s.pic_kontak,
            s.status_pengiriman,
            s.catatan,
            s.catatan_pic,
            s.drive_file_url,
            s.posisi,
            s.diteruskan_kepada,
            ld.ketua_tim,
            ld.anggota_tim,
            ld.status AS status_disposisi,
            ld.tanggal_disposisi_puu,
            s.created_at,
            s.updated_at
        FROM surat_masuk_puu_internal s
        LEFT JOIN lembar_disposisi ld ON (ld.unique_id = s.unique_id OR ld.surat_id = s.id)
        WHERE 1=1
    """
    params = []
    if q:
        robust_q = q.replace(".", "%").replace(" ", "%")
        sql += """ AND (
            s.nomor_nd ILIKE %s OR 
            s.dari ILIKE %s OR 
            s.dari_full ILIKE %s OR 
            s.hal ILIKE %s OR 
            s.pic_name ILIKE %s OR 
            s.no_agenda_dispo ILIKE %s OR 
            COALESCE(ld.agenda_puu, s.agenda_puu) ILIKE %s OR
            s.catatan ILIKE %s OR
            EXISTS (
                SELECT 1 FROM jsonb_array_elements_text(
                    CASE WHEN jsonb_typeof(ld.anggota_tim) = 'array' THEN ld.anggota_tim ELSE '[]'::jsonb END
                ) a WHERE a ILIKE %s
            ) OR
            EXISTS (
                SELECT 1 FROM jsonb_array_elements_text(
                    CASE WHEN jsonb_typeof(ld.ketua_tim) = 'array' THEN ld.ketua_tim ELSE '[]'::jsonb END
                ) k WHERE k ILIKE %s
            )
        )"""
        p = f"%{robust_q}%"
        params = [p, p, p, p, p, p, p, p, p, p]
    sql += " ORDER BY COALESCE(s.tanggal_diterima_puu, s.tanggal_surat) DESC NULLS LAST, s.tanggal_surat DESC NULLS LAST, s.id DESC LIMIT 150"
    
    rows = execute_query(sql, params)
    return {
        "status": "success",
        "count": len(rows) if rows else 0,
        "data": rows or [],
        "query": q
    }

@router.patch("/surat-internal/{letter_id}/terima-puu")
async def update_internal_terima_puu(letter_id: int, payload: TerimaPUURequest):
    tgl = payload.tanggal_diterima_puu if payload.tanggal_diterima_puu else None
    if tgl:
        execute_query(
            "UPDATE surat_masuk_puu_internal SET tanggal_diterima_puu = %s, updated_at = NOW() WHERE id = %s",
            [tgl, letter_id],
            fetch=False
        )
    else:
        execute_query(
            "UPDATE surat_masuk_puu_internal SET tanggal_diterima_puu = NULL, updated_at = NOW() WHERE id = %s",
            [letter_id],
            fetch=False
        )
    return {
        "status": "success",
        "message": "Tanggal diterima PUU berhasil diperbarui",
        "tanggal_diterima_puu": tgl,
        "is_verified_puu": bool(tgl)
    }

@router.patch("/surat-internal/{letter_id}/update")
async def update_surat_internal_detail(letter_id: int, payload: UpdateInternalSuratRequest):
    updates = []
    params = []
    if payload.tanggal_diterima_puu is not None:
        updates.append("tanggal_diterima_puu = %s")
        params.append(payload.tanggal_diterima_puu if payload.tanggal_diterima_puu else None)
    if payload.pic_name is not None:
        updates.append("pic_name = %s")
        params.append(payload.pic_name if payload.pic_name else None)
    if payload.agenda_puu is not None:
        updates.append("agenda_puu = %s")
        params.append(payload.agenda_puu if payload.agenda_puu else None)
    if payload.status_pengiriman is not None:
        updates.append("status_pengiriman = %s")
        params.append(payload.status_pengiriman if payload.status_pengiriman else None)
    if payload.catatan is not None:
        updates.append("catatan = %s")
        params.append(payload.catatan if payload.catatan else None)
        
    if updates:
        updates.append("updated_at = NOW()")
        sql = f"UPDATE surat_masuk_puu_internal SET {', '.join(updates)} WHERE id = %s RETURNING *"
        params.append(letter_id)
        rows = execute_query(sql, params)

        # Also sync to lembar_disposisi if relevant
        if rows and len(rows) > 0:
            uid = rows[0].get("unique_id")
            if payload.agenda_puu is not None and uid:
                execute_query(
                    "UPDATE lembar_disposisi SET agenda_puu = %s, updated_at = NOW() WHERE unique_id = %s OR surat_id = %s",
                    [payload.agenda_puu if payload.agenda_puu else None, uid, letter_id],
                    fetch=False
                )

        return {"status": "success", "data": rows[0] if rows else None}
    return {"status": "noop"}

@router.get("/personnel/search")
async def api_search_staff(q: str):
    return search_staff_pppk(q)

@router.post("/internal/{unique_id}/pic")
async def api_assign_pic(unique_id: str, request: Request):
    data = await request.json()
    nama = data.get("nama")
    execute_query("UPDATE surat_masuk_puu_internal SET pic_name = %s WHERE unique_id = %s", [nama, unique_id], fetch=False)
    return {"status": "success", "pic": nama}

@router.post("/sync/internal")
async def api_sync_internal():
    count = sync_internal_from_pool()
    return {"count": count}

@router.post("/internal/{unique_id}/notes")
async def api_update_internal_notes(unique_id: str, request: Request):
    data = await request.json()
    catatan = data.get("catatan")
    execute_query("UPDATE surat_masuk_puu_internal SET catatan = %s WHERE unique_id = %s", [catatan, unique_id], fetch=False)
    return {"status": "success"}

@router.get("/internal/{unique_id}/timeline")
async def api_get_timeline(unique_id: str):
    events = get_letter_timeline(unique_id)
    return events

@router.post("/disposisi/generate/{unique_id}")
async def api_generate_and_link(unique_id: str):
    try:
        file_path = await asyncio.to_thread(generate_disposisi_docx, unique_id)
        drive_url = await asyncio.to_thread(upload_to_gdrive, file_path, unique_id)
        if not drive_url:
            return {
                "status": "partial", 
                "message": "File generated but failed to upload to Google Drive. You can download it directly.", 
                "download_url": f"/api/disposisi/download/{unique_id}"
            }
        return {
            "status": "success", 
            "drive_url": drive_url,
            "filename": os.path.basename(file_path)
        }
    except Exception as e:
        logger.error("Gagal generate disposisi %s: %s", unique_id, scrub_sensitive(e))
        return {"status": "error", "message": "Gagal membuat atau mengunggah lembar disposisi"}

def _upload_and_cleanup(file_path: str, unique_id: str) -> None:
    try:
        upload_to_gdrive(file_path, unique_id)
    finally:
        try:
            if file_path and os.path.exists(file_path):
                os.unlink(file_path)
        except OSError:
            pass


@router.get("/disposisi/download/{unique_id}")
async def download_disposisi(unique_id: str, background_tasks: BackgroundTasks):
    try:
        res = execute_query("SELECT drive_file_url FROM surat_masuk_puu_internal WHERE unique_id = %s", [unique_id])
        if res and res[0].get('drive_file_url'):
            return RedirectResponse(url=res[0]['drive_file_url'])
            
        file_path = await asyncio.to_thread(generate_disposisi_docx, unique_id)
        background_tasks.add_task(_upload_and_cleanup, file_path, unique_id)
        return FileResponse(path=file_path, filename=os.path.basename(file_path))
    except Exception as e:
        logger.error("Gagal mengunduh disposisi %s: %s", unique_id, scrub_sensitive(e))
        return {"status": "error", "message": "Gagal mengunduh lembar disposisi"}
