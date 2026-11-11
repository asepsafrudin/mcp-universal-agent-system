"""
ocr_scan_adapter.py
-------------------
Adapter Ekstraksi untuk Dokumen Hasil Pindaian / Scanned Raster Image PDF.
Mendeteksi orientasi halaman (OSD Auto-Deskew 0/90/180/270 derajat) dan mengarahkan
pemrosesan OCR ke RunPod GPU Cloud (atau fallback lokal) sesuai Protokol §13 AGENTS.md.
"""

import asyncio
import base64
import logging
import os
import sys
import subprocess
from pathlib import Path
from typing import Dict, Any, List, Optional

logger = logging.getLogger("universal-document-extractor.ocr")

import fitz

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


class OCRScanAdapter:
    """Adapter OCR untuk dokumen pindaian (scanned raster)."""

    # Ambang minimum 'Orientation confidence' tesseract OSD agar sudut dipercaya.
    # Kalibrasi: teks kapital semua salah-baca (upright -> 180) pada confidence 10.4,
    # sedangkan deteksi benar pada teks huruf campuran >= 13.25. Margin tipis dan sampel
    # kecil, jadi diset konservatif: ragu -> 0 (tidak memutar halaman).
    OSD_MIN_CONFIDENCE = 12.0

    def __init__(self, pdf_path: str):
        self.pdf_path = Path(pdf_path)
        if not self.pdf_path.exists():
            raise FileNotFoundError(f"File PDF tidak ditemukan: {pdf_path}")
        self.doc = fitz.open(str(self.pdf_path))
        self.total_pages = len(self.doc)

    def close(self) -> None:
        """Menutup dokumen PyMuPDF. Aman dipanggil berulang kali."""
        doc = getattr(self, "doc", None)
        if doc is not None:
            try:
                if not doc.is_closed:
                    doc.close()
            except Exception:
                pass

    def __enter__(self) -> "OCRScanAdapter":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def is_scanned_raster(self, threshold_words_per_page: int = 30) -> bool:
        """
        Deteksi dini (triage): Memeriksa apakah PDF merupakan hasil pindaian raster.
        Jika rata-rata kata teks vektor per halaman < threshold, dokumen diklasifikasikan sebagai scan.
        """
        if self.total_pages == 0:
            return True

        total_words = 0
        pages_to_check = min(5, self.total_pages)
        for i in range(pages_to_check):
            text = self.doc[i].get_text("text")
            words = text.split()
            total_words += len(words)

        avg_words = total_words / pages_to_check
        return avg_words < threshold_words_per_page

    def detect_orientation(self, page_index: int = 0) -> int:
        """
        Deteksi rotasi halaman menggunakan Tesseract OSD (--psm 0) jika tersedia.
        Returns sudut rotasi: 0, 90, 180, atau 270 derajat.
        """
        pix = None
        try:
            page = self.doc[page_index]
            pix = page.get_pixmap(dpi=150)
            img_bytes = pix.tobytes("png")
            # Lepas pixmap sedini mungkin; buffer PNG sudah cukup untuk OSD
            pix = None

            # Jalankan tesseract OSD jika binary ada.
            # Input biner: text=False agar byte PNG tidak didekode sebagai teks.
            res = subprocess.run(
                ["tesseract", "stdin", "stdout", "--psm", "0"],
                input=img_bytes,
                capture_output=True,
                timeout=10,
            )
            stdout_text = res.stdout.decode("utf-8", errors="replace")
            angle: Optional[int] = None
            confidence = 0.0
            for line in stdout_text.splitlines():
                if "Rotate:" in line:
                    angle = int(line.split("Rotate:")[1].strip())
                elif "Orientation confidence:" in line:
                    confidence = float(line.split("Orientation confidence:")[1].strip())
            # OSD kurang andal pada teks huruf kapital semua / halaman jarang teks:
            # sudut dengan confidence rendah diabaikan agar halaman tidak diputar keliru.
            if angle is not None and confidence >= self.OSD_MIN_CONFIDENCE:
                return angle
        except Exception:
            pass
        finally:
            pix = None

        return 0

    def auto_deskew_pages(self) -> Dict[int, int]:
        """
        Deteksi dan putar orientasi halaman pindaian yang miring/terbalik ke orientasi tegak (0°).
        Memanfaatkan tesseract OSD dengan ambang confidence aman.
        
        Returns:
            Dict mapping nomor_halaman (1-indexed) -> sudut_rotasi_yang_diterapkan (derajat).
        """
        rotations_applied: Dict[int, int] = {}
        for idx in range(self.total_pages):
            angle = self.detect_orientation(idx)
            if angle and angle != 0:
                page = self.doc[idx]
                page.set_rotation((page.rotation + angle) % 360)
                rotations_applied[idx + 1] = angle
        return rotations_applied

    def extract_with_runpod_ocr(self) -> Dict[str, Any]:
        """
        Eksekusi ekstraksi OCR berpresisi tinggi dengan auto-deskew OSD.
        Sesuai Protokol §13 AGENTS.md, default pengerjaan menggunakan RunPod OCR.
        """
        # 1. Jalankan Auto-Deskew OSD pada seluruh halaman
        rotations_applied = self.auto_deskew_pages()

        # 2. OCR Cloud RunPod — endpoint dibaca dari env saat dipanggil (biasanya berubah-ubah),
        #    gagal dicatat eksplisit, dan selalu jatuh ke fallback layer teks bila tak tersedia.
        try:
            endpoint = (
                os.getenv("RUNPOD_OCR_ENDPOINT_ID", "").strip()
                or os.getenv("RUNPOD_ENDPOINT_ID", "").strip()
                or None
            )
            image_b64 = base64.b64encode(self.pdf_path.read_bytes()).decode("utf-8")

            async def _submit() -> Dict[str, Any]:
                from integrations.runpod.client import RunPodClient

                return await RunPodClient().run_job(
                    input_data={"image": image_b64},
                    endpoint_id=endpoint,
                    sync=True,
                    timeout_seconds=180,
                )

            job_result = asyncio.run(_submit())
            if job_result and job_result.get("success"):
                output = job_result.get("output") or {}
                text = output.get("raw_text") if isinstance(output, dict) else None
                if text is None and isinstance(output.get("data"), dict):
                    text = output["data"].get("raw_text")
                if text:
                    return {
                        "success": True,
                        "engine": "runpod_gpu_cloud",
                        "total_pages": self.total_pages,
                        "auto_deskew_applied": rotations_applied,
                        "markdown_content": text,
                    }
                logger.warning("RunPod OCR selesai tanpa teks: %s", str(job_result)[:200])
        except Exception as exc:  # noqa: BLE001
            logger.warning("RunPod OCR gagal (%s): %s", type(exc).__name__, exc)

        # 3. Fallback PyMuPDF Text Layer jika OCR Cloud tidak aktif
        pages_text: List[str] = []
        for idx, page in enumerate(self.doc):
            t = page.get_text("text").strip()
            if t:
                pages_text.append(f"<!-- Page {idx + 1} -->\n{t}")

        fallback_md = "\n\n---\n\n".join(pages_text)
        return {
            "success": True,
            "engine": "local_raster_fallback",
            "total_pages": self.total_pages,
            "auto_deskew_applied": rotations_applied,
            "markdown_content": fallback_md if fallback_md else "*[Halaman Gambar Pindaian — Memerlukan Pemrosesan RunPod OCR]*",
        }

