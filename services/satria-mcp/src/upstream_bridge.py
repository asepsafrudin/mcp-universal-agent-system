"""Adapter asinkron menuju layanan upstream (mcp-unified, JEV, MAF, Vane, docTR)."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sys
from datetime import timedelta
from pathlib import Path
from typing import Any

import httpx
from mcp import ClientSession
from mcp.client.sse import sse_client

from config import SatriaMcpSettings
from document_formatter import classify_document_archetype, format_structured_document_markdown
from profile_store import LegalTrackPreference, RecursiveUserProfile
from vision_reconstructor import (
    is_image_file,
    is_weak_ocr,
    page_has_significant_images,
    prepare_image_bytes,
    reconstruct_image_with_vlm,
    render_pdf_page_png,
)

logger = logging.getLogger("satria_mcp.upstream")

# Direktori unggahan yang diizinkan untuk tool ekstrak_dokumen (sandbox path)
_ALLOWED_UPLOAD_SUBDIRS = ("storage/librechat/uploads", "storage/satria_uploads")
_SUPPORTED_UPLOAD_EXTS = frozenset(
    {".pdf", ".docx", ".xlsx", ".txt", ".md", ".csv", ".png", ".jpg", ".jpeg", ".webp"}
)


def resolve_latest_upload_path(
    repo_root: Path,
    user_id: str | None = None,
    canonical_user_id: str | None = None,
) -> Path:
    """Cari berkas unggahan terbaru milik user di dalam sandbox folder upload."""
    search_dirs: list[Path] = []
    has_user_scope = bool(
        (user_id and user_id.strip()) or (canonical_user_id and canonical_user_id.strip())
    )

    librechat_root = (repo_root / "storage/librechat/uploads").resolve()
    if user_id and user_id.strip():
        safe_uid = Path(user_id.strip()).name
        user_dir = (librechat_root / safe_uid).resolve()
        if user_dir.is_relative_to(librechat_root) and user_dir.is_dir():
            search_dirs.append(user_dir)

    if canonical_user_id and canonical_user_id.strip():
        by_user_root = (repo_root / "storage/satria_uploads/by_user").resolve()
        safe_cid = re.sub(r"[^A-Za-z0-9._-]+", "_", canonical_user_id.strip()).strip("._-")
        if safe_cid:
            wa_user_dir = (by_user_root / safe_cid).resolve()
            if wa_user_dir.is_relative_to(by_user_root) and wa_user_dir.is_dir():
                search_dirs.append(wa_user_dir)

    if not has_user_scope and not search_dirs:
        for sub in _ALLOWED_UPLOAD_SUBDIRS:
            d = (repo_root / sub).resolve()
            if d.is_dir():
                search_dirs.append(d)

    candidates: list[Path] = []
    for d in search_dirs:
        for p in d.rglob("*"):
            if p.is_file() and p.suffix.lower() in _SUPPORTED_UPLOAD_EXTS:
                candidates.append(p.resolve())

    if not candidates:
        raise ValueError("Belum ada berkas unggahan ditemukan di folder upload Anda.")

    candidates.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return candidates[0]


def resolve_safe_upload_path(
    raw_path: str,
    repo_root: Path,
    user_id: str | None = None,
    canonical_user_id: str | None = None,
) -> Path:
    """Validasi path file agar tidak bisa keluar dari direktori upload yang diizinkan."""
    cleaned = (raw_path or "").strip()
    if cleaned.lower() in {"", "latest", "terbaru"}:
        return resolve_latest_upload_path(
            repo_root,
            user_id=user_id,
            canonical_user_id=canonical_user_id,
        )
    if cleaned.startswith("/"):
        raise ValueError("Path dokumen harus berupa path relatif di dalam folder upload atau 'latest'.")
    if ".." in Path(cleaned).parts:
        raise ValueError("Path traversal ('..') tidak diizinkan.")

    allowed_roots = [(repo_root / sub).resolve() for sub in _ALLOWED_UPLOAD_SUBDIRS]
    for root in allowed_roots:
        candidate = (root / cleaned).resolve()
        if candidate.is_relative_to(root):
            return candidate
    raise ValueError("Lokasi file berada di luar sandbox direktori upload.")


def determine_legal_track(
    text: str,
    requested_track: str,
    profile: RecursiveUserProfile,
) -> str:
    """Tentukan jalur analisis MAF (Track A Drafting vs Track B Counsel vs BPHN 6 Dimensi vs 7 Pilar DIM)."""
    req = str(requested_track or "").strip().lower()
    if req in ("7_pillars", "7pillars", "dim_7pilar", "7_pilar"):
        return "7_pillars"
    if req in ("track_a", "track_b", "bphn_6d", "evaluasi_6d", "track_c"):
        return "bphn_6d" if req in ("bphn_6d", "evaluasi_6d", "track_c") else req

    lowered = text.lower()
    pillars_signals = (
        "7 pilar",
        "tujuh pilar",
        "matriks disposisi",
        "parking_lot",
        "alternative_vehicle",
        "disposisi dim",
    )
    bphn_signals = (
        "6 dimensi",
        "enam dimensi",
        "bphn",
        "pedoman evaluasi",
        "dimensi pancasila",
        "disharmoni regulasi",
        "evaluasi puu",
        "evaluasi peraturan",
        "rekomendasi bphn",
    )
    drafting_signals = ("raperda", "perkada", "pasal", "ayat", "naskah akademik", "harmonisasi")
    counsel_signals = ("pendapat hukum", "irac", "kontrak", "perjanjian", "ptun", "sengketa")

    if any(k in lowered for k in pillars_signals):
        return "7_pillars"
    if any(k in lowered for k in bphn_signals):
        return "bphn_6d"
    if any(k in lowered for k in drafting_signals):
        return "track_a"
    if any(k in lowered for k in counsel_signals):
        return "track_b"
    if profile.preferred_legal_track == LegalTrackPreference.TRACK_A_DRAFTING:
        return "track_a"
    if profile.preferred_legal_track == LegalTrackPreference.TRACK_B_COUNSEL:
        return "track_b"
    return "track_a"


# Pemetaan prefix/nama tool -> modul suite modular `servers/`
_MODULAR_SERVER_MODULES: dict[str, tuple[str, ...]] = {
    "legal": (
        "servers.legal.tools.research_tools",
        "servers.legal.tools.verification_tools",
        "servers.legal.tools.bphn_tools",
        "servers.legal.tools.dim_audit_tools",
    ),
    "knowledge": (
        "servers.knowledge.tools.knowledge_search",
        "servers.knowledge.tools.knowledge_stats",
    ),
    "memory": (
        "servers.memory.tools.memory_search",
        "servers.memory.tools.memory_save",
        "servers.memory.tools.memory_list",
    ),
    "decision": (
        "servers.decision.tools.classify",
    ),
}


def _resolve_server_group(tool_name: str) -> str | None:
    if tool_name.startswith(("vane_", "legal_")):
        return "legal"
    if tool_name.startswith("knowledge_"):
        return "knowledge"
    if tool_name.startswith("memory_"):
        return "memory"
    if tool_name.startswith("decision_"):
        return "decision"
    return None


class UpstreamBridge:
    """Penghubung non-blocking menuju suite modular `servers/`, JEV (:8009), dan docTR (:8090)."""

    def __init__(self, settings: SatriaMcpSettings, repo_root: Path | None = None) -> None:
        self._cfg = settings
        self._repo_root = repo_root or Path(__file__).resolve().parents[3]

    async def call_modular_server(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        timeout_seconds: float = 30.0,
    ) -> dict[str, Any] | None:
        """Panggil tool langsung dari suite modular `servers/` (tanpa daemon legacy :8000)."""
        group = _resolve_server_group(tool_name)
        if group is None:
            return None

        repo_root_str = str(self._repo_root)
        if repo_root_str not in sys.path:
            sys.path.insert(0, repo_root_str)

        try:
            import importlib

            from servers.base import tool_registry

            for mod_path in _MODULAR_SERVER_MODULES.get(group, ()):
                try:
                    importlib.import_module(mod_path)
                except Exception as imp_exc:  # noqa: BLE001
                    logger.debug("Gagal impor modul '%s': %s", mod_path, imp_exc)

            tool = tool_registry.get_tool(tool_name)
            if tool is None:
                return None

            res = await asyncio.wait_for(tool.execute(arguments), timeout=timeout_seconds)
            ok = bool(getattr(res, "success", False))
            data = getattr(res, "data", None)
            err = getattr(res, "error", None)
            output_str = (
                data
                if isinstance(data, str)
                else json.dumps(data if data is not None else {"error": err}, ensure_ascii=False, indent=2)
            )
            return {
                "ok": ok,
                "upstream_tool": tool_name,
                "source": "servers_modular",
                "output": output_str,
                "raw_data": data,
                **({"error": err} if not ok and err else {}),
            }
        except asyncio.TimeoutError:
            return {
                "ok": False,
                "upstream_tool": tool_name,
                "source": "servers_modular",
                "error": f"Eksekusi modular '{tool_name}' melebihi batas {timeout_seconds:.0f}s.",
            }
        except Exception as exc:  # noqa: BLE001
            logger.warning("Eksekusi modular '%s' gagal, coba fallback SSE/REST: %s", tool_name, exc)
            return None

    async def call_mcp_unified(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        timeout_seconds: float = 30.0,
    ) -> dict[str, Any]:
        """Panggil tool spesifik via suite modular `servers/` terlebih dahulu, lalu fallback SSE/REST."""
        modular_res = await self.call_modular_server(
            tool_name,
            arguments,
            timeout_seconds=timeout_seconds,
        )
        if modular_res is not None:
            return modular_res

        sse_url = f"{self._cfg.mcp_unified_url.rstrip('/')}/sse"
        try:
            async with sse_client(
                url=sse_url,
                timeout=min(timeout_seconds, 10.0),
                sse_read_timeout=timeout_seconds,
            ) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    res = await session.call_tool(
                        tool_name,
                        arguments=arguments,
                        read_timeout_seconds=timedelta(seconds=timeout_seconds),
                    )
                    texts = [
                        getattr(item, "text", str(item))
                        for item in getattr(res, "content", [])
                    ]
                    return {
                        "ok": not bool(getattr(res, "isError", False)),
                        "upstream_tool": tool_name,
                        "output": "\n".join(texts),
                    }
        except Exception as exc:  # noqa: BLE001
            logger.info("SSE mcp-unified '%s' dialihkan ke REST fallback: %s", tool_name, exc)
            # REST Fallback ke endpoint /tools/call
            try:
                rest_url = f"{self._cfg.mcp_unified_url.rstrip('/')}/tools/call"
                async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                    resp = await client.post(
                        rest_url,
                        json={"tool": tool_name, "payload": arguments},
                    )
                    if resp.status_code == 200:
                        body = resp.json()
                        data_val = body.get("data")
                        return {
                            "ok": bool(body.get("success", False)),
                            "upstream_tool": tool_name,
                            "output": data_val if isinstance(data_val, str) else json.dumps(data_val, ensure_ascii=False, indent=2),
                            "raw_data": data_val,
                        }
            except Exception as rest_exc:  # noqa: BLE001
                logger.warning("REST fallback '%s' juga gagal: %s", tool_name, rest_exc)

            return {
                "ok": False,
                "upstream_tool": tool_name,
                "error": f"Upstream mcp server belum merespons: {type(exc).__name__}",
            }

    async def triage_with_jev(
        self,
        text: str,
        profile: RecursiveUserProfile,
    ) -> dict[str, Any]:
        """Coba klasifikasi via JEV (:8009); fallback ringan bila daemon JEV belum aktif."""
        url = f"{self._cfg.jev_url.rstrip('/')}/tools/decision_classify"
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.post(url, json={"task": text[:1500]})
                if resp.status_code == 200:
                    data = resp.json()
                    return {"source": "jev_cpu", "data": data}
        except Exception as exc:  # noqa: BLE001
            logger.debug("JEV (:8009) tidak aktif, memakai fallback lokal: %s", exc)

        return {
            "source": "local_deterministic_fallback",
            "jurisdiction_hint": profile.jurisdiction_level.value,
            "track_hint": determine_legal_track(text, "auto", profile),
        }

    def _extract_tier0_local(self, safe_path: Path, max_pages: int = 15) -> dict[str, Any] | None:
        """Ekstraksi cepat Tier-0 untuk PDF digital native, DOCX, XLSX, dan berkas teks."""
        import sys

        repo_root_str = str(self._repo_root)
        if repo_root_str not in sys.path:
            sys.path.insert(0, repo_root_str)

        suffix = safe_path.suffix.lower()
        if suffix == ".pdf":
            try:
                import fitz

                pages_out: list[dict[str, Any]] = []
                tables_out: list[dict[str, Any]] = []
                with fitz.open(str(safe_path)) as doc:
                    total_pages = len(doc)
                    for idx in range(min(total_pages, max_pages)):
                        page = doc[idx]
                        text = page.get_text("text").strip()
                        page_tables: list[list[list[str]]] = []
                        if hasattr(page, "find_tables"):
                            try:
                                finder = page.find_tables()
                                for tbl in getattr(finder, "tables", []):
                                    rows = tbl.extract()
                                    if rows:
                                        cleaned_rows = [
                                            [str(c or "").strip() for c in row]
                                            for row in rows
                                        ]
                                        page_tables.append(cleaned_rows)
                                        tables_out.append({"page": idx + 1, "rows": cleaned_rows})
                            except Exception:
                                pass
                        pages_out.append(
                            {
                                "page": idx + 1,
                                "text": text,
                                "table_count": len(page_tables),
                                "has_images": page_has_significant_images(page),
                            }
                        )

                full_text = "\n\n---\n\n".join(p["text"] for p in pages_out if p["text"]).strip()
                if len(full_text.split()) < 20:
                    return None  # Kemungkinan PDF scan raster; lanjutkan ke docTR / VLM

                visual_pages = [
                    p["page"]
                    for p in pages_out
                    if p["has_images"] and len(p["text"].split()) < 60
                ]
                page_texts = [p["text"] for p in pages_out]
                classification = classify_document_archetype(
                    safe_path,
                    page_texts,
                    repo_root=self._repo_root,
                    table_count=len(tables_out),
                )
                canvas_md = format_structured_document_markdown(
                    file_name=safe_path.name,
                    classification=classification,
                    page_texts=page_texts,
                    tables=tables_out,
                    total_pages=total_pages,
                    method="pymupdf_tier0_structured",
                )
                return {
                    "ok": True,
                    "method": "pymupdf_tier0_structured",
                    "archetype": classification.get("archetype"),
                    "subtype": classification.get("subtype"),
                    "file_name": safe_path.name,
                    "total_pages": total_pages,
                    "extracted_pages": len(pages_out),
                    "tables_count": len(tables_out),
                    "tables": tables_out[:20],
                    "visual_pages": visual_pages,
                    "verbatim_text": full_text,
                    "canvas_artifact_markdown": canvas_md,
                    "grounding_summary": self._build_grounding_summary(
                        file_name=safe_path.name,
                        source_type="digital_native",
                        method="pymupdf_tier0_structured",
                        pages_covered=[p["page"] for p in pages_out],
                        total_pages=total_pages,
                    ),
                }
            except Exception as exc:
                logger.warning("Tier-0 PyMuPDF gagal untuk %s: %s", safe_path.name, exc)
                return None

        if suffix == ".docx":
            try:
                from shared.office import read_docx

                res = read_docx(str(safe_path))
                return {
                    "ok": True,
                    "method": "office_read_docx",
                    "file_name": safe_path.name,
                    "document": res,
                    "grounding_summary": self._build_grounding_summary(
                        file_name=safe_path.name,
                        source_type="digital_native",
                        method="office_read_docx",
                    ),
                }
            except Exception as exc:
                logger.warning("read_docx gagal untuk %s: %s", safe_path.name, exc)
                return {"ok": False, "error": f"Gagal membaca DOCX: {exc}"}

        if suffix == ".xlsx":
            try:
                from shared.office import read_xlsx

                res = read_xlsx(str(safe_path))
                return {
                    "ok": True,
                    "method": "office_read_xlsx",
                    "file_name": safe_path.name,
                    "spreadsheet": res,
                    "grounding_summary": self._build_grounding_summary(
                        file_name=safe_path.name,
                        source_type="digital_native",
                        method="office_read_xlsx",
                    ),
                }
            except Exception as exc:
                logger.warning("read_xlsx gagal untuk %s: %s", safe_path.name, exc)
                return {"ok": False, "error": f"Gagal membaca XLSX: {exc}"}

        if suffix in {".txt", ".md", ".csv"}:
            content = safe_path.read_text(encoding="utf-8", errors="replace")[:50000]
            return {
                "ok": True,
                "method": "plain_text",
                "file_name": safe_path.name,
                "text": content,
                "grounding_summary": self._build_grounding_summary(
                    file_name=safe_path.name,
                    source_type="digital_native",
                    method="plain_text",
                ),
            }

        return None

    @staticmethod
    def _build_grounding_summary(
        *,
        file_name: str,
        source_type: str,
        method: str,
        pages_covered: list[int] | None = None,
        total_pages: int | None = None,
        visual_pages: list[int] | None = None,
    ) -> dict[str, Any]:
        """Bangun ringkasan metadata grounding untuk blok verifikasi sumber."""
        summary: dict[str, Any] = {
            "file_name": file_name,
            "source_type": source_type,
            "method": method,
        }
        if pages_covered is not None:
            summary["pages_covered"] = pages_covered
        if total_pages is not None:
            summary["total_pages"] = total_pages
        if visual_pages:
            summary["visual_pages"] = visual_pages
        return summary

    def _wrap_untrusted(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Terapkan scrubbing dan penandaan untrusted pada output ekstraksi."""
        try:
            import sys

            repo_root_str = str(self._repo_root)
            if repo_root_str not in sys.path:
                sys.path.insert(0, repo_root_str)
            from servers.security_primitives import scrub_sensitive_data, tag_untrusted

            return tag_untrusted(
                scrub_sensitive_data(payload),
                text_fields=("verbatim_text", "text", "document", "spreadsheet", "ocr", "reconstructed_markdown"),
            )
        except Exception:
            return payload

    async def _call_doctr_raw(self, safe_path: Path) -> dict[str, Any]:
        """Kirim berkas ke docTR lokal (:8090/extract).

        PRD 41 Fase 0: docTR dinonaktifkan kecuali `OCR_ALLOW_DOCTR_FALLBACK=true`.
        """
        if os.getenv("OCR_ALLOW_DOCTR_FALLBACK", "").strip().lower() not in {
            "1",
            "true",
            "yes",
            "on",
        }:
            return {
                "ok": False,
                "error": "docTR dinonaktifkan (OCR_ALLOW_DOCTR_FALLBACK=false); gunakan Tier VLM/oar-ocr.",
            }
        url = f"{self._cfg.doctr_ocr_url.rstrip('/')}/extract"
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                with safe_path.open("rb") as fh:
                    files = {"file": (safe_path.name, fh, "application/octet-stream")}
                    resp = await client.post(url, files=files, data={"mode": "layout"})
                if resp.status_code != 200:
                    return {"ok": False, "error": f"docTR mengembalikan status {resp.status_code}."}
                return {"ok": True, "ocr": resp.json()}
        except Exception as exc:  # noqa: BLE001
            logger.warning("docTR OCR gagal: %s", exc)
            return {"ok": False, "error": f"Layanan docTR tidak dapat dijangkau: {type(exc).__name__}"}

    async def _reconstruct_pdf_pages_vlm(
        self,
        safe_path: Path,
        pages: list[int],
        mode: str,
    ) -> list[dict[str, Any]]:
        """Rekonstruksi maksimal 5 halaman PDF bergambar/diagram via Tier-1 VLM."""
        results: list[dict[str, Any]] = []
        for page_num in pages[:5]:
            png_bytes = render_pdf_page_png(safe_path, page_num, dpi=150, max_side=1200)
            vlm_res = await reconstruct_image_with_vlm(
                png_bytes,
                repo_root=self._repo_root,
                mode=mode,
                page_label=f"{safe_path.name} (Halaman {page_num})",
            )
            if vlm_res.get("ok"):
                results.append({"page": page_num, **vlm_res})
        return results

    async def extract_document_via_doctr(self, safe_path: Path, mode: str = "auto") -> dict[str, Any]:
        """Ekstrak & rekonstruksi dokumen: Tier-0 digital -> docTR OCR -> Tier-1 VLM untuk gambar/diagram/tabel."""
        if not safe_path.exists() or not safe_path.is_file():
            return {"ok": False, "error": "Berkas dokumen tidak ditemukan di folder upload."}

        # Jalur 1: Berkas gambar langsung (PNG/JPG/WEBP) -> Rekonstruksi VLM Tier-1, fallback docTR
        if is_image_file(safe_path):
            img_bytes = prepare_image_bytes(safe_path, max_side=1200)
            vlm_res = await reconstruct_image_with_vlm(
                img_bytes,
                repo_root=self._repo_root,
                mode=mode,
                page_label=safe_path.name,
            )
            if vlm_res.get("ok"):
                return self._wrap_untrusted(
                    {
                        "ok": True,
                        "method": vlm_res["provider"],
                        "model": vlm_res["model"],
                        "file_name": safe_path.name,
                        "reconstructed_markdown": vlm_res["markdown"],
                        "grounding_summary": self._build_grounding_summary(
                            file_name=safe_path.name,
                            source_type="vlm_visual",
                            method=f"{vlm_res['provider']}:{vlm_res['model']}",
                            pages_covered=[1],
                            total_pages=1,
                            visual_pages=[1],
                        ),
                        "canvas_artifact_markdown": (
                            f"# Rekonstruksi Digital Gambar — {safe_path.name}\n\n"
                            f"> **Metode:** `{vlm_res['provider']}` (`{vlm_res['model']}`) | **Mode:** `{mode}`\n\n"
                            f"{vlm_res['markdown']}\n"
                        ),
                    }
                )
            doctr_fb = await self._call_doctr_raw(safe_path)
            if doctr_fb.get("ok"):
                doctr_fb["grounding_summary"] = self._build_grounding_summary(
                    file_name=safe_path.name,
                    source_type="ocr_doctr",
                    method="docTR_layout",
                    pages_covered=[1],
                    total_pages=1,
                )
            return self._wrap_untrusted(doctr_fb)

        # Jalur 2: Tier-0 lokal (PDF digital native, DOCX, XLSX, TXT/MD/CSV)
        tier0_res = self._extract_tier0_local(safe_path)
        if tier0_res is not None:
            visual_pages = tier0_res.get("visual_pages") or []
            if visual_pages and mode != "verbatim":
                vlm_pages = await self._reconstruct_pdf_pages_vlm(safe_path, visual_pages, mode)
                if vlm_pages:
                    vlm_section = "\n\n---\n\n".join(
                        f"### Rekonstruksi Visual Halaman {vp['page']}\n\n{vp['markdown']}"
                        for vp in vlm_pages
                    )
                    tier0_res["visual_reconstructions"] = vlm_pages
                    tier0_res["grounding_summary"] = self._build_grounding_summary(
                        file_name=safe_path.name,
                        source_type="digital_native+vlm_visual",
                        method=f"pymupdf_tier0_structured+{vlm_pages[0]['provider']}",
                        pages_covered=tier0_res.get("grounding_summary", {}).get("pages_covered"),
                        total_pages=tier0_res.get("total_pages"),
                        visual_pages=[vp["page"] for vp in vlm_pages],
                    )
                    tier0_res["canvas_artifact_markdown"] = (
                        f"{tier0_res['canvas_artifact_markdown']}\n\n---\n\n"
                        f"## Rekonstruksi Diagram & Objek Visual\n\n{vlm_section}\n"
                    )
            return self._wrap_untrusted(tier0_res)

        # Jalur 3: PDF scan raster / paparan berbasis gambar -> docTR dulu, naik ke VLM bila OCR lemah atau mode visual
        doctr_res = await self._call_doctr_raw(safe_path)
        doctr_text = ""
        if doctr_res.get("ok"):
            ocr_data = doctr_res.get("ocr")
            doctr_text = ocr_data.get("data", "") if isinstance(ocr_data, dict) else str(ocr_data or "")

        needs_vlm = (not doctr_res.get("ok")) or is_weak_ocr(doctr_text) or mode in ("diagram", "table")
        if needs_vlm and safe_path.suffix.lower() == ".pdf":
            import fitz

            with fitz.open(str(safe_path)) as doc:
                target_pages = list(range(1, min(len(doc), 5) + 1))
                total_pages = len(doc)
            vlm_pages = await self._reconstruct_pdf_pages_vlm(safe_path, target_pages, mode)
            if vlm_pages:
                vlm_section = "\n\n---\n\n".join(
                    f"### Halaman {vp['page']} dari {total_pages}\n\n{vp['markdown']}"
                    for vp in vlm_pages
                )
                return self._wrap_untrusted(
                    {
                        "ok": True,
                        "method": vlm_pages[0]["provider"],
                        "model": vlm_pages[0]["model"],
                        "file_name": safe_path.name,
                        "total_pages": total_pages,
                        "reconstructed_pages": len(vlm_pages),
                        "ocr_fallback_text": doctr_text,
                        "reconstructed_markdown": vlm_section,
                        "grounding_summary": self._build_grounding_summary(
                            file_name=safe_path.name,
                            source_type="ocr_doctr+vlm_visual" if doctr_text.strip() else "vlm_visual",
                            method=f"{vlm_pages[0]['provider']}:{vlm_pages[0]['model']}",
                            pages_covered=[vp["page"] for vp in vlm_pages],
                            total_pages=total_pages,
                            visual_pages=[vp["page"] for vp in vlm_pages],
                        ),
                        "canvas_artifact_markdown": (
                            f"# Rekonstruksi Digital Paparan/Scan — {safe_path.name}\n\n"
                            f"> **Metode:** `{vlm_pages[0]['provider']}` (`{vlm_pages[0]['model']}`) | **Halaman Direkonstruksi:** `{len(vlm_pages)}/{total_pages}`\n\n"
                            f"{vlm_section}\n"
                        ),
                    }
                )

        if doctr_res.get("ok"):
            doctr_res["grounding_summary"] = self._build_grounding_summary(
                file_name=safe_path.name,
                source_type="ocr_doctr",
                method="docTR_layout",
            )
            doctr_res["canvas_artifact_markdown"] = (
                f"# Hasil OCR Dokumen — {safe_path.name}\n\n"
                f"> **Metode:** `docTR_layout`\n\n"
                f"{doctr_text}\n"
            )
        return self._wrap_untrusted(doctr_res)

    def validate_upload_path(
        self,
        raw_path: str,
        user_id: str | None = None,
        canonical_user_id: str | None = None,
    ) -> Path:
        """Ekspos validasi path upload agar dipakai dispatcher sebelum membuat job."""
        return resolve_safe_upload_path(
            raw_path,
            self._repo_root,
            user_id=user_id,
            canonical_user_id=canonical_user_id,
        )
