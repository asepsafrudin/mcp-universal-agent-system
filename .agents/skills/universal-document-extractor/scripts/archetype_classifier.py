"""
archetype_classifier.py
-----------------------
Pengklasifikasi Otomatis Arketipe Dokumen Negara (Archetype Classifier).
Mengidentifikasi arketipe dokumen secara objektif dari geometri layout, rasio tabel vs teks,
dimensi halaman (portrait vs landscape), dan pola leksikal/heading.
"""

import re
from pathlib import Path
from typing import Dict, Any, List, Optional


class ArchetypeClassifier:
    """Mesin klasifikasi arketipe dokumen universal."""

    ARCHETYPE_CORRESPONDENCE = "ARCHETYPE_1_CORRESPONDENCE"
    ARCHETYPE_COMPLEX_TABULAR = "ARCHETYPE_2_COMPLEX_TABULAR"
    ARCHETYPE_NARRATIVE_POLICY = "ARCHETYPE_3_NARRATIVE_POLICY"
    ARCHETYPE_PRESENTATION_SLIDES = "ARCHETYPE_4_PRESENTATION_SLIDES"
    ARCHETYPE_SPREADSHEETS = "ARCHETYPE_5_SPREADSHEETS"

    CORRESPONDENCE_KEYWORDS = [
        r"\bnomor\s*:\s*", r"\bsifat\s*:\s*", r"\blampiran\s*:\s*", r"\bhal\s*:\s*",
        r"\byth\.\s+", r"\bkepada\s+yth", r"\bnota\s+dinas\b", r"\btembusan\s*:\s*",
        r"\bmenteri\s+dalam\s+negeri\b", r"\bgubernur\b", r"\bbupati\b", r"\bwalikota\b"
    ]

    STATUTORY_KEYWORDS = [
        r"\bmenimbang\s*:\s*", r"\bmengingat\s*:\s*", r"\bmemutuskan\s*:\s*",
        r"\bmenetapkan\s*:\s*", r"\bbatang\s+tubuh\b", r"\bpasal\s+\d+\b",
        r"\bbab\s+[ivxlcdm]+\b", r"\bnaskah\s+akademik\b", r"\bpenjelasan\s+pasal\b"
    ]

    TABULAR_HEADER_KEYWORDS = [
        r"\bsub\s+urusan\b", r"\bpemerintah\s+pusat\b", r"\bdaerah\s+provinsi\b",
        r"\bdaerah\s+kab/kota\b", r"\bsemula\b.*\bmenjadi\b", r"\brekomendasi\b",
        r"\busulan\s+perubahan\b", r"\bpermasalahan\b", r"\bketerangan\b"
    ]

    @classmethod
    def classify(
        cls,
        file_path: str,
        text_samples: List[str] = None,
        is_landscape: bool = False,
        table_count: int = 0,
        total_pages: int = 1,
    ) -> Dict[str, Any]:
        """
        Klasifikasi dokumen ke salah satu dari 5 arketipe universal.
        """
        path = Path(file_path)
        ext = path.suffix.lower()

        # 1. Deteksi Berdasarkan Ekstensi File Pasti
        if ext in [".xlsx", ".xls", ".csv"]:
            return {
                "archetype": cls.ARCHETYPE_SPREADSHEETS,
                "name": "Lembar Kerja & Data Numerik (Spreadsheet)",
                "confidence": 1.0,
                "reason": f"Ekstensi berkas {ext} terdefinisi sebagai lembar kerja kuantitatif."
            }

        if ext in [".pptx", ".ppt"]:
            return {
                "archetype": cls.ARCHETYPE_PRESENTATION_SLIDES,
                "name": "Dokumen Paparan & Presentasi Visual (Slide Deck)",
                "confidence": 1.0,
                "reason": f"Ekstensi berkas {ext} terdefinisi sebagai slide presentasi."
            }

        # 2. Khusus PDF / DOCX: Analisis Karakteristik Geometri dan Konten
        sample_text = " ".join(text_samples or [])[:15000].lower()

        # Cek apakah orientasi halaman dominan Landscape (Slide Paparan PDF)
        if is_landscape and total_pages > 1 and table_count == 0:
            return {
                "archetype": cls.ARCHETYPE_PRESENTATION_SLIDES,
                "name": "Dokumen Paparan & Presentasi Visual (Slide Deck PDF Landscape)",
                "confidence": 0.88,
                "reason": "Orientasi halaman dokumen adalah landscape tanpa tabel formal kontinu (pola slide paparan)."
            }

        # Hitung skor leksikal
        corr_score = sum(1 for kw in cls.CORRESPONDENCE_KEYWORDS if re.search(kw, sample_text))
        stat_score = sum(1 for kw in cls.STATUTORY_KEYWORDS if re.search(kw, sample_text))
        tab_score = sum(1 for kw in cls.TABULAR_HEADER_KEYWORDS if re.search(kw, sample_text))

        # Cek apakah dominan tabel kontinu
        if table_count >= 1 and (tab_score >= 2 or table_count >= total_pages * 0.5):
            return {
                "archetype": cls.ARCHETYPE_COMPLEX_TABULAR,
                "name": "Tabular Kompleks & Matriks Kebijakan/DIM",
                "confidence": 0.92,
                "reason": f"Ditemukan {table_count} tabel dengan kata kunci matriks pembagian kewenangan/DIM (skor: {tab_score})."
            }

        # Cek apakah naskah dinas pendek (1-4 halaman dengan kop dan penandatangan)
        if total_pages <= 4 and corr_score >= 3:
            return {
                "archetype": cls.ARCHETYPE_CORRESPONDENCE,
                "name": "Naskah Dinas & Korespondensi Resmi",
                "confidence": 0.90,
                "reason": f"Dokumen ringkas ({total_pages} halaman) dengan pola kop/nomor surat dinas resmi (skor: {corr_score})."
            }

        # Cek apakah regulasi / naskah akademik berbab
        if stat_score >= 3:
            return {
                "archetype": cls.ARCHETYPE_NARRATIVE_POLICY,
                "name": "Dokumen Naratif Regulasi, Kebijakan & Naskah Akademik",
                "confidence": 0.89,
                "reason": f"Terdeteksi struktur konsiderans / batang tubuh perundang-undangan atau naskah akademik (skor: {stat_score})."
            }

        # Fallback default berbasis perbandingan skor
        if tab_score > stat_score and tab_score > corr_score:
            return {
                "archetype": cls.ARCHETYPE_COMPLEX_TABULAR,
                "name": "Tabular Kompleks & Matriks Kebijakan/DIM",
                "confidence": 0.70,
                "reason": "Dominasi leksikal menunjukkan karakteristik matriks/tabel kebijakan."
            }
        elif corr_score > stat_score:
            return {
                "archetype": cls.ARCHETYPE_CORRESPONDENCE,
                "name": "Naskah Dinas & Korespondensi Resmi",
                "confidence": 0.70,
                "reason": "Dominasi leksikal menunjukkan format persuratan kedinasan."
            }
        else:
            return {
                "archetype": cls.ARCHETYPE_NARRATIVE_POLICY,
                "name": "Dokumen Naratif Regulasi, Kebijakan & Laporan",
                "confidence": 0.70,
                "reason": "Struktur naratif umum naskah kebijakan atau laporan."
            }
