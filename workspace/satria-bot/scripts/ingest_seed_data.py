#!/usr/bin/env python3
"""
Ingest Seed Data 60 Regulasi Operasional Kemendagri ke Knowledge Base (pgvector).
Layer 1 (Data Layer) - Satria Cognitive Architecture

Namespace: puu:regulasi:operasional (mematuhi taksonomi resmi AGENTS.md §5)
Model Vektor: nomic-embed-text (768 dimensi via Ollama)
Target Database: PostgreSQL 16 (tabel knowledge_documents)

Penggunaan:
    /home/aseps/MCP/.venv/bin/python workspace/satria-bot/scripts/ingest_seed_data.py [--dry-run]
"""

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path
from typing import Any

# Setup path agar dapat mengimpor core/mcp-unified
MCP_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(MCP_ROOT / "workspace" / "satria-bot" / "src"))
from _bootstrap_path import ensure_paths  # noqa: E402

ensure_paths()

from knowledge.rag_engine import RAGEngine  # noqa: E402
from core.secrets import load_runtime_secrets  # noqa: E402

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("satria_seed_ingest")

SEED_JSON_PATH = MCP_ROOT / "storage" / "admin_data" / "satria_seed" / "master_data_regulasi_operasional_verified.json"
DEFAULT_NAMESPACE = "puu:regulasi:operasional"


def format_regulation_markdown(reg: dict[str, Any]) -> str:
    """
    Format metadata regulasi menjadi markdown kaya struktur untuk optimasi semantic embedding.
    """
    number = reg.get("authentic_number") or reg.get("number", "Tanpa Nomor")
    title = reg.get("title", "Tanpa Judul")
    year = reg.get("year", 2024)
    status = reg.get("status", "aktif")
    reg_type = reg.get("type", "Regulasi")
    theme = reg.get("theme", "Umum")
    unit_label = reg.get("unit_otk_2025") or reg.get("unitLabel", "Kemendagri")
    unit = reg.get("unit", "lintas")
    scope = reg.get("operationalScope", "Seluruh unit Kemendagri dan Pemda")
    summary = reg.get("summary", "")
    key_points = reg.get("keyPoints", [])
    jdih_url = reg.get("jdih_url", "https://jdih.kemendagri.go.id")

    points_md = "\n".join([f"{i+1}. {pt}" for i, pt in enumerate(key_points)])

    return f"""# [{number}] {title}

- **Nomor Regulasi**: {number}
- **Tahun**: {year}
- **Tipe Dokumen**: {reg_type}
- **Status Keberlakuan**: {status}
- **Tema Operasional**: {theme}
- **Unit Pengampu (OTK 2025)**: {unit_label}
- **Kode Unit Internal**: {unit}
- **Ruang Lingkup Operasional**: {scope}
- **Tautan JDIH**: {jdih_url}

## Ringkasan Eksekutif
{summary}

## Poin-Poin Kunci & Prosedur Operasional
{points_md}
"""


async def run_ingestion(dry_run: bool = False, namespace: str = DEFAULT_NAMESPACE):
    load_runtime_secrets()

    if not SEED_JSON_PATH.exists():
        logger.error(f"Berkas seed tidak ditemukan di {SEED_JSON_PATH}")
        sys.exit(1)

    with open(SEED_JSON_PATH, encoding="utf-8") as f:
        regulations: list[dict[str, Any]] = json.load(f)

    logger.info(f"Memuat {len(regulations)} regulasi terverifikasi dari {SEED_JSON_PATH}")
    logger.info(f"Target Namespace: {namespace}")

    if dry_run:
        logger.info("--- [DRY-RUN MODE] Hanya memvalidasi struktur teks ---")
        for reg in regulations[:3]:
            doc_id = f"satria_reg_{reg['id']:03d}"
            content = format_regulation_markdown(reg)
            logger.info(f"Sample Doc ID: {doc_id} | Panjang Teks: {len(content)} karakter")
            print(f"\n--- Preview: {doc_id} ---\n{content[:300]}...\n")
        logger.info(f"Total validasi: {len(regulations)} item siap di-ingest.")
        return

    rag = RAGEngine()
    initialized = await rag.initialize()
    if not initialized:
        logger.error("Gagal menginisialisasi RAGEngine!")
        sys.exit(1)

    logger.info("RAGEngine berhasil terhubung ke pgvector & Ollama nomic-embed-text.")

    success_count = 0
    fail_count = 0

    for i, reg in enumerate(regulations):
        doc_id = f"satria_reg_{reg['id']:03d}"
        content = format_regulation_markdown(reg)
        metadata = {
            "reg_id": reg.get("id"),
            "number": reg.get("authentic_number") or reg.get("number"),
            "raw_draft_number": reg.get("raw_draft_number"),
            "title": reg.get("title"),
            "year": reg.get("year"),
            "theme": reg.get("theme"),
            "unit": reg.get("unit"),
            "unitLabel": reg.get("unitLabel"),
            "unit_otk_2025": reg.get("unit_otk_2025"),
            "status": reg.get("status"),
            "type": reg.get("type"),
            "jdih_url": reg.get("jdih_url"),
            "source": "satria_master_data_verified",
            "operationalScope": reg.get("operationalScope")
        }

        try:
            ok = await rag.add_document(
                doc_id=doc_id,
                content=content,
                metadata=metadata,
                namespace=namespace
            )
            if ok:
                success_count += 1
                if (i + 1) % 10 == 0 or (i + 1) == len(regulations):
                    logger.info(f"Progres Ingest: {i + 1}/{len(regulations)} selesai (ID: {doc_id})")
            else:
                fail_count += 1
                logger.warning(f"Gagal meng-ingest {doc_id}")
        except Exception as e:
            fail_count += 1
            logger.error(f"Exception saat ingest {doc_id}: {e}")

    logger.info("=" * 60)
    logger.info("HASIL AKHIR INGEST SEED DATA REGULASI:")
    logger.info(f"  Total Dokumen    : {len(regulations)}")
    logger.info(f"  Berhasil         : {success_count}")
    logger.info(f"  Gagal            : {fail_count}")
    logger.info(f"  Namespace Target : {namespace}")
    logger.info("=" * 60)

    # Uji Coba Verifikasi Temu-Balik Semantik (Verification Probe)
    test_query = "Bagaimana standar naskah dinas elektronik dan penomoran surat?"
    logger.info(f"Menjalankan Verification Probe: '{test_query}'...")
    probe_result = await rag.query(test_query, namespace=namespace, top_k=2)
    logger.info(f"Probe Hasil: {len(probe_result.sources)} dokumen ditemukan.")
    for src in probe_result.sources:
        meta = src.get("metadata", {})
        if isinstance(meta, str):
            try:
                meta = json.loads(meta)
            except Exception:
                meta = {}
        logger.info(f"  - [{src.get('similarity', 0):.4f}] {src.get('id')}: {meta.get('number')} - {meta.get('title')}")


def main():
    parser = argparse.ArgumentParser(description="Ingest 60 Seed Regulasi ke RAG pgvector")
    parser.add_argument("--dry-run", action="store_true", help="Validasi format tanpa menulis ke database")
    parser.add_argument("--namespace", default=DEFAULT_NAMESPACE, help="Namespace database target")
    args = parser.parse_args()

    asyncio.run(run_ingestion(dry_run=args.dry_run, namespace=args.namespace))


if __name__ == "__main__":
    main()
