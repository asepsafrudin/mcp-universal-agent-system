from fastapi import APIRouter, Depends, Request
from typing import Optional
import logging
from src.database import execute_query
from src.security import require_admin_access, scrub_sensitive
from src.services.sync_service import trigger_etl_korespondensi
from src.services.anomaly_report_service import load_history, create_draft_report, send_report_by_id, create_and_send_report
import os
import subprocess
import sys
import json

logger = logging.getLogger("admin")
router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin_access)])
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

_LOG_WHITELIST = {
    "web_app": os.path.join(BASE_DIR, "logs", "web_app.log"),
    "sync_service": os.path.join(BASE_DIR, "logs", "sync_service.log"),
    "vault_sync": os.path.join(BASE_DIR, "logs", "vault_sync.log"),
    "etl_background": os.path.join(BASE_DIR, "logs", "etl_background.log"),
    "server": os.path.join(BASE_DIR, "server.log"),
}


@router.get("/logs")
async def api_get_logs(lines: int = 50, source: str = "web_app"):
    if source not in _LOG_WHITELIST:
        return {"status": "error", "message": "Sumber log tidak dikenal"}
    log_file = _LOG_WHITELIST[source]
    # Fallback ke .log.1 jika file aktif baru terotasi (0 byte)
    if (not os.path.exists(log_file) or os.path.getsize(log_file) == 0) and os.path.exists(f"{log_file}.1"):
        log_file = f"{log_file}.1"

    if not os.path.exists(log_file):
        return {"status": "error", "message": "Log file not found"}
    
    try:
        with open(log_file, "r") as f:
            content = f.readlines()
            return {"status": "success", "logs": content[-lines:]}
    except Exception as e:
        logger.error("Gagal membaca log: %s", scrub_sensitive(e))
        return {"status": "error", "message": "Gagal membaca file log"}

@router.get("/scripts/registry")
async def api_get_scripts_registry():
    registry_path = os.path.join(BASE_DIR, "docs", "SCRIPTS_REGISTRY.md")
    if not os.path.exists(registry_path):
        return {"status": "error", "message": "Registry file not found"}
    
    try:
        with open(registry_path, "r") as f:
            content = f.read()
        return {"status": "success", "content": content}
    except Exception as e:
        logger.error("Gagal membaca registry skrip: %s", scrub_sensitive(e))
        return {"status": "error", "message": "Gagal membaca registry skrip"}

@router.post("/full-sync")
async def api_full_sync():
    trigger_etl_korespondensi()
    return {"status": "success", "message": "Full Sync triggered in background."}

@router.post("/auto-registry-audit")
async def api_auto_registry_audit():
    script_path = os.path.join(BASE_DIR, "scripts", "audit_consistency_db.py")
    try:
        subprocess.Popen([sys.executable, script_path])
        return {"status": "success", "message": "Audit konsistensi dimulai di background."}
    except Exception as e:
        logger.error("Gagal memulai audit registry: %s", scrub_sensitive(e))
        return {"status": "error", "message": "Gagal memulai audit konsistensi"}

# -------------------------------------------------------------
# MASTER DATA STRUKTUR TIM PUU (SURAT TUGAS & PEGAWAI)
# -------------------------------------------------------------
from pydantic import BaseModel
from typing import List, Dict, Any

class PegawaiCreateRequest(BaseModel):
    nip: str
    nama_lengkap: str
    nama_gelar: str
    pangkat_gol: Optional[str] = None
    golongan: Optional[str] = None
    status_kepegawaian: Optional[str] = "PNS"
    jabatan_fungsional: Optional[str] = None
    peran_organisasi: Optional[str] = "ANGGOTA"
    tim_kerja_id: Optional[int] = None
    surat_tugas_id: Optional[int] = None
    urutan: Optional[int] = 1
    is_active: Optional[bool] = True
    status_operasional: Optional[str] = "AKTIF"
    status_sk: Optional[str] = "DEFINITIF"
    dokumen_referensi_sementara: Optional[str] = None
    tampil_di_disposisi_cetak: Optional[bool] = True
    keterangan_transisi: Optional[str] = None
    tanggal_mulai_transisi: Optional[str] = None
    tanggal_selesai_transisi: Optional[str] = None
    pengganti_sementara_id: Optional[int] = None

class PegawaiUpdateRequest(BaseModel):
    nip: Optional[str] = None
    nama_lengkap: Optional[str] = None
    nama_gelar: Optional[str] = None
    pangkat_gol: Optional[str] = None
    golongan: Optional[str] = None
    status_kepegawaian: Optional[str] = None
    jabatan_fungsional: Optional[str] = None
    peran_organisasi: Optional[str] = None
    tim_kerja_id: Optional[int] = None
    surat_tugas_id: Optional[int] = None
    urutan: Optional[int] = None
    is_active: Optional[bool] = None
    status_operasional: Optional[str] = None
    status_sk: Optional[str] = None
    dokumen_referensi_sementara: Optional[str] = None
    tampil_di_disposisi_cetak: Optional[bool] = None
    keterangan_transisi: Optional[str] = None
    tanggal_mulai_transisi: Optional[str] = None
    tanggal_selesai_transisi: Optional[str] = None
    pengganti_sementara_id: Optional[int] = None

class SuratTugasUpdateRequest(BaseModel):
    nomor_surat_tugas: Optional[str] = None
    tanggal_penetapan: Optional[str] = None
    pejabat_penetap: Optional[str] = None
    nama_pejabat: Optional[str] = None
    tahun_anggaran: Optional[int] = None

@router.get("/puu/pegawai")
async def get_all_puu_pegawai(tim_id: Optional[int] = None, active_only: bool = False):
    """List all personnel in Master PUU."""
    sql = """
        SELECT 
            p.id,
            p.nip,
            p.nama_lengkap,
            p.nama_gelar,
            p.pangkat_gol,
            p.golongan,
            p.status_kepegawaian,
            p.status_sk,
            p.dokumen_referensi_sementara,
            p.tampil_di_disposisi_cetak,
            p.jabatan_fungsional,
            p.peran_organisasi,
            p.status_operasional,
            p.keterangan_transisi,
            p.tanggal_mulai_transisi,
            p.tanggal_selesai_transisi,
            p.pengganti_sementara_id,
            plt.nama_gelar AS pengganti_nama_gelar,
            p.tim_kerja_id,
            t.nama_tim,
            t.singkatan AS tim_singkatan,
            p.surat_tugas_id,
            p.urutan,
            p.is_active,
            p.created_at,
            p.updated_at
        FROM master_puu_pegawai p
        LEFT JOIN master_puu_tim_kerja t ON p.tim_kerja_id = t.id
        LEFT JOIN master_puu_pegawai plt ON p.pengganti_sementara_id = plt.id
        WHERE 1=1
    """
    params = []
    if tim_id:
        sql += " AND p.tim_kerja_id = %s"
        params.append(tim_id)
    if active_only:
        sql += " AND p.is_active = TRUE AND p.status_operasional = 'AKTIF'"

    sql += """ ORDER BY 
        CASE p.peran_organisasi
            WHEN 'PENANGGUNG_JAWAB' THEN 1
            WHEN 'KETUA_TIM' THEN 2
            WHEN 'ANGGOTA' THEN 3
            ELSE 4
        END,
        p.tim_kerja_id ASC NULLS FIRST, 
        p.urutan ASC, 
        p.id ASC;"""

    rows = execute_query(sql, params)
    return {"status": "success", "data": rows or []}

@router.post("/puu/pegawai")
async def create_puu_pegawai(payload: PegawaiCreateRequest):
    """Create new pegawai in Master PUU."""
    sql = """
        INSERT INTO master_puu_pegawai (
            nip, nama_lengkap, nama_gelar, pangkat_gol, golongan, 
            status_kepegawaian, jabatan_fungsional, peran_organisasi, 
            tim_kerja_id, surat_tugas_id, urutan, is_active,
            status_operasional, status_sk, dokumen_referensi_sementara,
            tampil_di_disposisi_cetak, keterangan_transisi, tanggal_mulai_transisi,
            tanggal_selesai_transisi, pengganti_sementara_id
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        ) RETURNING *;
    """
    params = [
        payload.nip.strip(),
        payload.nama_lengkap.strip(),
        payload.nama_gelar.strip(),
        payload.pangkat_gol,
        payload.golongan,
        payload.status_kepegawaian,
        payload.jabatan_fungsional,
        payload.peran_organisasi,
        payload.tim_kerja_id,
        payload.surat_tugas_id or 1,
        payload.urutan or 1,
        payload.is_active if payload.is_active is not None else True,
        payload.status_operasional or "AKTIF",
        payload.status_sk or "DEFINITIF",
        payload.dokumen_referensi_sementara,
        payload.tampil_di_disposisi_cetak if payload.tampil_di_disposisi_cetak is not None else True,
        payload.keterangan_transisi,
        payload.tanggal_mulai_transisi or None,
        payload.tanggal_selesai_transisi or None,
        payload.pengganti_sementara_id,
    ]
    try:
        rows = execute_query(sql, params)
        return {"status": "success", "message": "Pegawai berhasil ditambahkan", "data": rows[0] if rows else None}
    except Exception as e:
        logger.error("Gagal menambah pegawai PUU: %s", scrub_sensitive(e))
        return {"status": "error", "message": "Gagal menambahkan data pegawai"}

@router.put("/puu/pegawai/{pegawai_id}")
async def update_puu_pegawai(pegawai_id: int, payload: PegawaiUpdateRequest):
    """Update pegawai details, team assignment, or transition/mutation status."""
    rows = execute_query("SELECT * FROM master_puu_pegawai WHERE id = %s", [pegawai_id])
    if not rows:
        return {"status": "error", "message": "Pegawai tidak ditemukan"}
    
    current = rows[0]

    sql = """
        UPDATE master_puu_pegawai
        SET 
            nip = COALESCE(%s, nip),
            nama_lengkap = COALESCE(%s, nama_lengkap),
            nama_gelar = COALESCE(%s, nama_gelar),
            pangkat_gol = COALESCE(%s, pangkat_gol),
            golongan = COALESCE(%s, golongan),
            status_kepegawaian = COALESCE(%s, status_kepegawaian),
            jabatan_fungsional = COALESCE(%s, jabatan_fungsional),
            peran_organisasi = COALESCE(%s, peran_organisasi),
            tim_kerja_id = %s,
            surat_tugas_id = COALESCE(%s, surat_tugas_id),
            urutan = COALESCE(%s, urutan),
            is_active = COALESCE(%s, is_active),
            status_operasional = COALESCE(%s, status_operasional),
            status_sk = COALESCE(%s, status_sk),
            dokumen_referensi_sementara = COALESCE(%s, dokumen_referensi_sementara),
            tampil_di_disposisi_cetak = COALESCE(%s, tampil_di_disposisi_cetak),
            keterangan_transisi = COALESCE(%s, keterangan_transisi),
            tanggal_mulai_transisi = %s,
            tanggal_selesai_transisi = %s,
            pengganti_sementara_id = %s,
            updated_at = NOW()
        WHERE id = %s
        RETURNING *;
    """
    params = [
        payload.nip,
        payload.nama_lengkap,
        payload.nama_gelar,
        payload.pangkat_gol,
        payload.golongan,
        payload.status_kepegawaian,
        payload.jabatan_fungsional,
        payload.peran_organisasi,
        payload.tim_kerja_id if payload.tim_kerja_id is not None else current.get("tim_kerja_id"),
        payload.surat_tugas_id,
        payload.urutan,
        payload.is_active,
        payload.status_operasional,
        payload.status_sk,
        payload.dokumen_referensi_sementara,
        payload.tampil_di_disposisi_cetak,
        payload.keterangan_transisi,
        payload.tanggal_mulai_transisi if payload.tanggal_mulai_transisi is not None else current.get("tanggal_mulai_transisi"),
        payload.tanggal_selesai_transisi if payload.tanggal_selesai_transisi is not None else current.get("tanggal_selesai_transisi"),
        payload.pengganti_sementara_id if payload.pengganti_sementara_id is not None else current.get("pengganti_sementara_id"),
        pegawai_id,
    ]

    try:
        updated = execute_query(sql, params)
        return {"status": "success", "message": "Data pegawai berhasil diperbarui", "data": updated[0] if updated else None}
    except Exception as e:
        logger.error("Gagal memperbarui pegawai PUU %s: %s", pegawai_id, scrub_sensitive(e))
        return {"status": "error", "message": "Gagal memperbarui data pegawai"}

@router.delete("/puu/pegawai/{pegawai_id}")
async def delete_puu_pegawai(pegawai_id: int):
    """Deactivate or soft-delete pegawai."""
    try:
        execute_query("UPDATE master_puu_pegawai SET is_active = FALSE, updated_at = NOW() WHERE id = %s", [pegawai_id], fetch=False)
        return {"status": "success", "message": "Pegawai berhasil dinonaktifkan"}
    except Exception as e:
        logger.error("Gagal menonaktifkan pegawai PUU %s: %s", pegawai_id, scrub_sensitive(e))
        return {"status": "error", "message": "Gagal menonaktifkan pegawai"}

@router.get("/puu/tim")
async def get_all_puu_tim():
    """List all PUU working groups (Tim Kerja)."""
    rows = execute_query("SELECT * FROM master_puu_tim_kerja WHERE is_active = TRUE ORDER BY urutan ASC")
    return {"status": "success", "data": rows or []}

@router.get("/puu/surat-tugas")
async def get_puu_surat_tugas():
    """Get active Surat Tugas SK metadata."""
    rows = execute_query("SELECT * FROM master_puu_surat_tugas WHERE is_active = TRUE ORDER BY id DESC LIMIT 1")
    return {"status": "success", "data": rows[0] if rows else None}

@router.put("/puu/surat-tugas/{id}")
async def update_puu_surat_tugas(id: int, payload: SuratTugasUpdateRequest):
    """Update Surat Tugas SK metadata."""
    sql = """
        UPDATE master_puu_surat_tugas
        SET 
            nomor_surat_tugas = COALESCE(%s, nomor_surat_tugas),
            tanggal_penetapan = COALESCE(%s, tanggal_penetapan),
            pejabat_penetap = COALESCE(%s, pejabat_penetap),
            nama_pejabat = COALESCE(%s, nama_pejabat),
            tahun_anggaran = COALESCE(%s, tahun_anggaran),
            updated_at = NOW()
        WHERE id = %s
        RETURNING *;
    """
    params = [
        payload.nomor_surat_tugas,
        payload.tanggal_penetapan,
        payload.pejabat_penetap,
        payload.nama_pejabat,
        payload.tahun_anggaran,
        id
    ]
    try:
        updated = execute_query(sql, params)
        return {"status": "success", "message": "Surat tugas berhasil diperbarui", "data": updated[0] if updated else None}
    except Exception as e:
        return {"status": "error", "message": str(e)}
