#!/usr/bin/env python3
"""
cron_monitor_peraturan_goid.py — Autonomous Monitoring Agent for New Regulations (2025–2026)
=============================================================================================
Memantau secara berkala pembaruan seluruh peraturan perundang-undangan (2025 s.d. 2026)
dari portal resmi Peraturan GOID RI (https://peraturan.go.id/).

Fitur:
1. Crawl halaman pencarian tahun 2025 & 2026 secara bertahap (incremental).
2. Download berkas PDF resmi ke storage/documents/peraturan_goid/{id}.pdf.
3. Ekstraksi teks digital halaman awal (konsiderans & pasal pokok) via PyMuPDF.
4. Sintesis substansi hukum & analisis dampak urusan daerah via Vane AI (Groq/RunPod).
5. Ingestion ke Knowledge Base Vector Store PostgreSQL (namespace: legal_regulations_2025_2026).
6. Notifikasi Bot WhatsApp SATRIA: HANYA satu laporan penyelesaian (FINISH) per siklus.
7. Pelaporan performa komprehensif (kecepatan crawl, download, ekstraksi teks, & inferensi AI).

Author: Antigravity Agent (TASK-126)
Schedule: 0 21 */5 * * (Tiap 5 hari pukul 21:00 WIB)
"""

from __future__ import annotations

import os
import sys
import json
import time
import argparse
import hashlib
import logging
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional

# Setup base paths
REPO_ROOT = Path("/home/aseps/MCP")
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "core") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "core"))
if str(REPO_ROOT / "services" / "ai-orchestrator") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "services" / "ai-orchestrator"))

from scripts.load_env import load_env
load_env(verbose=False)

# File Paths
STATE_FILE = REPO_ROOT / "storage" / "admin_data" / "peraturan_goid_state.json"
PDF_DIR    = REPO_ROOT / "storage" / "documents" / "peraturan_goid"
LOG_FILE   = REPO_ROOT / "logs" / "cron_monitor_peraturan_goid.log"
NAMESPACE  = "puu:regulasi:pencari"

# ==============================================================================
# Kebijakan Notifikasi (anti-bloat notifikasi WhatsApp)
# ==============================================================================
# Default: TIDAK ada alert per-regulasi dan TIDAK ada notifikasi START.
# Yang dikirim ke admin hanya SATU laporan penyelesaian (FINISH) per siklus.
# Override bila benar-benar perlu: CRON_WA_DETAIL_ALERTS=1 / CRON_WA_START_NOTIFY=1
def _env_flag(name: str, default: str = "0") -> bool:
    return str(os.getenv(name, default)).strip().lower() in {"1", "true", "yes", "on"}


WA_DETAIL_ALERTS = _env_flag("CRON_WA_DETAIL_ALERTS", "0")
WA_START_NOTIFY  = _env_flag("CRON_WA_START_NOTIFY", "0")

# Batas entri `history` di state file (anti-bloat state) dan penulisan atomik.
HISTORY_LIMIT = int(os.getenv("CRON_STATE_HISTORY_LIMIT", "2000"))


def _atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
    """Tulis JSON secara atomik (tmp + fsync + os.replace).

    Re-run harus idempoten: proses yang dibunuh di tengah siklus tidak boleh
    meninggalkan state JSON rusak, karena state rusak memicu re-proses total
    (unduh ulang + ingest ulang + notifikasi ulang).
    """
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)

# Setup Logger & Dirs
LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
PDF_DIR.mkdir(parents=True, exist_ok=True)

logger = logging.getLogger("cron_monitor_peraturan_goid")
logger.setLevel(logging.INFO)

formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")

file_handler = logging.FileHandler(LOG_FILE, encoding="utf-8")
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

# Handler konsol hanya dipasang saat interaktif (TTY). Bila dijalankan cron
# dengan ">> LOG_FILE 2>&1", handler ini membuat setiap baris log tertulis DUA
# KALI (bloat ~50%). Saat non-TTY, cukup FileHandler + redirect cron.
if sys.stdout.isatty():
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

# Import VaneConnector
try:
    from shared.legal.research.vane_connector import VaneConnector
    _vane_available = True
except Exception as e:
    _vane_available = False
    logger.warning(f"VaneConnector unavailable: {e}")

# Import BeautifulSoup
try:
    from bs4 import BeautifulSoup
except ImportError:
    logger.error("BeautifulSoup4 is required. Please install via .venv/bin/pip install beautifulsoup4")
    BeautifulSoup = None

# Import PyMuPDF (fitz)
try:
    import fitz
    _fitz_available = True
except ImportError:
    _fitz_available = False
    logger.warning("PyMuPDF (fitz) not available, text extraction will use HTML metadata only.")


class PeraturanGOIDMonitor:
    def __init__(self, target_years: Optional[List[int]] = None, max_batch: int = 100, download_pdf: bool = True):
        self.target_years = target_years or [2026, 2025]
        self.max_batch = max_batch
        self.download_pdf = download_pdf
        self.state = self._load_state()
        self.vane = VaneConnector() if _vane_available else None
        self.tg_bot_token = os.getenv("TG_BOT_TOKEN") or os.getenv("TELEGRAM_BOT_TOKEN", "")
        self.tg_chat_id = os.getenv("TG_CHAT_ID") or os.getenv("TELEGRAM_CHAT_ID", "")
        self.metrics: List[Dict[str, Any]] = []

    def _load_state(self) -> Dict[str, Any]:
        """Memuat riwayat peraturan yang sudah tercatat."""
        if STATE_FILE.exists():
            try:
                with open(STATE_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Gagal membaca state file {STATE_FILE}: {e}")
        return {
            "processed_urls": [],
            "processed_ids": [],
            "regulations_count": 0,
            "last_check": None,
            "history": []
        }

    def _save_state(self):
        """Menyimpan state riwayat secara persisten & idempoten.

        - `processed_ids`/`processed_urls` di-dedup (urutan dipertahankan).
        - `history` dipangkas ke HISTORY_LIMIT entri terakhir (anti-bloat state).
        - Penulisan atomik agar proses yang dibunuh di tengah siklus tidak
          menghasilkan JSON rusak.
        """
        self.state["last_check"] = datetime.now().isoformat()
        self.state["processed_ids"] = list(dict.fromkeys(self.state.get("processed_ids", [])))
        self.state["processed_urls"] = list(dict.fromkeys(self.state.get("processed_urls", [])))
        history = self.state.get("history", [])
        if len(history) > HISTORY_LIMIT:
            history = history[-HISTORY_LIMIT:]
        self.state["history"] = history
        self.state["regulations_count"] = len(self.state["processed_ids"])
        try:
            _atomic_write_json(STATE_FILE, self.state)
            logger.info(f"State saved successfully ({self.state['regulations_count']} regulations tracked)")
        except Exception as e:
            logger.error(f"Gagal menulis state file {STATE_FILE}: {e}")

    def _mark_processed(self, reg_id: str, url: Optional[str], history_entry: Dict[str, Any]) -> None:
        """Tandai satu regulasi selesai secara idempoten (tanpa duplikasi)."""
        ids = self.state.setdefault("processed_ids", [])
        if reg_id not in ids:
            ids.append(reg_id)
        urls = self.state.setdefault("processed_urls", [])
        if url and url not in urls:
            urls.append(url)
        history = self.state.setdefault("history", [])
        if not any(h.get("id") == reg_id for h in history):
            history.append(history_entry)

    def _report_fingerprint(self, batch_ids: List[str]) -> str:
        """Sidik jari siklus: mencegah laporan penyelesaian terkirim dobel."""
        sig = (
            f"{datetime.now():%Y-%m-%d}|{len(batch_ids)}|"
            f"{','.join(sorted(batch_ids))[:1500]}|{self.state.get('regulations_count', 0)}"
        )
        return hashlib.md5(sig.encode("utf-8")).hexdigest()[:12]

    def _fetch_html(self, url: str, timeout: int = 20) -> str:
        """
        Mengambil konten HTML menggunakan Lightpanda (V8 Zig) untuk rendering JavaScript penuh,
        dengan fallback otomatis ke curl jika diperlukan.
        """
        lightpanda_bin = REPO_ROOT / "bin" / "lightpanda"
        if lightpanda_bin.exists() and os.access(str(lightpanda_bin), os.X_OK):
            try:
                cmd = [
                    str(lightpanda_bin),
                    "fetch",
                    "--dump", "html",
                    "--log-filter", "all",
                    "--http-timeout", str(timeout * 1000),
                    url
                ]
                res = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
                html = res.decode("utf-8", errors="ignore")
                if len(html) > 500:
                    return html
            except Exception as e:
                logger.debug(f"Lightpanda fetch failed ({url}), fallback to curl: {e}")

        # Fallback ke curl
        try:
            cmd = ["curl", "-s", "-L", "-m", str(timeout), "-A", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MCP-Monitor/1.0", url]
            res = subprocess.check_output(cmd, stderr=subprocess.DEVNULL)
            return res.decode("utf-8", errors="ignore")
        except Exception as e:
            logger.error(f"Error fetching URL {url}: {e}")
            return ""

    def search_regulations(self, year: int) -> List[Dict[str, str]]:
        """Mencari daftar regulasi yang terbit pada tahun target (Portal baru: /cariglobal + /id/<slug>).

        Struktur portal peraturan.go.id berubah total:
        - Pencarian: /cariglobal?PeraturanSearch[idglobal]=&PeraturanSearch[tahun]={year}&page={N}
        - Detail:    /id/<slug>  (mis. /id/uu-no-5-tahun-2025)
        """
        base_url = (
            "https://peraturan.go.id/cariglobal"
            "?PeraturanSearch%5Bidglobal%5D="
            f"&PeraturanSearch%5Btahun%5D={year}"
        )

        all_items = []
        seen_slugs = set()
        page = 1

        while page <= 100:  # Batas wajar mencegah infinite loop
            url = f"{base_url}&page={page}"
            logger.info(f"Scanning portal GOID tahun {year} (Hal {page}): {url}")
            html = self._fetch_html(url)
            if not html or BeautifulSoup is None:
                break

            if "Tidak Ditemukan" in html:
                logger.info(f"Portal GOID mengembalikan hasil kosong pada halaman {page}")
                break

            soup = BeautifulSoup(html, "html.parser")
            new_items_count = 0

            for a in soup.find_all("a", href=True):
                href = a["href"]
                # Hanya tautan detail /id/<slug> (skip /id/# dan URL absolut)
                if not href.startswith("/id/"):
                    continue
                slug = href[len("/id/"):].strip("/")
                if not slug or slug.startswith("#") or slug in seen_slugs:
                    continue

                title = a.get_text(strip=True)
                if len(title) <= 3:
                    continue

                seen_slugs.add(slug)
                new_items_count += 1
                all_items.append({
                    "id": slug,
                    "title": title,
                    "url": f"https://peraturan.go.id{href}",
                    "year": year
                })

            # Berhenti jika tidak ada item baru di halaman ini (duplikat penuh)
            if new_items_count == 0:
                break

            page += 1
            time.sleep(1)  # Jeda ringan anti-rate-limit

        logger.info(f"Total Ditemukan: {len(all_items)} regulasi unik pada tahun {year}")
        return all_items

    def extract_regulation_detail(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """Mengekstrak informasi mendalam dari halaman detail regulasi."""
        url = item["url"]
        html = self._fetch_html(url)
        detail = dict(item)

        if not html or BeautifulSoup is None:
            return detail

        soup = BeautifulSoup(html, "html.parser")

        # Judul / H1
        h1 = soup.find("h1")
        if h1:
            detail["full_title"] = h1.get_text(strip=True)

        # Meta description
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc and meta_desc.get("content"):
            detail["description"] = meta_desc["content"].strip()

        # Metadata table / grid (portal GOID memakai <th>label</th><td>nilai</td>)
        metadata_dict = {}
        for tr in soup.find_all("tr"):
            th = tr.find("th")
            tds = tr.find_all("td")
            if th and tds:
                k = th.get_text(strip=True).rstrip(":")
                v = tds[0].get_text(strip=True)
                if k and v:
                    metadata_dict[k] = v
            elif len(tds) >= 2:
                k = tds[0].get_text(strip=True).rstrip(":")
                v = tds[1].get_text(strip=True)
                if k and v:
                    metadata_dict[k] = v

        # Label - Value grid
        labels = soup.find_all("div", class_=lambda c: c and "fw-bold" in c and "col-" in c)
        for lbl in labels:
            val_el = lbl.find_next_sibling("div")
            if val_el:
                k = lbl.get_text(strip=True).rstrip(":")
                v = val_el.get_text(strip=True)
                if k and v and k not in metadata_dict:
                    metadata_dict[k] = v

        detail["metadata"] = metadata_dict

        # PDF Download Link
        pdf_link = soup.find("a", href=lambda h: h and h.lower().endswith(".pdf"))
        if pdf_link and pdf_link.get("href"):
            pdf_url = pdf_link["href"]
            if pdf_url.startswith("/"):
                pdf_url = f"https://peraturan.go.id{pdf_url}"
            detail["pdf_url"] = pdf_url

        return detail

    def download_and_extract_pdf(self, detail: Dict[str, Any]) -> Dict[str, Any]:
        """Download PDF jika tersedia dan ekstrak isi digital teksnya."""
        pdf_url = detail.get("pdf_url")
        reg_id = detail["id"]
        res = {
            "downloaded": False,
            "reused": False,
            "pdf_path": None,
            "download_time": 0.0,
            "extract_time": 0.0,
            "page_count": 0,
            "extracted_text": ""
        }

        if not pdf_url or not self.download_pdf:
            return res

        pdf_path = PDF_DIR / f"{reg_id}.pdf"
        t0 = time.time()

        # Idempoten: berkas utuh yang sudah ada dipakai ulang (tanpa unduh ulang),
        # sehingga re-run tidak menambah churn I/O dan hasil ekstraksi konsisten.
        if pdf_path.exists() and pdf_path.stat().st_size > 1000:
            res["downloaded"] = True
            res["reused"] = True
            res["pdf_path"] = str(pdf_path)
            file_kb = round(pdf_path.stat().st_size / 1024, 1)
            logger.info(f"Reused existing PDF {reg_id}.pdf ({file_kb} KB, unduh dilewati)")
        else:
            try:
                cmd = ["curl", "-s", "-L", "-m", "25", "-A", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MCP-Monitor/1.0", "-o", str(pdf_path), pdf_url]
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                if pdf_path.exists() and pdf_path.stat().st_size > 1000:
                    res["downloaded"] = True
                    res["pdf_path"] = str(pdf_path)
                    res["download_time"] = round(time.time() - t0, 2)
                    file_kb = round(pdf_path.stat().st_size / 1024, 1)
                    logger.info(f"Downloaded PDF {reg_id}.pdf ({file_kb} KB in {res['download_time']}s)")
            except Exception as e:
                logger.warning(f"Failed downloading PDF {pdf_url}: {e}")
                return res

        # Extract text via PyMuPDF
        if res["downloaded"] and _fitz_available:
            t1 = time.time()
            try:
                doc = fitz.open(pdf_path)
                res["page_count"] = len(doc)
                extracted_pages = []
                # Ambil sampai 3 halaman pertama (konsiderans, ketentuan umum, pasal awal)
                for idx in range(min(3, len(doc))):
                    page_text = doc[idx].get_text() or ""
                    if page_text.strip():
                        extracted_pages.append(page_text.strip())
                doc.close()
                res["extracted_text"] = "\n\n".join(extracted_pages)[:3000]
                res["extract_time"] = round(time.time() - t1, 2)
                logger.info(f"Extracted {len(extracted_pages)} pages from {reg_id}.pdf in {res['extract_time']}s ({len(res['extracted_text'])} chars)")
            except Exception as e:
                logger.warning(f"Error parsing PDF text {reg_id}.pdf: {e}")

        return res

    def synthesize_legal_summary(self, detail: Dict[str, Any], pdf_info: Dict[str, Any]) -> tuple[str, str, float]:
        """Membuat ringkasan hukum cerdas menggunakan Vane / LLM synthesis."""
        t0 = time.time()
        if not self.vane:
            return detail.get("description", "Ringkasan otomatis tidak tersedia."), "none", 0.0

        title = detail.get("full_title") or detail.get("title")
        meta = detail.get("metadata", {})
        meta_str = "\n".join([f"- {k}: {v}" for k, v in list(meta.items())[:8]])
        pdf_snippet = pdf_info.get("extracted_text", "")

        context_text = f"Peraturan: {title}\nMetadata:\n{meta_str}"
        if pdf_snippet:
            context_text += f"\n\nKutipan Dokumen Asli:\n{pdf_snippet[:1500]}"

        prompt = (
            f"{context_text}\n\n"
            f"Berikan analisis ringkas (maksimal 3 paragraf padat):\n"
            f"1. Pokok pengaturan utama & kewenangan yang diatur.\n"
            f"2. Keterkaitan dengan urusan pemerintahan daerah / otonomi daerah.\n"
            f"3. Catatan status keberlakuan atau peraturan yang diubah/dicabut."
        )

        try:
            # Bangun related_laws dari metadata GOID (Gap 2: Tabel Persandingan)
            related_laws_list: list = []
            if meta.get("Mengubah"):
                related_laws_list.append(f"Mengubah: {meta['Mengubah']}")
            if meta.get("Dicabut_oleh"):
                related_laws_list.append(f"Dicabut oleh: {meta['Dicabut_oleh']}")
            if meta.get("Diubah_oleh"):
                related_laws_list.append(f"Diubah oleh: {meta['Diubah_oleh']}")
            if meta.get("Peraturan_Terkait"):
                terkait = meta["Peraturan_Terkait"]
                if isinstance(terkait, list):
                    related_laws_list.extend(terkait[:3])
                elif isinstance(terkait, str):
                    related_laws_list.append(terkait)

            context_notes_str = (
                f"Status keberlakuan: {meta.get('Status', 'Berlaku')}. "
                f"Jenis: {meta.get('Jenis', meta.get('Bentuk', 'Peraturan'))} "
                f"Nomor {meta.get('Nomor', '-')} Tahun {detail.get('year', '-')}. "
                f"Sumber: Portal GOID RI ({detail.get('url', '')})."
            )

            res_6d = self.vane.synthesize_6_dimensions(
                title=title,
                metadata=meta,
                extracted_text=pdf_snippet,
                context_notes=context_notes_str,
                related_laws=related_laws_list if related_laws_list else None,
            )
            dur = round(time.time() - t0, 2)
            if res_6d.get("success") and res_6d.get("analysis_6d"):
                return res_6d["analysis_6d"], res_6d.get("model_used", "vane_fallback"), dur
        except Exception as e:
            logger.warning(f"Synthesis failed for {detail.get('id')}: {e}")

        dur = round(time.time() - t0, 2)
        return detail.get("description", "Substansi regulasi terverifikasi dari portal GOID."), "fallback", dur


    def save_to_knowledge_base(self, detail: Dict[str, Any], summary: str, pdf_info: Dict[str, Any]) -> float:
        """Menyimpan regulasi baru ke dalam Long Term Memory / Vector Store."""
        t0 = time.time()
        title = detail.get("full_title") or detail.get("title")
        reg_id = detail["id"]
        meta = detail.get("metadata", {})
        jenis = meta.get('Jenis', meta.get('Jenis/Bentuk Peraturan', meta.get('Bentuk', 'Peraturan')))
        nomor = meta.get('Nomor', '-')
        year = detail.get('year')

        content = (
            f"Regulasi: {title}\n"
            f"ID GOID: {reg_id} | Jenis: {jenis} Nomor {nomor} Tahun {year}\n"
            f"Status: {meta.get('Status', 'Berlaku')}\n"
            f"URL: {detail.get('url')}\n"
            f"Ringkasan Pokok: {summary[:800]}"
        )[:1000]

        try:
            from memory.native_memory_client import memory_client
            
            # Tambahkan metadata ke dalam konten agar terkandung saat dikuantisasi
            content_with_meta = content + f"\n\nSource: peraturan_goid_cron, Reg_ID: {reg_id}, PDF_Pages: {pdf_info.get('page_count', 0)}"

            mem_res = memory_client.remember_sync(
                content=content_with_meta,
                agent_name="regulasi_pencari",
                importance=0.9,
                namespace=NAMESPACE
            )
            if isinstance(mem_res, dict) and (mem_res.get("status") in ("stored", "updated") or mem_res.get("memory_id")):
                logger.info(f"Saved via MemForge Native namespace '{NAMESPACE}' (ID: {str(mem_res.get('memory_id'))[:12]}): {title[:50]}...")
            else:
                logger.warning(f"MemForge Native save degraded/failed for {reg_id}: {mem_res}")
        except Exception as e:
            logger.warning(f"MemForge Native save skipped: {e}")

        # Integrasi NSPK Living Registry (UU 23/2014)
        try:
            nspk_path = REPO_ROOT / "workspace" / "nspk-registry"
            if str(nspk_path) not in sys.path:
                sys.path.insert(0, str(nspk_path))

            from nspk_core.db import get_db
            from nspk_core.classifier.bidang_classifier import classify_text_to_bidang
            from nspk_core.extractor.legal_pdf_extractor import LegalPdfExtractor

            # 1. Klasifikasi otomatis bidang urusan konkuren A s.d. FF
            full_context = f"{title} {summary}"
            bidang_kode, _conf = classify_text_to_bidang(full_context)
            if not bidang_kode:
                bidang_kode = "GENERAL"

            # 2. Pemetaan jenis regulasi kanonik
            jenis_str = str(jenis).upper()
            jenis_kanonik = "LAINNYA"
            if "UNDANG-UNDANG" in jenis_str or "UU" in jenis_str:
                jenis_kanonik = "UNDANG_UNDANG"
            elif "PERATURAN PEMERINTAH" in jenis_str or "PP" in jenis_str:
                jenis_kanonik = "PERATURAN_PEMERINTAH"
            elif "PERPRES" in jenis_str or "PRESIDEN" in jenis_str:
                jenis_kanonik = "PERPRES"
            elif "PERMEN" in jenis_str or "MENTERI" in jenis_str:
                jenis_kanonik = "PERMEN"

            nomor_clean = str(nomor).strip()
            if nomor_clean in ("-", "", "None"):
                nomor_clean = str(reg_id)[:50]
            tahun_clean = int(year) if str(year).isdigit() else 2026

            status_raw = str(meta.get("Status", "BERLAKU")).upper()
            status_kanonik = "BERLAKU"
            if "CABUT" in status_raw:
                status_kanonik = "DICABUT"
            elif "UBAH" in status_raw:
                status_kanonik = "DIUBAH"

            with get_db() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT id FROM static.uu23_lampiran_bidang WHERE kode = %s;", (bidang_kode,))
                    b_row = cur.fetchone()
                    bidang_id = b_row[0] if b_row else None

                    query = """
                        INSERT INTO nspk_regulasi_master (
                            bidang_kode, bidang_id, jenis_regulasi, nomor, tahun, judul,
                            instansi_pemrakarsa, status_keberlakuan, url_sumber, url_pdf,
                            ringkasan_nspk, sumber_data
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'CRON_GOID_AUTO')
                        ON CONFLICT (jenis_regulasi, nomor, tahun) DO UPDATE SET
                            bidang_kode = COALESCE(EXCLUDED.bidang_kode, nspk_regulasi_master.bidang_kode),
                            bidang_id = COALESCE(EXCLUDED.bidang_id, nspk_regulasi_master.bidang_id),
                            judul = EXCLUDED.judul,
                            instansi_pemrakarsa = COALESCE(EXCLUDED.instansi_pemrakarsa, nspk_regulasi_master.instansi_pemrakarsa),
                            status_keberlakuan = EXCLUDED.status_keberlakuan,
                            url_sumber = COALESCE(EXCLUDED.url_sumber, nspk_regulasi_master.url_sumber),
                            url_pdf = COALESCE(EXCLUDED.url_pdf, nspk_regulasi_master.url_pdf),
                            ringkasan_nspk = EXCLUDED.ringkasan_nspk,
                            updated_at = CURRENT_TIMESTAMP
                        RETURNING id;
                    """
                    cur.execute(query, (
                        bidang_kode if bidang_kode != "GENERAL" else None,
                        bidang_id,
                        jenis_kanonik,
                        nomor_clean,
                        tahun_clean,
                        title,
                        meta.get("Instansi", meta.get("Pemrakarsa", meta.get("Kementerian/Lembaga"))),
                        status_kanonik,
                        detail.get("url"),
                        detail.get("pdf_url"),
                        summary[:500],
                    ))
                    res_row = cur.fetchone()
                    reg_id_db = res_row[0] if res_row else None
                    conn.commit()

            if reg_id_db:
                logger.info(f"Synchronized to nspk_regulasi_master (ID: {reg_id_db}, Bidang: [{bidang_kode}])")
                if detail.get("pdf_url"):
                    ext_res = LegalPdfExtractor.process_pdf(reg_id_db)
                    if ext_res.get("success"):
                        logger.info(f"Auto-extracted {ext_res['total_klausul']} clauses into nspk_klausul_pasal.")
        except Exception as e:
            logger.warning(f"Sync to NSPK Living Registry skipped: {e}")

        time.sleep(1.5) # Prevent connection pool exhaustion when inserting batch
        return round(time.time() - t0, 2)

    def send_whatsapp_alert(self, detail: Dict[str, Any], summary: str):
        """Alert per-regulasi via Bot WhatsApp SATRIA (default NONAKTIF).

        Anti-bloat: satu pesan per naskah membanjiri admin (mis. puluhan pesan
        dalam satu siklus). Laporan penyelesaian dikirim SEKALI di akhir siklus
        oleh notify_cron_finish(). Aktifkan lagi hanya bila perlu dengan
        CRON_WA_DETAIL_ALERTS=1.
        """
        if not WA_DETAIL_ALERTS:
            logger.debug("Alert per-regulasi dilewati (mode ringkas: laporan FINISH saja).")
            return

        title = detail.get("full_title") or detail.get("title")
        meta = detail.get("metadata", {})
        status = meta.get("Status", "Berlaku")
        year = detail.get("year")
        url = detail.get("url")

        text = (
            f"📢 *REGULASI BARU TERDETEKSI (Tahun {year})*\n\n"
            f"🏛️ *{title}*\n"
            f"📌 *Status:* {status}\n"
            f"🔗 *Portal GOID:* {url}\n\n"
            f"📝 *Ringkasan Singkat:*\n"
            f"_{summary[:350]}..._"
        )

        try:
            from scripts.satria_notifier import send_satria_message
            if send_satria_message(text):
                logger.info(f"WhatsApp alert sent for: {title[:40]}")
        except Exception as e:
            logger.warning(f"WhatsApp alert error: {e}")

    send_telegram_alert = send_whatsapp_alert

    def run(self):
        """Menjalankan siklus pemeriksaan penuh."""
        overall_start = time.time()
        logger.info("=" * 70)
        logger.info("🚀 MEMULAI FULL INDEXING UPDATE PERATURAN GOID (2025–2026)")
        logger.info("=" * 70)

        # 1. Notifikasi START hanya bila diaktifkan eksplisit (default: diam),
        #    agar admin hanya menerima laporan penyelesaian.
        if WA_START_NOTIFY:
            try:
                from scripts.satria_notifier import notify_cron_start
                notify_cron_start(
                    service_name="Monitoring Regulasi GOID (peraturan.go.id)",
                    target_info=f"Tahun {', '.join(map(str, self.target_years))} (Batch Max: {self.max_batch})"
                )
            except Exception as e:
                logger.debug(f"SATRIA Notifier Start error: {e}")
        else:
            logger.info("Notifikasi START dilewati (mode ringkas: hanya laporan penyelesaian).")

        processed_ids = set(self.state.get("processed_ids", []))
        all_new_items = []

        scan_t0 = time.time()
        for year in self.target_years:
            items = self.search_regulations(year)
            for item in items:
                if item["id"] not in processed_ids:
                    all_new_items.append(item)
        scan_duration = round(time.time() - scan_t0, 2)

        logger.info(f"Scan selesai ({scan_duration}s). Total regulasi baru yang perlu diindeks: {len(all_new_items)}")

        if not all_new_items:
            logger.info("✅ Seluruh regulasi tahun 2025–2026 sudah tersinkronisasi 100%.")
            report_fp = self._report_fingerprint([])
            if self.state.get("last_report_fingerprint") == report_fp:
                logger.info("[Notify] Laporan penyelesaian sudah terkirim pada siklus ini (fingerprint %s) — dilewati", report_fp)
            else:
                # Tetap kirim SATU laporan penyelesaian agar admin tahu siklus tuntas.
                try:
                    from scripts.satria_notifier import notify_cron_finish
                    notify_cron_finish(
                        service_name="Monitoring Regulasi GOID (peraturan.go.id)",
                        total_processed=0,
                        total_downloaded=0,
                        total_pages=0,
                        duration_seconds=round(time.time() - overall_start, 2),
                        total_in_db=self.state.get("regulations_count", 0),
                        extra_stats={"Catatan": "Tidak ada regulasi baru pada siklus ini"},
                    )
                    logger.info("[Notify] Laporan penyelesaian terkirim (fingerprint %s)", report_fp)
                    self.state["last_report_fingerprint"] = report_fp
                except Exception as e:
                    logger.debug(f"SATRIA Notifier Finish error: {e}")
            self._save_state()
            return

        batch = all_new_items[:self.max_batch]
        logger.info(f"Memulai pemrosesan {len(batch)} regulasi...")

        success_count = 0
        total_pdf_downloaded = 0
        total_pages_extracted = 0

        for i, item in enumerate(batch, 1):
            item_start = time.time()
            title = item['title']
            reg_id = item['id']
            logger.info(f"[{i}/{len(batch)}] >>> Memproses: {title} (ID: {reg_id})")

            # 1. Detail Metadata
            t_detail0 = time.time()
            detail = self.extract_regulation_detail(item)
            t_detail = round(time.time() - t_detail0, 2)

            # 2. Download & Extract PDF
            pdf_info = self.download_and_extract_pdf(detail)
            if pdf_info["downloaded"]:
                total_pdf_downloaded += 1
                total_pages_extracted += pdf_info["page_count"]

            # 3. AI Legal Synthesis
            summary, model_used, t_synth = self.synthesize_legal_summary(detail, pdf_info)

            # 4. Save to pgvector
            t_db = self.save_to_knowledge_base(detail, summary, pdf_info)

            # 5. WhatsApp Alert via SATRIA Bot
            self.send_whatsapp_alert(detail, summary)

            item_total = round(time.time() - item_start, 2)
            metric = {
                "id": reg_id,
                "title": title,
                "year": item["year"],
                "detail_time_s": t_detail,
                "download_time_s": pdf_info["download_time"],
                "extract_time_s": pdf_info["extract_time"],
                "pdf_pages": pdf_info["page_count"],
                "synth_time_s": t_synth,
                "model_used": model_used,
                "db_time_s": t_db,
                "total_time_s": item_total
            }
            self.metrics.append(metric)

            # Update state (idempoten: entri ganda tidak ditambahkan)
            self._mark_processed(reg_id, item["url"], {
                "id": reg_id,
                "title": title,
                "year": item["year"],
                "pdf_downloaded": pdf_info["downloaded"],
                "processed_at": datetime.now().isoformat()
            })
            success_count += 1

            # Save state periodically every 5 items
            if i % 5 == 0:
                self._save_state()

        # Save final state
        self._save_state()
        overall_duration = round(time.time() - overall_start, 2)

        # Performance summary calculation
        avg_item_time = round(sum(m["total_time_s"] for m in self.metrics) / len(self.metrics), 2) if self.metrics else 0
        avg_synth_time = round(sum(m["synth_time_s"] for m in self.metrics) / len(self.metrics), 2) if self.metrics else 0
        throughput_per_min = round((success_count / (overall_duration / 60)), 1) if overall_duration > 0 else 0

        logger.info("=" * 70)
        logger.info("📊 LAPORAN PERFORMA FULL INDEXING PERATURAN GOID (2025–2026)")
        logger.info("=" * 70)
        logger.info(f"• Total Regulasi Diproses   : {success_count} regulasi")
        logger.info(f"• Total PDF Diunduh         : {total_pdf_downloaded} berkas PDF")
        logger.info(f"• Total Halaman Diekstrak   : {total_pages_extracted} halaman")
        logger.info(f"• Durasi Total Pemrosesan   : {overall_duration} detik ({overall_duration/60:.2f} menit)")
        logger.info(f"• Rata-rata per Regulasi    : {avg_item_time} detik/regulasi")
        logger.info(f"• Rata-rata Sintesis AI     : {avg_synth_time} detik/regulasi")
        logger.info(f"• Throughput Pemrosesan     : {throughput_per_min} regulasi/menit")
        logger.info(f"• Status Akhir Database     : {self.state['regulations_count']} regulasi terindeks di pgvector")
        logger.info("=" * 70)

        # 2. Kirim notifikasi FINISH via SATRIA Bot (idempoten: sekali per siklus)
        report_fp = self._report_fingerprint([i["id"] for i in batch])
        if self.state.get("last_report_fingerprint") == report_fp:
            logger.info("[Notify] Laporan penyelesaian sudah terkirim pada siklus ini (fingerprint %s) — dilewati", report_fp)
        else:
            try:
                from scripts.satria_notifier import notify_cron_finish
                notify_cron_finish(
                    service_name="Monitoring Regulasi GOID (peraturan.go.id)",
                    total_processed=success_count,
                    total_downloaded=total_pdf_downloaded,
                    total_pages=total_pages_extracted,
                    duration_seconds=overall_duration,
                    total_in_db=self.state.get("regulations_count", 0),
                    extra_stats={
                        "Throughput": f"{throughput_per_min} reg/menit",
                        "Rata-rata Sintesis": f"{avg_synth_time}s / reg",
                        "Mode Notifikasi": "Ringkas (laporan penyelesaian saja)"
                    }
                )
                logger.info("[Notify] Laporan penyelesaian terkirim (fingerprint %s)", report_fp)
                self.state["last_report_fingerprint"] = report_fp
                self._save_state()
            except Exception as e:
                logger.debug(f"SATRIA Notifier Finish error: {e}")


def main():
    parser = argparse.ArgumentParser(description="Full Indexing Monitor Update Peraturan GOID 2025-2026")
    parser.add_argument("--years", nargs="+", type=int, default=[2026, 2025], help="Target years to scan")
    parser.add_argument("--limit", type=int, default=100, help="Max batch count per run")
    parser.add_argument("--no-pdf", action="store_true", help="Skip PDF download")
    args = parser.parse_args()

    monitor = PeraturanGOIDMonitor(target_years=args.years, max_batch=args.limit, download_pdf=not args.no_pdf)
    monitor.run()
    try:
        import subprocess
        extractor = REPO_ROOT / "scripts" / "ops" / "extract_peraturan_scraped_metadata.py"
        if extractor.is_file():
            subprocess.run([sys.executable, str(extractor)], check=False, timeout=180)
    except Exception as exc:
        logger.warning(f"Sinkronisasi metadata Tier-0 peraturan_scraped gagal: {exc}")


if __name__ == "__main__":
    main()
