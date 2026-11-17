"""
workspace/nspk-registry/nspk_core/importer/data_hydrator.py
Engine re-hidrasi dan pengayaan data regulasi baseline:
Membaca nspk_regulasi_master yang belum memiliki URL PDF / judul terpotong,
lalu mencocokkan balik ke portal JDIH BPK secara otomatis.
"""

from __future__ import annotations

import logging
import re
import asyncio
from typing import Dict, Any, List

from nspk_core.db import get_db
from nspk_core.harvester.bpk_connector import BpkHarvester
from nspk_core.extractor.legal_pdf_extractor import LegalPdfExtractor

logger = logging.getLogger("nspk_data_hydrator")


class NspkDataHydrator:
    """Melakukan pengayaan otomatis untuk data regulasi yang masih berupa stub."""

    @classmethod
    def get_unhydrated_regulations(cls, limit: int = 10) -> List[Dict[str, Any]]:
        """Mengambil daftar regulasi yang belum memiliki url_pdf atau bersumber BASELINE."""
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, bidang_kode, jenis_regulasi, nomor, tahun, judul
                    FROM nspk_regulasi_master
                    WHERE url_pdf IS NULL OR sha256_dokumen IS NULL
                    ORDER BY tahun DESC, id ASC
                    LIMIT %s;
                    """,
                    (limit,),
                )
                rows = cur.fetchall()
                return [
                    {
                        "id": r[0],
                        "bidang_kode": r[1],
                        "jenis": r[2],
                        "nomor": r[3],
                        "tahun": r[4],
                        "judul": r[5],
                    }
                    for r in rows
                ]

    @classmethod
    async def hydrate_single_regulation(cls, reg: Dict[str, Any]) -> Dict[str, Any]:
        """Mencari URL resmi BPK untuk regulasi tertentu dan memperbaruinya di DB."""
        reg_id = reg["id"]
        jenis_human = reg["jenis"].replace("_", " ").title()
        nomor = reg["nomor"]
        tahun = reg["tahun"]

        query = f"{jenis_human} Nomor {nomor} Tahun {tahun}"
        logger.info(f"Mencari data BPK untuk Regulasi ID {reg_id}: {query}...")

        search_results = await BpkHarvester.search_regulasi(query, max_results=3)
        if not search_results:
            return {"success": False, "id": reg_id, "error": "Tidak ditemukan di pencarian BPK"}

        # Ambil hasil pencarian yang paling cocok dengan nomor dan tahun
        matched_detail = None
        for res in search_results:
            detail = await BpkHarvester.fetch_detail_regulasi(res["url_sumber"])
            if detail and str(detail.get("tahun")) == str(tahun):
                # Cek kesesuaian nomor (abaikan karakter khusus / spasi)
                det_nomor = re.sub(r"[^0-9a-zA-Z]", "", str(detail.get("nomor", "")))
                tgt_nomor = re.sub(r"[^0-9a-zA-Z]", "", str(nomor))
                if det_nomor == tgt_nomor or tgt_nomor in det_nomor:
                    matched_detail = detail
                    break

        if not matched_detail:
            return {"success": False, "id": reg_id, "error": "Nomor dan tahun tidak cocok persis"}

        # Update nspk_regulasi_master
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    UPDATE nspk_regulasi_master
                    SET judul = COALESCE(NULLIF(%s, ''), judul),
                        instansi_pemrakarsa = COALESCE(NULLIF(%s, ''), instansi_pemrakarsa),
                        status_keberlakuan = %s,
                        url_sumber = %s,
                        url_pdf = %s,
                        sumber_data = 'HYDRATED_BPK',
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = %s;
                    """,
                    (
                        matched_detail["judul"],
                        matched_detail.get("instansi_pemrakarsa"),
                        matched_detail["status_keberlakuan"],
                        matched_detail["url_sumber"],
                        matched_detail["url_pdf"],
                        reg_id,
                    ),
                )
                conn.commit()

        # Jika ada URL PDF, otomatis ekstrak pasalnya
        extract_res = None
        if matched_detail.get("url_pdf"):
            logger.info(f"Langsung mengekstrak klausul PDF untuk ID {reg_id}...")
            extract_res = LegalPdfExtractor.process_pdf(reg_id)

        return {
            "success": True,
            "id": reg_id,
            "judul": matched_detail["judul"],
            "url_pdf": matched_detail["url_pdf"],
            "status": matched_detail["status_keberlakuan"],
            "extract_res": extract_res,
        }

    @classmethod
    async def hydrate_batch(cls, limit: int = 5) -> Dict[str, Any]:
        """Menghidrasi batch regulasi yang belum ber-PDF."""
        items = cls.get_unhydrated_regulations(limit=limit)
        results = []
        for it in items:
            res = await cls.hydrate_single_regulation(it)
            results.append(res)
            await asyncio.sleep(1)  # Sopan terhadap rate-limit BPK
        return {"total_processed": len(items), "details": results}
