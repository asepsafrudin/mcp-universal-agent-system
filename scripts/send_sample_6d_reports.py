#!/usr/bin/env python3
"""
send_sample_6d_reports.py — Analisis Yuridis 6 Dimensi BPHN untuk 2 Sampel Regulasi BPK
======================================================================================
1. Membaca berkas PDF & metadata dari 2 regulasi penting (2026).
2. Mengeksekusi evaluasi 6 Dimensi BPHN via VaneConnector (Groq/RunPod).
3. Mengirimkan laporan lengkap & mendalam ke Telegram admin chat.
"""

from __future__ import annotations

import os
import sys
import time
import logging
import requests
from pathlib import Path

REPO_ROOT = Path("/home/aseps/MCP")
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "core" / "mcp-unified") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "core" / "mcp-unified"))

from scripts.load_env import load_env
load_env(verbose=False)

from integrations.vane_connector import VaneConnector
import fitz  # PyMuPDF

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] [%(levelname)s] %(message)s")
logger = logging.getLogger("send_sample_6d")

PDF_DIR = REPO_ROOT / "storage" / "documents" / "peraturan_bpk"

TG_BOT_TOKEN = os.getenv("TG_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN", "")
TG_CHAT_ID   = os.getenv("TG_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID", "")


def send_telegram_chunked(text: str, parse_mode: str = "Markdown"):
    """Mengirim pesan panjang ke Telegram dengan pemecahan per 3800 karakter."""
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        logger.error("TG_BOT_TOKEN atau TG_CHAT_ID belum terkonfigurasi.")
        return

    url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
    
    chunks = []
    curr = ""
    for line in text.split("\n"):
        if len(curr) + len(line) + 1 > 3800:
            chunks.append(curr)
            curr = line + "\n"
        else:
            curr += line + "\n"
    if curr.strip():
        chunks.append(curr)

    for idx, chunk in enumerate(chunks, 1):
        payload = {
            "chat_id": TG_CHAT_ID,
            "text": chunk,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True
        }
        try:
            resp = requests.post(url, json=payload, timeout=15)
            if resp.status_code != 200:
                # Fallback to plain text if markdown parse error
                payload.pop("parse_mode", None)
                resp = requests.post(url, json=payload, timeout=15)
            logger.info(f"Telegram Part {idx}/{len(chunks)} Status: {resp.status_code}")
            time.sleep(1.0)
        except Exception as e:
            logger.error(f"Telegram Error: {e}")


def extract_pdf_snippet(pdf_path: Path, max_pages: int = 5) -> str:
    """Mengekstrak teks halaman konsiderans & pasal awal."""
    if not pdf_path.exists():
        return ""
    try:
        doc = fitz.open(pdf_path)
        pages_text = []
        for i in range(min(max_pages, len(doc))):
            t = doc[i].get_text() or ""
            if t.strip():
                pages_text.append(f"--- Halaman {i+1} ---\n{t.strip()}")
        doc.close()
        return "\n\n".join(pages_text)
    except Exception as e:
        logger.error(f"Error reading PDF {pdf_path}: {e}")
        return ""


def main():
    logger.info("=" * 70)
    logger.info("🚀 MENJALANKAN LEGAL AGENT: ANALISIS 6 DIMENSI BPHN (2 SAMPEL)")
    logger.info("=" * 70)

    vane = VaneConnector()

    samples = [
        {
            "reg_id": "350096",
            "title": "UU No. 5 Tahun 2026 tentang Perubahan Ketiga atas Undang-Undang Nomor 2 Tahun 2002 tentang Kepolisian Negara Republik Indonesia",
            "nomor": "5",
            "tahun": "2026",
            "jenis": "Undang-Undang",
            "status": "Berlaku",
            "url": "https://peraturan.bpk.go.id/Details/350096/uu-no-5-tahun-2026",
            "pdf_file": PDF_DIR / "350096.pdf",
            "focus_notes": "Fokus pada penguatan kelembagaan Kepolisian, batasan usia pensiun, wewenang pembinaan ketertiban umum di daerah, dan harmonisasi dengan Perda Trantibum."
        },
        {
            "reg_id": "352436",
            "title": "UU No. 2 Tahun 2026 tentang Pelindungan Pekerja Rumah Tangga (PPRT)",
            "nomor": "2",
            "tahun": "2026",
            "jenis": "Undang-Undang",
            "status": "Berlaku",
            "url": "https://peraturan.bpk.go.id/Details/352436/uu-no-2-tahun-2026",
            "pdf_file": PDF_DIR / "352436.pdf",
            "focus_notes": "Fokus pada pengakuan hak dasar PRT, peran Pengawasan Ketenagakerjaan Dinas Tenaga Kerja Daerah, kewajiban pelaporan tingkat RT/RW/Desa, dan penyelesaian sengketa hubungan kerja."
        }
    ]

    for i, s in enumerate(samples, 1):
        logger.info(f"[{i}/2] Memproses Analisis 6 Dimensi: {s['title']}")
        pdf_text = extract_pdf_snippet(s["pdf_file"])
        logger.info(f"• Berkas PDF: {s['pdf_file'].name} ({len(pdf_text)} karakter teks terbaca)")

        t0 = time.time()
        res = vane.synthesize_6_dimensions(
            title=s["title"],
            metadata={
                "Jenis": s["jenis"],
                "Nomor": s["nomor"],
                "Tahun": s["tahun"],
                "Status": s["status"],
                "Tautan Resmi": s["url"]
            },
            extracted_text=pdf_text,
            context_notes=s["focus_notes"]
        )
        elapsed = round(time.time() - t0, 2)
        logger.info(f"• AI Synthesis selesai dalam {elapsed}s via {res.get('model_used')}")

        if not res.get("success"):
            logger.error(f"Gagal: {res.get('error')}")
            continue

        analysis_body = res["analysis_6d"]

        # Format Pesan Laporan Telegram
        telegram_report = (
            f"🏛️ *LAPORAN ANALISIS YURIDIS 6 DIMENSI (BPHN)*\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"📄 *Regulasi:* {s['title']}\n"
            f"📌 *Status:* {s['status']} | *Tahun:* {s['tahun']}\n"
            f"🔗 [Tautan Portal BPK]({s['url']})\n"
            f"🤖 *Engine AI:* `{res.get('model_used')}`\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"{analysis_body}\n\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"⚖️ _Disusun secara otomatis oleh Legal AI Agent MCP Unified berdasarkan Pedoman BPHN No. PHN-HN.01.03-07._"
        )

        logger.info("• Mengirim laporan lengkap ke Telegram...")
        send_telegram_chunked(telegram_report)
        logger.info(f"✅ Laporan {i} terkirim!")

    logger.info("=" * 70)
    logger.info("🎉 SELURUH LAPORAN 6 DIMENSI TELAH TERKIRIM KE TELEGRAM")
    logger.info("=" * 70)


if __name__ == "__main__":
    main()
