from fastapi import APIRouter, Query
from typing import Optional, List, Dict, Any
from src.database import execute_query
from src.services.logic_service import CorrespondenceLogicService
import re as _re

router = APIRouter(prefix="/api/arsip", tags=["arsip"])
logic_service = CorrespondenceLogicService()

# ── Nama bulan Indonesia ─────────────────────────────────────────────────────
_BULAN = ["", "Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def _format_tanggal(date_str: str) -> str:
    """Ubah '6/1' → '6 Jan', '12/11' → '12 Nov'."""
    try:
        parts = date_str.split("/")
        day = int(parts[0])
        month = int(parts[1])
        if 1 <= month <= 12:
            return f"{day} {_BULAN[month]}"
    except Exception:
        pass
    return date_str


def parse_posisi_human_readable(posisi_str: str, unit_map: Dict[str, str], action_map: Dict[str, str]) -> Dict[str, Any]:
    """
    Ubah string posisi mentah menjadi steps yang terbaca manusia.

    Contoh input : "SES 6/1 KOREKSI 6/1 SES 7/1 TTD 8/1"
    Contoh steps :
        [
          { unit: "SES", unit_label: "Sekretaris Dirjen", aksi: "", aksi_label: "Diterima", tanggal: "6 Jan" },
          { unit: "SES", unit_label: "Sekretaris Dirjen", aksi: "KOREKSI", aksi_label: "Koreksi / Perbaikan", tanggal: "6 Jan" },
          { unit: "SES", unit_label: "Sekretaris Dirjen", aksi: "", aksi_label: "Diterima", tanggal: "7 Jan" },
          { unit: "",    unit_label: "",                  aksi: "TTD",    aksi_label: "Tanda Tangan", tanggal: "8 Jan" },
        ]
    summary : "Tanda Tangan — 8 Jan"
    """
    if not posisi_str or str(posisi_str).strip().upper() in ("NULL", "-", ""):
        return {"steps": [], "summary": "-", "full_text": "-", "raw": posisi_str or ""}

    # Token: angka/tanggal (D/M) atau kata
    token_pattern = _re.compile(r'(\d{1,2}/\d{1,2})|([A-Za-z][A-Za-z0-9]*)', _re.IGNORECASE)
    tokens = [(m.group(1), m.group(2)) for m in token_pattern.finditer(posisi_str)]

    UNITS_SET = set(unit_map.keys())
    ACTIONS_SET = set(action_map.keys())

    steps: List[Dict[str, Any]] = []
    # State saat parsing
    pending_unit: str = ""
    pending_action: str = ""

    def _make_step(unit: str, action: str, date_str: str) -> Dict[str, Any]:
        unit_label = unit_map.get(unit.upper(), unit) if unit else ""
        action_label = action_map.get(action.upper(), action) if action else "Diterima"
        date_label = _format_tanggal(date_str) if date_str else "-"
        # Buat label ringkas
        parts = []
        if unit_label:
            parts.append(unit_label)
        parts.append(action_label)
        label = " — ".join(parts) + f" ({date_label})"
        return {
            "unit": unit,
            "unit_label": unit_label,
            "aksi": action,
            "aksi_label": action_label,
            "tanggal_raw": date_str,
            "tanggal": date_label,
            "label": label,
        }

    for date_tok, word_tok in tokens:
        if date_tok:
            # Setiap kali ada tanggal → buat step dari pending state
            steps.append(_make_step(pending_unit, pending_action, date_tok))
            # Reset untuk step berikutnya
            pending_unit = ""
            pending_action = ""
        elif word_tok:
            w = word_tok.upper()
            if w in UNITS_SET:
                pending_unit = w
            elif w in ACTIONS_SET:
                pending_action = w
            # Kata lain (nama, keterangan) diabaikan

    # Flush sisa jika ada unit/aksi yang belum dapat tanggal
    if pending_unit or pending_action:
        steps.append(_make_step(pending_unit, pending_action, ""))

    if not steps:
        return {"steps": [], "summary": posisi_str, "full_text": posisi_str, "raw": posisi_str}

    # Summary = step terakhir yang paling informatif
    last = steps[-1]
    summary = last["label"]

    # Full text: narasi berurutan
    full_text = " → ".join(
        f"{s['unit_label']} [{s['aksi_label']}] {s['tanggal']}"
        if s['unit_label'] else f"[{s['aksi_label']}] {s['tanggal']}"
        for s in steps
    )

    return {
        "steps": steps,
        "summary": summary,
        "full_text": full_text,
        "raw": posisi_str,
    }


@router.get("/surat-keluar-puu")
@router.get("/puu-vault")
async def get_surat_keluar_puu(q: Optional[str] = None):
    """Surat Keluar PUU — hanya surat dari Substansi Perundang-Undangan.
    Filter: nomor_nd berakhiran '/PUU' (case-insensitive).
    """
    master_rows = execute_query("SELECT kategori, kode, label FROM master_istilah WHERE aktif = true")
    unit_map = {r['kode']: r['label'] for r in master_rows if r['kategori'] == 'UNIT'}
    action_map = {r['kode']: r['label'] for r in master_rows if r['kategori'] == 'AKSI'}

    sql = """
        SELECT
            s.*,
            s.hal as spreadsheet_hal,
            u.hal as ocr_hal,
            u.confidence_score,
            u.source_url,
            u.is_human_corrected,
            u.nomor_surat as ocr_nomor,
            u.id as unified_id,
            r.posisi as raw_posisi,
            r.diteruskan_kepada as raw_diteruskan_kepada
        FROM surat_keluar_puu s
        LEFT JOIN mcp_korespondensi_unified u ON REPLACE(LOWER(s.nomor_nd), ' ', '') = REPLACE(LOWER(u.nomor_surat), ' ', '')
        LEFT JOIN korespondensi_raw_pool r ON s.raw_pool_id = r.id
        WHERE s.nomor_nd ~* '/PUU\\s*$'
    """
    params = []
    if q:
        sql += " AND (s.hal ILIKE %s OR s.nomor_nd ILIKE %s OR r.posisi ILIKE %s OR r.diteruskan_kepada ILIKE %s)"
        params = [f"%{q}%", f"%{q}%", f"%{q}%", f"%{q}%"]

    sql += " ORDER BY s.tanggal_surat DESC NULLS LAST LIMIT 100"

    rows = execute_query(sql, params)

    parsed_rows = []
    for r in (rows or []):
        r_dict = dict(r)
        r_dict['nomor_surat'] = r.get('nomor_nd')
        r_dict['tanggal'] = r.get('tanggal_surat').isoformat() if r.get('tanggal_surat') else '-'
        r_dict['doc_id'] = r.get('unique_id')
        r_dict['hal_sheet'] = r.get('spreadsheet_hal')
        r_dict['hal_ocr'] = r.get('ocr_hal')
        r_dict['status_pengiriman'] = r.get('status_pengiriman', '-')

        # ── Resolusi tujuan (prioritas: kolom tujuan > diteruskan_kepada) ────
        tujuan_val = (r.get('tujuan') or '').strip()
        if not tujuan_val:
            tujuan_val = (r.get('raw_diteruskan_kepada') or '').strip()

        # ── Parse posisi → human-readable ────────────────────────────────────
        posisi_raw = (r.get('raw_posisi') or '').strip()
        posisi_parsed = parse_posisi_human_readable(posisi_raw, unit_map, action_map)
        r_dict['posisi_raw'] = posisi_raw or '-'
        r_dict['posisi_steps'] = posisi_parsed['steps']
        r_dict['posisi_summary'] = posisi_parsed['summary']
        r_dict['posisi_full'] = posisi_parsed['full_text']

        # Fallback tujuan → ringkasan posisi jika masih kosong
        if not tujuan_val:
            tujuan_val = posisi_parsed['summary']

        r_dict['tujuan'] = tujuan_val or '-'
        r_dict['signer_name'] = tujuan_val or '-'

        p = logic_service.parse_nomor_nd(r.get('nomor_nd', '') or '')
        r_dict['kode'] = p.get('kode_klasifikasi', '-')
        r_dict['nomor_urut_nd'] = p.get('nomor_urut', '-')
        r_dict['unit_nd'] = p.get('unit_pengolah', '-')

        # ── Cek Status TTD / Selesai ────────────────────────────────────
        raw_status = (r.get('status_pengiriman') or '').strip()
        has_ttd = any(step.get('aksi') == 'TTD' for step in posisi_parsed['steps'])
        
        if has_ttd or raw_status in ('Selesai / Siap Dikirim', 'Arsip Final'):
            r_dict['status_pengiriman'] = 'Telah Ditandatangani'
            r_dict['is_selesai'] = True
        elif not raw_status or raw_status == '-':
            if any(step.get('aksi') in ('KOREKSI', 'REVISI') for step in posisi_parsed['steps']):
                r_dict['status_pengiriman'] = 'Proses Koreksi / Paraf'
            else:
                r_dict['status_pengiriman'] = 'Dalam Proses'
            r_dict['is_selesai'] = False
        else:
            r_dict['status_pengiriman'] = raw_status
            r_dict['is_selesai'] = False

        parsed_rows.append(r_dict)

    return {"status": "success", "data": parsed_rows, "total": len(parsed_rows)}


@router.get("/korespondensi")
async def get_arsip_korespondensi(
    tahun: Optional[int] = Query(default=None, description="Filter tahun (2024 atau 2025)"),
    q: str = "",
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
):
    """
    Mengambil arsip korespondensi surat tahun lama (2024–2025) yang dipetakan ke modul Arsip.
    """
    base_where = """
        (
            unique_id LIKE 'supabase_ula:2024%%'
            OR unique_id LIKE 'supabase_ula:2025%%'
            OR EXTRACT(YEAR FROM COALESCE(tanggal_surat, tanggal_diterima_ula)) < 2026
        )
    """
    sql = f"""
        SELECT
            id,
            unique_id,
            CASE
                WHEN unique_id LIKE 'supabase_ula:2024%%' THEN 2024
                WHEN unique_id LIKE 'supabase_ula:2025%%' THEN 2025
                ELSE EXTRACT(YEAR FROM COALESCE(tanggal_surat, tanggal_diterima_ula))::INT
            END AS tahun,
            no_agenda_dispo,
            nomor_nd AS nomor_surat,
            tanggal_surat,
            tanggal_diterima_ula,
            dari AS asal_surat,
            hal,
            diteruskan_kepada,
            posisi AS arahan_lanjut,
            catatan,
            drive_file_url,
            filter_reason,
            created_at
        FROM surat_masuk_puu_eksternal
        WHERE {base_where}
    """
    params: List[Any] = []

    if tahun in (2024, 2025):
        sql += " AND (unique_id LIKE %s OR EXTRACT(YEAR FROM COALESCE(tanggal_surat, tanggal_diterima_ula)) = %s)"
        params.extend([f"supabase_ula:{tahun}%", tahun])

    if q:
        robust_q = q.replace(".", "%").replace(" ", "%")
        sql += " AND (nomor_nd ILIKE %s OR dari ILIKE %s OR hal ILIKE %s OR no_agenda_dispo ILIKE %s)"
        p = f"%{robust_q}%"
        params.extend([p, p, p, p])

    sql += " ORDER BY COALESCE(tanggal_surat, tanggal_diterima_ula) DESC NULLS LAST, id DESC LIMIT %s OFFSET %s"
    params.extend([limit, offset])

    rows = execute_query(sql, params) or []

    stats_rows = execute_query(f"""
        SELECT
            COUNT(*) AS total,
            COUNT(*) FILTER (WHERE unique_id LIKE 'supabase_ula:2024%%' OR EXTRACT(YEAR FROM COALESCE(tanggal_surat, tanggal_diterima_ula)) = 2024) AS y2024,
            COUNT(*) FILTER (WHERE unique_id LIKE 'supabase_ula:2025%%' OR EXTRACT(YEAR FROM COALESCE(tanggal_surat, tanggal_diterima_ula)) = 2025) AS y2025
        FROM surat_masuk_puu_eksternal
        WHERE {base_where}
    """)
    stats = stats_rows[0] if stats_rows else {"total": 0, "y2024": 0, "y2025": 0}

    return {
        "status": "success",
        "data": rows,
        "count": len(rows),
        "stats": stats,
    }


@router.get("/{category}")
async def get_arsip_category(category: str, q: Optional[str] = None):
    cat_map = {
        "puu": "STRICT_ARSIP_PUU",
        "sekretaris": "STRICT_ARSIP_SEKRETARIS",
        "dirjen": "STRICT_ARSIP_DIRJEN"
    }

    if category.lower() not in cat_map:
        return {"status": "error", "message": "Kategori arsip tidak ditemukan"}

    target_namespace = cat_map[category.lower()]

    sql = """
        SELECT DISTINCT ON (u.file_hash)
            u.*,
            v.namespace,
            CAST(COALESCE(u.confidence_score, v.confidence_score) AS FLOAT) as ai_conf_display
        FROM mcp_korespondensi_unified u
        JOIN vision_results v ON u.file_hash = v.file_hash
        WHERE u.status = 'FINAL'
          AND u.ocr_method IN ('ocr', 'pdf+ocr', 'google_vision_high_fidelity', 'vision-spatial', 'pdf+ocr+doctr')
          AND v.namespace = %s
    """
    params = [target_namespace]

    if q:
        sql += " AND (u.hal ILIKE %s OR u.nomor_surat ILIKE %s OR u.signer_name ILIKE %s)"
        params.extend([f"%{q}%", f"%{q}%", f"%{q}%"])

    inner_sql = sql + " ORDER BY u.file_hash, u.processed_at DESC"
    final_sql = f"SELECT * FROM ({inner_sql}) AS sub ORDER BY tanggal_iso DESC NULLS LAST LIMIT 100"

    rows = execute_query(final_sql, params)

    if rows:
        for row in rows:
            row['tanggal_display'] = logic_service.format_display_date(row.get('tanggal'))
            anomaly_res = logic_service.detect_metadata_anomalies(row.get('tanggal'), row.get('nomor_surat'))
            row['anomaly'] = anomaly_res

    return {"status": "success", "data": rows}
