"""
BPHN 6 Dimensions Evaluation Tools — MCP Legal & Research Server.

Implementasi Standar Baku Evaluasi Peraturan Perundang-undangan berdasarkan
Pedoman Kepala BPHN Kemenkumham RI No. PHN-HN.01.03-07 Tahun 2020:
1. Dimensi Pancasila
2. Dimensi Ketepatan Jenis PUU
3. Dimensi Potensi Disharmoni Regulasi
4. Dimensi Kejelasan Rumusan & Terminologi
5. Dimensi Efektivitas Pelaksanaan & Kelembagaan
6. Dimensi Dampak Sosial, Ekonomi & Anggaran
Serta Rekomendasi Final BPHN: PERTAHANKAN / UBAH / CABUT.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Optional

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from shared.legal.research.vane_connector import VaneConnector
from servers.paths import REPO_ROOT_STR

logger = logging.getLogger("servers.legal.bphn")

_REPO_ROOT = Path(f"{REPO_ROOT_STR}").resolve()
_ALLOWED_TEXT_EXTS = {".txt", ".md", ".json", ".docx", ".pdf"}


def _read_text_from_file_if_path(candidate: str) -> tuple[str, str]:
    """
    Jika parameter candidate merujuk ke path berkas yang valid di dalam workspace,
    ekstrak isinya. Kembalikan tuple (content_text, detected_title).
    """
    cleaned = (candidate or "").strip()
    if not cleaned or len(cleaned) > 500 or "\n" in cleaned:
        return cleaned, ""

    candidate_path = Path(cleaned)
    target_path: Optional[Path] = None

    if candidate_path.is_absolute():
        try:
            resolved = candidate_path.resolve()
            if resolved.is_relative_to(_REPO_ROOT) and resolved.is_file():
                target_path = resolved
        except Exception:
            target_path = None
    else:
        # Coba relatif ke workspace atau subfolder umum
        for base in [_REPO_ROOT, _REPO_ROOT / "storage/librechat/uploads", _REPO_ROOT / "workspace"]:
            test_p = (base / cleaned).resolve()
            if test_p.is_relative_to(_REPO_ROOT) and test_p.is_file():
                target_path = test_p
                break

    if target_path and target_path.suffix.lower() in _ALLOWED_TEXT_EXTS:
        ext = target_path.suffix.lower()
        if ext in {".txt", ".md", ".json"}:
            try:
                return target_path.read_text(encoding="utf-8", errors="replace"), target_path.stem
            except Exception as e:
                logger.warning("Gagal membaca file teks %s: %s", target_path, e)
        elif ext == ".docx":
            try:
                import docx
                doc = docx.Document(target_path)
                full_text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
                return full_text, target_path.stem
            except Exception as e:
                logger.warning("Gagal mengekstrak teks docx %s: %s", target_path, e)
        elif ext == ".pdf":
            try:
                import fitz  # PyMuPDF
                doc = fitz.open(target_path)
                pages_text = [page.get_text() for page in doc]
                return "\n".join(pages_text), target_path.stem
            except Exception as e:
                logger.warning("Gagal mengekstrak teks pdf %s: %s", target_path, e)

    return candidate, ""


@register_tool
class LegalEvaluateBphn6DTool(BaseTool):
    """Evaluasi Yuridis Komprehensif Berbasis Standar Baku 6 Dimensi BPHN (Pedoman No. PHN-HN.01.03-07)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="legal_evaluate_bphn_6d",
            description=(
                "Evaluasi naskah hukum/peraturan komprehensif berdasarkan Pedoman BPHN No. PHN-HN.01.03-07 "
                "melalui Standar Baku 6 Dimensi (Pancasila, Ketepatan Jenis PUU, Potensi Disharmoni Regulasi, "
                "Kejelasan Rumusan, Efektivitas Pelaksanaan, Dampak Sosio-Ekonomi) dengan rekomendasi BPHN "
                "PERTAHANKAN, UBAH, atau CABUT."
            ),
            returns="Laporan evaluasi yuridis 6 dimensi lengkap dengan pra-analisis dan rekomendasi BPHN",
            parameters=[
                ToolParameter(
                    name="text",
                    type="string",
                    description="Teks naskah peraturan, draf pasal, atau path berkas (.md, .txt, .docx, .pdf)",
                    required=False,
                ),
                ToolParameter(
                    name="naskah_text",
                    type="string",
                    description="Alias untuk teks peraturan",
                    required=False,
                ),
                ToolParameter(
                    name="title",
                    type="string",
                    description="Judul naskah atau peraturan yang dievaluasi",
                    default="Evaluasi Peraturan Perundang-undangan (Pedoman BPHN)",
                ),
                ToolParameter(
                    name="metadata",
                    type="object",
                    description="Metadata peraturan (contoh: jenis_peraturan, nomor, tahun, pemrakarsa)",
                    required=False,
                ),
                ToolParameter(
                    name="context_notes",
                    type="string",
                    description="Catatan konteks historis, politis, atau isu krusial khusus",
                    required=False,
                ),
                ToolParameter(
                    name="related_laws",
                    type="array",
                    description="Daftar peraturan terkait untuk persandingan normatif",
                    required=False,
                ),
                ToolParameter(
                    name="cross_references",
                    type="array",
                    description="Daftar referensi silang dokumen/pasal [{'title': '...', 'content': '...'}]",
                    required=False,
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        raw_text = str(payload.get("text") or payload.get("naskah_text", "")).strip()
        title = str(payload.get("title", "")).strip()

        # Ekstraksi file jika raw_text merujuk ke path file
        extracted_content, detected_title = _read_text_from_file_if_path(raw_text)
        if not extracted_content:
            return ToolResult.failure(
                "Teks peraturan ('text' atau 'naskah_text') wajib diisi atau merujuk ke berkas yang valid.",
                error_code="invalid_params",
            )

        if not title or title == "Evaluasi Peraturan Perundang-undangan (Pedoman BPHN)":
            if detected_title:
                title = f"Evaluasi 6 Dimensi BPHN — {detected_title}"
            else:
                first_line = extracted_content.splitlines()[0][:80].strip("# \t")
                title = first_line if first_line else "Evaluasi Yuridis 6 Dimensi BPHN"

        metadata = payload.get("metadata")
        if not isinstance(metadata, dict):
            metadata = {}

        context_notes = str(payload.get("context_notes", "")).strip() or None
        related_laws = payload.get("related_laws")
        if not isinstance(related_laws, list):
            related_laws = None

        cross_references = payload.get("cross_references")
        if not isinstance(cross_references, list):
            cross_references = None

        try:
            vc = VaneConnector()
            eval_res = await vc.synthesize_6_dimensions_async(
                title=title,
                metadata=metadata,
                extracted_text=extracted_content,
                context_notes=context_notes,
                cross_references=cross_references,
                related_laws=related_laws,
            )

            if not eval_res.get("success"):
                return ToolResult.failure(
                    eval_res.get("error", "Gagal melakukan evaluasi 6 Dimensi BPHN."),
                    error_code="synthesis_error",
                    context={"title": title, "version": eval_res.get("analysis_version")},
                )

            analysis_markdown = eval_res.get("analysis") or eval_res.get("analysis_6d") or ""
            return ToolResult.success(
                {
                    "title": eval_res.get("title", title),
                    "analysis_version": eval_res.get("analysis_version", "6D-v2.0-BPHN-PHN.01.03-07"),
                    "provider": eval_res.get("provider"),
                    "model": eval_res.get("model") or eval_res.get("model_used"),
                    "metadata": metadata,
                    "analysis_markdown": analysis_markdown,
                    "canvas_artifact": {
                        "type": "markdown",
                        "title": f"Hasil Evaluasi 6 Dimensi BPHN — {title}",
                        "content": analysis_markdown,
                    },
                }
            )
        except Exception as exc:
            logger.error("[legal_evaluate_bphn_6d] Eksekusi error: %s", exc, exc_info=True)
            return ToolResult.failure(
                f"Kesalahan internal saat evaluasi 6 dimensi: {exc}",
                error_code="internal_error",
            )
