"""
Perkakas Intake Berkas ULA Non-SRIKANDI.

Mencatat penerimaan awal berkas fisik/kurir/WA, membaca metadata lampiran PDF otomatis
(termasuk Auto-OCR untuk berkas scan fisik), mendukung mode preview sebelum komit,
mengarsipkan & mengompres berkas scan, menerbitkan nomor resi tanda terima,
serta menyinkronkan ke SQLite WAL, Tabel Supabase, dan Supabase Storage Bucket.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
import uuid

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.ula.tools.db import (
    get_single_intake,
    get_ula_db,
    init_ula_db_schema,
    query_intake_records,
    update_intake_status,
)
from servers.ula.tools.path_guard import is_safe_path
from servers.ula.tools.pdf_extractor import (
    archive_and_compress_ula_pdf,
    extract_pdf_and_parse_metadata,
)
from servers.ula.tools.register_engine import (
    allocate_register_number,
    get_register_sequences_summary,
    preview_next_register_number,
)
from servers.ula.tools.supabase_client import push_intake_to_supabase, update_supabase_intake_status
from servers.paths import REPO_ROOT_STR

logger = logging.getLogger(__name__)

_LIBRECHAT_UPLOADS_DIR = Path(f"{REPO_ROOT_STR}/storage/librechat/uploads")
_ULA_ATTACHMENTS_DIR = Path(f"{REPO_ROOT_STR}/storage/ula_discovery/attachments")


def _resolve_upload_path(lampiran_path: str) -> str:
    """Resolusi otomatis jalur file PDF dari unggahan LibreChat atau lampiran ULA."""
    clean = lampiran_path.strip()
    if not clean:
        return clean

    direct = Path(clean)
    if direct.is_absolute() and direct.is_file() and is_safe_path(clean):
        return clean

    candidates: list[Path] = []
    for base_dir in (_LIBRECHAT_UPLOADS_DIR, _ULA_ATTACHMENTS_DIR):
        if base_dir.is_dir():
            candidates.extend(p for p in base_dir.rglob("*.pdf") if p.is_file())

    if not candidates:
        return clean

    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    lower_clean = clean.lower()
    if lower_clean in {"latest", "terbaru", "lampiran.pdf", "berkas.pdf"}:
        return str(candidates[0])

    target_name = Path(clean).name.lower()
    if "__" in target_name:
        target_name = target_name.split("__", 1)[1]

    for p in candidates:
        pname = p.name.lower()
        if pname == target_name or pname.endswith("__" + target_name) or target_name in pname:
            return str(p)

    return clean


def _format_structured_verbatim_pages(verbatim_body: str, total_pages: int | None = None) -> str:
    """Memformat teks verbatim mentah menjadi bagian per halaman yang rapi tanpa mengubah isi kata."""
    stripped = (verbatim_body or "").strip()
    if not stripped or stripped == "*[Tidak ada lampiran PDF]*":
        return "*[Tidak ada lampiran PDF]*"

    pages = [p.strip() for p in re.split(r"\n\s*---\s*\n", stripped) if p.strip()]
    if not pages:
        return "*[Tidak ada teks verbatim]*"

    page_total = total_pages if (total_pages and total_pages >= len(pages)) else len(pages)
    rendered_pages: List[str] = []

    for idx, page_text in enumerate(pages, start=1):
        lines = page_text.splitlines()
        quoted_lines: List[str] = []
        for ln in lines:
            clean_ln = ln.rstrip()
            if not clean_ln:
                quoted_lines.append(">")
            else:
                # Pertahankan pemisahan baris asli surat agar rapih saat di-wrap di panel Canvas
                quoted_lines.append(f"> {clean_ln}  ")
        page_block = "\n".join(quoted_lines)
        rendered_pages.append(f"### 📄 Halaman {idx} dari {page_total}\n\n{page_block}")

    return "\n\n---\n\n".join(rendered_pages)


def _build_canvas_markdown(
    *,
    mode_label: str,
    nomor_resi: str,
    kategori: str,
    kanal: str,
    pengirim: str,
    perihal: str,
    sifat: str,
    unit_tujuan: str,
    extracted_meta: Dict[str, Any],
    intake_id: str = "DRAFT-PREVIEW",
) -> str:
    """Menyusun dokumen Canvas Markdown (Sovereign Metadata + Verbatim Terstruktur) untuk panel kanan LibreChat."""
    heur = extracted_meta.get("metadata_terekstrak", {}) if "metadata_terekstrak" in extracted_meta else extracted_meta.get("metadata_heuristics", {})
    sha256_val = extracted_meta.get("source_sha256", "-")
    retention_val = extracted_meta.get("verbatim_retention_pct", 100.0)
    method_val = extracted_meta.get("method", "-")
    total_pages = extracted_meta.get("total_pages")
    arketipe = heur.get("arketipe_dokumen", "SURAT_DINAS_MASUK")
    no_surat = heur.get("nomor_surat") or "-"
    tgl_surat = heur.get("tanggal_surat") or "-"
    penandatangan = heur.get("penandatangan") or "-"
    tujuan_surat = heur.get("tujuan_surat") or "-"
    tembusan_list = heur.get("tembusan") or []
    tembusan_str = "<br>".join(f"• {t}" for t in tembusan_list) if tembusan_list else "-"
    unit_list = heur.get("unit_tujuan_list_terdeteksi") or []
    unit_terkait_row = (
        f"| **Unit Terkait (Multi-Unit)** | {', '.join(f'`{u}`' for u in unit_list)} |\n"
        if len(unit_list) > 1
        else ""
    )

    koreksi_list = extracted_meta.get("koreksi_operator") or []
    koreksi_section = ""
    if koreksi_list:
        koreksi_rows = "\n".join(
            f"| `{k.get('waktu_utc', '-')[:19]}` | `{k.get('field', '-')}` | `{k.get('nilai_lama', '-')}` → `{k.get('nilai_baru', '-')}` | {k.get('alasan', '-')} |"
            for k in koreksi_list[-5:]
        )
        koreksi_section = (
            f"\n### 📝 Riwayat Koreksi Metadata Operator\n\n"
            f"| Waktu (UTC) | Field | Perubahan | Alasan |\n"
            f"|:---|:---|:---|:---|\n"
            f"{koreksi_rows}\n"
        )

    verbatim_body = extracted_meta.get("verbatim_full_text") or extracted_meta.get("text_preview") or "*[Tidak ada lampiran PDF]*"
    structured_verbatim = _format_structured_verbatim_pages(verbatim_body, total_pages=total_pages)
    pages_badge = f" | **Halaman:** `{total_pages}`" if total_pages else ""

    return (
        f"# 🏛️ Digital Twin Verbatim — Loket ULA Ditjen Bina Bangda\n\n"
        f"> **Status Dokumen:** `{mode_label}` | **ID Tiket:** `{intake_id}`{pages_badge}  \n"
        f"> **SHA-256 Sumber:** `{sha256_val}`  \n"
        f"> **Fidelitas Verbatim:** `{retention_val}%` (`{method_val}`)\n\n"
        f"---\n\n"
        f"## 1. Sovereign Metadata & Buku Register\n\n"
        f"| Atribut Register | Nilai Terbaca / Terverifikasi |\n"
        f"|:---|:---|\n"
        f"| **Nomor Resi ULA** | **`{nomor_resi}`** |\n"
        f"| **Arketipe Dokumen** | `{arketipe}` ({kategori}) |\n"
        f"| **Kanal Kedatangan** | `{kanal}` |\n"
        f"| **Nomor Surat Asli** | `{no_surat}` |\n"
        f"| **Tanggal Surat** | `{tgl_surat}` |\n"
        f"| **Sifat Surat** | `{sifat}` |\n"
        f"| **Instansi Pengirim** | {pengirim} |\n"
        f"| **Perihal** | {perihal} |\n"
        f"| **Tujuan pada Surat** | {tujuan_surat} |\n"
        f"| **Pejabat Penandatangan** | {penandatangan} |\n"
        f"| **Tembusan** | {tembusan_str} |\n"
        f"| **Unit Tujuan Bangda (Utama)** | **`{unit_tujuan}`** |\n"
        f"{unit_terkait_row}"
        f"{koreksi_section}\n"
        f"---\n\n"
        f"## 2. Transkripsi Verbatim Sumber (Terstruktur per Halaman)\n\n"
        f"{structured_verbatim}\n"
    )



@register_tool
class ULARegisterIntakeTool(BaseTool):
    """Pencatatan awal penerimaan naskah/surat non-SRIKANDI, Auto-OCR scan PDF, dan penerbitan resi."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_register_intake",
            description=(
                "Mencatat penerimaan awal berkas naskah masuk dari kanal non-SRIKANDI "
                "(loket fisik, kurir, WhatsApp), mengekstrak metadata berkas scan PDF secara otomatis "
                "(Digital Native + Auto-OCR), mengarsipkan & mengunggah berkas fisik ke Supabase Storage, "
                "serta menerbitkan nomor resi tanda terima. Gunakan preview_only=true bila ingin menampilkan "
                "hasil pembacaan OCR ke operator sebelum menyimpan permanen ke buku register."
            ),
            parameters=[
                ToolParameter(
                    name="kanal_asal",
                    type="string",
                    description="Kanal kedatangan berkas: FISIK_LOKET, KURIR, WHATSAPP, atau LAINNYA",
                    required=True,
                ),
                ToolParameter(
                    name="pengirim",
                    type="string",
                    description="Nama instansi/pejabat pengirim naskah (isi '-' agar diisi otomatis dari OCR PDF)",
                    required=True,
                ),
                ToolParameter(
                    name="perihal",
                    type="string",
                    description="Hal / perihal surat (isi '-' agar diisi otomatis dari OCR PDF)",
                    required=True,
                ),
                ToolParameter(
                    name="sifat_surat",
                    type="string",
                    description="Sifat surat: BIASA, PENTING, KILAT, atau RAHASIA",
                    required=False,
                    default="BIASA",
                ),
                ToolParameter(
                    name="unit_tujuan",
                    type="string",
                    description="Unit kerja tujuan di Ditjen Bina Bangda (misal: DIT_SUPD_I, DIT_SUPD_II, DIT_PEIPD, SETDITJEN)",
                    required=False,
                    default="DITJEN_BINA_BANGDA",
                ),
                ToolParameter(
                    name="kategori_berkas",
                    type="string",
                    description=(
                        "Kategori berkas: 'EKSTERNAL' (surat masuk Pemda/K/L/luar, format nomor: 0001/L/YYYY) "
                        "atau 'INTERNAL' (Nota Dinas/telaahan antar-unit Bangda, format nomor: 0001/{unit}/Bangda/YYYY). "
                        "Default: EKSTERNAL"
                    ),
                    required=False,
                    default="EKSTERNAL",
                ),
                ToolParameter(
                    name="lampiran_path",
                    type="string",
                    description="Jalur berkas PDF scan/digital (isi 'latest' untuk berkas PDF yang baru diunggah di LibreChat)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="catatan_loket",
                    type="string",
                    description="Catatan tambahan dari petugas penerima loket ULA",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="preview_only",
                    type="boolean",
                    description=(
                        "Set true untuk hanya mengekstrak & menampilkan preview hasil OCR dan estimasi nomor resi "
                        "tanpa menyimpan ke database (untuk verifikasi operator). Default: false"
                    ),
                    required=False,
                    default=False,
                ),
            ],
            returns="JSON berisikan intake_id, nomor_resi_sementara, metadata_terekstrak, arsip lampiran, dan status_sync_srikandi",
            examples=[
                (
                    '{"kanal_asal": "FISIK_LOKET", "pengirim": "-", "perihal": "-", '
                    '"lampiran_path": "latest", "preview_only": true}'
                ),
                (
                    '{"kanal_asal": "FISIK_LOKET", "pengirim": "Bappeda Prov Jabar", '
                    '"perihal": "Konsultasi Ranperda RTRW", "lampiran_path": "latest", "preview_only": false}'
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        kanal = str(payload.get("kanal_asal", "FISIK_LOKET")).strip().upper()
        pengirim = str(payload.get("pengirim", "")).strip()
        perihal = str(payload.get("perihal", "")).strip()
        sifat = str(payload.get("sifat_surat", "BIASA")).strip().upper()
        unit_tujuan = str(payload.get("unit_tujuan", "DITJEN_BINA_BANGDA")).strip()
        lampiran_path = payload.get("lampiran_path")
        catatan = payload.get("catatan_loket")
        preview_only = bool(payload.get("preview_only", False))

        extracted_meta: Dict[str, Any] = {}
        resolved_pdf_path: str | None = None

        if lampiran_path:
            clean_path = _resolve_upload_path(str(lampiran_path).strip())
            if not is_safe_path(clean_path):
                return ToolResult.failure(f"Jalur berkas lampiran tidak diizinkan: {clean_path}", "UNSAFE_PATH")

            p = Path(clean_path)
            if not p.is_file():
                return ToolResult.failure(f"Berkas lampiran tidak ditemukan: {clean_path}", "FILE_NOT_FOUND")

            resolved_pdf_path = str(p)
            if p.suffix.lower() == ".pdf":
                try:
                    pdf_res = await asyncio.to_thread(extract_pdf_and_parse_metadata, str(p))
                    if pdf_res.get("success"):
                        extracted_meta = pdf_res
                        heuristics = pdf_res.get("metadata_heuristics", {})
                        # Perkaya dari hasil ekstraksi/OCR jika parameter dikosongkan atau diisi '-'
                        if (not pengirim or pengirim == "-") and heuristics.get("pengirim_terdeteksi"):
                            pengirim = heuristics["pengirim_terdeteksi"]
                        if (not perihal or perihal == "-") and heuristics.get("perihal"):
                            perihal = heuristics["perihal"]
                        if sifat == "BIASA" and heuristics.get("sifat_surat"):
                            sifat = heuristics["sifat_surat"]
                        if unit_tujuan == "DITJEN_BINA_BANGDA" and heuristics.get("unit_tujuan_terdeteksi"):
                            unit_tujuan = heuristics["unit_tujuan_terdeteksi"]
                except Exception as exc:
                    logger.warning("Ekstraksi PDF gagal pada intake: %s", exc)
                    extracted_meta["extraction_error"] = str(exc)

        if not preview_only:
            if not pengirim or pengirim == "-":
                return ToolResult.failure("Parameter 'pengirim' wajib diisi atau terdeteksi dari berkas.", "INVALID_PARAMETER")
            if not perihal or perihal == "-":
                return ToolResult.failure("Parameter 'perihal' wajib diisi atau terdeteksi dari berkas.", "INVALID_PARAMETER")

        # Klasifikasi kategori berkas (EKSTERNAL vs INTERNAL)
        kategori_raw = str(payload.get("kategori_berkas", "")).strip().upper()
        if kategori_raw in {"INTERNAL", "EKSTERNAL"}:
            kategori = kategori_raw
        else:
            pengirim_upper = pengirim.upper()
            perihal_upper = perihal.upper()
            is_internal = (
                kanal == "INTERNAL"
                or "NOTA DINAS" in perihal_upper
                or "TELAAHAN" in perihal_upper
                or any(k in pengirim_upper for k in ("SUPD", "PEIPD", "SETDITJEN", "SEKRETARIAT", "SUBDIT"))
            )
            kategori = "INTERNAL" if is_internal else "EKSTERNAL"

        now = datetime.now(timezone.utc)
        unit_for_reg = pengirim if kategori == "INTERNAL" else unit_tujuan

        # Mode Preview: kembalikan hasil ekstraksi OCR dan estimasi nomor register tanpa komit DB
        if preview_only:
            next_seq, next_resi, unit_kode = await asyncio.to_thread(
                preview_next_register_number,
                kategori,
                unit_for_reg,
                now.year,
            )
            disp_pengirim = pengirim if pengirim and pengirim != "-" else "(Belum terdeteksi - mohon sebutkan)"
            disp_perihal = perihal if perihal and perihal != "-" else "(Belum terdeteksi - mohon sebutkan)"
            canvas_md = _build_canvas_markdown(
                mode_label="PREVIEW VERIFIKASI (BELUM DISIMPAN KE DB)",
                nomor_resi=f"{next_resi} (Estimasi)",
                kategori=kategori,
                kanal=kanal,
                pengirim=disp_pengirim,
                perihal=disp_perihal,
                sifat=sifat,
                unit_tujuan=unit_tujuan,
                extracted_meta=extracted_meta,
                intake_id="PREVIEW-VERBATIM",
            )
            return ToolResult.success({
                "mode": "PREVIEW_ONLY",
                "butuh_konfirmasi_operator": True,
                "estimasi_nomor_resi": next_resi,
                "estimasi_nomor_urut": next_seq,
                "kategori_berkas": kategori,
                "unit_kode_register": unit_kode,
                "kanal_asal": kanal,
                "pengirim": disp_pengirim,
                "perihal": disp_perihal,
                "sifat_surat": sifat,
                "unit_tujuan": unit_tujuan,
                "lampiran_path": resolved_pdf_path or lampiran_path,
                "metadata_terekstrak": extracted_meta,
                "canvas_artifact_markdown": canvas_md,
                "instruksi_lanjut": (
                    "WAJIB buka panel Canvas Markdown di sebelah kanan menggunakan sintaks "
                    ":::artifact{identifier=\"ula-digital-twin\" type=\"text/markdown\" title=\"Digital Twin Verbatim - Loket ULA\"} "
                    "yang membungkus isi 'canvas_artifact_markdown' secara utuh! "
                    "Lalu di kolom chat tanyakan apakah petugas loket ULA sudah yakin untuk menyimpan ke buku register."
                ),
            })

        seq_num, nomor_resi, unit_kode = await asyncio.to_thread(
            allocate_register_number,
            kategori,
            unit_for_reg,
            now.year,
        )

        date_str = now.strftime("%Y%m%d")
        unique_suffix = uuid.uuid4().hex[:6].upper()
        intake_id = f"ULA-INTAKE-{date_str}-{unique_suffix}"
        now_iso = now.isoformat()

        # Arsipkan & kompres berkas PDF fisik + Digital Twin Verbatim (.verbatim.md) ke storage permanen ULA
        final_lampiran_path = resolved_pdf_path or (str(lampiran_path) if lampiran_path else None)
        if resolved_pdf_path and Path(resolved_pdf_path).suffix.lower() == ".pdf":
            archive_res = await asyncio.to_thread(
                archive_and_compress_ula_pdf,
                resolved_pdf_path,
                intake_id,
                2.0,
                extracted_meta.get("verbatim_markdown"),
            )
            if archive_res.get("success") and archive_res.get("archived_path"):
                final_lampiran_path = archive_res["archived_path"]
                extracted_meta["archive_info"] = archive_res

        # Pastikan skema tabel tersedia dan simpan rekaman intake
        def _persist_intake() -> None:
            init_ula_db_schema()
            with get_ula_db() as conn:
                conn.execute(
                    """
                    INSERT INTO ula_intake_records (
                        intake_id, nomor_resi_sementara, waktu_registrasi_utc, kanal_asal,
                        pengirim, perihal, sifat_surat, lampiran_path, catatan_loket,
                        metadata_terekstrak_json, status_sync_srikandi, unit_tujuan,
                        kategori_berkas, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        intake_id,
                        nomor_resi,
                        now_iso,
                        kanal,
                        pengirim,
                        perihal,
                        sifat,
                        final_lampiran_path,
                        catatan,
                        json.dumps(extracted_meta, ensure_ascii=False),
                        "PENDING_SRIKANDI_UPLOAD",
                        unit_tujuan,
                        kategori,
                        now_iso,
                    ),
                )

        try:
            await asyncio.to_thread(_persist_intake)
        except Exception as exc:
            logger.error("Gagal menyimpan intake ke database: %s", exc)
            return ToolResult.failure(f"Gagal menyimpan ke database intake: {exc}", "DB_WRITE_ERROR")

        canvas_final_md = _build_canvas_markdown(
            mode_label="TEREGISTRASI RESMI DI BUKU REGISTER ULA",
            nomor_resi=nomor_resi,
            kategori=kategori,
            kanal=kanal,
            pengirim=pengirim,
            perihal=perihal,
            sifat=sifat,
            unit_tujuan=unit_tujuan,
            extracted_meta=extracted_meta,
            intake_id=intake_id,
        )

        data = {
            "intake_id": intake_id,
            "nomor_resi_sementara": nomor_resi,
            "nomor_urut_register": seq_num,
            "kategori_berkas": kategori,
            "unit_kode_register": unit_kode,
            "waktu_registrasi_utc": now_iso,
            "kanal_asal": kanal,
            "pengirim": pengirim,
            "perihal": perihal,
            "sifat_surat": sifat,
            "unit_tujuan": unit_tujuan,
            "catatan_loket": catatan,
            "lampiran_path": final_lampiran_path,
            "metadata_terekstrak": extracted_meta,
            "canvas_artifact_markdown": canvas_final_md,
            "status_sync_srikandi": "PENDING_SRIKANDI_UPLOAD",
        }

        # Asinkron dual-write / sinkronisasi ke Tabel Supabase + Supabase Storage Bucket
        try:
            asyncio.create_task(push_intake_to_supabase(data))
        except Exception as exc:
            logger.debug("Background task push Supabase tidak dapat dijadwalkan: %s", exc)

        return ToolResult.success(data)


@register_tool
class ULASearchIntakeTool(BaseTool):
    """Pencarian dan inspeksi tiket intake berkas masuk ULA non-SRIKANDI."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_search_intake",
            description=(
                "Mencari daftar surat masuk / tiket intake di database loket ULA berdasarkan "
                "intake_id, nomor resi, kata kunci pengirim/perihal, status sinkronisasi SRIKANDI, "
                "kanal asal, atau unit tujuan."
            ),
            parameters=[
                ToolParameter(
                    name="intake_id",
                    type="string",
                    description="ID tiket intake atau nomor resi sementara untuk pencarian spesifik",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="search",
                    type="string",
                    description="Kata kunci pencarian pada pengirim, perihal, nomor resi, atau intake_id",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="status_sync_srikandi",
                    type="string",
                    description="Filter status sinkronisasi: PENDING_SRIKANDI_UPLOAD atau SYNCED_TO_SRIKANDI",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="kanal_asal",
                    type="string",
                    description="Filter kanal kedatangan: FISIK_LOKET, KURIR, EMAIL, atau WHATSAPP",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="unit_tujuan",
                    type="string",
                    description="Filter kode unit kerja tujuan di Ditjen Bina Bangda",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="limit",
                    type="integer",
                    description="Batas jumlah hasil maksimal (default: 20)",
                    required=False,
                    default=20,
                ),
            ],
            returns="Objek JSON berisikan total, limit, offset, dan daftar items tiket intake",
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        intake_id = payload.get("intake_id")
        search = payload.get("search")
        status_sync = payload.get("status_sync_srikandi")
        kanal = payload.get("kanal_asal")
        unit = payload.get("unit_tujuan")
        limit = int(payload.get("limit") or 20)

        if intake_id:
            clean_id = str(intake_id).strip()
            single = await asyncio.to_thread(get_single_intake, clean_id)
            if single is not None:
                return ToolResult.success({"total": 1, "limit": 1, "offset": 0, "items": [single]})
            res = await asyncio.to_thread(query_intake_records, search=clean_id, limit=limit)
            return ToolResult.success(res)

        res = await asyncio.to_thread(
            query_intake_records,
            status=str(status_sync).strip() if status_sync else None,
            kanal=str(kanal).strip() if kanal else None,
            unit=str(unit).strip() if unit else None,
            search=str(search).strip() if search else None,
            limit=limit,
        )
        return ToolResult.success(res)


@register_tool
class ULAUpdateIntakeStatusTool(BaseTool):
    """Pembaruan status sinkronisasi SRIKANDI, catatan loket, dan koreksi metadata pasca-registrasi (verbatim tetap utuh)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_update_intake_status",
            description=(
                "Memperbarui status sinkronisasi SRIKANDI, nomor agenda resmi, catatan loket, "
                "atau mengoreksi metadata pasca-registrasi (unit_tujuan utama, unit_tujuan_list multi-unit, "
                "tembusan, pengirim, perihal, sifat_surat) secara non-destruktif tanpa mengubah transkripsi verbatim."
            ),
            parameters=[
                ToolParameter(
                    name="intake_id",
                    type="string",
                    description="ID tiket intake (ULA-INTAKE-...) atau nomor resi sementara (misal 0121/L/2026)",
                    required=True,
                ),
                ToolParameter(
                    name="status_sync_srikandi",
                    type="string",
                    description="Status baru sinkronisasi SRIKANDI (misal SYNCED_TO_SRIKANDI)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="nomor_agenda_srikandi",
                    type="string",
                    description="Nomor agenda resmi setelah naskah diinput ke SRIKANDI",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="catatan_loket",
                    type="string",
                    description="Catatan tambahan atau hasil verifikasi operator loket ULA",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="unit_tujuan",
                    type="string",
                    description="Koreksi unit tujuan utama/koordinator di Ditjen Bina Bangda (misal SETDITJEN, DIT_PEIPD, DIT_SUPD_IV)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="unit_tujuan_list",
                    type="array",
                    description="Daftar seluruh unit tujuan Bangda bila surat ditujukan ke >1 unit (misal ['SETDITJEN','DIT_PEIPD','DIT_SUPD_I'])",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="tembusan",
                    type="array",
                    description="Daftar pihak tembusan surat (array string)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="pengirim",
                    type="string",
                    description="Koreksi nama instansi/pejabat pengirim",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="perihal",
                    type="string",
                    description="Koreksi perihal surat",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="sifat_surat",
                    type="string",
                    description="Koreksi sifat surat (BIASA, PENTING, SEGERA, RAHASIA)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="alasan_koreksi",
                    type="string",
                    description="Alasan/catatan audit koreksi metadata oleh operator",
                    required=False,
                    default=None,
                ),
            ],
            returns="Objek JSON tiket intake ULA yang telah diperbarui beserta jejak audit koreksi",
        )

    @staticmethod
    def _normalize_list_param(value: Any) -> Optional[List[str]]:
        if value is None:
            return None
        if isinstance(value, list):
            return [str(v).strip() for v in value if str(v).strip()]
        if isinstance(value, str):
            parts = [p.strip() for p in value.replace(";", "\n").splitlines()]
            return [p for p in parts if p]
        return [str(value).strip()]

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        intake_id = str(payload.get("intake_id", "")).strip()
        if not intake_id:
            return ToolResult.failure("Parameter 'intake_id' wajib diisi.", "INVALID_PARAMETER")

        status_sync = payload.get("status_sync_srikandi")
        nomor_agenda = payload.get("nomor_agenda_srikandi")
        catatan = payload.get("catatan_loket")
        unit_tujuan = payload.get("unit_tujuan")
        pengirim = payload.get("pengirim")
        perihal = payload.get("perihal")
        sifat_surat = payload.get("sifat_surat")
        tembusan = self._normalize_list_param(payload.get("tembusan"))
        unit_tujuan_list = self._normalize_list_param(payload.get("unit_tujuan_list"))
        alasan_koreksi = payload.get("alasan_koreksi")

        updated = await asyncio.to_thread(
            update_intake_status,
            intake_id,
            status_sync_srikandi=str(status_sync).strip() if status_sync is not None else None,
            nomor_agenda_srikandi=str(nomor_agenda).strip() if nomor_agenda is not None else None,
            catatan_loket=str(catatan).strip() if catatan is not None else None,
            unit_tujuan=str(unit_tujuan).strip() if unit_tujuan is not None else None,
            pengirim=str(pengirim).strip() if pengirim is not None else None,
            perihal=str(perihal).strip() if perihal is not None else None,
            sifat_surat=str(sifat_surat).strip() if sifat_surat is not None else None,
            tembusan=tembusan,
            unit_tujuan_list=unit_tujuan_list,
            alasan_koreksi=str(alasan_koreksi).strip() if alasan_koreksi is not None else None,
        )
        if updated is None:
            return ToolResult.failure(f"Tiket intake '{intake_id}' tidak ditemukan.", "NOT_FOUND")

        metadata_changed = any(
            x is not None for x in (unit_tujuan, pengirim, perihal, sifat_surat, tembusan, unit_tujuan_list)
        )
        try:
            asyncio.create_task(
                update_supabase_intake_status(
                    updated["intake_id"],
                    status_sync_srikandi=str(status_sync).strip() if status_sync is not None else None,
                    nomor_agenda_srikandi=str(nomor_agenda).strip() if nomor_agenda is not None else None,
                    catatan_loket=str(catatan).strip() if catatan is not None else None,
                    unit_tujuan=updated["unit_tujuan"] if unit_tujuan is not None else None,
                    pengirim=updated["pengirim"] if pengirim is not None else None,
                    perihal=updated["perihal"] if perihal is not None else None,
                    sifat_surat=updated["sifat_surat"] if sifat_surat is not None else None,
                    metadata_terekstrak=updated["metadata_terekstrak"] if metadata_changed else None,
                )
            )
        except Exception as exc:
            logger.debug("Background task update Supabase tidak dapat dijadwalkan: %s", exc)

        updated["canvas_artifact_markdown"] = _build_canvas_markdown(
            mode_label="TEREGISTRASI RESMI (DIPERBARUI)",
            nomor_resi=updated.get("nomor_resi_sementara") or "-",
            kategori=updated.get("kategori_berkas") or "EKSTERNAL",
            kanal=updated.get("kanal_asal") or "-",
            pengirim=updated.get("pengirim") or "-",
            perihal=updated.get("perihal") or "-",
            sifat=updated.get("sifat_surat") or "BIASA",
            unit_tujuan=updated.get("unit_tujuan") or "DITJEN_BINA_BANGDA",
            extracted_meta=updated.get("metadata_terekstrak") or {},
            intake_id=updated["intake_id"],
        )

        return ToolResult.success(updated)


@register_tool
class ULAGetRegisterStatusTool(BaseTool):
    """Inspeksi dan pengecekan nomor buku register loket ULA Ditjen Bina Bangda."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="ula_get_register_status",
            description=(
                "Melihat nomor register terakhir atau ringkasan buku register loket ULA Ditjen Bina Bangda "
                "untuk berkas EKSTERNAL (.../L/YYYY) maupun berkas INTERNAL (.../{Direktorat}/Bangda/YYYY). "
                "Dapat digunakan untuk melihat urutan nomor aktif dan estimasi nomor berikutnya."
            ),
            parameters=[
                ToolParameter(
                    name="tahun",
                    type="integer",
                    description="Tahun kalender buku register (default: tahun berjalan)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="kategori",
                    type="string",
                    description="Kategori berkas: EKSTERNAL atau INTERNAL (opsional)",
                    required=False,
                    default=None,
                ),
                ToolParameter(
                    name="unit",
                    type="string",
                    description="Nama unit/direktorat untuk berkas internal (misal: SUPD II, PEIPD, Sekretariat)",
                    required=False,
                    default=None,
                ),
            ],
            returns="JSON berisikan ringkasan buku register, nomor terakhir, dan preview nomor berikutnya",
            examples=[
                ('{"kategori": "EKSTERNAL"}'),
                ('{"kategori": "INTERNAL", "unit": "SUPD II"}'),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        tahun_val = payload.get("tahun")
        kategori_val = payload.get("kategori")
        unit_val = payload.get("unit")

        tahun = int(tahun_val) if tahun_val else datetime.now(timezone.utc).year

        # Ambil ringkasan seluruh sequence buku register
        summary = await asyncio.to_thread(get_register_sequences_summary, tahun)

        data: Dict[str, Any] = {
            "tahun": tahun,
            "buku_register": summary,
        }

        # Jika pengguna menanyakan kategori tertentu, berikan preview nomor berikutnya
        if kategori_val:
            kat_clean = str(kategori_val).strip().upper()
            next_seq, next_fmt, unit_kd = await asyncio.to_thread(
                preview_next_register_number,
                kat_clean,
                str(unit_val).strip() if unit_val else None,
                tahun,
            )
            data["preview_berikutnya"] = {
                "kategori": kat_clean,
                "unit_kode": unit_kd,
                "nomor_urut_berikutnya": next_seq,
                "format_berikutnya": next_fmt,
            }

        return ToolResult.success(data)
