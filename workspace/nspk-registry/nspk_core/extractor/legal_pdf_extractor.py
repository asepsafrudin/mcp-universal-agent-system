"""
workspace/nspk-registry/nspk_core/extractor/legal_pdf_extractor.py
Deep Legal PDF Extractor: Mengurai Konsiderans, Pasal, Ayat, dan Tabel Lampiran NSPK.
"""

from __future__ import annotations

import re
import json
import logging
from typing import Dict, Any
import fitz  # PyMuPDF

from nspk_core.db import get_db
from .pdf_downloader import NspkPdfDownloader

logger = logging.getLogger("nspk_legal_extractor")

class LegalPdfExtractor:
    """Extractor hierarkis dokumen hukum NSPK dari PDF ke PostgreSQL."""

    @classmethod
    def classify_kewenangan(cls, text: str) -> str:
        t_low = text.lower()
        has_pusat = any(x in t_low for x in ["menteri", "pemerintah pusat", "kementerian"])
        has_prov = any(x in t_low for x in ["gubernur", "pemerintah daerah provinsi", "perangkat daerah provinsi"])
        has_kab = any(x in t_low for x in ["bupati", "wali kota", "pemerintah daerah kabupaten", "kabupaten/kota"])

        matches = sum([bool(has_pusat), bool(has_prov), bool(has_kab)])
        if matches > 1:
            return "BERSAMA"
        if has_kab:
            return "KABUPATEN_KOTA"
        if has_prov:
            return "PROVINSI"
        if has_pusat:
            return "PUSAT"
        return "GENERAL"

    @classmethod
    def classify_nspk_type(cls, text: str) -> str:
        t_low = text.lower()
        if any(x in t_low for x in ["standar teknis", "indikator", "mutu", "spm", "spesifikasi"]):
            return "STANDAR"
        if any(x in t_low for x in ["tata cara", "prosedur", "mekanisme", "alur", "tahapan", "permohonan"]):
            return "PROSEDUR"
        if any(x in t_low for x in ["kriteria", "persyaratan", "kualifikasi"]):
            return "KRITERIA"
        if any(x in t_low for x in ["wajib", "dilarang", "berwenang", "tugas dan kewenangan"]):
            return "NORMA"
        return "NORMA"

    @classmethod
    def process_pdf(cls, regulasi_id: int) -> Dict[str, Any]:
        """Menjalankan alur lengkap: download -> parse hierarkis -> simpan ke DB."""
        # 1. Pastikan PDF terunduh
        dl_res = NspkPdfDownloader.download_for_regulasi(regulasi_id)
        if not dl_res.get("success"):
            return dl_res

        pdf_path = dl_res["file_path"]
        logger.info(f"Mengekstraksi naskah hukum dari {pdf_path} (ID: {regulasi_id})...")

        with fitz.open(pdf_path) as doc:
            total_pages = len(doc)
            if total_pages == 0:
                return {"success": False, "error": "PDF kosong / 0 halaman"}

            # Ekstrak seluruh teks per halaman
            pages_text = []
            full_text = ""
            for pno in range(total_pages):
                p_txt = doc[pno].get_text()
                pages_text.append(p_txt)
                full_text += f"\n--- [HALAMAN {pno+1}] ---\n" + p_txt

            if len(full_text.strip()) < 200:
                return {
                    "success": False,
                    "error": "Teks terlalu pendek (< 200 karakter). Dokumen terindikasi scanned raster gambar (perlu OCR).",
                    "is_scanned": True
                }

            extracted_clauses = []
            extracted_tables = []

            # 2. Ekstraksi Konsiderans (Menimbang & Mengingat)
            menimbang_match = re.search(r'Menimbang\s*:\s*(.*?)(?=Mengingat\s*:|\bMEMUTUSKAN\b)', full_text, re.DOTALL | re.IGNORECASE)
            if menimbang_match:
                raw_menimbang = menimbang_match.group(1).strip()
                # Pisahkan butir huruf a, b, c
                butir_list = re.split(r'\n\s*([a-z])\.\s+', raw_menimbang)
                if len(butir_list) > 1:
                    for idx in range(1, len(butir_list), 2):
                        huruf = butir_list[idx]
                        teks = butir_list[idx+1].strip() if idx+1 < len(butir_list) else ""
                        extracted_clauses.append({
                            "bagian_tipe": "KONSIDERANS_MENIMBANG",
                            "nomor_bab": None,
                            "judul_bab": "Menimbang",
                            "nomor_pasal": None,
                            "nomor_ayat": None,
                            "teks_klausul": f"Menimbang huruf {huruf}: {teks}",
                            "klasifikasi_nspk": "NORMA",
                            "entitas_kewenangan": "GENERAL"
                        })

            mengingat_match = re.search(r'Mengingat\s*:\s*(.*?)(?=\bMEMUTUSKAN\b)', full_text, re.DOTALL | re.IGNORECASE)
            if mengingat_match:
                raw_mengingat = mengingat_match.group(1).strip()
                # Pisahkan butir angka 1, 2, 3
                butir_list = re.split(r'\n\s*([0-9]+)\.\s+', raw_mengingat)
                if len(butir_list) > 1:
                    for idx in range(1, len(butir_list), 2):
                        no_urut = butir_list[idx]
                        teks = butir_list[idx+1].strip() if idx+1 < len(butir_list) else ""
                        extracted_clauses.append({
                            "bagian_tipe": "KONSIDERANS_MENGINGAT",
                            "nomor_bab": None,
                            "judul_bab": "Mengingat",
                            "nomor_pasal": None,
                            "nomor_ayat": int(no_urut) if no_urut.isdigit() else None,
                            "teks_klausul": f"Mengingat angka {no_urut}: {teks}",
                            "klasifikasi_nspk": "NORMA",
                            "entitas_kewenangan": "GENERAL"
                        })

            # 3. Ekstraksi Batang Tubuh (Pasal demi Pasal)
            current_bab_no = ""
            current_bab_judul = ""

            # Regex mencari BAB dan Pasal
            pasal_pattern = re.compile(r'Pasal\s+([0-9]+)\s*\n(.*?)(?=\n\s*Pasal\s+[0-9]+|\n\s*BAB\s+[IVXLCDM]+|\n\s*LAMPIRAN|\Z)', re.DOTALL | re.IGNORECASE)

            for p_match in pasal_pattern.finditer(full_text):
                p_num = int(p_match.group(1))
                p_body = p_match.group(2).strip()

                # Cari jika ada BAB di atas pasal ini
                before_text = full_text[:p_match.start()]
                bab_matches = list(re.finditer(r'BAB\s+([IVXLCDM]+)\s*\n+([^\n]+)', before_text, re.IGNORECASE))
                if bab_matches:
                    current_bab_no = f"BAB {bab_matches[-1].group(1).upper()}"
                    current_bab_judul = bab_matches[-1].group(2).strip()

                # Pisahkan jika ada ayat: (1), (2)
                ayat_pattern = re.compile(r'\(([0-9]+)\)\s+(.*?)(?=\([0-9]+\)|\Z)', re.DOTALL)
                ayat_matches = list(ayat_pattern.finditer(p_body))

                kewenangan = cls.classify_kewenangan(p_body)
                nspk_type = cls.classify_nspk_type(p_body)

                if ayat_matches:
                    for a_m in ayat_matches:
                        a_num = int(a_m.group(1))
                        a_txt = a_m.group(2).strip()
                        extracted_clauses.append({
                            "bagian_tipe": "BATANG_TUBUH",
                            "nomor_bab": current_bab_no,
                            "judul_bab": current_bab_judul,
                            "nomor_pasal": p_num,
                            "nomor_ayat": a_num,
                            "teks_klausul": f"Pasal {p_num} ayat ({a_num}): {a_txt}",
                            "klasifikasi_nspk": cls.classify_nspk_type(a_txt),
                            "entitas_kewenangan": cls.classify_kewenangan(a_txt)
                        })
                else:
                    extracted_clauses.append({
                        "bagian_tipe": "BATANG_TUBUH",
                        "nomor_bab": current_bab_no,
                        "judul_bab": current_bab_judul,
                        "nomor_pasal": p_num,
                        "nomor_ayat": 1,
                        "teks_klausul": f"Pasal {p_num}: {p_body}",
                        "klasifikasi_nspk": nspk_type,
                        "entitas_kewenangan": kewenangan
                    })

            # 4. Ekstraksi Tabel Lampiran Teknis (PyMuPDF Table Finder)
            lampiran_page_start = None
            for pno in range(total_pages):
                p_txt = pages_text[pno]
                if "LAMPIRAN" in p_txt.upper():
                    lampiran_page_start = pno
                    break

            if lampiran_page_start is not None:
                for pno in range(lampiran_page_start, min(total_pages, lampiran_page_start + 15)):
                    page = doc[pno]
                    tabs = page.find_tables()
                    for tab in tabs:
                        table_data = tab.extract()
                        if table_data and len(table_data) > 1:  # Minimal header + 1 baris
                            extracted_tables.append({
                                "nomor_lampiran": f"Lampiran Hal. {pno+1}",
                                "judul_lampiran": f"Tabel Teknis Matriks SPM Hal. {pno+1}",
                                "halaman_mulai": pno + 1,
                                "total_baris": len(table_data),
                                "data_tabel_json": table_data[:50],  # Ambil hingga 50 baris pertama
                                "teks_ringkasan": f"Tabel {len(table_data)} baris x {len(table_data[0])} kolom"
                            })

        # 5. Simpan ke Database PostgreSQL dengan rekonsiliasi non-destruktif (menjaga ID klausul & edge L2)
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, bagian_tipe, nomor_pasal, nomor_ayat, teks_klausul
                    FROM nspk_klausul_pasal
                    WHERE regulasi_id = %s
                    ORDER BY id ASC;
                    """,
                    (regulasi_id,),
                )
                existing_rows = cur.fetchall()
                by_exact_key: Dict[tuple, list[int]] = {}
                by_pos_key: Dict[tuple, list[int]] = {}
                for row_id, b_tipe, n_pasal, n_ayat, t_klausul in existing_rows:
                    exact_key = (b_tipe, n_pasal, n_ayat, t_klausul)
                    by_exact_key.setdefault(exact_key, []).append(row_id)
                    pos_key = (b_tipe, n_pasal, n_ayat)
                    by_pos_key.setdefault(pos_key, []).append(row_id)

                used_ids: set[int] = set()
                clauses_to_update = []
                clauses_to_insert = []

                for c in extracted_clauses:
                    exact_key = (c["bagian_tipe"], c["nomor_pasal"], c["nomor_ayat"], c["teks_klausul"])
                    matched_id = None
                    candidates = by_exact_key.get(exact_key, [])
                    while candidates:
                        cand = candidates.pop(0)
                        if cand not in used_ids:
                            matched_id = cand
                            break
                    if matched_id is None:
                        pos_key = (c["bagian_tipe"], c["nomor_pasal"], c["nomor_ayat"])
                        pos_candidates = by_pos_key.get(pos_key, [])
                        while pos_candidates:
                            cand = pos_candidates.pop(0)
                            if cand not in used_ids:
                                matched_id = cand
                                break

                    if matched_id is not None:
                        used_ids.add(matched_id)
                        clauses_to_update.append((
                            c["bagian_tipe"], c["nomor_bab"], c["judul_bab"],
                            c["nomor_pasal"], c["nomor_ayat"], c["teks_klausul"],
                            c["klasifikasi_nspk"], c["entitas_kewenangan"],
                            matched_id,
                        ))
                    else:
                        clauses_to_insert.append((
                            regulasi_id, c["bagian_tipe"], c["nomor_bab"], c["judul_bab"],
                            c["nomor_pasal"], c["nomor_ayat"], c["teks_klausul"],
                            c["klasifikasi_nspk"], c["entitas_kewenangan"],
                        ))

                if clauses_to_update:
                    cur.executemany(
                        """
                        UPDATE nspk_klausul_pasal
                        SET bagian_tipe = %s, nomor_bab = %s, judul_bab = %s,
                            nomor_pasal = %s, nomor_ayat = %s, teks_klausul = %s,
                            klasifikasi_nspk = %s, entitas_kewenangan = %s
                        WHERE id = %s;
                        """,
                        clauses_to_update,
                    )

                if clauses_to_insert:
                    cur.executemany(
                        """
                        INSERT INTO nspk_klausul_pasal (
                            regulasi_id, bagian_tipe, nomor_bab, judul_bab, nomor_pasal,
                            nomor_ayat, teks_klausul, klasifikasi_nspk, entitas_kewenangan
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
                        """,
                        clauses_to_insert,
                    )

                # Hanya hapus klausul usang yang TIDAK dirujuk oleh nspk_edge_relasi
                obsolete_ids = [r[0] for r in existing_rows if r[0] not in used_ids]
                if obsolete_ids:
                    cur.execute(
                        """
                        DELETE FROM nspk_klausul_pasal k
                        WHERE k.regulasi_id = %s
                          AND k.id = ANY(%s)
                          AND NOT EXISTS (
                              SELECT 1 FROM nspk_edge_relasi e WHERE e.klausul_id = k.id
                          );
                        """,
                        (regulasi_id, obsolete_ids),
                    )

                # Rekonsiliasi Tabel Lampiran
                cur.execute("DELETE FROM nspk_lampiran_tabel WHERE regulasi_id = %s;", (regulasi_id,))
                if extracted_tables:
                    cur.executemany(
                        """
                        INSERT INTO nspk_lampiran_tabel (
                            regulasi_id, nomor_lampiran, judul_lampiran, halaman_mulai,
                            total_baris, data_tabel_json, teks_ringkasan
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s);
                        """,
                        [
                            (
                                regulasi_id, t["nomor_lampiran"], t["judul_lampiran"], t["halaman_mulai"],
                                t["total_baris"], json.dumps(t["data_tabel_json"]), t["teks_ringkasan"],
                            )
                            for t in extracted_tables
                        ],
                    )

                conn.commit()

        logger.info(f"✅ Sukses mengekstrak {len(extracted_clauses)} klausul dan {len(extracted_tables)} tabel lampiran untuk regulasi ID {regulasi_id}.")
        return {
            "success": True,
            "regulasi_id": regulasi_id,
            "total_pages": total_pages,
            "total_klausul": len(extracted_clauses),
            "total_tabel": len(extracted_tables),
            "contoh_klausul": extracted_clauses[:3] if extracted_clauses else []
        }

