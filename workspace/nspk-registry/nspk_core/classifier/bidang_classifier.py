"""
workspace/nspk-registry/nspk_core/classifier/bidang_classifier.py
Pengklasifikasi teks regulasi ke salah satu dari 32 Bidang Urusan Konkuren UU 23/2014 (A s.d. FF).
"""

from __future__ import annotations

import re
from typing import Optional, Tuple

# Pemetaan kata kunci domain spesifik ke kode bidang kanonik A s.d. FF
BIDANG_KEYWORDS = {
    "A": ["pendidikan", "sekolah", "guru", "kurikulum", "peserta didik", "pendidikan dasar", "pendidikan menengah", "paud"],
    "B": ["kesehatan", "rumah sakit", "puskesmas", "tenaga kesehatan", "obat", "pelayanan kesehatan", "farmasi", "medis"],
    "C": ["pekerjaan umum", "penataan ruang", "jalan", "jembatan", "air minum", "drainase", "tata ruang", "rdtr", "kkpr", "bangunan gedung", "pbg", "simbg", "irigasi"],
    "D": ["perumahan", "kawasan permukiman", "rumah susun", "kumuh", "perumahan rakyat"],
    "E": ["satpol pp", "satuan polisi pamong praja", "ketenteraman", "ketertiban umum", "pemadam kebakaran", "bencana", "penanggulangan bencana"],
    "F": ["sosial", "rehabilitasi sosial", "pemberdayaan sosial", "bantuan sosial", "fakir miskin", "disabilitas"],
    "G": ["tenaga kerja", "ketenagakerjaan", "upah", "buruh", "pelatihan kerja", "pemagangan", "hubungan industrial", "pesangon"],
    "H": ["pemberdayaan perempuan", "perlindungan anak", "kekerasan perempuan", "gender", "anak"],
    "I": ["pangan", "kedaulatan pangan", "ketahanan pangan", "cadangan pangan", "gizi"],
    "J": ["pertanahan", "tanah", "agraria", "ganti kerugian tanah", "hak atas tanah"],
    "K": ["lingkungan hidup", "amdal", "pencemaran lingkungan", "limbah", "b3", "keanekaragaman hayati"],
    "L": ["administrasi kependudukan", "kependudukan", "pencatatan sipil", "ktp", "kartu keluarga", "akta"],
    "M": ["pemberdayaan masyarakat", "desa", "desa tertinggal", "lembaga kemasyarakatan desa", "bumdes"],
    "N": ["pengendalian penduduk", "keluarga berencana", "kb", "kontrasepsi"],
    "O": ["perhubungan", "transportasi", "lalu lintas", "angkutan jalan", "pelabuhan", "bandara", "perkeretaapian"],
    "P": ["komunikasi dan informatika", "kominfo", "telekomunikasi", "penyiaran", "sandi negara", "sistem elektronik"],
    "Q": ["koperasi", "usaha kecil", "usaha menengah", "umkm", "usaha mikro"],
    "R": ["penanaman modal", "investasi", "ptsp", "oss", "perizinan berusaha"],
    "S": ["pemuda", "kepemudaan", "olahraga", "keolahragaan", "atlet"],
    "T": ["statistik", "sensus", "survei statistik"],
    "U": ["persandian", "kriptografi", "keamanan siber"],
    "V": ["kebudayaan", "cagar budaya", "kesenian", "tradisi"],
    "W": ["perpustakaan", "koleksi buku", "pustakawan"],
    "X": ["kearsipan", "arsip", "arsiparis"],
    "Y": ["kelautan", "perikanan", "nelayan", "pembudidaya ikan", "wilayah pesisir", "pulau kecil"],
    "Z": ["pariwisata", "wisata", "destinasi pariwisata", "ekonomi kreatif", "hotel", "hiburan"],
    "AA": ["pertanian", "tanaman pangan", "hortikultura", "perkebunan", "peternakan", "pupuk", "benih"],
    "BB": ["kehutanan", "hutan", "kawasan hutan", "hasil hutan", "konservasi hutan"],
    "CC": ["energi", "sumber daya mineral", "esdm", "tambang", "minerba", "ketenagalistrikan", "minyak", "gas bumi"],
    "DD": ["perdagangan", "ekspor", "impor", "pasar", "metrologi legal", "distribusi barang", "perlindungan konsumen"],
    "EE": ["perindustrian", "industri", "kawasan industri", "standar industri"],
    "FF": ["transmigrasi", "pemukiman transmigrasi", "transmigran"],
}


def classify_text_to_bidang(text: str) -> Tuple[Optional[str], float]:
    """
    Mengklasifikasikan teks dokumen/judul ke salah satu kode bidang UU 23/2014 (A s.d. FF).
    Mengembalikan (kode_bidang, confidence_score).
    """
    if not text:
        return None, 0.0

    t_low = text.lower()
    best_bidang = None
    max_score = 0

    for kode, keywords in BIDANG_KEYWORDS.items():
        score = 0
        for kw in keywords:
            # Beri bobot lebih tinggi jika kata kunci muncul utuh
            pattern = rf"\b{re.escape(kw)}\b"
            matches = len(re.findall(pattern, t_low))
            if matches > 0:
                score += matches * (2 if len(kw.split()) > 1 else 1)

        if score > max_score:
            max_score = score
            best_bidang = kode

    if max_score == 0:
        return None, 0.0

    # Normalisasi skor keyakinan kasar
    confidence = min(round(0.60 + (max_score * 0.08), 2), 0.98)
    return best_bidang, confidence
