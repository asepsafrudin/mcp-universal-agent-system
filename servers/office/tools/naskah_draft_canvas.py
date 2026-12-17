"""Tool section-based drafting & pratinjau A4 HTML untuk Satria Canvas.

Menyimpan state draf aktif di `storage/naskah_dinas_drafts/<draft_id>.json`
agar revisi parsial tidak memaksa LLM menulis ulang seluruh naskah, sekaligus
menghasilkan pratinjau HTML bergaya kertas A4 tanpa CDN eksternal.
"""

from __future__ import annotations

import asyncio
import datetime
import html
import json
import pathlib
import re
import uuid
from typing import Any, Dict, List, Optional

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.office.tools.naskah_dinas_tools import (
    _DEFAULT_OUT_DIR,
    _build_nota_dinas_sync,
    _build_surat_dinas_sync,
    check_redaksional,
    check_tier_anti_duplication,
)
from servers.office.tools.path_guard import is_safe_path, validate_extension

_ROOT = pathlib.Path(__file__).resolve().parents[3]
_DRAFT_DIR = _ROOT / "storage" / "naskah_dinas_drafts"
_DRAFT_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{4,64}$")

_DEFAULT_YTH_BY_TIER = {
    1: "Sekretaris Direktorat Jenderal Bina Pembangunan Daerah",
    2: "Direktur Jenderal Bina Pembangunan Daerah",
    3: "Pejabat Pimpinan Tinggi Pratama Tujuan",
}
_DEFAULT_DARI_BY_TIER = {
    1: "Analis Hukum Ahli Madya",
    2: "Sekretaris Direktorat Jenderal Bina Pembangunan Daerah",
    3: "Sekretaris Direktorat Jenderal Bina Pembangunan Daerah",
}
_SIGNER_BY_TIER = {
    1: ("LADY DIANA HANDAYANI, M.H.", "Pembina Tingkat I (IV/b)", "NIP 19830306 200812 2 001"),
    2: ("Drs. MADDAREMMENG, M.Si", "Pembina Utama Madya (IV/d)", "NIP 19700920 199101 1 001"),
    3: ("Drs. MADDAREMMENG, M.Si", "Pembina Utama Madya (IV/d)", "NIP 19700920 199101 1 001"),
}


def _validate_draft_id(draft_id: str) -> str:
    clean = (draft_id or "").strip()
    if not _DRAFT_ID_RE.match(clean):
        raise ValueError(
            "draft_id harus berupa 4–64 karakter alfanumerik, '-' atau '_'."
        )
    return clean


def _draft_file_path(
    draft_id: str, draft_dir: Optional[pathlib.Path] = None
) -> pathlib.Path:
    clean = _validate_draft_id(draft_id)
    base = (draft_dir or _DRAFT_DIR).resolve()
    target = (base / f"{clean}.json").resolve()
    if target.parent != base:
        raise ValueError("draft_id tidak valid.")
    return target


def _validate_state(state: Dict[str, Any]) -> Dict[str, Any]:
    tier = int(state.get("tier", 1))
    meta = state.get("metadata") or {}
    sec = state.get("sections") or {}
    points = list(sec.get("points") or [])
    violations = check_redaksional(
        hal=str(meta.get("hal", "")),
        opening=str(sec.get("opening", "")),
        points=points,
        closing_request=str(sec.get("closing_request", "")),
        closing=str(sec.get("closing", "")),
    )
    prior_pts = sec.get("prior_tier_points") or []
    if tier == 2 and prior_pts:
        violations.extend(check_tier_anti_duplication(list(prior_pts), points))
    return {"valid": len(violations) == 0, "violations": violations}


def _render_naskah_a4_html(state: Dict[str, Any]) -> str:
    """Merender pratinjau HTML bergaya kertas A4 self-contained tanpa CDN eksternal."""
    tier = int(state.get("tier", 1))
    doc_type = str(state.get("doc_type", "nota_dinas"))
    meta = state.get("metadata") or {}
    sec = state.get("sections") or {}
    validation = state.get("validation") or {"valid": True, "violations": []}
    is_valid = bool(validation.get("valid", True))
    violations: List[str] = list(validation.get("violations") or [])

    doc_label = "SURAT DINAS" if (doc_type == "surat_dinas" or tier == 3) else "NOTA DINAS"
    nomor = html.escape(str(meta.get("nomor") or "100.4.3/.../PUU"))
    tanggal = html.escape(str(meta.get("tanggal") or datetime.date.today().strftime("%d %B %Y")))
    sifat = html.escape(str(meta.get("sifat") or "Segera"))
    lampiran = html.escape(str(meta.get("lampiran") or "Satu berkas"))
    hal = html.escape(str(meta.get("hal") or "-"))
    yth = html.escape(str(meta.get("yth") or _DEFAULT_YTH_BY_TIER.get(tier, "-")))
    dari = html.escape(str(meta.get("dari") or _DEFAULT_DARI_BY_TIER.get(tier, "-")))
    tembusan = html.escape(str(meta.get("tembusan") or "-"))

    opening = html.escape(str(sec.get("opening") or ""))
    points_html = "".join(
        f"<li>{html.escape(str(pt))}</li>" for pt in (sec.get("points") or [])
    )
    closing_request = html.escape(str(sec.get("closing_request") or ""))
    closing = html.escape(str(sec.get("closing") or ""))

    signer_name, signer_rank, signer_nip = _SIGNER_BY_TIER.get(
        tier, _SIGNER_BY_TIER[1]
    )

    if is_valid:
        banner_html = (
            '<div class="banner ok">Status Guardrail Redaksional: '
            '<strong>LULUS (0 pelanggaran)</strong></div>'
        )
    else:
        items = "".join(f"<li>{html.escape(v)}</li>" for v in violations)
        banner_html = (
            f'<div class="banner warn">Status Guardrail Redaksional: '
            f'<strong>{len(violations)} Pelanggaran</strong><ul>{items}</ul></div>'
        )

    return f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="utf-8">
<title>Pratinjau {doc_label} — {html.escape(str(state.get("draft_id", "")))}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: 16px; background: #e5e7eb; font-family: Arial, Helvetica, sans-serif; color: #111827; }}
  .banner {{ max-width: 210mm; margin: 0 auto 12px auto; padding: 10px 14px; border-radius: 6px; font-size: 12px; line-height: 1.4; }}
  .banner.ok {{ background: #ecfdf5; border: 1px solid #10b981; color: #065f46; }}
  .banner.warn {{ background: #fffbeb; border: 1px solid #f59e0b; color: #92400e; }}
  .banner ul {{ margin: 6px 0 0 18px; padding: 0; }}
  .a4-page {{ max-width: 210mm; min-height: 297mm; margin: 0 auto; background: #ffffff; padding: 20mm 22mm; box-shadow: 0 4px 16px rgba(0,0,0,0.12); font-size: 11pt; line-height: 1.5; }}
  .kop {{ text-align: center; border-bottom: 3px double #111827; padding-bottom: 8px; margin-bottom: 14px; }}
  .kop .instansi {{ font-size: 13pt; font-weight: bold; letter-spacing: 0.4px; }}
  .kop .unit {{ font-size: 14pt; font-weight: bold; }}
  .kop .alamat {{ font-size: 9pt; margin-top: 2px; }}
  .judul {{ text-align: center; font-weight: bold; font-size: 12pt; margin: 14px 0 10px 0; text-decoration: underline; }}
  .meta-table {{ width: 100%; border-collapse: collapse; margin-bottom: 14px; font-size: 11pt; }}
  .meta-table td {{ vertical-align: top; padding: 2px 4px; border: none; }}
  .meta-table td.lbl {{ width: 110px; }}
  .meta-table td.sep {{ width: 14px; text-align: center; }}
  .body-text {{ text-align: justify; margin: 0 0 10px 0; }}
  ol.butir {{ margin: 6px 0 12px 22px; padding: 0; text-align: justify; }}
  ol.butir li {{ margin-bottom: 6px; }}
  .ttd {{ margin-top: 26px; margin-left: 52%; font-size: 11pt; }}
  .ttd .ruang {{ height: 48px; }}
  .draft-id {{ text-align: right; font-size: 9px; color: #6b7280; margin-top: 18px; }}
</style>
</head>
<body>
  {banner_html}
  <div class="a4-page">
    <div class="kop">
      <div class="instansi">KEMENTERIAN DALAM NEGERI REPUBLIK INDONESIA</div>
      <div class="unit">DIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH</div>
      <div class="alamat">Jalan Taman Makam Pahlawan Nomor 20 Kalibata, Jakarta Selatan 12750</div>
    </div>
    <div class="judul">{doc_label}</div>
    <table class="meta-table">
      <tr><td class="lbl">Yth.</td><td class="sep">:</td><td>{yth}</td></tr>
      <tr><td class="lbl">Dari</td><td class="sep">:</td><td>{dari}</td></tr>
      <tr><td class="lbl">Tembusan</td><td class="sep">:</td><td>{tembusan}</td></tr>
      <tr><td class="lbl">Tanggal</td><td class="sep">:</td><td>{tanggal}</td></tr>
      <tr><td class="lbl">Nomor</td><td class="sep">:</td><td>{nomor}</td></tr>
      <tr><td class="lbl">Sifat</td><td class="sep">:</td><td>{sifat}</td></tr>
      <tr><td class="lbl">Lampiran</td><td class="sep">:</td><td>{lampiran}</td></tr>
      <tr><td class="lbl">Hal</td><td class="sep">:</td><td><strong>{hal}</strong></td></tr>
    </table>
    <p class="body-text">{opening}</p>
    <ol class="butir">{points_html}</ol>
    <p class="body-text">{closing_request}</p>
    <p class="body-text">{closing}</p>
    <div class="ttd">
      <div><strong>{dari},</strong></div>
      <div class="ruang"></div>
      <div><strong>{html.escape(signer_name)}</strong></div>
      <div>{html.escape(signer_rank)}</div>
      <div>{html.escape(signer_nip)}</div>
    </div>
    <div class="draft-id">Draft ID: {html.escape(str(state.get("draft_id", "")))} | Tier {tier}</div>
  </div>
</body>
</html>"""


def _save_draft_state(
    state: Dict[str, Any], draft_dir: Optional[pathlib.Path] = None
) -> pathlib.Path:
    path = _draft_file_path(state["draft_id"], draft_dir=draft_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _load_draft_state(
    draft_id: str, draft_dir: Optional[pathlib.Path] = None
) -> Dict[str, Any]:
    path = _draft_file_path(draft_id, draft_dir=draft_dir)
    if not path.is_file():
        raise FileNotFoundError(f"Draf dengan draft_id='{draft_id}' tidak ditemukan.")
    return json.loads(path.read_text(encoding="utf-8"))


def _apply_patch(state: Dict[str, Any], patch: Dict[str, Any]) -> List[str]:
    changed: List[str] = []
    meta = state.setdefault("metadata", {})
    sec = state.setdefault("sections", {})

    meta_patch = patch.get("metadata") if isinstance(patch.get("metadata"), dict) else {}
    for key in ("nomor", "tanggal", "sifat", "lampiran", "hal", "yth", "dari", "tembusan"):
        val = meta_patch.get(key, patch.get(key))
        if val is not None:
            meta[key] = str(val)
            changed.append(f"metadata.{key}")

    for key in ("opening", "closing_request", "closing"):
        val = patch.get(key)
        if val is not None:
            sec[key] = str(val)
            changed.append(f"sections.{key}")

    if isinstance(patch.get("points"), list):
        sec["points"] = [str(p) for p in patch["points"]]
        changed.append("sections.points")

    if isinstance(patch.get("points_set"), dict):
        pts = list(sec.get("points") or [])
        for idx_raw, text in patch["points_set"].items():
            idx = int(idx_raw)
            if 0 <= idx < len(pts):
                pts[idx] = str(text)
                changed.append(f"sections.points[{idx}]")
            else:
                raise IndexError(f"Indeks butir {idx} di luar jangkauan (total {len(pts)}).")
        sec["points"] = pts

    if isinstance(patch.get("points_append"), list):
        pts = list(sec.get("points") or [])
        pts.extend(str(p) for p in patch["points_append"])
        sec["points"] = pts
        changed.append("sections.points_append")

    if isinstance(patch.get("points_remove"), list):
        pts = list(sec.get("points") or [])
        remove_idxs = {int(i) for i in patch["points_remove"]}
        sec["points"] = [p for i, p in enumerate(pts) if i not in remove_idxs]
        changed.append("sections.points_remove")

    return changed


def draft_naskah_create_sync(
    payload: Dict[str, Any], draft_dir: Optional[pathlib.Path] = None
) -> Dict[str, Any]:
    """Membuat state draf naskah dinas baru dan menghasilkan pratinjau A4 HTML."""
    tier = int(payload.get("tier", 1))
    doc_type = str(payload.get("doc_type") or ("surat_dinas" if tier == 3 else "nota_dinas"))
    raw_id = str(payload.get("draft_id") or f"nd-{uuid.uuid4().hex[:8]}")
    draft_id = _validate_draft_id(raw_id)

    meta_in = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
    sec_in = payload.get("sections") if isinstance(payload.get("sections"), dict) else {}

    state: Dict[str, Any] = {
        "draft_id": draft_id,
        "doc_type": doc_type,
        "tier": tier,
        "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "metadata": {
            "nomor": str(meta_in.get("nomor") or payload.get("nomor") or "AUTO"),
            "tanggal": str(meta_in.get("tanggal") or payload.get("tanggal") or datetime.date.today().strftime("%d %B %Y")),
            "sifat": str(meta_in.get("sifat") or payload.get("sifat") or "Segera"),
            "lampiran": str(meta_in.get("lampiran") or payload.get("lampiran") or "Satu berkas"),
            "hal": str(meta_in.get("hal") or payload.get("hal") or ""),
            "yth": str(meta_in.get("yth") or payload.get("yth") or _DEFAULT_YTH_BY_TIER.get(tier, "")),
            "dari": str(meta_in.get("dari") or payload.get("dari") or _DEFAULT_DARI_BY_TIER.get(tier, "")),
            "tembusan": str(meta_in.get("tembusan") or payload.get("tembusan") or "-"),
        },
        "sections": {
            "opening": str(sec_in.get("opening") or payload.get("opening") or ""),
            "points": [str(p) for p in (sec_in.get("points") or payload.get("points") or [])],
            "closing_request": str(sec_in.get("closing_request") or payload.get("closing_request") or ""),
            "closing": str(sec_in.get("closing") or payload.get("closing") or ""),
            "prior_tier_points": list(sec_in.get("prior_tier_points") or payload.get("prior_tier_points") or []),
        },
    }
    state["validation"] = _validate_state(state)
    saved = _save_draft_state(state, draft_dir=draft_dir)
    return {
        "draft_id": draft_id,
        "draft_path": str(saved),
        "valid": state["validation"]["valid"],
        "violations": state["validation"]["violations"],
        "html_preview": _render_naskah_a4_html(state),
    }


def draft_naskah_patch_sync(
    draft_id: str, patch: Dict[str, Any], draft_dir: Optional[pathlib.Path] = None
) -> Dict[str, Any]:
    """Memperbarui sebagian section/metadata draf tanpa menulis ulang seluruh dokumen."""
    state = _load_draft_state(draft_id, draft_dir=draft_dir)
    changed = _apply_patch(state, patch)
    state["updated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    state["validation"] = _validate_state(state)
    _save_draft_state(state, draft_dir=draft_dir)
    return {
        "draft_id": state["draft_id"],
        "changed_fields": changed,
        "valid": state["validation"]["valid"],
        "violations": state["validation"]["violations"],
        "html_preview": _render_naskah_a4_html(state),
    }


def draft_naskah_get_sync(
    draft_id: str, draft_dir: Optional[pathlib.Path] = None
) -> Dict[str, Any]:
    """Membaca state draf aktif dan menghasilkan pratinjau A4 HTML."""
    state = _load_draft_state(draft_id, draft_dir=draft_dir)
    return {
        "draft_id": state["draft_id"],
        "state": state,
        "valid": state["validation"]["valid"],
        "violations": state["validation"]["violations"],
        "html_preview": _render_naskah_a4_html(state),
    }


@register_tool
class DraftNaskahCanvasTool(BaseTool):
    """Mengelola draf naskah dinas berbasis section dan pratinjau A4 HTML untuk Canvas."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="draft_naskah_canvas",
            description=(
                "Membuat, menambal per bagian (patch), membaca, atau memfinalisasi draf Naskah Dinas "
                "berbasis state persisten dengan keluaran pratinjau HTML bergaya kertas A4."
            ),
            returns="Objek JSON berisi draft_id, status validasi guardrail, dan html_preview A4.",
            parameters=[
                ToolParameter(
                    name="action",
                    type="string",
                    description="Aksi yang dijalankan: 'create', 'patch', 'get', atau 'finalize'.",
                ),
                ToolParameter(
                    name="draft_id",
                    type="string",
                    description="ID draf persisten (wajib untuk patch/get/finalize; opsional saat create).",
                    required=False,
                    default="",
                ),
                ToolParameter(
                    name="tier",
                    type="integer",
                    description="1 (PUU->Sesditjen), 2 (Sesditjen->Dirjen), atau 3 (Surat Dinas).",
                    required=False,
                    default=1,
                ),
                ToolParameter(
                    name="metadata",
                    type="object",
                    description="Metadata surat (hal, sifat, lampiran, tanggal, nomor, yth, dari, tembusan).",
                    required=False,
                ),
                ToolParameter(
                    name="sections",
                    type="object",
                    description="Bagian teks naskah (opening, points, closing_request, closing).",
                    required=False,
                ),
                ToolParameter(
                    name="patch",
                    type="object",
                    description="Perubahan parsial untuk action='patch' (mis. metadata, opening, points_set, points_append, points_remove).",
                    required=False,
                ),
                ToolParameter(
                    name="output_path",
                    type="string",
                    description="Jalur keluaran .docx untuk action='finalize' (opsional, default ke storage/naskah_dinas_output/).",
                    required=False,
                    default="",
                ),
                ToolParameter(
                    name="export_pdf",
                    type="boolean",
                    description="Jika true pada finalize, konversi juga ke PDF.",
                    required=False,
                    default=True,
                ),
                ToolParameter(
                    name="strict",
                    type="boolean",
                    description="Jika true pada finalize, tolak bila masih ada pelanggaran redaksional.",
                    required=False,
                    default=True,
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        action = str(payload.get("action") or "").strip().lower()
        try:
            if action == "create":
                data = await asyncio.to_thread(draft_naskah_create_sync, payload)
                return ToolResult.success(data)

            draft_id = str(payload.get("draft_id") or "")
            if action == "patch":
                patch = payload.get("patch")
                if not isinstance(patch, dict) or not patch:
                    return ToolResult.failure(
                        "Parameter 'patch' wajib berupa objek non-kosong untuk action='patch'.",
                        error_code="invalid_patch",
                    )
                data = await asyncio.to_thread(draft_naskah_patch_sync, draft_id, patch)
                return ToolResult.success(data)

            if action == "get":
                data = await asyncio.to_thread(draft_naskah_get_sync, draft_id)
                return ToolResult.success(data)

            if action == "finalize":
                state = await asyncio.to_thread(_load_draft_state, draft_id)
                validation = _validate_state(state)
                strict = bool(payload.get("strict", True))
                if strict and not validation["valid"]:
                    return ToolResult.failure(
                        f"Pelanggaran redaksional terdeteksi: {'; '.join(validation['violations'])}",
                        error_code="redaksional_violation",
                    )

                out_path_str = str(payload.get("output_path") or "").strip()
                if not out_path_str:
                    out_path_str = str(_DEFAULT_OUT_DIR / f"{state['draft_id']}.docx")
                if not is_safe_path(out_path_str) or not validate_extension(
                    out_path_str, frozenset({".docx"})
                ):
                    return ToolResult.failure(
                        f"Jalur output tidak valid atau ditolak: {out_path_str}",
                        error_code="unsafe_path",
                    )

                tier = int(state.get("tier", 1))
                meta = state.get("metadata") or {}
                sec = state.get("sections") or {}
                export_pdf = bool(payload.get("export_pdf", True))

                if tier == 3 or state.get("doc_type") == "surat_dinas":
                    pts = list(sec.get("points") or [])
                    isi = " ".join(pts)
                    paragraphs = [
                        str(sec.get("opening") or ""),
                        isi or str(sec.get("closing_request") or ""),
                        str(sec.get("closing") or ""),
                    ]
                    built = await asyncio.to_thread(
                        _build_surat_dinas_sync,
                        str(meta.get("tanggal") or ""),
                        str(meta.get("nomor") or "AUTO"),
                        str(meta.get("sifat") or "Segera"),
                        str(meta.get("lampiran") or "Satu berkas"),
                        str(meta.get("hal") or ""),
                        str(meta.get("yth") or ""),
                        paragraphs,
                        out_path_str,
                        export_pdf,
                    )
                else:
                    built = await asyncio.to_thread(
                        _build_nota_dinas_sync,
                        tier,
                        str(meta.get("tanggal") or ""),
                        str(meta.get("nomor") or "AUTO"),
                        str(meta.get("sifat") or "Segera"),
                        str(meta.get("lampiran") or "Satu berkas"),
                        str(meta.get("hal") or ""),
                        str(sec.get("opening") or ""),
                        list(sec.get("points") or []),
                        str(sec.get("closing_request") or ""),
                        str(sec.get("closing") or ""),
                        out_path_str,
                        export_pdf,
                    )
                built["draft_id"] = state["draft_id"]
                return ToolResult.success(built)

            return ToolResult.failure(
                f"Aksi tidak dikenal: '{action}'. Gunakan 'create', 'patch', 'get', atau 'finalize'.",
                error_code="invalid_action",
            )
        except (ValueError, IndexError) as exc:
            return ToolResult.failure(str(exc), error_code="validation_error")
        except FileNotFoundError as exc:
            return ToolResult.failure(str(exc), error_code="draft_not_found")
