"""
Dashboard API Router
Menyediakan endpoint untuk data ringkasan dashboard terintegrasi:
- Disposisi PUU live metrics (Total, Belum Proses, Dalam Proses, Selesai)
- Korespondensi metrics (Eksternal, Internal, Surat Keluar, Substansi, Raw Pool)
- Visualisasi Distribusi dan Aktivitas Terkini
"""

from datetime import datetime
from typing import Any, List, Dict
from fastapi import APIRouter
from src.database import execute_query
from src.services.sync_service import get_stats, get_personnel_stats
from src.services.personnel import get_hukum_pics
import logging

logger = logging.getLogger("dashboard_router")

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


def _format_relative_time(dt_value: Any) -> str:
    """Mengkonversi datetime/date/string menjadi format ramah waktu (mis. '2 jam lalu')."""
    if not dt_value:
        return "Baru saja"
    try:
        if isinstance(dt_value, str):
            # Parse ISO or standard date string
            cleaned = dt_value.replace("Z", "+00:00")
            if "T" in cleaned:
                dt_value = datetime.fromisoformat(cleaned)
            else:
                dt_value = datetime.strptime(cleaned[:10], "%Y-%m-%d")
        
        now = datetime.now(tz=dt_value.tzinfo) if getattr(dt_value, 'tzinfo', None) else datetime.now()
        delta = now - dt_value
        seconds = int(delta.total_seconds())
        if seconds < 0:
            return "Hari ini"
        elif seconds < 60:
            return "Baru saja"
        elif seconds < 3600:
            return f"{seconds // 60} menit lalu"
        elif seconds < 86400:
            return f"{seconds // 3600} jam lalu"
        elif seconds < 604800:
            return f"{delta.days} hari lalu"
        else:
            return dt_value.strftime("%d %b %Y")
    except Exception:
        return str(dt_value)[:10] if dt_value else "Hari ini"


def _build_activities() -> List[Dict[str, Any]]:
    """
    Mengambil aktivitas nyata terbaru dari lembar disposisi dan surat masuk eksternal/internal.
    """
    try:
        rows = execute_query("""
            SELECT 
                d.id,
                COALESCE(d.agenda_puu, d.no_agenda_ses, d.unique_id, CONCAT('DSP-', d.id)) AS nomor,
                COALESCE(d.perihal, '-') AS perihal,
                COALESCE(d.direktorat, '-') AS sumber,
                COALESCE(d.status, 'belum_proses') AS status,
                COALESCE(d.updated_at, d.created_at) AS tgl
            FROM lembar_disposisi d
            ORDER BY COALESCE(d.updated_at, d.created_at) DESC NULLS LAST
            LIMIT 8;
        """)

        activities = []
        for r in (rows or []):
            nomor = r.get("nomor") or ""
            perihal = r.get("perihal") or ""
            sumber = r.get("sumber") or ""
            status = (r.get("status") or "").lower()

            if "selesai" in status:
                icon = "CheckSquare"
                color = "text-emerald-500"
            elif "proses" in status:
                icon = "FileText"
                color = "text-blue-500"
            else:
                icon = "Mail"
                color = "text-amber-500"

            text_display = f"[{nomor}] {sumber} — {perihal[:65]}{'...' if len(perihal) > 65 else ''}"

            activities.append({
                "id": str(r.get("id")),
                "text": text_display,
                "time": _format_relative_time(r.get("tgl")),
                "icon": icon,
                "color": color,
                "status": status,
            })
        return activities
    except Exception as e:
        logger.error(f"Failed to build activities: {e}")
        return []


def _build_chart_data() -> List[Dict[str, Any]]:
    """
    Mengambil distribusi surat per unit/direktorat asal dari lembar_disposisi.
    """
    try:
        rows = execute_query("""
            SELECT 
                COALESCE(NULLIF(TRIM(direktorat), ''), 'Lainnya') AS bidang,
                COUNT(*) AS jumlah
            FROM lembar_disposisi
            GROUP BY bidang
            ORDER BY jumlah DESC
            LIMIT 7;
        """)

        if rows:
            return [{"bidang": r.get("bidang") or "Lainnya", "jumlah": int(r.get("jumlah") or 0)} for r in rows]

        # Fallback ke surat_masuk_puu_internal
        fallback_rows = execute_query("""
            SELECT 
                COALESCE(NULLIF(TRIM(SPLIT_PART(dari, ' - ', 2)), ''), 'Lainnya') AS bidang,
                COUNT(*) AS jumlah
            FROM surat_masuk_puu_internal
            WHERE dari IS NOT NULL
            GROUP BY bidang
            ORDER BY jumlah DESC
            LIMIT 7;
        """)
        return [{"bidang": r.get("bidang") or "Lainnya", "jumlah": int(r.get("jumlah") or 0)} for r in (fallback_rows or [])]
    except Exception as e:
        logger.error(f"Failed to build chart data: {e}")
        return []


def _fetch_all_live_metrics() -> Dict[str, Any]:
    """
    Kueri tunggal komprehensif ke database untuk memperoleh seluruh metrik riil:
    - Lembar Disposisi (Total, Belum Proses, Dalam Proses, Selesai)
    - Surat Eksternal, Internal, Surat Keluar PUU, Substansi PUU, dan Raw Pool
    """
    metrics = {
        # Disposisi Core Stats
        "total_disposisi": 0,
        "disposisi_belum_proses": 0,
        "disposisi_dalam_proses": 0,
        "disposisi_selesai": 0,
        
        # Korespondensi Counts
        "total_surat_masuk": 0,
        "surat_eksternal": 0,
        "surat_internal": 0,
        "surat_keluar_puu": 0,
        "surat_substansi_puu": 0,
        "total_arsip_raw": 0,
        
        # User/Compatibility Aliases
        "surat_masuk_untuk_saya": 0,
        "surat_keluar_saya": 0,
        "agenda_saya": 0,
        "tindak_lanjut_pending_saya": 0,
        "kegiatan_bidang_saya": 0,
        "laporan_saya": 0,
    }

    try:
        # 1. Lembar Disposisi breakdown
        dispo_rows = execute_query("""
            SELECT 
                COUNT(*) as total,
                COUNT(*) FILTER (WHERE status = 'belum_proses' OR status IS NULL) as belum_proses,
                COUNT(*) FILTER (WHERE status = 'proses') as proses,
                COUNT(*) FILTER (WHERE status = 'selesai') as selesai
            FROM lembar_disposisi;
        """)
        if dispo_rows:
            d = dispo_rows[0]
            metrics["total_disposisi"] = int(d.get("total") or 0)
            metrics["disposisi_belum_proses"] = int(d.get("belum_proses") or 0)
            metrics["disposisi_dalam_proses"] = int(d.get("proses") or 0)
            metrics["disposisi_selesai"] = int(d.get("selesai") or 0)

        # 2. Surat & Arsip table counts
        counts_rows = execute_query("""
            SELECT 
                (SELECT COUNT(*) FROM surat_masuk_puu_eksternal) AS eksternal,
                (SELECT COUNT(*) FROM surat_masuk_puu_internal) AS internal,
                (SELECT COUNT(*) FROM surat_keluar_puu) AS keluar,
                (SELECT COUNT(*) FROM surat_untuk_substansi_puu) AS substansi,
                (SELECT COUNT(*) FROM korespondensi_raw_pool) AS raw_pool;
        """)
        if counts_rows:
            c = counts_rows[0]
            eksternal = int(c.get("eksternal") or 0)
            internal = int(c.get("internal") or 0)
            keluar = int(c.get("keluar") or 0)
            substansi = int(c.get("substansi") or 0)
            raw_pool = int(c.get("raw_pool") or 0)

            metrics["surat_eksternal"] = eksternal
            metrics["surat_internal"] = internal
            metrics["total_surat_masuk"] = eksternal + internal
            metrics["surat_keluar_puu"] = keluar
            metrics["surat_substansi_puu"] = substansi
            metrics["total_arsip_raw"] = raw_pool

        # 3. Compatibility mapping for legacy frontend components
        metrics["surat_masuk_untuk_saya"] = metrics["total_surat_masuk"]
        metrics["surat_keluar_saya"] = metrics["surat_keluar_puu"]
        metrics["agenda_saya"] = metrics["total_disposisi"]
        metrics["tindak_lanjut_pending_saya"] = metrics["disposisi_belum_proses"]
        metrics["kegiatan_bidang_saya"] = metrics["surat_substansi_puu"]
        metrics["laporan_saya"] = metrics["total_arsip_raw"]

    except Exception as e:
        logger.error(f"Failed to fetch live dashboard metrics: {e}")

    return metrics


@router.get("/summary")
async def api_dashboard_summary():
    """
    Endpoint utama dashboard. Mengembalikan seluruh data ringkasan live dari database.
    """
    metrics = _fetch_all_live_metrics()
    chart_data = _build_chart_data()
    activities = _build_activities()
    stats = get_stats()

    return {
        "status": "success",
        "metrics": metrics,
        "chart_data": chart_data,
        "activities": activities,
        "stats": stats,
    }


@router.get("/metrics")
async def api_dashboard_metrics():
    """
    Endpoint aggregate metrics global.
    """
    metrics = _fetch_all_live_metrics()
    chart_data = _build_chart_data()
    activities = _build_activities()

    return {
        "status": "success",
        "metrics": metrics,
        "chart_data": chart_data,
        "activities": activities,
    }
