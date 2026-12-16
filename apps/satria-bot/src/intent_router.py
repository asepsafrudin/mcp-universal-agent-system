"""Intent Router — Layer 5 (Orchestration).

Modul pengarah niat (intent classifier) untuk memilah pesan masuk WhatsApp
ke jalur pemrosesan yang tepat (RAG hukum, OCR media, pembuatan dokumen, atau percakapan umum).
"""

from __future__ import annotations

import logging
import re

logger = logging.getLogger("satria_router")


class IntentRouter:
    """Layer 5: Intent Router.

    Bertugas memilah pesan masuk apakah harus masuk ke RAG, OCR, atau percakapan biasa.
    """

    @staticmethod
    async def route(message: str, has_media: bool) -> str:
        """Mengembalikan jenis intent dari pesan masuk."""
        # Aturan AGENTS.md: Delegasikan pembacaan media ke RunPod OCR
        if has_media:
            logger.info("Media terdeteksi, routing ke RunPod OCR.")
            return "ocr_extraction"

        text_lower = message.lower()

        # TASK-301: Deteksi permohonan pratinjau berkas PDF sumber (Archive Concierge)
        if (
            any(
                kw in text_lower
                for kw in (
                    "preview pdf",
                    "pdf sumber",
                    "sumber kode:",
                    "minta akses preview",
                    "canvas preview",
                )
            )
            or re.search(r"\bSARM_(?:DAERAH|KL)_[A-Za-z0-9_]+\b", message, re.IGNORECASE)
            or re.match(r"^(?:!|\b)(?:setujui|approve|tolak|reject)\s+REQ-", message.strip(), re.IGNORECASE)
        ):
            return "intent_pdf_archive_request"

        # Pembersihan / reset siklus hidup memori (Memory Lifecycle)
        if any(
            kw in text_lower
            for kw in (
                "bersihkan memory",
                "bersihkan memori",
                "hapus memori",
                "clear memory",
                "reset memory",
                "tutup sesi",
                "mulai sesi baru",
                "bersihkan kontak",
            )
        ):
            return "memory_reset"

        # Pelacakan korespondensi dan surat dinas (Satria Correspondence)
        if any(
            kw in text_lower
            for kw in (
                "korespondensi",
                "surat masuk",
                "surat keluar",
                "lacak surat",
                "arsip dan perpustakaan",
                "disposisi surat",
            )
        ):
            return "correspondence_query"

        # Pertanyaan kapabilitas sistem, perkakas, atau kesiapan agen
        if any(
            kw in text_lower
            for kw in (
                "eksekusi perintah",
                "code editor",
                "terhubung dengan agen",
                "cek koneksi dengan agen",
                "koneksi dengan agen",
                "tools ocr siap",
                "siap dioperasikan",
                "jalankan agen",
            )
        ):
            return "capability_discovery"

        # Evaluasi Doktrin Hukum & Metodologi 6 Dimensi BPHN
        if any(
            kw in text_lower
            for kw in (
                "bphn",
                "6 dimensi",
                "enam dimensi",
                "analisis doktrin",
                "evaluasi perda",
                "metode yang digunakan oleh bphn",
            )
        ):
            return "legal_doctrine_bphn"

        # Deteksi intent penyusunan Kerangka Acuan Kerja (KAK / TOR) (doc 07 Fase 2)
        if re.search(r"\b(kak|tor|kerangka acuan kerja|rancangan kegiatan)\b", text_lower):
            return "tor_drafting"

        if any(keyword in text_lower for keyword in ["buatkan surat", "draft", "naskah"]):
            return "document_drafting"

        # Heuristik RAG pencarian regulasi operasional Kemendagri
        if any(keyword in text_lower for keyword in ["aturan", "pasal", "uu", "permendagri", "regulasi"]):
            return "legal_rag_search"

        # Single-URL reader (dialihkan ke sidecar rust-crawler)
        if re.search(r"https?://[^\s<>\"']+", message, re.IGNORECASE):
            return "url_reader"

        return "general_conversation"
