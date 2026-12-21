"""
clusters.py — REST API Router for Dynamic Legal Policy Clusters & Intelligence Overview
"""
from fastapi import APIRouter, HTTPException, Query
import logging
from typing import Dict, Any, Optional
from ..services.cluster_service import ClusterService
from ..database import execute_query
from ..security import scrub_sensitive

logger = logging.getLogger("clusters")
router = APIRouter(prefix="/api/clusters", tags=["Legal Clusters Intelligence"])

@router.get("/overview")
async def get_clusters_overview():
    """Mengembalikan ringkasan lengkap klaster kebijakan hukum, pilar makro, dan radar urgensi."""
    try:
        data = ClusterService.get_cluster_overview()
        return {
            "status": "success",
            "data": data
        }
    except Exception as e:
        logger.error("Error get_clusters_overview: %s", scrub_sensitive(e))
        raise HTTPException(status_code=500, detail="Gagal memuat ringkasan klaster")

@router.get("/{cluster_id}/letters")
async def get_cluster_letters(
    cluster_id: int,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """Mengambil daftar surat dalam klaster tertentu."""
    try:
        sql = """
            SELECT 
                s.id, s.nomor_nd as nomor_surat, s.dari, s.hal, 
                s.tanggal_surat, s.urgency_level, s.drive_file_url,
                s.is_verified_puu, s.ai_summary_points, s.extracted_metadata,
                s.pdf_processed_at,
                c.cluster_name, c.macro_pillar, c.color_scheme
            FROM surat_masuk_puu_eksternal s
            JOIN legal_cluster_registry c ON s.primary_cluster_id = c.id
            WHERE c.id = %s
            ORDER BY s.id DESC
            LIMIT %s OFFSET %s;
        """
        rows = execute_query(sql, (cluster_id, limit, offset))
        total_row = execute_query("SELECT COUNT(*) as total FROM surat_masuk_puu_eksternal WHERE primary_cluster_id = %s;", (cluster_id,))
        
        return {
            "status": "success",
            "cluster_id": cluster_id,
            "total": total_row[0]["total"] if total_row else 0,
            "data": rows
        }
    except Exception as e:
        logger.error("Error get_cluster_letters(%s): %s", cluster_id, scrub_sensitive(e))
        raise HTTPException(status_code=500, detail="Gagal mengambil daftar surat klaster")

@router.post("/classify-all")
async def classify_all_letters():
    """Jalankan klasifikasi ulang seluruh surat ke dalam klaster dinamis."""
    try:
        res = ClusterService.classify_all_letters()
        return {
            "status": "success",
            "message": "Klasifikasi ulang klaster hukum berhasil.",
            "data": res
        }
    except Exception as e:
        logger.error("Error classify_all_letters: %s", scrub_sensitive(e))
        raise HTTPException(status_code=500, detail="Gagal menjalankan klasifikasi klaster")
