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
from _bootstrap_path import MCP_ROOT, ensure_paths

ensure_paths()

from core.secrets import load_runtime_secrets  # noqa: E402

logger = logging.getLogger("satria_ocr_handler")

# Direktori isolasi penyimpanan media masuk
INBOX_DIR = MCP_ROOT / "storage" / "satria_data" / "inbox"
OUTBOX_DIR = MCP_ROOT / "storage" / "satria_data" / "outbox"

SUPPORTED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tiff", ".tif"}
SUPPORTED_DOC_EXTS = {".pdf"}


class SatriaOCRHandler:
    """
    Handler OCR dan Pemrosesan Dokumen berbasis RunPod GPU Serverless untuk Satria Bot.
    """

    def __init__(
        self,
        inbox_dir: Path = INBOX_DIR,
        default_namespace: str = "bot:satria:memory",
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
        """Lazy initialization untuk modul RunPod tools."""
        if self._initialized:
            return True

        load_runtime_secrets()
        self.ocr_endpoint_id = (
            self.ocr_endpoint_id
            or os.getenv("RUNPOD_OCR_ENDPOINT_ID")
            or os.getenv("RUNPOD_ENDPOINT_ID")
            or "s1dfdtqol2p7ix"
        ).strip()
        self.heavy_endpoint_id = (
            self.heavy_endpoint_id
            or os.getenv("RUNPOD_HEAVY_OCR_ENDPOINT_ID")
            or "lhpduw3m4ro1w1"
        ).strip()

        try:
            from integrations.runpod.tools import (
                runpod_ocr_process,
                runpod_process_heavy_document,
            )
            from integrations.runpod.client import get_runpod_client

            self._runpod_ocr_fn = runpod_ocr_process
            self._runpod_heavy_fn = runpod_process_heavy_document
            self._runpod_client = get_runpod_client()
            self._initialized = True
            logger.info(
                f"SatriaOCRHandler berhasil diinisialisasi (OCR Endpoint: {self.ocr_endpoint_id}, "
                f"Heavy Endpoint: {self.heavy_endpoint_id})"
            )
            return True
        except ImportError as e:
            logger.error(f"Gagal mengimpor modul integrations.runpod: {e}")
            return False
        except Exception as e:
            logger.error(f"Inisialisasi SatriaOCRHandler gagal: {e}")
            return False

    def ensure_ready(self) -> bool:
        """Pemeriksaan nyata untuk endpoint /health (audit P0-1)."""
        return self._lazy_init()

    async def check_health(self) -> dict[str, Any]:
        """Cek ketersediaan dan status worker GPU di endpoint RunPod."""
        if not self._lazy_init():
            return {"status": "unavailable", "reason": "Modul RunPod tidak dapat dimuat"}

        try:
            res = await self._runpod_client.check_health(endpoint_id=self.ocr_endpoint_id)
            return {
                "status": "ok" if res.get("workers", {}).get("ready", 0) >= 0 else "degraded",
                "endpoint_id": self.ocr_endpoint_id,
                "workers": res.get("workers", {}),
            }
        except Exception as e:
            logger.warning(f"RunPod health check error: {e}")
            return {"status": "error", "endpoint_id": self.ocr_endpoint_id, "error": str(e)}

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

        target_name = f"wa_{timestamp}_{rand_id}{ext}"
        target_path = self.inbox_dir / target_name

        if media_bytes:
            with open(target_path, "wb") as f:
                f.write(media_bytes)
        elif media_base64:
            clean_b64 = re.sub(r"^data:[^;]+;base64,", "", media_base64.strip())
            decoded = base64.b64decode(clean_b64)
            with open(target_path, "wb") as f:
                f.write(decoded)
        else:
            raise ValueError("media_bytes atau media_base64 wajib disediakan")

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
        1. File lokal yang sudah ada di disk.
        2. Stream bytes atau base64 langsung dari webhook Baileys.
        """
        if not self._lazy_init():
            return {
                "success": False,
                "error": "RunPod OCR integration tidak tersedia",
                "text": "",
            }

        target_path: Path | None = None

        try:
            # 1. Resolusi berkas target
            if file_path:
                target_path = Path(file_path)
                if not target_path.exists():
                    return {"success": False, "error": f"File tidak ditemukan: {file_path}", "text": ""}
            elif media_bytes or media_base64:
                target_path = self.save_media_to_inbox(
                    media_bytes=media_bytes,
                    media_base64=media_base64,
                    original_filename=original_filename,
                )
            else:
                return {"success": False, "error": "Tidak ada media atau path yang diberikan", "text": ""}

            ext = target_path.suffix.lower()
            ns = namespace or self.default_namespace
            start_t = time.perf_counter()

            # 2. Rute Pemrosesan: Dokumen Tebal (Heavy PDF) vs Gambar Tunggal
            if ext == ".pdf":
                logger.info(f"[OCR] Memproses dokumen PDF: {target_path.name} via RunPod Heavy Doc Worker")
                res = await self._runpod_heavy_fn(
                    file_path=str(target_path),
                    chunk_size=10,
                    namespace=ns,
                    save_to_memory=save_to_memory,
                    endpoint_id=self.heavy_endpoint_id,
                )
                duration = time.perf_counter() - start_t

                if not res.get("success"):
                    logger.warning(f"[OCR] Heavy Doc worker gagal, fallback ke single OCR: {res.get('error')}")
                    # Fallback ke OCR standar
                    res = await self._runpod_ocr_fn(
                        file_path=str(target_path),
                        endpoint_id=self.ocr_endpoint_id,
                        namespace=ns,
                        save_to_memory=save_to_memory,
                    )

                raw_text = res.get("full_markdown") or res.get("data", {}).get("text") or ""
                return {
                    "success": res.get("success", False),
                    "file_path": str(target_path),
                    "file_name": target_path.name,
                    "mime_type": "application/pdf",
                    "text": raw_text,
                    "page_count": res.get("total_pages", 1),
                    "metadata": res.get("metadata", {}),
                    "duration_sec": round(duration, 2),
                    "engine": "runpod_heavy_document",
                    "sender_id": sender_id,
                }

            elif ext in SUPPORTED_IMAGE_EXTS:
                logger.info(
                    "[OCR] Memproses gambar: %s via RunPod OCR Worker (%s)",
                    target_path.name,
                    self.ocr_endpoint_id,
                )
                res = await self._runpod_ocr_fn(
                    file_path=str(target_path),
                    endpoint_id=self.ocr_endpoint_id,
                    namespace=ns,
                    save_to_memory=save_to_memory,
                )
                duration = time.perf_counter() - start_t

                output_data = res.get("data", {})
                raw_text = ""
                if isinstance(output_data, dict):
                    raw_text = output_data.get("text") or output_data.get("raw_text") or ""
                elif isinstance(output_data, str):
                    raw_text = output_data

                return {
                    "success": res.get("success", False),
                    "file_path": str(target_path),
                    "file_name": target_path.name,
                    "mime_type": mimetypes.guess_type(str(target_path))[0] or "image/png",
                    "text": raw_text,
                    "data": output_data,
                    "duration_sec": round(duration, 2),
                    "engine": "runpod_ocr_process",
                    "job_id": res.get("job_id"),
                    "sender_id": sender_id,
                }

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
