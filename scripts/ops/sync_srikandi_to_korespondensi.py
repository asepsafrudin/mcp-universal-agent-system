#!/usr/bin/env python3
"""
scripts/ops/sync_srikandi_to_korespondensi.py
=============================================
Sinkronisasi idempoten database SRIKANDI lokal (``storage/admin_data/srikandi_korespondensi.db``)
ke PostgreSQL ``mcp_knowledge`` (:5433) milik ``korespondensi-server``:

1. Fase Arsip (``arsip.srikandi_surat`` & ``arsip.srikandi_lampiran``):
   - Menyelaraskan kolom tambahan SQLite (``tanggal_surat``, ``profil_id``,
     ``isi_ringkas``, ``verifikator_json``, ``penandatangan_json``, ``linimasa_json``).
   - Upsert seluruh baris ``srikandi_surat`` dan ``srikandi_lampiran`` secara idempoten.

2. Fase Operasional (``public.korespondensi_raw_pool``):
   - Memetakan naskah **sah** (bukan draf ``XXX``/kosong) dari ``srikandi_surat``
     yang nomor naskahnya belum tercatat di ``public.korespondensi_raw_pool``.
   - Menggunakan ``unique_id = 'SRK-<sqlite_id>'`` dan ``data_group = 'SRIKANDI'``
     dengan ``ON CONFLICT (unique_id) DO UPDATE`` agar aman dijalankan berulang kali.

Penggunaan:
    .venv/bin/python3 scripts/ops/sync_srikandi_to_korespondensi.py --dry-run
    .venv/bin/python3 scripts/ops/sync_srikandi_to_korespondensi.py
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

try:
    from scripts.load_env import load_env
    load_env()
except Exception:
    pass

import psycopg2
from psycopg2.extras import Json

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("sync_srikandi_to_korespondensi")

DEFAULT_SQLITE_DB = REPO_ROOT / "storage" / "admin_data" / "srikandi_korespondensi.db"

_MONTH_MAP: Dict[str, int] = {
    "januari": 1, "jan": 1, "january": 1,
    "februari": 2, "feb": 2, "february": 2,
    "maret": 3, "mar": 3, "march": 3,
    "april": 4, "apr": 4,
    "mei": 5, "may": 5,
    "juni": 6, "jun": 6, "june": 6,
    "juli": 7, "jul": 7, "july": 7,
    "agustus": 8, "agu": 8, "ags": 8, "aug": 8, "august": 8,
    "september": 9, "sep": 9, "sept": 9,
    "oktober": 10, "okt": 10, "oct": 10, "october": 10,
    "november": 11, "nopember": 11, "nov": 11,
    "desember": 12, "des": 12, "dec": 12, "december": 12,
}


def is_naskah_sah(nomor: Optional[str], status: Optional[str]) -> bool:
    """Mengecek apakah naskah sudah sah/definitif (bukan draf XXX atau kosong)."""
    if not nomor or not nomor.strip():
        return False
    nomor_clean = nomor.strip().upper()
    if "XXX" in nomor_clean or "/XX/" in nomor_clean or nomor_clean.startswith("XX"):
        return False
    if status and "draft" in status.lower():
        return False
    return True


def normalize_nomor(nomor: Optional[str]) -> str:
    """Normalisasi nomor naskah untuk pencocokan lintas tabel."""
    if not nomor:
        return ""
    return re.sub(r"\s+", "", nomor.strip().lower())


def parse_srikandi_date(raw: Optional[str]) -> Optional[date]:
    """Mengubah string tanggal SRIKANDI (Indonesia/ISO/DMY) menjadi objek date."""
    text = (raw or "").strip()
    if not text or text == "-":
        return None

    m_iso = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m_iso:
        try:
            return date(int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3)))
        except ValueError:
            pass

    m_id = re.search(r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})", text)
    if m_id:
        day = int(m_id.group(1))
        month_num = _MONTH_MAP.get(m_id.group(2).lower())
        year = int(m_id.group(3))
        if month_num:
            try:
                return date(year, month_num, day)
            except ValueError:
                pass

    m_dmy = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", text)
    if m_dmy:
        try:
            return date(int(m_dmy.group(3)), int(m_dmy.group(2)), int(m_dmy.group(1)))
        except ValueError:
            pass

    return None


def parse_json_safe(raw: Optional[str]) -> Any:
    """Parse JSON string secara aman, mengembalikan None jika kosong/tidak valid."""
    if not raw or not str(raw).strip():
        return None
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except Exception:
        return None


def get_pg_connection():
    """Membuka koneksi ke PostgreSQL mcp_knowledge (:5433)."""
    return psycopg2.connect(
        host=os.getenv("PG_HOST") or os.getenv("POSTGRES_HOST") or "127.0.0.1",
        port=int(os.getenv("PG_PORT") or os.getenv("POSTGRES_PORT") or "5433"),
        dbname=os.getenv("PG_DATABASE") or os.getenv("POSTGRES_DB") or os.getenv("PG_DB") or "mcp_knowledge",
        user=os.getenv("PG_USER") or os.getenv("POSTGRES_USER") or "mcp_user",
        password=os.getenv("POSTGRES_PASSWORD") or os.getenv("PG_PASSWORD") or "",
        connect_timeout=5,
    )


def ensure_pg_arsip_schema(cur) -> None:
    """Memastikan skema dan kolom arsip.srikandi_surat & arsip.srikandi_lampiran lengkap."""
    cur.execute("CREATE SCHEMA IF NOT EXISTS arsip;")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS arsip.srikandi_surat (
            id SERIAL PRIMARY KEY,
            profile_id VARCHAR(100) NOT NULL,
            owner_profile_id VARCHAR(100),
            module_source VARCHAR(100) NOT NULL,
            nomor_naskah TEXT,
            tanggal_naskah TEXT,
            tanggal_diterima TEXT,
            pengirim TEXT,
            penerima TEXT,
            perihal TEXT,
            sifat_naskah VARCHAR(100),
            status_disposisi TEXT,
            lampiran_urls JSONB,
            detail_url TEXT,
            detail_metadata JSONB,
            local_file_path TEXT,
            raw_text TEXT,
            scraped_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
            CONSTRAINT uq_srikandi_surat UNIQUE (profile_id, module_source, nomor_naskah, perihal)
        );
    """)
    alter_cols = [
        "owner_profile_id VARCHAR(100)",
        "tanggal_surat TEXT",
        "profil_id TEXT",
        "isi_ringkas TEXT",
        "verifikator_json JSONB",
        "penandatangan_json JSONB",
        "linimasa_json JSONB",
    ]
    for col_def in alter_cols:
        cur.execute(f"ALTER TABLE arsip.srikandi_surat ADD COLUMN IF NOT EXISTS {col_def};")

    cur.execute(
        "CREATE INDEX IF NOT EXISTS idx_pg_srikandi_owner_nomor "
        "ON arsip.srikandi_surat (owner_profile_id, nomor_naskah);"
    )

    cur.execute("""
        CREATE TABLE IF NOT EXISTS arsip.srikandi_lampiran (
            id SERIAL PRIMARY KEY,
            sqlite_id INTEGER UNIQUE,
            nomor_naskah TEXT,
            filename TEXT,
            file_type VARCHAR(50),
            file_size BIGINT,
            sha256 VARCHAR(128),
            local_path TEXT,
            download_url TEXT,
            downloaded_at TEXT,
            synced_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cur.execute(
        "CREATE INDEX IF NOT EXISTS idx_pg_srikandi_lampiran_nomor "
        "ON arsip.srikandi_lampiran (nomor_naskah);"
    )


def sync_srikandi_to_korespondensi(
    sqlite_db: Path = DEFAULT_SQLITE_DB,
    dry_run: bool = False,
    sync_raw_pool: bool = True,
) -> Dict[str, Any]:
    """Menjalankan sinkronisasi SQLite SRIKANDI -> PostgreSQL korespondensi-server."""
    if not sqlite_db.exists():
        raise FileNotFoundError(f"Database SQLite SRIKANDI tidak ditemukan: {sqlite_db}")

    sq_conn = sqlite3.connect(f"file:{sqlite_db}?mode=ro", uri=True, timeout=10.0)
    sq_conn.row_factory = sqlite3.Row
    sq_cur = sq_conn.cursor()

    sq_cur.execute("SELECT * FROM srikandi_surat ORDER BY id ASC")
    surat_rows = [dict(r) for r in sq_cur.fetchall()]

    sq_cur.execute("SELECT * FROM srikandi_lampiran ORDER BY id ASC")
    lampiran_rows = [dict(r) for r in sq_cur.fetchall()]
    sq_conn.close()

    pg_conn = get_pg_connection()
    pg_cur = pg_conn.cursor()

    stats: Dict[str, Any] = {
        "dry_run": dry_run,
        "sqlite_surat_total": len(surat_rows),
        "sqlite_lampiran_total": len(lampiran_rows),
        "pg_arsip_surat_upserted": 0,
        "pg_arsip_lampiran_upserted": 0,
        "raw_pool_sah_candidates": 0,
        "raw_pool_matched_existing": 0,
        "raw_pool_upserted": 0,
        "pg_arsip_surat_total_after": 0,
        "pg_arsip_lampiran_total_after": 0,
        "timestamp": datetime.now().isoformat(),
    }

    try:
        if not dry_run:
            ensure_pg_arsip_schema(pg_cur)

            # 1. Upsert arsip.srikandi_surat
            for r in surat_rows:
                lampiran_json = parse_json_safe(r.get("lampiran_urls")) or []
                detail_meta = parse_json_safe(r.get("detail_metadata"))
                verif_json = parse_json_safe(r.get("verifikator_json"))
                ttd_json = parse_json_safe(r.get("penandatangan_json"))
                lini_json = parse_json_safe(r.get("linimasa_json"))
                scraped_at = r.get("scraped_at") or datetime.now().isoformat()

                pg_cur.execute(
                    """
                    INSERT INTO arsip.srikandi_surat (
                        profile_id, owner_profile_id, module_source, nomor_naskah,
                        tanggal_naskah, tanggal_diterima, pengirim, penerima,
                        perihal, sifat_naskah, status_disposisi, lampiran_urls,
                        detail_url, detail_metadata, local_file_path, raw_text,
                        scraped_at, tanggal_surat, profil_id, isi_ringkas,
                        verifikator_json, penandatangan_json, linimasa_json
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                    ON CONFLICT ON CONSTRAINT uq_srikandi_surat
                    DO UPDATE SET
                        owner_profile_id = COALESCE(EXCLUDED.owner_profile_id, arsip.srikandi_surat.owner_profile_id),
                        tanggal_naskah = COALESCE(NULLIF(EXCLUDED.tanggal_naskah, ''), arsip.srikandi_surat.tanggal_naskah),
                        tanggal_diterima = COALESCE(NULLIF(EXCLUDED.tanggal_diterima, ''), arsip.srikandi_surat.tanggal_diterima),
                        pengirim = COALESCE(NULLIF(EXCLUDED.pengirim, ''), arsip.srikandi_surat.pengirim),
                        penerima = COALESCE(NULLIF(EXCLUDED.penerima, ''), arsip.srikandi_surat.penerima),
                        sifat_naskah = COALESCE(NULLIF(EXCLUDED.sifat_naskah, ''), arsip.srikandi_surat.sifat_naskah),
                        status_disposisi = EXCLUDED.status_disposisi,
                        lampiran_urls = COALESCE(EXCLUDED.lampiran_urls, arsip.srikandi_surat.lampiran_urls),
                        detail_url = COALESCE(NULLIF(EXCLUDED.detail_url, ''), arsip.srikandi_surat.detail_url),
                        detail_metadata = COALESCE(EXCLUDED.detail_metadata, arsip.srikandi_surat.detail_metadata),
                        local_file_path = COALESCE(NULLIF(EXCLUDED.local_file_path, ''), arsip.srikandi_surat.local_file_path),
                        raw_text = COALESCE(NULLIF(EXCLUDED.raw_text, ''), arsip.srikandi_surat.raw_text),
                        scraped_at = EXCLUDED.scraped_at,
                        tanggal_surat = COALESCE(NULLIF(EXCLUDED.tanggal_surat, ''), arsip.srikandi_surat.tanggal_surat),
                        profil_id = COALESCE(NULLIF(EXCLUDED.profil_id, ''), arsip.srikandi_surat.profil_id),
                        isi_ringkas = COALESCE(NULLIF(EXCLUDED.isi_ringkas, ''), arsip.srikandi_surat.isi_ringkas),
                        verifikator_json = COALESCE(EXCLUDED.verifikator_json, arsip.srikandi_surat.verifikator_json),
                        penandatangan_json = COALESCE(EXCLUDED.penandatangan_json, arsip.srikandi_surat.penandatangan_json),
                        linimasa_json = COALESCE(EXCLUDED.linimasa_json, arsip.srikandi_surat.linimasa_json)
                    """,
                    (
                        r.get("profile_id") or "default",
                        r.get("owner_profile_id") or r.get("profile_id") or "default",
                        r.get("module_source") or "surat_masuk",
                        r.get("nomor_naskah") or "",
                        r.get("tanggal_naskah") or "",
                        r.get("tanggal_diterima") or "",
                        r.get("pengirim") or "",
                        r.get("penerima") or "",
                        r.get("perihal") or "",
                        r.get("sifat_naskah") or "Biasa",
                        r.get("status_disposisi") or "",
                        Json(lampiran_json),
                        r.get("detail_url") or "",
                        Json(detail_meta) if detail_meta is not None else None,
                        r.get("local_file_path") or "",
                        r.get("raw_text") or "",
                        scraped_at,
                        r.get("tanggal_surat") or "",
                        r.get("profil_id") or "",
                        r.get("isi_ringkas") or "",
                        Json(verif_json) if verif_json is not None else None,
                        Json(ttd_json) if ttd_json is not None else None,
                        Json(lini_json) if lini_json is not None else None,
                    ),
                )
                stats["pg_arsip_surat_upserted"] += 1

            # 2. Upsert arsip.srikandi_lampiran
            for l in lampiran_rows:
                pg_cur.execute(
                    """
                    INSERT INTO arsip.srikandi_lampiran (
                        sqlite_id, nomor_naskah, filename, file_type, file_size,
                        sha256, local_path, download_url, downloaded_at, synced_at
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                    ON CONFLICT (sqlite_id) DO UPDATE SET
                        nomor_naskah = EXCLUDED.nomor_naskah,
                        filename = EXCLUDED.filename,
                        file_type = EXCLUDED.file_type,
                        file_size = EXCLUDED.file_size,
                        sha256 = COALESCE(EXCLUDED.sha256, arsip.srikandi_lampiran.sha256),
                        local_path = EXCLUDED.local_path,
                        download_url = COALESCE(EXCLUDED.download_url, arsip.srikandi_lampiran.download_url),
                        downloaded_at = COALESCE(EXCLUDED.downloaded_at, arsip.srikandi_lampiran.downloaded_at),
                        synced_at = NOW()
                    """,
                    (
                        l.get("id"),
                        l.get("nomor_naskah") or "",
                        l.get("filename") or "",
                        l.get("file_type") or "",
                        l.get("file_size"),
                        l.get("sha256"),
                        l.get("local_path") or "",
                        l.get("download_url") or "",
                        l.get("downloaded_at") or "",
                    ),
                )
                stats["pg_arsip_lampiran_upserted"] += 1
        else:
            stats["pg_arsip_surat_upserted"] = len(surat_rows)
            stats["pg_arsip_lampiran_upserted"] = len(lampiran_rows)

        # 3. Jembatan ke public.korespondensi_raw_pool (hanya naskah sah yang belum ada di pool non-SRIKANDI)
        if sync_raw_pool:
            pg_cur.execute(
                "SELECT nomor_nd FROM public.korespondensi_raw_pool "
                "WHERE nomor_nd IS NOT NULL AND (data_group IS NULL OR data_group != 'SRIKANDI')"
            )
            existing_non_srk_nomors = {
                normalize_nomor(row[0]) for row in pg_cur.fetchall() if row[0]
            }

            for r in surat_rows:
                nomor = (r.get("nomor_naskah") or "").strip()
                status_dispo = r.get("status_disposisi") or ""
                if not is_naskah_sah(nomor, status_dispo):
                    continue

                stats["raw_pool_sah_candidates"] += 1
                norm_num = normalize_nomor(nomor)
                if norm_num in existing_non_srk_nomors:
                    stats["raw_pool_matched_existing"] += 1
                    continue

                module_src = r.get("module_source") or "surat_masuk"
                uid = f"SRK-{r['id']}"
                tgl_surat = parse_srikandi_date(r.get("tanggal_naskah") or r.get("tanggal_surat"))
                tgl_terima = parse_srikandi_date(r.get("tanggal_diterima"))
                sheet_name = "Surat Masuk" if module_src == "surat_masuk" else f"SRIKANDI_{module_src.upper()}"
                link_file = r.get("detail_url") or r.get("local_file_path") or ""

                if not dry_run:
                    pg_cur.execute(
                        """
                        INSERT INTO public.korespondensi_raw_pool (
                            unique_id, tanggal, nomor_nd, dari, hal, posisi, disposisi,
                            source_spreadsheet_id, source_sheet_name, ingested_at, updated_at,
                            data_group, owner_unit, sheet_identity, link_file,
                            diteruskan_kepada, tanggal_diterima
                        ) VALUES (
                            %s, %s, %s, %s, %s, %s, %s,
                            %s, %s, NOW(), NOW(),
                            %s, %s, %s, %s,
                            %s, %s
                        )
                        ON CONFLICT (unique_id) DO UPDATE SET
                            tanggal = COALESCE(EXCLUDED.tanggal, public.korespondensi_raw_pool.tanggal),
                            nomor_nd = EXCLUDED.nomor_nd,
                            dari = EXCLUDED.dari,
                            hal = EXCLUDED.hal,
                            posisi = EXCLUDED.posisi,
                            disposisi = COALESCE(NULLIF(EXCLUDED.disposisi, ''), public.korespondensi_raw_pool.disposisi),
                            link_file = COALESCE(NULLIF(EXCLUDED.link_file, ''), public.korespondensi_raw_pool.link_file),
                            diteruskan_kepada = COALESCE(NULLIF(EXCLUDED.diteruskan_kepada, ''), public.korespondensi_raw_pool.diteruskan_kepada),
                            tanggal_diterima = COALESCE(EXCLUDED.tanggal_diterima, public.korespondensi_raw_pool.tanggal_diterima),
                            updated_at = NOW()
                        """,
                        (
                            uid,
                            tgl_surat,
                            nomor,
                            r.get("pengirim") or "SRIKANDI",
                            r.get("perihal") or "-",
                            status_dispo or module_src,
                            r.get("isi_ringkas") or "",
                            "SRIKANDI_DB",
                            sheet_name,
                            "SRIKANDI",
                            "PUU",
                            f"SRIKANDI:{module_src}",
                            link_file,
                            r.get("penerima") or "",
                            tgl_terima,
                        ),
                    )
                stats["raw_pool_upserted"] += 1

        if not dry_run:
            pg_conn.commit()
            pg_cur.execute("SELECT COUNT(*) FROM arsip.srikandi_surat")
            stats["pg_arsip_surat_total_after"] = pg_cur.fetchone()[0]
            pg_cur.execute("SELECT COUNT(*) FROM arsip.srikandi_lampiran")
            stats["pg_arsip_lampiran_total_after"] = pg_cur.fetchone()[0]
            pg_cur.execute("SELECT COUNT(*) FROM public.korespondensi_raw_pool WHERE data_group = 'SRIKANDI'")
            stats["pg_raw_pool_srikandi_total"] = pg_cur.fetchone()[0]

    except Exception:
        pg_conn.rollback()
        raise
    finally:
        pg_cur.close()
        pg_conn.close()

    return stats


def main():
    parser = argparse.ArgumentParser(description="Sinkronisasi database SRIKANDI ke PostgreSQL korespondensi-server")
    parser.add_argument("--dry-run", action="store_true", help="Simulasi tanpa menulis ke PostgreSQL")
    parser.add_argument("--skip-raw-pool", action="store_true", help="Hanya sinkronkan skema arsip.*, lewati korespondensi_raw_pool")
    parser.add_argument("--sqlite-db", type=Path, default=DEFAULT_SQLITE_DB, help="Path SQLite SRIKANDI")
    args = parser.parse_args()

    res = sync_srikandi_to_korespondensi(
        sqlite_db=args.sqlite_db,
        dry_run=args.dry_run,
        sync_raw_pool=not args.skip_raw_pool,
    )
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
