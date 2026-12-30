"""
OCR Handler — Layer 5 (Media & Document Intelligence)
Satria Cognitive Assistant

Menangani ekstraksi teks, pembacaan dokumen scan/digital, dan analisis gambar
dari pesan WhatsApp menggunakan RunPod GPU Serverless Workers.

Sesuai Protokol:
- AGENTS.md §13: Protokol Analisis Visi & OCR (RunPod Default / Cloud-First).
- AGENTS.md §4: Storage Isolation — lampiran diunduh ke storage/satria_data/inbox/.
- 02-TDD-Satria-Bot.md: Delegasi OCR non-blocking async.
"""

from __future__ import annotations

import base64
import logging
import mimetypes
import os
import re
import time
import uuid
from pathlib import Path
from typing import Any

# Bootstrap path terpusat (audit P0-2): MCP_ROOT dipakai untuk direktori storage.
from _bootstrap_path import MCP_ROOT, ensure_env, ensure_paths

ensure_paths()

from servers.memory.namespace import BOT_SATRIA  # noqa: E402

try:
    from core.secrets import load_runtime_secrets  # noqa: E402
except ImportError:
    load_runtime_secrets = ensure_env

logger = logging.getLogger("satria_ocr_handler")


def _doctr_fallback_enabled() -> bool:
    """Return True only when legacy docTR fallback is explicitly enabled.

    PRD 41 Fase 0: docTR is retired by default; Tier 2 uses Rust `oar-ocr`.
    """
    return os.getenv("OCR_ALLOW_DOCTR_FALLBACK", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }

# Direktori isolasi penyimpanan media masuk
INBOX_DIR = MCP_ROOT / "storage" / "satria_data" / "inbox"
OUTBOX_DIR = MCP_ROOT / "storage" / "satria_data" / "outbox"
ALLOWED_MEDIA_ROOTS = (
    INBOX_DIR,
    MCP_ROOT / "storage" / "admin_data" / "incoming_docs",
    MCP_ROOT / "storage" / "librechat" / "uploads",
    MCP_ROOT / "storage" / "satria_uploads",
)
MAX_MEDIA_BYTES = 15 * 1024 * 1024

SUPPORTED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif"}
SUPPORTED_DOC_EXTS = {".pdf"}
SUPPORTED_ALL_EXTS = SUPPORTED_IMAGE_EXTS | SUPPORTED_DOC_EXTS


class SatriaOCRHandler:
    """
    Handler OCR dan Pemrosesan Dokumen berbasis RunPod GPU Serverless untuk Satria Bot.
    """

    def __init__(
        self,
        inbox_dir: Path = INBOX_DIR,
        default_namespace: str = BOT_SATRIA,
        ocr_endpoint_id: str | None = None,
        heavy_endpoint_id: str | None = None,
    ):
        load_runtime_secrets()
        self.inbox_dir = inbox_dir
        self.default_namespace = default_namespace
        self.ocr_endpoint_id = (
            ocr_endpoint_id
            or os.getenv("RUNPOD_OCR_ENDPOINT_ID")
            or os.getenv("RUNPOD_ENDPOINT_ID")
            or "s1dfdtqol2p7ix"
        ).strip()
        self.heavy_endpoint_id = (
            heavy_endpoint_id
            or os.getenv("RUNPOD_HEAVY_OCR_ENDPOINT_ID")
            or "lhpduw3m4ro1w1"
        ).strip()
        self._initialized = False
        self._runpod_ocr_fn = None
        self._runpod_heavy_fn = None
        self._runpod_client = None

        self._ensure_storage_dir()

    def _ensure_storage_dir(self) -> None:
        """Pastikan direktori storage/satria_data/inbox ada."""
        self.inbox_dir.mkdir(parents=True, exist_ok=True)
        OUTBOX_DIR.mkdir(parents=True, exist_ok=True)

    def _lazy_init(self) -> bool:
        """Inisialisasi pipeline OCR 4-Tier (PyMuPDF -> docTR :8090 -> Tesseract/GCV)."""
        if self._initialized:
            return True

        load_runtime_secrets()
        self.doctr_url = os.getenv("DOCTR_OCR_URL", "http://127.0.0.1:8090").rstrip("/")
        self._initialized = True
        logger.info(
            "SatriaOCRHandler 4-Tier diinisialisasi (oar-ocr Rust on-demand; docTR fallback=%s)",
            "enabled" if _doctr_fallback_enabled() else "disabled",
        )
        return True

    def ensure_ready(self) -> bool:
        """Pemeriksaan nyata untuk endpoint /health (audit P0-1)."""
        return self._lazy_init()

    async def check_health(self) -> dict[str, Any]:
        """Cek ketersediaan backend OCR lokal (oar-ocr) dan docTR bila diaktifkan."""
        self._lazy_init()
        oar_ok = False
        try:
            from shared.ocr_worker import is_oar_worker_available

            oar_ok = bool(is_oar_worker_available())
        except Exception:
            oar_ok = False

        doctr_enabled = _doctr_fallback_enabled()
        doctr_ok = False
        if doctr_enabled:
            try:
                import httpx
                async with httpx.AsyncClient(timeout=3.0) as client:
                    resp = await client.get(f"{self.doctr_url}/docs")
                    doctr_ok = resp.status_code == 200
            except Exception:
                doctr_ok = False

        return {
            "status": "ok" if (oar_ok or doctr_ok) else "degraded",
            "local_backend": "oar" if oar_ok else ("doctr" if doctr_ok else "none"),
            "oar_worker_available": oar_ok,
            "doctr_url": self.doctr_url,
            "doctr_enabled": doctr_enabled,
            "doctr_reachable": doctr_ok,
        }

    def _validate_safe_media_path(self, raw_path: str | Path) -> Path:
        """Pastikan path berada di dalam sandbox direktori media yang diizinkan."""
        raw_str = str(raw_path).strip()
        if not raw_str or "\x00" in raw_str:
            raise ValueError("Path media kosong atau tidak valid.")

        candidate = Path(raw_str)
        if candidate.is_symlink():
            raise ValueError("Symlink tidak diizinkan untuk berkas media OCR.")

        resolved = candidate.resolve(strict=False)
        allowed_roots = [self.inbox_dir.resolve(), *(r.resolve() for r in ALLOWED_MEDIA_ROOTS)]
        if not any(resolved.is_relative_to(root) for root in allowed_roots):
            raise ValueError(f"Path media berada di luar sandbox yang diizinkan: {resolved.name}")

        if not resolved.exists() or not resolved.is_file():
            raise FileNotFoundError(f"File tidak ditemukan: {resolved.name}")

        if resolved.stat().st_size > MAX_MEDIA_BYTES:
            raise ValueError(f"Ukuran berkas melebihi batas {MAX_MEDIA_BYTES // (1024 * 1024)} MB.")

        return resolved

    @staticmethod
    def _validate_magic_bytes(file_path: Path) -> bool:
        """Validasi magic bytes berkas agar sesuai dengan ekstensinya."""
        ext = file_path.suffix.lower()
        with open(file_path, "rb") as fh:
            header = fh.read(16)
        if not header:
            return False
        if ext == ".pdf":
            return header.startswith(b"%PDF-")
        if ext == ".png":
            return header.startswith(b"\x89PNG\r\n\x1a\n")
        if ext in {".jpg", ".jpeg"}:
            return header.startswith(b"\xff\xd8\xff")
        if ext == ".webp":
            return len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP"
        if ext == ".bmp":
            return header.startswith(b"BM")
        if ext in {".tif", ".tiff"}:
            return header.startswith((b"II*\x00", b"MM\x00*"))
        return False

    def save_media_to_inbox(
        self,
        media_bytes: bytes | None = None,
        media_base64: str | None = None,
        original_filename: str | None = None,
        mime_type: str | None = None,
    ) -> Path:
        """
        Menyimpan berkas media masuk ke direktori storage/satria_data/inbox/
        dengan konvensi penamaan yang aman dan terisolasi.
        """
        self._ensure_storage_dir()
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        rand_id = uuid.uuid4().hex[:8]

        ext = ""
        if original_filename:
            ext = Path(original_filename).suffix.lower()
        if not ext and mime_type:
            ext = mimetypes.guess_extension(mime_type) or ""
        if not ext:
            ext = ".png"
        if ext not in SUPPORTED_ALL_EXTS:
            raise ValueError(f"Ekstensi berkas '{ext}' tidak diizinkan.")

        if media_bytes is not None:
            payload = media_bytes
        elif media_base64:
            clean_b64 = re.sub(r"^data:[^;]+;base64,", "", media_base64.strip())
            payload = base64.b64decode(clean_b64)
        else:
            raise ValueError("media_bytes atau media_base64 wajib disediakan")

        if len(payload) > MAX_MEDIA_BYTES:
            raise ValueError(f"Ukuran berkas melebihi batas {MAX_MEDIA_BYTES // (1024 * 1024)} MB.")

        target_name = f"wa_{timestamp}_{rand_id}{ext}"
        target_path = (self.inbox_dir / target_name).resolve()
        if not target_path.is_relative_to(self.inbox_dir.resolve()):
            raise ValueError("Path target berada di luar inbox.")

        with open(target_path, "wb") as f:
            f.write(payload)

        if not self._validate_magic_bytes(target_path):
            target_path.unlink(missing_ok=True)
            raise ValueError(f"Magic bytes tidak sesuai dengan ekstensi {ext}.")

        logger.info(f"Media berhasil disimpan di inbox: {target_path} ({target_path.stat().st_size} bytes)")
        return target_path

    async def process_document(
        self,
        file_path: str | Path | None = None,
        media_bytes: bytes | None = None,
        media_base64: str | None = None,
        original_filename: str | None = None,
        sender_id: str | None = None,
        save_to_memory: bool = True,
        namespace: str | None = None,
    ) -> dict[str, Any]:
        """
        Memproses dokumen/gambar via RunPod OCR.

        Mendukung:
        1. File lokal yang sudah ada di disk (wajib di dalam sandbox media).
        2. Stream bytes atau base64 langsung dari webhook Baileys.
        """
        target_path: Path | None = None

        try:
            # 1. Resolusi & validasi sandbox berkas target sebelum menyentuh engine OCR
            if file_path:
                target_path = self._validate_safe_media_path(file_path)
            elif media_bytes or media_base64:
                target_path = self.save_media_to_inbox(
                    media_bytes=media_bytes,
                    media_base64=media_base64,
                    original_filename=original_filename,
                )
            else:
                return {"success": False, "error": "Tidak ada media atau path yang diberikan", "text": ""}

            ext = target_path.suffix.lower()
            if ext not in SUPPORTED_ALL_EXTS:
                return {
                    "success": False,
                    "error": f"Format berkas '{ext}' belum didukung. Gunakan PDF atau gambar (PNG/JPG/WEBP).",
                    "text": "",
                    "file_path": str(target_path),
                }

            if not self._validate_magic_bytes(target_path):
                return {
                    "success": False,
                    "error": f"Magic bytes berkas tidak valid untuk format '{ext}'.",
                    "text": "",
                    "file_path": str(target_path),
                }

            if not self._lazy_init():
                return {
                    "success": False,
                    "error": "Pipeline OCR tidak tersedia",
                    "text": "",
                }
            start_t = time.perf_counter()

            # 2. Rute Pemrosesan Berjenjang (4-Tier OCR)
            if ext == ".pdf":
                import asyncio

                raw_text = ""
                page_count = 1
                engine_used = "none"

                # Tier 0: Ekstraksi digital native PyMuPDF (hemat biaya, batas 25 halaman)
                try:
                    import fitz

                    def _extract_tier0(path_str: str) -> tuple[str, int]:
                        parts: list[str] = []
                        with fitz.open(path_str) as doc:
                            total = len(doc)
                            for idx in range(min(total, 25)):
                                txt = doc[idx].get_text("text").strip()
                                if txt:
                                    parts.append(f"[Halaman {idx + 1}]\n{txt}")
                        return "\n\n".join(parts), total

                    tier0_text, page_count = await asyncio.to_thread(_extract_tier0, str(target_path))
                    if page_count > 0 and (len(tier0_text.strip()) / min(page_count, 25)) >= 50:
                        raw_text = tier0_text
                        engine_used = "tier0_pymupdf_digital"
                except Exception as exc:
                    logger.warning("[OCR] Tier 0 PyMuPDF gagal: %s", exc)

                # Tier 2: Rust oar-ocr on-demand (fallback ke docTR :8090)
                if not raw_text:
                    try:
                        from shared.ocr_worker import extract_with_oar, is_oar_worker_available

                        if is_oar_worker_available():
                            oar_text, oar_engine = await asyncio.to_thread(
                                extract_with_oar, str(target_path), "layout"
                            )
                            if isinstance(oar_text, str) and len(oar_text.strip()) > 30:
                                raw_text = oar_text.strip()
                                engine_used = f"tier2_{oar_engine}"
                    except Exception as exc:
                        logger.warning("[OCR] Tier 2 oar-ocr PDF gagal: %s", exc)

                if not raw_text and _doctr_fallback_enabled():
                    try:
                        import httpx

                        async with httpx.AsyncClient(timeout=45.0) as client:
                            with open(target_path, "rb") as fh:
                                resp = await client.post(
                                    f"{self.doctr_url}/extract",
                                    files={"file": (target_path.name, fh, "application/pdf")},
                                    data={"mode": "layout"},
                                )
                        if resp.status_code == 200:
                            payload_json = resp.json()
                            candidate = payload_json.get("data", "") if isinstance(payload_json, dict) else ""
                            if isinstance(candidate, str) and len(candidate.strip()) > 30:
                                raw_text = candidate.strip()
                                engine_used = "tier2_doctr_local"
                    except Exception as exc:
                        logger.warning("[OCR] Tier 2 docTR gagal: %s", exc)

                # Tier 1 / Fallback: Tesseract OSD + Google Cloud Vision via servers.ula
                if not raw_text:
                    try:
                        from servers.ula.tools.pdf_extractor import _ocr_pdf_pages

                        ocr_pages, method_used = await asyncio.to_thread(
                            _ocr_pdf_pages, target_path, min(page_count or 1, 5)
                        )
                        candidate = "\n\n".join(ocr_pages).strip()
                        if candidate:
                            raw_text = candidate
                            engine_used = f"tier1_{method_used}"
                    except Exception as exc:
                        logger.warning("[OCR] Tier 1 ULA fallback gagal: %s", exc)

                duration = time.perf_counter() - start_t
                from servers.security_primitives import scrub_sensitive_data, tag_untrusted

                return tag_untrusted(
                    {
                        "success": bool(raw_text),
                        "file_path": str(target_path),
                        "file_name": target_path.name,
                        "mime_type": "application/pdf",
                        "text": scrub_sensitive_data(raw_text),
                        "page_count": page_count,
                        "duration_sec": round(duration, 2),
                        "engine": engine_used,
                        "sender_id": sender_id,
                    },
                    text_fields=("text",),
                )

            elif ext in SUPPORTED_IMAGE_EXTS:
                import asyncio

                raw_text = ""
                engine_used = "none"

                # Tier 2: Rust oar-ocr on-demand (fallback ke docTR :8090)
                try:
                    from shared.ocr_worker import extract_with_oar, is_oar_worker_available

                    if is_oar_worker_available():
                        oar_text, oar_engine = await asyncio.to_thread(
                            extract_with_oar, str(target_path), "layout"
                        )
                        if isinstance(oar_text, str) and oar_text.strip():
                            raw_text = oar_text.strip()
                            engine_used = f"tier2_{oar_engine}"
                except Exception as exc:
                    logger.warning("[OCR] Tier 2 oar-ocr gambar gagal: %s", exc)

                if not raw_text and _doctr_fallback_enabled():
                    try:
                        import httpx

                        mime = mimetypes.guess_type(str(target_path))[0] or "image/png"
                        async with httpx.AsyncClient(timeout=45.0) as client:
                            with open(target_path, "rb") as fh:
                                resp = await client.post(
                                    f"{self.doctr_url}/extract",
                                    files={"file": (target_path.name, fh, mime)},
                                    data={"mode": "layout"},
                                )
                        if resp.status_code == 200:
                            payload_json = resp.json()
                            candidate = payload_json.get("data", "") if isinstance(payload_json, dict) else ""
                            if isinstance(candidate, str) and candidate.strip():
                                raw_text = candidate.strip()
                                engine_used = "tier2_doctr_local"
                    except Exception as exc:
                        logger.warning("[OCR] Tier 2 docTR gambar gagal: %s", exc)

                # Tier 1 Fallback: Google Cloud Vision via servers.bridge.tools.vision
                if not raw_text:
                    try:
                        from servers.bridge.tools import vision

                        res = await asyncio.to_thread(vision.ocr, str(target_path), "DOCUMENT_TEXT_DETECTION")
                        if isinstance(res, dict) and res.get("status") == "ok" and res.get("text"):
                            raw_text = res["text"].strip()
                            engine_used = "tier1_google_vision"
                    except Exception as exc:
                        logger.warning("[OCR] Tier 1 Google Vision gambar gagal: %s", exc)

                duration = time.perf_counter() - start_t
                from servers.security_primitives import scrub_sensitive_data, tag_untrusted

                return tag_untrusted(
                    {
                        "success": bool(raw_text),
                        "file_path": str(target_path),
                        "file_name": target_path.name,
                        "mime_type": mimetypes.guess_type(str(target_path))[0] or "image/png",
                        "text": scrub_sensitive_data(raw_text),
                        "duration_sec": round(duration, 2),
                        "engine": engine_used,
                        "sender_id": sender_id,
                    },
                    text_fields=("text",),
                )

            else:
                return {
                    "success": False,
                    "error": f"Format berkas '{ext}' belum didukung. Gunakan PDF atau gambar (PNG/JPG/WEBP).",
                    "text": "",
                    "file_path": str(target_path),
                }

        except Exception as e:
            logger.error(f"[OCR] Exception saat memproses dokumen: {e}")
            return {
                "success": False,
                "error": str(e),
                "text": "",
                "file_path": str(target_path) if target_path else None,
            }

    def cleanup_old_inbox_files(self, max_age_hours: int = 24) -> int:
        """
        Membersihkan file lama di inbox yang berusia melebihi max_age_hours
        demi menjaga kebersihan storage (AGENTS.md §4).
        """
        now = time.time()
        max_age_sec = max_age_hours * 3600
        removed = 0

        try:
            for item in self.inbox_dir.iterdir():
                if item.is_file():
                    age = now - item.stat().st_mtime
                    if age > max_age_sec:
                        item.unlink(missing_ok=True)
                        removed += 1
            if removed > 0:
                logger.info(f"Pembersihan inbox: {removed} berkas lama dihapus.")
        except Exception as e:
            logger.warning(f"Gagal membersihkan berkas lama inbox: {e}")

        return removed


# Singleton instance OCR handler
satria_ocr = SatriaOCRHandler()
