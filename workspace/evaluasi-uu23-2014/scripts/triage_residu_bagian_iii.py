#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""TASK-218 — Builder triage & mapping 242 record residu Bagian III.

Membaca  : storage/reports/matriks_komparasi_residu_v4.json
           storage/reports/uu23_2014_naskah_asli.json
           workspace/evaluasi-uu23-2014/storage/reports/task-218-inventaris-residu.csv
Menulis  : workspace/evaluasi-uu23-2014/storage/reports/task-218-triage.csv
           workspace/evaluasi-uu23-2014/storage/reports/task-218-mapping.json

TIDAK memutasi master maupun matriks. Patch hanya diusulkan pada field
`patch_rujukan_pasal` dan baru diterapkan pada Fase 3 setelah persetujuan.
"""

import csv
import json
import re
from collections import Counter
from pathlib import Path

BASE = Path("/home/aseps/MCP")
RESIDU = BASE / "storage/reports/matriks_komparasi_residu_v4.json"
MASTER = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
BASELINE = BASE / "storage/reports/uu23_2014_naskah_asli.json"
INV = BASE / "workspace/evaluasi-uu23-2014/storage/reports/task-218-inventaris-residu.csv"
OUT_CSV = BASE / "workspace/evaluasi-uu23-2014/storage/reports/task-218-triage.csv"
OUT_JSON = BASE / "workspace/evaluasi-uu23-2014/storage/reports/task-218-mapping.json"

TAG_RE = re.compile(r"<[^>]+>")
PASAL_RE = re.compile(r"\bPasal\s+(\d+[A-Za-z]?)", re.I)
BAB_RE = re.compile(r"\bBAB\s+([IVXLCDM]+)\b", re.I)
ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII",
         "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX", "XXI", "XXII",
         "XXIII", "XXIV", "XXV", "XXVI", "XXVII"]
NOOP_TYPES = {"TETAP_DIPERTAHANKAN"}
NOOP_MARKERS = ("[Tidak ada usulan perubahan]", "[TIDAK ADA USULAN]")
STOP = set("""yang dan atau untuk pada dalam dengan dari ke oleh sebagai adalah ini itu tidak akan dapat
telah sudah juga agar bagi secara terhadap adanya hal ketentuan pasal ayat huruf angka berdasarkan
sebagaimana dimaksud dilakukan harus wajib perlu daerah pemerintah pusat provinsi kabupaten kota
undang nomor tahun tentang serta antara lain menjadi sesuai lebih paling hanya masih belum ada
tanpa melalui suatu semua setiap karena maka jika apabila namun tetapi para""".split())


def clean(value):
    if isinstance(value, (list, tuple)):
        value = " ".join(str(x) for x in value)
    text = TAG_RE.sub(" ", str(value or ""))
    text = re.sub(r"[*_`]+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def d(disp, pasal="", ayat="", terkait="", conf="MEDIUM", alasan="", bab="", patch="", bukti="", bukti_base=""):
    return {"disposisi": disp, "pasal": pasal, "ayat": ayat, "terkait": terkait,
            "confidence": conf, "alasan": alasan, "bab": bab, "patch": patch,
            "bukti": bukti, "bukti_base": bukti_base}


# ---------------------------------------------------------------------------
# Keputusan hasil triase (D1–D5 disetujui 2026-10-17)
# ---------------------------------------------------------------------------
DEC = {
    # ===== P1 — EXPLICIT_PASAL (13) =====
    "SARM-DAERAH-02-013": d("MAPPED_PASAL", "27", "", "", "HIGH",
                            "Rujukan eksplisit Pasal 27; perbaikan nomenklatur batang tubuh dan penjelasan."),
    "SARM-DAERAH-02-027": d("MAPPED_PASAL", "289", "4", "27;288", "MEDIUM",
                            "Pasal 27 hanya konteks kewenangan laut; substansi usulan adalah pembagian hasil PNBP/DBH SDA."),
    "SARM-DAERAH-02-043": d("MAPPED_PASAL", "363", "", "366", "MEDIUM",
                            "Angka 18/34 adalah rujukan UUD 1945, bukan locus UU 23; substansi PKS kerja sama."),
    "SARM-DAERAH-04-006": d("MAPPED_PASAL", "219", "", "209", "HIGH",
                            "Kutipan eksplisit Pasal 219 dan Pasal 209 tentang badan penunjang urusan."),
    "SARM-DAERAH-04-016": d("MAPPED_PASAL", "289", "", "288", "HIGH",
                            "Kutipan eksplisit Pasal 289 dan Pasal 288 tentang DBH."),
    "SARM-DAERAH-04-017": d("MAPPED_PASAL", "281", "", "", "HIGH",
                            "Kutipan eksplisit Pasal 281 tentang hubungan keuangan antardaerah."),
    "SARM-DAERAH-08-060": d("MAPPED_BAB", "", "", "XVIII", "MEDIUM",
                            "Multi-isu desa (hak masyarakat, sistem informasi); tidak menunjuk satu pasal.", bab="XVIII"),
    "SARM-DAERAH-08-062": d("MAPPED_PASAL", "386", "", "387", "HIGH",
                            "Kutipan eksplisit Pasal 386 dan 387 tentang inovasi daerah."),
    "SARM-DAERAH-10-013": d("MAPPED_PASAL", "398A", "", "398", "HIGH",
                            "Usulan eksplisit klausul baru Pasal 398A; anchor baseline Pasal 398 (ketentuan pidana)."),
    "SARM-DAERAH-14-017": d("MAPPED_PASAL", "347", "", "", "HIGH",
                            "Rujukan eksplisit Pasal 347 tentang maklumat pelayanan publik."),
    "SARM-DAERAH-16-001": d("MAPPED_PASAL", "9", "", "10;14;25;33;216;251;255;256;269;350;360;361", "MEDIUM",
                            "Daftar perubahan multi-pasal; Pasal 9 dipilih sebagai pasal utama (klasifikasi urusan)."),
    "SARM-KL-10-005": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                        "Sasaran eksplisit Lampiran huruf J Pertanahan, bukan batang tubuh."),
    "SARM-KL-17-002": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                        "Sasaran eksplisit perubahan Lampiran pembagian urusan; Pasal 12 hanya rujukan konteks."),

    # ===== P2 — BAB_ONLY (77) : override spesifik =====
    "SARM-DAERAH-02-001": d("MAPPED_PASAL", "12", "", "", "MEDIUM",
                            "Pembagian urusan kebudayaan/cagar budaya berada pada daftar urusan Pasal 12."),
    "SARM-DAERAH-02-002": d("MAPPED_PASAL", "12", "", "", "MEDIUM",
                            "Ekonomi kreatif/pariwisata adalah urusan pada Pasal 12."),
    "SARM-DAERAH-02-003": d("MAPPED_PASAL", "12", "", "", "MEDIUM",
                            "Penambahan sub-urusan pariwisata menyasar daftar urusan Pasal 12."),
    "SARM-DAERAH-02-010": d("MAPPED_PASAL", "25", "", "", "MEDIUM",
                             "Urusan pemerintahan umum diatur pada Pasal 25."),
    "SARM-DAERAH-02-011": d("MAPPED_PASAL", "12", "", "", "MEDIUM",
                             "Nomenklatur komunikasi dan informatika/persandian ada pada Pasal 12."),
    "SARM-DAERAH-02-015": d("MAPPED_PASAL", "27", "2", "", "HIGH",
                             "Membahas penjelasan 'pengaturan administratif' yang melekat pada Pasal 27 ayat (2) huruf b."),
    "SARM-DAERAH-02-016": d("MAPPED_PASAL", "27", "2", "", "MEDIUM",
                             "Perizinan budidaya laut termasuk pengaturan administratif Pasal 27 ayat (2)."),
    "SARM-DAERAH-02-017": d("MAPPED_PASAL", "27", "3", "4", "MEDIUM",
                             "Pembagian kewenangan provinsi/kabupaten di laut bersandar pada Pasal 27 ayat (3)-(4)."),
    "SARM-DAERAH-02-029": d("MAPPED_PASAL", "289", "", "288", "MEDIUM",
                             "Dana bagi hasil kelautan/perikanan termasuk DBH sumber daya alam Pasal 289."),
    "SARM-DAERAH-02-030": d("MAPPED_PASAL", "290", "", "", "MEDIUM",
                             "Kapasitas fiskal dan pembagian kewenangan terkait alokasi DAU Pasal 290."),
    "SARM-DAERAH-02-031": d("MAPPED_BAB", "", "", "XI", "MEDIUM",
                             "Penyelarasan seluruh ketentuan APBD dengan UU HKPD bersifat lintas pasal BAB XI.", bab="XI"),
    "SARM-DAERAH-02-032": d("MAPPED_PASAL", "352", "", "", "MEDIUM",
                             "Evaluasi kinerja pelayanan publik oleh GWPP diatur Pasal 352."),
    "SARM-DAERAH-02-038": d("MAPPED_PASAL", "363", "2", "", "HIGH",
                             "Kerja sama dengan lembaga/pemerintah luar negeri diatur Pasal 363 ayat (2) huruf c."),
    "SARM-DAERAH-02-039": d("MAPPED_PASAL", "368", "", "", "MEDIUM",
                             "Indikator dan evaluasi kerja sama bersandar pada Pasal 368."),
    "SARM-DAERAH-02-040": d("MAPPED_BAB", "", "", "XVII", "MEDIUM",
                             "Pembentukan forum FK-KAD belum memiliki pasal tunggal; bersifat BAB XVII.", bab="XVII"),
    "SARM-DAERAH-02-041": d("MAPPED_BAB", "", "", "XVII", "MEDIUM",
                             "Kerja sama antar-DPRD tidak diatur pasal tunggal; bersifat BAB XVII.", bab="XVII"),
    "SARM-DAERAH-02-042": d("MAPPED_PASAL", "366", "2", "", "MEDIUM",
                             "Sanksi dan ganti rugi wanprestasi termasuk materi kontrak kerja sama Pasal 366 ayat (2)."),
    "SARM-DAERAH-02-044": d("MAPPED_PASAL", "378", "", "", "MEDIUM",
                             "Pengawasan pelaksanaan pembagian urusan oleh gubernur diatur Pasal 378."),
    "SARM-DAERAH-04-005": d("MAPPED_BAB", "", "", "VII", "MEDIUM",
                             "Rekomendasi bersifat arsitektur BAB VII (hubungan pusat-daerah dan pembentukan daerah).", bab="VII"),
    "SARM-DAERAH-04-008": d("MAPPED_PASAL", "251", "", "", "MEDIUM",
                             "Fasilitasi/klarifikasi Perda berada pada rezim pembatalan Perda Pasal 251."),
    "SARM-DAERAH-04-009": d("MAPPED_PASAL", "251", "", "", "MEDIUM",
                             "Klarifikasi Perda/Perkada berada pada rezim pembatalan Perda Pasal 251."),
    "SARM-DAERAH-04-012": d("MAPPED_PASAL", "250", "1", "", "HIGH",
                             "Rumusan hampir verbatim Pasal 250 ayat (1) tentang larangan bertentangan dengan peraturan lebih tinggi."),
    "SARM-DAERAH-04-013": d("MAPPED_BAB", "", "", "X", "MEDIUM",
                             "Prioritas pembangunan daerah bersifat lintas pasal BAB X.", bab="X"),
    "SARM-DAERAH-04-015": d("MAPPED_PASAL", "279", "1", "", "MEDIUM",
                             "Keseimbangan sumber keuangan dengan beban urusan bersandar pada Pasal 279 ayat (1)."),
    "SARM-DAERAH-06-016": d("MAPPED_PASAL", "133", "", "187", "MEDIUM",
                             "Penguatan kode etik dan pengawasan DPRD bersandar pada Pasal 133 (dan 187 untuk kab/kota)."),
    "SARM-DAERAH-06-033": d("MAPPED_PASAL", "384", "", "385", "MEDIUM",
                             "Perlindungan hukum ASN saat dipanggil APH diatur Pasal 384."),
    "SARM-DAERAH-06-034": d("MAPPED_PASAL", "389", "", "", "HIGH",
                             "Perlindungan hukum atas inovasi diatur Pasal 389."),
    "SARM-DAERAH-06-087": d("MAPPED_PASAL", "133", "", "187", "MEDIUM",
                             "Duplikat substansi kode etik DPRD; Pasal 133 (dan 187)."),
    "SARM-DAERAH-06-097": d("MAPPED_PASAL", "384", "", "385", "MEDIUM",
                             "Duplikat substansi perlindungan hukum ASN; Pasal 384."),
    "SARM-DAERAH-06-098": d("MAPPED_PASAL", "389", "", "", "HIGH",
                             "Duplikat substansi perlindungan inovasi; Pasal 389."),
    "SARM-DAERAH-07-001": d("MAPPED_BAB", "", "", "II;VI", "MEDIUM",
                             "Dualisme batas wilayah melintasi BAB II dan BAB VI.", bab="II;VI"),
    "SARM-DAERAH-08-027": d("MAPPED_PASAL", "231", "", "", "MEDIUM",
                             "Penegasan kelembagaan agar tidak tumpang tindih sektoral bersandar pada Pasal 231."),
    "SARM-DAERAH-08-040": d("MAPPED_BAB", "", "", "X", "MEDIUM",
                             "Pembaruan norma pembangunan daerah bersifat lintas pasal BAB X.", bab="X"),
    "SARM-DAERAH-08-058": d("MAPPED_BAB", "", "", "XIII", "MEDIUM",
                             "Usulan penambahan pasal sarana-prasarana pelayanan publik bersifat BAB XIII.", bab="XIII"),
    "SARM-DAERAH-08-066": d("NO_OP", "", "", "", "HIGH",
                             "PDF sumber hal. 73: BAB XXVII 'Tidak ada/Tidak ada/Tidak ada'; teks rusak adalah kontaminasi stitching dari hal. 74.",
                             bukti="PDF sumber hal. 73: 'BAB XXVII Ketentuan Penutup — Tidak ada / Tidak ada / Tidak ada'. Teks 'ERINTAHAN KONKUREN…' adalah kontaminasi header Lampiran Pendidikan hal. 74.",
                             bukti_base="BAB XXVII — KETENTUAN PENUTUP (Pasal 403–411)"),
    "SARM-DAERAH-10-001": d("MAPPED_PASAL", "1", "", "", "HIGH",
                             "Penambahan angka definisi baru pada Ketentuan Umum Pasal 1."),
    "SARM-DAERAH-12-001": d("MAPPED_PASAL", "65", "", "66", "MEDIUM",
                             "Penambahan ayat pejabat pelaksana harian menyasar tugas kepala daerah Pasal 65."),
    "SARM-DAERAH-14-005": d("MAPPED_PASAL", "19", "", "", "MEDIUM",
                             "Sinkronisasi kewenangan K/L di daerah bersandar pada Pasal 19."),
    "SARM-DAERAH-14-006": d("MAPPED_PASAL", "27", "", "28;29", "MEDIUM",
                             "Kewenangan pengelolaan sumber daya laut provinsi/kabupaten diatur Pasal 27."),
    "SARM-DAERAH-14-007": d("MAPPED_BAB", "", "", "VI", "MEDIUM",
                             "Kebijakan penataan wilayah bersifat lintas pasal BAB VI.", bab="VI"),
    "SARM-DAERAH-14-008": d("MAPPED_BAB", "", "", "VII", "MEDIUM",
                             "Tipologi daerah dan penyaluran sumber daya bersifat BAB VII.", bab="VII"),
    "SARM-DAERAH-14-012": d("MAPPED_PASAL", "279", "", "", "MEDIUM",
                             "Transfer asimetris bersandar pada hubungan keuangan Pasal 279."),
    "SARM-DAERAH-14-013": d("MAPPED_PASAL", "280", "", "", "MEDIUM",
                             "Kewajiban dan wewenang pengelolaan keuangan daerah diatur Pasal 280."),
    "SARM-DAERAH-14-014": d("MAPPED_PASAL", "286", "", "", "MEDIUM",
                             "Pajak daerah dan bagi hasil PKB bersandar pada Pasal 286."),
    "SARM-DAERAH-14-015": d("MAPPED_PASAL", "280", "", "", "MEDIUM",
                             "Proporsi belanja pegawai termasuk pengelolaan keuangan Pasal 280."),
    "SARM-DAERAH-14-022": d("MAPPED_PASAL", "294", "3", "", "MEDIUM",
                             "Kebijakan dana desa diatur Pasal 294 ayat (3)."),
    "SARM-DAERAH-14-023": d("MAPPED_PASAL", "91", "", "", "MEDIUM",
                             "Pelimpahan validasi kepada gubernur bersandar pada tugas GWPP Pasal 91."),
    "SARM-DAERAH-16-004": d("MAPPED_PASAL", "1", "", "", "HIGH",
                             "Kewajiban ketentuan umum sesuai Lampiran II UU 12/2011 menyasar Pasal 1."),
    "SARM-DAERAH-17-003": d("MAPPED_PASAL", "5", "", "", "MEDIUM",
                             "Pembagian kekuasaan pusat-daerah bersandar pada Pasal 5."),
    "SARM-DAERAH-17-004": d("MAPPED_PASAL", "14", "", "", "MEDIUM",
                             "Tumpang tindih urusan kehutanan/kelautan/ESDM diatur Pasal 14."),
    "SARM-DAERAH-17-005": d("MAPPED_PASAL", "27", "", "28;29;30", "MEDIUM",
                             "Harmonisasi UU Kelautan menyasar rezim kewenangan laut Pasal 27 (BAB V)."),
    "SARM-DAERAH-17-007": d("MAPPED_PASAL", "57", "", "", "MEDIUM",
                             "Relasi DPRD-kepala daerah bersandar pada Pasal 57."),
    "SARM-DAERAH-17-009": d("MAPPED_PASAL", "251", "", "", "MEDIUM",
                             "Harmonisasi dan review Perda bersandar pada rezim pembatalan Pasal 251."),
    "SARM-DAERAH-17-010": d("MAPPED_PASAL", "274", "", "", "MEDIUM",
                             "Perencanaan berbasis data bersandar pada Pasal 274."),
    "SARM-DAERAH-17-012": d("MAPPED_PASAL", "343", "", "", "MEDIUM",
                             "Tata kelola BUMD diatur Pasal 343."),
    "SARM-DAERAH-17-013": d("MAPPED_PASAL", "345", "", "", "MEDIUM",
                             "Manajemen pelayanan publik diatur Pasal 345."),
    "SARM-DAERAH-17-014": d("MAPPED_PASAL", "354", "", "", "MEDIUM",
                             "Partisipasi masyarakat diatur Pasal 354."),
    "SARM-DAERAH-17-015": d("MAPPED_PASAL", "358", "", "", "MEDIUM",
                             "Pengelolaan perkotaan diatur Pasal 358."),
    "SARM-DAERAH-17-016": d("MAPPED_PASAL", "361", "", "", "MEDIUM",
                             "Kawasan perbatasan diatur Pasal 361."),
    "SARM-DAERAH-17-017": d("MAPPED_PASAL", "363", "", "364;366;368", "MEDIUM",
                             "Kerja sama daerah dan penyelesaian perselisihan diatur Pasal 363-370."),
    "SARM-DAERAH-17-018": d("MAPPED_PASAL", "371", "", "372", "MEDIUM",
                             "Hubungan pemerintah daerah dengan desa bersandar pada Pasal 371."),
    "SARM-DAERAH-17-019": d("MAPPED_PASAL", "373", "", "", "MEDIUM",
                             "Sistem pembinaan dan pengawasan diatur Pasal 373."),
    "SARM-DAERAH-17-020": d("MAPPED_PASAL", "384", "", "385", "MEDIUM",
                             "Tindakan hukum terhadap ASN diatur Pasal 384."),
    "SARM-DAERAH-17-021": d("MAPPED_PASAL", "389", "", "390", "MEDIUM",
                             "Insentif dan perlindungan hukum inovasi bersandar pada Pasal 389."),
    "SARM-DAERAH-17-022": d("MAPPED_PASAL", "391", "", "", "MEDIUM",
                             "Kewajiban informasi pemerintahan daerah diatur Pasal 391."),
    "SARM-DAERAH-17-023": d("MAPPED_PASAL", "396", "", "397", "MEDIUM",
                             "Peran dewan pertimbangan otonomi daerah diatur Pasal 396."),
    "SARM-DAERAH-17-024": d("MAPPED_PASAL", "398", "", "", "MEDIUM",
                             "Penegakan hukum/sanksi pidana bersandar pada Pasal 398."),
    "SARM-DAERAH-17-025": d("MAPPED_BAB", "", "", "XXV", "MEDIUM",
                             "Percepatan peraturan pelaksana bersifat lintas ketentuan lain-lain BAB XXV.", bab="XXV"),
    "SARM-DAERAH-17-026": d("MAPPED_BAB", "", "", "XXVI", "MEDIUM",
                             "Mekanisme transisi bersifat BAB XXVI.", bab="XXVI"),
    "SARM-DAERAH-17-027": d("MAPPED_PASAL", "407", "", "", "MEDIUM",
                             "Tenggat penyesuaian perda lama bersandar pada Pasal 407."),
    "SARM-DAERAH-17-029": d("MAPPED_BAB", "", "", "I;II;III;IV;V;VII;VIII;IX;X;XVI;XXI;XXV", "MEDIUM",
                             "Evaluasi sistematik 27 BAB; tidak dapat dipetakan ke satu pasal.", bab="I;II;III;IV;V;VII;VIII;IX;X;XVI;XXI;XXV"),
    "SARM-KL-06-002": d("MAPPED_BAB", "", "", "", "HIGH",
                         "Usulan eksplisit BAB baru Keamanan Informasi Daerah (tidak ada padanan baseline).",
                         bab="BARU"),

    # ===== P3 — NO_LOCUS (103) : override =====
    "SARM-DAERAH-02-072": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran eksplisit Lampiran Halaman 103 (urusan perikanan/TPI), bukan batang tubuh."),
    "SARM-DAERAH-02-073": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran eksplisit Lampiran Halaman 416 (izin usaha perikanan), bukan batang tubuh."),
    "SARM-DAERAH-04-011": d("MAPPED_PASAL", "350", "1", "", "MEDIUM",
                             "Permasalahan OSS/perizinan daerah bersandar pada Pasal 350 ayat (1)."),
    "SARM-DAERAH-06-068": d("MAPPED_PASAL", "13", "", "", "MEDIUM",
                             "Kriteria pembagian urusan konkuren diatur Pasal 13."),
    "SARM-DAERAH-06-069": d("MAPPED_PASAL", "19", "", "", "MEDIUM",
                             "Pelimpahan urusan pusat via dekonsentrasi diatur Pasal 19."),
    "SARM-DAERAH-06-070": d("MAPPED_PASAL", "12", "", "", "MEDIUM",
                             "Pertanahan dan penataan ruang berada pada daftar urusan Pasal 12."),
    "SARM-DAERAH-06-071": d("MAPPED_PASAL", "251", "", "", "MEDIUM",
                             "Pengawasan preventif dan pembatalan Perda bersandar pada Pasal 251."),
    "SARM-DAERAH-06-072": d("MAPPED_PASAL", "19", "", "", "MEDIUM",
                             "Pendanaan dekonsentrasi GWPP bersandar pada rezim Pasal 19."),
    "SARM-DAERAH-06-073": d("MAPPED_PASAL", "389", "", "", "HIGH",
                             "Perlindungan hukum ASN yang berinovasi diatur Pasal 389."),
    "SARM-DAERAH-06-074": d("MAPPED_PASAL", "12", "1", "", "MEDIUM",
                             "Usulan menjadikan persampahan Pelayanan Dasar menyasar Pasal 12 ayat (1)."),
    "SARM-DAERAH-06-075": d("MAPPED_PASAL", "14", "", "", "MEDIUM",
                             "Kewenangan kehutanan/DAS dan perizinan PBPH bersandar pada Pasal 14."),
    "SARM-DAERAH-08-121": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Metadata dokumen (surat pengantar), bukan usulan norma."),
    "SARM-DAERAH-08-122": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Metadata dokumen (ringkasan bagian), bukan usulan norma."),
    "SARM-DAERAH-08-123": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Metadata dokumen (deskripsi matriks), bukan usulan norma."),
    "SARM-DAERAH-08-124": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Metadata dokumen (deskripsi Lampiran), bukan usulan norma."),
    "SARM-DAERAH-08-125": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Metadata dokumen (penutup/otentikasi), bukan usulan norma."),
    "SARM-DAERAH-08-126": d("MAPPED_PASAL", "246", "", "", "MEDIUM",
                             "Pengaturan teknis melalui Perkada bersandar pada Pasal 246."),
    "SARM-DAERAH-08-127": d("MAPPED_BAB", "", "", "IX", "MEDIUM",
                             "Hierarki PP/Perpres/Permen bersifat lintas instrumen BAB IX.", bab="IX"),
    "SARM-DAERAH-08-128": d("MAPPED_PASAL", "309", "", "", "MEDIUM",
                             "Fleksibilitas realokasi anggaran bersandar pada kedudukan APBD Pasal 309."),
    "SARM-DAERAH-08-129": d("MAPPED_PASAL", "343", "", "", "MEDIUM",
                             "Kemandirian BLUD/BMD/BUMD bersandar pada tata kelola BUMD Pasal 343."),
    "SARM-DAERAH-08-130": d("MAPPED_PASAL", "65", "", "", "MEDIUM",
                             "Diskresi dan kewenangan kepala daerah bersandar pada Pasal 65."),
    "SARM-DAERAH-08-131": d("MAPPED_PASAL", "407", "", "", "MEDIUM",
                             "Pencegahan tumpang tindih regulasi sektoral bersandar pada Pasal 407."),
    "SARM-DAERAH-08-132": d("MAPPED_PASAL", "13", "", "", "MEDIUM",
                             "Hubungan kewenangan pusat-daerah bersandar pada prinsip Pasal 13."),
    "SARM-DAERAH-08-133": d("MAPPED_PASAL", "246", "", "", "MEDIUM",
                             "Penguatan regulasi lokal oleh kepala daerah bersandar pada Perkada Pasal 246."),
    "SARM-DAERAH-11-001": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan (kolom Pemerintah Pusat/Daerah), bukan batang tubuh."),
    "SARM-DAERAH-11-002": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan (kerja sama desa), bukan batang tubuh."),
    "SARM-DAERAH-11-003": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan (administrasi desa/kelurahan), bukan batang tubuh."),
    "SARM-DAERAH-11-004": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan (lembaga kemasyarakatan/adat), bukan batang tubuh."),
    "SARM-DAERAH-11-005": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan (pembentukan desa/kode desa), bukan batang tubuh."),
    "SARM-DAERAH-11-006": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan (kepala desa adat), bukan batang tubuh."),
    "SARM-DAERAH-11-007": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan (penataan desa/kelurahan), bukan batang tubuh."),
    "SARM-DAERAH-11-008": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan (fasilitasi kerja sama desa), bukan batang tubuh."),
    "SARM-DAERAH-11-009": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan (fasilitasi kerja sama desa), bukan batang tubuh."),
    "SARM-DAERAH-11-010": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan (fasilitasi kerja sama desa), bukan batang tubuh."),
    "SARM-DAERAH-11-011": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan berisi 'Tidak diatur', bukan usulan norma."),
    "SARM-DAERAH-11-012": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan berisi 'Tidak diatur', bukan usulan norma."),
    "SARM-DAERAH-11-013": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan (pembinaan administrasi desa), bukan batang tubuh."),
    "SARM-DAERAH-11-014": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan (pemberdayaan lembaga masyarakat), bukan batang tubuh."),
    "SARM-DAERAH-11-015": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan (pemberdayaan lembaga masyarakat), bukan batang tubuh."),
    "SARM-DAERAH-11-016": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Baris Lampiran urusan (pemberdayaan lembaga masyarakat), bukan batang tubuh."),
    "SARM-DAERAH-13-003": d("MAPPED_BAB", "", "", "VII", "MEDIUM",
                             "Kritik paradigma hierarkis bersifat lintas pasal BAB VII.", bab="VII"),
    "SARM-DAERAH-13-004": d("MAPPED_PASAL", "11", "", "", "MEDIUM",
                             "Ketidakjelasan pembagian urusan konkuren bersandar pada Pasal 11."),
    "SARM-DAERAH-13-014": d("MAPPED_PASAL", "225", "", "226", "MEDIUM",
                             "Degradasi peran camat bersandar pada tugas camat Pasal 225."),
    "SARM-DAERAH-13-016": d("MAPPED_PASAL", "377", "", "378", "MEDIUM",
                             "Pengawasan administratif pusat bersandar pada Pasal 377."),
    "SARM-DAERAH-13-017": d("MAPPED_PASAL", "373", "", "", "MEDIUM",
                             "Komitmen pembinaan/pengawasan berkelanjutan bersandar pada Pasal 373."),
    "SARM-DAERAH-13-018": d("MAPPED_PASAL", "407", "", "", "MEDIUM",
                             "Harmonisasi regulasi sektoral bersandar pada Pasal 407."),
    "SARM-DAERAH-13-019": d("MAPPED_PASAL", "13", "", "", "MEDIUM",
                             "Pembagian urusan berbasis karakteristik daerah bersandar pada Pasal 13."),
    "SARM-DAERAH-13-020": d("MAPPED_PASAL", "373", "", "374", "MEDIUM",
                             "Pembinaan berkelanjutan diatur Pasal 373-374."),
    "SARM-DAERAH-13-021": d("MAPPED_PASAL", "16", "", "17", "MEDIUM",
                             "Koordinasi penyusunan NSPK bersandar pada kewenangan Pemerintah Pusat Pasal 16."),
    "SARM-DAERAH-13-022": d("MAPPED_PASAL", "279", "", "", "MEDIUM",
                             "Sinergi dengan UU HKPD bersandar pada hubungan keuangan Pasal 279."),
    "SARM-DAERAH-13-023": d("MAPPED_PASAL", "225", "", "229", "MEDIUM",
                             "Penataan kecamatan/kelurahan bersandar pada Pasal 225 dan 229."),
    "SARM-DAERAH-13-024": d("MAPPED_PASAL", "225", "", "226;228", "MEDIUM",
                             "Tipologi dan pola karir camat bersandar pada Pasal 225-228."),
    "SARM-DAERAH-13-026": d("MAPPED_PASAL", "229", "", "", "MEDIUM",
                             "Diferensiasi status kelurahan bersandar pada Pasal 229."),
    "SARM-DAERAH-13-027": d("MAPPED_PASAL", "226", "", "", "MEDIUM",
                             "Pemulihan peran PATEN bersandar pada pelimpahan kewenangan Pasal 226."),
    "SARM-DAERAH-14-001": d("NO_OP", "", "", "", "HIGH",
                             "Tidak terdapat permasalahan/usulan; dipertahankan sesuai konsiderans."),
    "SARM-DAERAH-14-034": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Standardisasi nomenklatur sub-urusan/sub-bidang adalah materi Lampiran."),
    "SARM-DAERAH-16-002": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Pokok pikiran konsiderans adalah kaidah Lampiran II UU 12/2011, di luar batang tubuh UU 23."),
    "SARM-DAERAH-16-003": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Dasar hukum konsiderans adalah kaidah Lampiran II UU 12/2011, di luar batang tubuh UU 23."),
    "SARM-DAERAH-19-001": d("MAPPED_PASAL", "13A", "", "", "HIGH",
                             "Kolom Usulan Natuna: menambahkan Pasal 13A (Baru) tentang kebijakan afirmatif pangan/pertanian kepulauan."),
    "SARM-DAERAH-19-002": d("MAPPED_PASAL", "13", "", "", "HIGH",
                             "Rumusan hampir verbatim prinsip pembagian urusan Pasal 13 ayat (1)."),
    "SARM-DAERAH-19-003": d("MAPPED_PASAL", "14", "", "", "HIGH",
                             "Rumusan hampir verbatim Pasal 14 ayat (1)."),
    "SARM-DAERAH-19-004": d("MAPPED_PASAL", "27", "3", "", "HIGH",
                             "Rumusan kewenangan laut 0-12 mil provinsi = Pasal 27 ayat (3)."),
    "SARM-DAERAH-19-005": d("MAPPED_PASAL", "27", "3", "", "HIGH",
                             "Rumusan kewenangan laut 0-12 mil provinsi = Pasal 27 ayat (3)."),
    "SARM-DAERAH-19-006": d("MAPPED_PASAL", "27", "", "", "MEDIUM",
                             "Pengelolaan potensi kelautan pusat/provinsi bersandar pada Pasal 27."),
    "SARM-DAERAH-19-008": d("MAPPED_PASAL", "285", "1", "", "HIGH",
                             "Rumusan sumber pendapatan daerah = Pasal 285 ayat (1)."),
    "SARM-DAERAH-19-009": d("MAPPED_BAB", "", "", "361", "HIGH",
                             "Kolom Usulan Natuna: menambahkan BAB XVIA (Baru) Otonomi Khusus Perbatasan (Pasal 361A-361C).", bab="XVIA", patch="BAB XVIA"),
    "SARM-DAERAH-19-010": d("MAPPED_PASAL", "361", "", "", "HIGH",
                             "Kolom Usulan Natuna: klausul dana percepatan di luar DAU/DAK bagi 8 kabupaten perbatasan pada Pasal 361."),
    "SARM-DAERAH-19-011": d("MAPPED_PASAL", "363", "", "", "HIGH",
                             "Kerja sama antardaerah diatur Pasal 363."),
    "SARM-DAERAH-19-012": d("OUT_OF_SCOPE", "", "", "", "MEDIUM",
                             "Penarikan Wasnaker ke provinsi adalah materi Lampiran pembagian urusan."),
    "SARM-KL-05-001": d("MAPPED_PASAL", "27", "2", "", "HIGH",
                             "Rumusan hampir verbatim kewenangan pengelolaan sumber daya laut Pasal 27 ayat (2)."),
    "SARM-KL-05-002": d("MAPPED_PASAL", "27", "3", "", "HIGH",
                             "Rumusan hampir verbatim batas 12 mil Pasal 27 ayat (3)."),
    "SARM-KL-05-003": d("MAPPED_PASAL", "1", "", "", "MEDIUM",
                             "Definisi Nelayan Kecil diusulkan masuk Ketentuan Umum Pasal 1."),
    "SARM-KL-09-002": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran Lampiran urusan pangan (sub-urusan), bukan batang tubuh."),
    "SARM-KL-09-003": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran Lampiran urusan pangan (sub-urusan), bukan batang tubuh."),
    "SARM-KL-09-004": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran Lampiran urusan pangan (sub-urusan), bukan batang tubuh."),
    "SARM-KL-09-005": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran Lampiran urusan pangan (sub-urusan), bukan batang tubuh."),
    "SARM-KL-10-002": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran eksplisit Lampiran huruf C (PU dan penataan ruang)."),
    "SARM-KL-10-004": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran eksplisit Lampiran huruf J (pertanahan)."),
    "SARM-KL-10-006": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran eksplisit Lampiran huruf J (pertanahan)."),
    "SARM-KL-10-007": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran eksplisit Lampiran huruf J (pertanahan/GTRA)."),
    "SARM-KL-13-001": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "RDTR dan integrasi OSS adalah materi Lampiran tata ruang."),
    "SARM-KL-13-002": d("MAPPED_BAB", "", "", "XI", "MEDIUM",
                             "Harmonisasi objek pajak/retribusi bersifat lintas pasal BAB XI.", bab="XI"),
    "SARM-KL-13-003": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Penempatan urusan ketenagakerjaan adalah materi Lampiran."),
    "SARM-KL-13-004": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Satu Data Ketenagakerjaan adalah materi Lampiran."),
    "SARM-KL-13-005": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Transformasi digital di daerah adalah materi Lampiran urusan."),
    "SARM-KL-13-006": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Fragmen lanjutan; kolom Saran/Masukan hanya placeholder, konten substantif sudah digabung ke KL-13-005."),
    "SARM-KL-13-007": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Fragmen lanjutan; kolom Saran/Masukan hanya placeholder, konten substantif sudah digabung ke KL-13-005."),
    "SARM-KL-17-004": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Afirmasi tenaga kesehatan adalah materi Lampiran kesehatan."),
    "SARM-KL-17-005": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Integrasi kelembagaan perencanaan/penganggaran nasional di luar batang tubuh UU 23."),
    "SARM-KL-23-001": d("MAPPED_PASAL", "12", "", "", "MEDIUM",
                             "Nomenklatur komunikasi dan informatika berada pada daftar urusan Pasal 12."),
    "SARM-KL-24-002": d("MAPPED_PASAL", "27", "1", "", "HIGH",
                             "Kutipan hampir verbatim Pasal 27 ayat (1)."),
    "SARM-KL-24-003": d("MAPPED_PASAL", "27", "2", "", "HIGH",
                             "Kutipan hampir verbatim Pasal 27 ayat (2)."),
    "SARM-KL-24-004": d("MAPPED_PASAL", "27", "3", "", "HIGH",
                             "Kutipan hampir verbatim Pasal 27 ayat (3)."),
    "SARM-KL-24-005": d("MAPPED_PASAL", "27", "4", "", "HIGH",
                             "Kutipan hampir verbatim Pasal 27 ayat (4)."),
    "SARM-KL-24-006": d("MAPPED_PASAL", "27", "5", "", "HIGH",
                             "Kutipan hampir verbatim Pasal 27 ayat (5)."),
    "SARM-KL-31-002": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran Lampiran urusan kesehatan/farmasi (BPOM), bukan batang tubuh."),
    "SARM-KL-31-003": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran Lampiran urusan kesehatan/farmasi (BPOM), bukan batang tubuh."),
    "SARM-KL-31-004": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran Lampiran urusan kesehatan/farmasi (BPOM), bukan batang tubuh."),
    "SARM-KL-31-005": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran Lampiran urusan kesehatan/farmasi (BPOM), bukan batang tubuh."),
    "SARM-KL-31-006": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran Lampiran urusan kesehatan/farmasi (BPOM), bukan batang tubuh."),
    "SARM-KL-31-009": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran Lampiran urusan kesehatan/metrologi (BPOM), bukan batang tubuh."),
    "SARM-KL-35-001": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran Lampiran urusan kependudukan dan pembangunan keluarga."),
    "SARM-KL-35-002": d("OUT_OF_SCOPE", "", "", "", "HIGH",
                             "Sasaran Lampiran urusan kependudukan dan pembangunan keluarga."),
}

BAB_TITLE = {}
for b in json.loads(BASELINE.read_text(encoding="utf-8"))["bab_list"]:
    roman = re.match(r"BAB\s+([IVXLCDM]+)", b["nomor"], re.I).group(1).upper()
    BAB_TITLE[roman] = b["judul"]


def load():
    inv_rows = list(csv.DictReader(INV.open(encoding="utf-8")))
    master = {r["id_usulan"]: r for r in json.loads(MASTER.read_text(encoding="utf-8"))}
    recs = [master[r["id_usulan"]] for r in inv_rows]
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    pasal = {}
    for b in base["bab_list"]:
        for p in b["pasal_list"]:
            pasal[str(p["nomor"])] = p
    inv = {r["id_usulan"]: r for r in inv_rows}
    return recs, pasal, inv


def bab_romans(text):
    out = []
    for m in BAB_RE.finditer(clean(text).upper()):
        r = m.group(1).upper()
        if r in ROMAN and r not in out:
            out.append(r)
    return out


def quote_record(rec, pasal_no=""):
    fields = ("usulan_norma_baru", "bunyi_rekomendasi_saran", "pokok_masalah",
              "substansi_sumber", "keterangan")
    for f in fields:
        text = clean(rec.get(f))
        if not text:
            continue
        if pasal_no and re.search(rf"\bpasal\s+{re.escape(pasal_no)}", text, re.I):
            return text[:320]
    for f in fields:
        text = clean(rec.get(f))
        if len(text) >= 25:
            return text[:320]
    return clean(rec.get("rujukan_pasal"))[:320]


def quote_baseline(pasal_no, rec):
    p = PASAL.get(str(pasal_no))
    if not p:
        m = re.match(r"(\d+)", str(pasal_no))
        p = PASAL.get(m.group(1)) if m else None
    if not p:
        return ""
    text = clean(p.get("isi") or p.get("teks_lengkap"))
    if not text:
        return ""
    rec_text = clean(rec)
    if str(pasal_no) == "1":
        m = re.search(r"([A-Z][A-Za-z ]{2,60}?)\s+adalah\s+", rec_text)
        if m:
            term = m.group(1).strip()
            for s in re.split(r"(?<=[.;])\s+", text):
                if term.lower() in s.lower():
                    return s.strip()[:320]
        return text[:320]

    rtoks = [w for w in re.findall(r"[a-z]{4,}", rec_text.lower()) if w not in STOP]
    rset = set(rtoks)
    rbigrams = set(zip(rtoks, rtoks[1:]))
    sents = [s.strip() for s in re.split(r"(?<=[.;])\s+", text) if len(s.strip()) > 40]
    if not sents:
        return text[:320]

    def score(s):
        toks = [w for w in re.findall(r"[a-z]{4,}", s.lower()) if w not in STOP]
        tset = set(toks)
        bigrams = set(zip(toks, toks[1:]))
        return len(rset & tset) + 4 * len(rbigrams & bigrams)

    best = max(sents, key=score)
    return best[:320]


def main():
    global PASAL
    recs, PASAL, inv = load()
    rows, mapping = [], []
    missing = []

    for rec in recs:
        rid = rec["id_usulan"]
        meta = inv[rid]
        dec = DEC.get(rid)
        if not dec:
            cls = meta["klasifikasi_awal"]
            if cls == "NO_OP":
                dec = d("NO_OP", conf="HIGH", alasan="Tidak ada usulan perubahan (tetap dipertahankan).")
            elif cls == "BAB_ONLY":
                dec = d("MAPPED_BAB", conf="MEDIUM",
                        alasan="Rekomendasi bersifat tingkat BAB; tidak menunjuk pasal tunggal.")
            else:
                dec = d("AMBIGUOUS", conf="LOW",
                        alasan="Tidak ada lokus eksplisit dan bukti tidak cukup untuk memetakan.")
        disp = dec["disposisi"]
        pasal_no = dec["pasal"]
        ayat = dec["ayat"]

        romans = bab_romans(meta["bab_label"] + " " + clean(rec.get("rujukan_pasal")))
        if dec["bab"]:
            bab_sel = dec["bab"]
        elif len(romans) == 1:
            bab_sel = romans[0]
        elif romans:
            bab_sel = ";".join(romans)
        else:
            bab_sel = ""

        if disp == "MAPPED_BAB" and bab_sel:
            bab_label = " + ".join(
                f"BAB {r} — {BAB_TITLE.get(r, 'Baru (usulan)')}" if r != "BARU"
                else "BAB baru — Keamanan Informasi Daerah"
                for r in bab_sel.split(";"))
        elif disp == "MAPPED_BAB":
            bab_label = "BAB baru — Keamanan Informasi Daerah"
        else:
            bab_label = ""

        patch = dec.get("patch") or ""
        if disp == "MAPPED_PASAL" and pasal_no:
            patch = f"Pasal {pasal_no}" + (f" ayat ({ayat})" if ayat else "")

        bukti_rec = dec.get("bukti") or quote_record(rec, pasal_no)
        bukti_base = dec.get("bukti_base") or (quote_baseline(pasal_no, rec) if pasal_no else "")
        if not bukti_base and bab_sel:
            bukti_base = ", ".join(f"BAB {r} — {BAB_TITLE.get(r, 'Baru (usulan)')}"
                                   for r in bab_sel.split(";") if r != "BARU")

        if disp == "MAPPED_PASAL":
            base_no = re.match(r"\d+", str(pasal_no))
            if not base_no or base_no.group() not in PASAL:
                missing.append((rid, pasal_no))

        row = dict(meta)
        row.update({
            "status_triage": "TERISI",
            "disposisi": disp,
            "pasal_utama": pasal_no,
            "ayat": ayat,
            "pasal_terkait": dec["terkait"],
            "bab_hasil": bab_label,
            "confidence": dec["confidence"],
            "alasan_disposisi": dec["alasan"],
            "bukti_record": bukti_rec,
            "bukti_baseline": bukti_base,
            "patch_rujukan_pasal": patch,
        })
        rows.append(row)
        mapping.append({
            "id_usulan": rid,
            "prioritas": meta["prioritas"],
            "klasifikasi_awal": meta["klasifikasi_awal"],
            "tipe_perubahan": meta["tipe_perubahan"],
            "disposisi": disp,
            "pasal_utama": pasal_no,
            "ayat": ayat,
            "pasal_terkait": dec["terkait"],
            "bab": bab_label,
            "confidence": dec["confidence"],
            "alasan": dec["alasan"],
            "bukti_record": bukti_rec,
            "bukti_baseline": bukti_base,
            "usulan_patch_rujukan_pasal": patch,
        })

    assert len(rows) == 242, f"cakupan salah: {len(rows)}"
    ids = {r["id_usulan"] for r in rows}
    assert len(ids) == 242, "id duplikat"
    assert not missing, f"pasal tidak ada di baseline: {missing}"

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0].keys())
    with OUT_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    disp_counts = Counter(r["disposisi"] for r in rows)
    conf_counts = Counter(r["confidence"] for r in rows)
    per_class = Counter((r["klasifikasi_awal"], r["disposisi"]) for r in rows)
    payload = {
        "task": "TASK-218",
        "tanggal": "2026-10-17",
        "sumber": str(RESIDU),
        "aturan": {
            "D1": "Pasal + ayat bila eksplisit; fallback Pasal (pasal baru memakai anchor baseline).",
            "D2": "49 no-op tetap di residu dengan label NO_OP.",
            "D3": "Satu pasal utama + daftar pasal_terkait (tidak memecah record).",
            "D4": "Out-of-scope tetap di residu dengan label alasan.",
            "D5": "Publikasi ditahan sampai Gate 4 + sign-off pemilik.",
        },
        "total": len(rows),
        "ringkasan_disposisi": dict(disp_counts),
        "ringkasan_confidence": dict(conf_counts),
        "matriks_klasifikasi_disposisi": {f"{a}|{b}": c for (a, b), c in per_class.items()},
        "kandidat_patch": sum(1 for r in mapping if r["usulan_patch_rujukan_pasal"]),
        "records": mapping,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"✅ {OUT_CSV} ({len(rows)} baris)")
    print(f"✅ {OUT_JSON}")
    print("   disposisi:", dict(disp_counts))
    print("   confidence:", dict(conf_counts))
    print("   kandidat patch rujukan_pasal:", payload["kandidat_patch"])
    for k in ("P1", "P2", "P3", "P4"):
        sub = [r for r in rows if r["prioritas"] == k]
        print(f"   {k}:", dict(Counter(r["disposisi"] for r in sub)))


if __name__ == "__main__":
    main()
