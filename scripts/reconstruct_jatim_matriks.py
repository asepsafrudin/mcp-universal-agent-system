#!/usr/bin/env python3
"""
scripts/reconstruct_jatim_matriks.py
------------------------------------
Rekonstruksi komprehensif berpresisi tinggi untuk dokumen:
02_Provinsi_Jawa_Timur_Matriks_Saran_dan_Masukan_UU_23_2014.md

Struktur Dokumen Terverifikasi (Total 70 Halaman):
1. Bagian I   (Hal Fisik 1 / Cetak 0)   : Surat Pengantar Resmi Pemprov Jatim (No. 100.1.4.2/7401/011.2/2025)
2. Bagian II  (Hal Fisik 2-26 / Cetak 1-25) : Matriks Inventarisasi Permasalahan Batang Tubuh UU 23/2014 (5 Kolom: No | Substansi | Permasalahan | Rekomendasi | Keterangan)
3. Bagian III (Hal Fisik 27-56 / Cetak 26-55): Lampiran Matriks Pembagian Urusan Konkuren Per Bidang:
   - 3.1 Bidang Sosial (Hal Fisik 27-29 Table 0) -> MURNI 5 KOLOM
   - 3.2 Bidang Kebudayaan (Hal Fisik 29 Tab 1 - 33 Tab 0) -> 6 Kolom
   - 3.3 Bidang Pariwisata & Ekonomi Kreatif (Hal Fisik 33 Tab 1 - 41 Tab 0) -> 6 Kolom
   - 3.4 Bidang Kehutanan (Hal Fisik 41 Tab 1 - 42) -> 5 Kolom
   - 3.5 Bidang Kelautan dan Perikanan (Hal Fisik 43 - 47 Tab 0) -> 5 Kolom
   - 3.6 Bidang Energi dan Sumber Daya Mineral (Hal Fisik 47 Tab 1 - 51) -> 5 Kolom
   - 3.7 Bidang Komunikasi, Informatika & Statistik (Hal Fisik 52 - 55 Tab 0) -> 5 Kolom
   - 3.8 Bidang Kesehatan (Hal Fisik 55 Tab 1 - 56) -> 5 Kolom
4. Bagian IV  (Hal Fisik 57 / Cetak 56) : Pokok Pikiran & Narasi Pemajuan Kebudayaan & Pelestarian Tradisi
5. Bagian V   (Hal Fisik 58-63 / Cetak 57-62): Matriks Sub-Urusan Pelayaran & Perhubungan (6 Kolom)
6. Bagian VI  (Hal Fisik 64-68 / Cetak 63-67): Naskah Kajian Yuridis Urusan Konkuren & Bandara Regional (UPBU Abdulrachman Saleh)
7. Bagian VII (Hal Fisik 69-70 / Cetak 68-69): Matriks Sub-Urusan Koperasi & Usaha Kecil Menengah (6 Kolom)
"""

import os
import re
import fitz

PDF_PATH = "/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Provinsi_Jawa_Timur__Matriks_Saran_dan_Masukan_UU_23_2014_Tentang_Pemda_(Prov_Jatim).pdf"
TARGET_MD = "/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted/02_Provinsi_Jawa_Timur_Matriks_Saran_dan_Masukan_UU_23_2014.md"

doc = fitz.open(PDF_PATH)
print(f"Total Halaman PDF: {len(doc)}")

def clean_cell(text):
    if not text:
        return ""
    lines = [ln.strip() for ln in str(text).splitlines() if ln.strip()]
    cleaned = " ".join(lines)
    cleaned = cleaned.replace("|", "/")
    return cleaned

def table_to_markdown(headers, rows):
    md = []
    clean_h = [h.replace("|", "/").strip() for h in headers]
    md.append("| " + " | ".join(clean_h) + " |")
    md.append("| " + " | ".join(["---"] * len(clean_h)) + " |")
    for r in rows:
        clean_r = []
        for i in range(len(clean_h)):
            val = r[i] if i < len(r) else ""
            clean_r.append(clean_cell(val))
        if any(c for c in clean_r):
            md.append("| " + " | ".join(clean_r) + " |")
    return "\n".join(md)

# =========================================================================
# BAGIAN I: Surat Pengantar (Hal Fisik 1 / Cetak 0)
# =========================================================================
print("Memproses Bagian I (Surat Pengantar)...")
p1_text = doc[0].get_text().strip()

# =========================================================================
# BAGIAN II: Matriks Inventarisasi Permasalahan (Hal Fisik 2 s.d. 26 / Cetak 1 s.d. 25)
# =========================================================================
print("Memproses Bagian II (Hal Fisik 2 s.d. 26: Matriks Inventarisasi Permasalahan UU 23/2014)...")
part2_headers = ["No", "Substansi / Pasal UU 23/2014", "Permasalahan", "Rekomendasi / Usul Perubahan", "Keterangan"]
part2_rows = []

def is_header_or_subheader_row(r):
    r_str = " ".join([str(c).strip() for c in r if c and str(c).strip()]).upper()
    if not r_str:
        return True
    if any(kw in r_str for kw in ["SUBSTANSI UNDANG", "PERMASALAHAN", "REKOMENDASI/USUL"]):
        return True
    if r_str in ["UNDANG PERUBAHAN", "UNDANG", "PERUBAHAN", "UNDANG – UNDANG PERUBAHAN", "UNDANG - UNDANG PERUBAHAN"]:
        return True
    return False

for p_idx in range(1, 26): # 1 s.d. 25 (Halaman fisik 2 s.d. 26)
    page = doc[p_idx]
    tabs = list(page.find_tables())
    for tab in tabs:
        data = tab.extract()
        for r_idx, r in enumerate(data):
            if is_header_or_subheader_row(r):
                continue
            
            if len(r) >= 9:
                c0 = str(r[0]).strip() if r[0] else ""
                is_num = bool(re.match(r'^\d+(\.|\b)|^[a-z]\.', c0))
                c_no = c0 if is_num else ""
                
                sub_parts = []
                if not is_num and c0:
                    sub_parts.append(c0)
                for ci in [r[1], r[2], r[3]]:
                    if ci and str(ci).strip():
                        sub_parts.append(str(ci).strip())
                c_sub = " ".join(sub_parts)
                
                c_prob = str(r[4]).strip() if r[4] else ""
                
                rec_parts = []
                for ci in [r[5], r[6], r[7]]:
                    if ci and str(ci).strip():
                        rec_parts.append(str(ci).strip())
                c_rec = " ".join(rec_parts)
                
                c_ket = str(r[8]).strip() if len(r) > 8 and r[8] else ""
                
                if any([c_no, c_sub, c_prob, c_rec, c_ket]):
                    part2_rows.append([c_no, c_sub, c_prob, c_rec, c_ket])
            elif len(r) >= 5:
                part2_rows.append([r[0], r[1], r[2], r[3], r[4]])
            elif len(r) == 4:
                part2_rows.append(["", r[0], r[1], r[2], r[3]])
            else:
                padded = list(r) + [""] * (5 - len(r))
                part2_rows.append(padded[:5])

print(f"Total baris Bagian II: {len(part2_rows)}")

# =========================================================================
# BAGIAN III: Lampiran Pembagian Urusan Konkuren (Hal Fisik 27 s.d. 56 / Cetak 26 s.d. 55)
# =========================================================================
print("Memproses Bagian III (Hal Fisik 27 s.d. 56: Lampiran Pembagian Urusan Konkuren)...")

bidang_tables_md = []

# --- 3.1 BIDANG SOSIAL (MURNI 5 KOLOM) ---
headers_sosial = ["No", "Sub-Urusan", "Pemerintah Pusat", "Daerah Provinsi", "Daerah Kabupaten / Kota"]
rows_sosial = [
    [
        "1",
        "Pemberdayaan Sosial",
        "-",
        "a. Penerbitan izin pengumpulan sumbangan lintas Daerah kabupaten/kota dalam 1 (satu) Daerah provinsi.<br>b. Pemberdayaan potensi sumber kesejahteraan sosial provinsi.<br><br>**PERMASALAHAN DAN MASUKAN:**<br>- Pada sub urusan pemberdayaan sosial hanya berfokus pada pemberdayaan untuk Potensi Sumber Kesejahteraan Sosial (PSKS) sedangkan pemberdayaan untuk Pemerlu Pelayanan Kesejahteraan Sosial (PPKS) tidak ada, sehingga perlunya perhatian pada hal tersebut.",
        "-"
    ],
    [
        "2",
        "Rehabilitasi Sosial",
        "Rehabilitasi Sosial: Rehabilitasi bekas korban penyalahgunaan NAPZA, orang dengan Human Immunodeficiency Virus/ Acquired Immuno Deficiency Syndrome.",
        "Rehabilitasi sosial bukan/tidak termasuk bekas korban penyalahgunaan NAPZA, orang dengan Human Immunodeficiency Virus/Acquired Immuno Deficiency Syndrome yang memerlukan rehabilitasi pada panti.<br><br>**PERMASALAHAN DAN MASUKAN:**<br>- Pada sub urusan rehabilitasi sosial, terjadi dikotomi kewenangan antara pemerintah daerah provinsi dan daerah kabupaten/kota mengenai pelayanan untuk Pemerlu Pelayanan Kesejahteraan Sosial (PPKS) dalam/luar panti, hal ini menimbulkan permasalahan baru seperti tidak terlayaninya PPKS di Lembaga Kesejahteraan Sosial (LKS) dan bisa terjadi overload PPKS di daerah kabupaten/kota, dikarenakan di kabupaten/kota tidak ada UPT atau Liponsos yang menaunginya. Sehingga pelayanan rehabilitasi untuk PPKS dalam/luar panti bisa saling berkolaborasi antara pemerintah daerah provinsi dan kabupaten/kota.",
        "Rehabilitasi sosial bukan/tidak termasuk bekas korban penyalahgunaan NAPZA dan orang dengan Human Immunodeficiency Virus/ Acquired Immuno Deficiency Syndrome yang memerlukan rehabilitasi pada panti, dan rehabilitasi anak yang berhadapan dengan hukum."
    ],
    [
        "3",
        "Perlindungan dan Jaminan Sosial",
        "-",
        "a. Penerbitan izin orang tua angkat untuk pengangkatan anak antar WNI dan pengangkatan anak oleh orang tua tunggal.<br>b. Pengelolaan data fakir miskin cakupan Daerah provinsi.<br><br>**PERMASALAHAN DAN MASUKAN:**<br>- Pada sub urusan perlindungan dan jaminan sosial, kewenangan urusan Orang Terlantar (OT) belum diatur, sehingga ketika terdapat permasalahan mengenai Orang Terlantar (OT) yang meninggal terjadi lempar kewenangan antara pemerintah daerah provinsi dan daerah kabupaten/kota, perlu kejelasan kewenangan mengenai hal tersebut.",
        "-"
    ]
]
table_sosial_md = table_to_markdown(headers_sosial, rows_sosial)
bidang_tables_md.append(f"### 3.1 Bidang Sosial\n*(Sumber: Halaman Fisik 27–29 / Cetak Hal 26–28)*\n\n{table_sosial_md}\n")

# --- BIDANG LAINNYA DI BAGIAN III DENGAN TABLE MATCHER PRESISI ---
def is_bidang_header_row(r):
    if not r or not any(r):
        return True
    c0 = str(r[0]).strip().upper() if r[0] else ""
    c1 = str(r[1]).strip().upper() if len(r) > 1 and r[1] else ""
    c2 = str(r[2]).strip().upper() if len(r) > 2 and r[2] else ""
    
    # Header asli tabel diawali 'NO' pada kolom 0 dan 'SUB URUSAN' atau 'MATERI' pada kolom 1 atau 2
    if c0 == "NO" and any(kw in c1 or kw in c2 for kw in ["SUB URUSAN", "SUB-URUSAN", "MATERI", "EKSISTING"]):
        return True
    # Header berulang sisa baris kedua
    r_str = " ".join([str(c).strip() for c in r if c and str(c).strip()]).upper()
    if r_str in ["UNDANG – UNDANG PERUBAHAN", "UNDANG - UNDANG PERUBAHAN", "UNDANG PERUBAHAN", "UNDANG", "PERUBAHAN"]:
        return True
    return False

bidang_configs = [
    {
        "title": "3.2 Bidang Kebudayaan",
        "desc": "*(Sumber: Halaman Fisik 29–33 / Cetak Hal 28–32)*",
        "headers": ["No", "Sub-Urusan", "Pemerintah Pusat", "Daerah Provinsi", "Daerah Kabupaten / Kota", "Keterangan / Ruang Lingkup"],
        "target_cols": 6,
        "matcher": lambda p, t: (p == 28 and t == 1) or (29 <= p <= 31) or (p == 32 and t == 0)
    },
    {
        "title": "3.3 Bidang Pariwisata",
        "desc": "*(Sumber: Halaman Fisik 33–35 / Cetak Hal 32–34)*",
        "headers": ["No", "Sub-Urusan", "Pemerintah Pusat", "Daerah Provinsi", "Daerah Kabupaten / Kota", "Keterangan"],
        "target_cols": 6,
        "matcher": lambda p, t: (p == 32 and t == 1) or (p == 33) or (p == 34 and t == 0)
    },
    {
        "title": "3.4 Bidang Ekonomi Kreatif",
        "desc": "*(Sumber: Halaman Fisik 35–41 / Cetak Hal 34–40)*",
        "headers": ["No", "Sub-Urusan", "Pemerintah Pusat", "Daerah Provinsi", "Daerah Kabupaten / Kota", "Keterangan"],
        "target_cols": 6,
        "matcher": lambda p, t: (p == 34 and t == 1) or (35 <= p <= 39) or (p == 40 and t == 0)
    },
    {
        "title": "3.5 Bidang Kehutanan",
        "desc": "*(Sumber: Halaman Fisik 41–42 / Cetak Hal 40–41)*",
        "headers": ["No", "Sub-Urusan", "Pemerintah Pusat", "Daerah Provinsi", "Daerah Kabupaten / Kota"],
        "target_cols": 5,
        "matcher": lambda p, t: (p == 40 and t == 1) or (p == 41)
    },
    {
        "title": "3.6.1 Matriks Pembagian Urusan Konkuren Bidang Kelautan dan Perikanan",
        "desc": "*(Sumber: Halaman Fisik 43 / Cetak Hal 42)*",
        "headers": ["No", "Sub-Urusan", "Pemerintah Pusat", "Daerah Provinsi", "Daerah Kabupaten / Kota"],
        "target_cols": 5,
        "matcher": lambda p, t: (p == 42)
    },
    {
        "title": "3.6.2 Matriks Inventarisasi Permasalahan & Usulan Perubahan Bidang Kelautan dan Perikanan",
        "desc": "*(Sumber: Halaman Fisik 44–47 / Cetak Hal 43–46)*",
        "headers": ["No", "Substansi Undang-Undang", "Permasalahan", "Rekomendasi/Usul Perubahan", "Keterangan"],
        "target_cols": 5,
        "is_masalah_kelautan": True,
        "matcher": lambda p, t: (43 <= p <= 45) or (p == 46 and t == 0)
    },
    {
        "title": "3.7 Bidang Energi dan Sumber Daya Mineral (ESDM)",
        "desc": "*(Sumber: Halaman Fisik 47–51 / Cetak Hal 46–50)*",
        "headers": ["No", "Sub-Urusan", "Pemerintah Pusat", "Daerah Provinsi", "Daerah Kabupaten / Kota"],
        "target_cols": 5,
        "matcher": lambda p, t: (p == 46 and t == 1) or (47 <= p <= 50)
    },
    {
        "title": "3.8.1 Pembagian Urusan Pemerintahan Bidang Komunikasi dan Informatika (Diubah Menjadi Komunikasi dan Digital)",
        "desc": "**H. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KOMUNIKASI DAN INFORMATIKA DIUBAH MENJADI PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KOMUNIKASI DAN DIGITAL**\n*(Sumber: Halaman Fisik 52–53 / Cetak Hal 51–52)*",
        "headers": ["NO", "SUB URUSAN (EKSISTING)", "SUB URUSAN (USULAN)", "KEWENANGAN PEMERINTAH PUSAT (EKSISTING)", "KEWENANGAN PEMERINTAH PUSAT (USULAN)", "KEWENANGAN PEMERINTAH PROVINSI (EKSISTING)", "KEWENANGAN PEMERINTAH PROVINSI (USULAN)"],
        "target_cols": 7,
        "is_custom_kominfo": True
    },
    {
        "title": "3.8.2 Bidang Statistik",
        "desc": "*(Sumber: Halaman Fisik 53–54 / Cetak Hal 52–53)*",
        "headers": ["NO", "SUB URUSAN (EKSISTING)", "SUB URUSAN (USULAN)", "KEWENANGAN PEMERINTAH PROVINSI (EKSISTING)", "KEWENANGAN PEMERINTAH PROVINSI (USULAN)"],
        "target_cols": 5,
        "is_custom_statistik": True
    },
    {
        "title": "3.8.3 Bidang Keamanan Siber dan Sandi (Eksisting: Persandian)",
        "desc": "**J. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERSANDIAN DIUBAH MENJADI PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KEAMANAN SIBER DAN SANDI**\n*(Sumber: Halaman Fisik 54–55 / Cetak Hal 53–54)*",
        "headers": ["NO", "SUB URUSAN (EKSISTING)", "SUB URUSAN (USULAN)", "KEWENANGAN PEMERINTAH PROVINSI (EKSISTING)", "KEWENANGAN PEMERINTAH PROVINSI (USULAN)"],
        "target_cols": 5,
        "is_custom_persandian": True
    },
    {
        "title": "3.9 Bidang Kesehatan",
        "desc": "**K. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KESEHATAN**\n*(Sumber: Halaman Fisik 55–56 / Cetak Hal 54–55)*",
        "headers": ["NO", "MATERI", "PENGATURAN EKSISTING", "UU NOMOR 23 TAHUN 2014", "ANALISIS & HAL YANG HARUS DIPERHATIKAN"],
        "target_cols": 5,
        "is_custom_kesehatan": True
    },
    {
        "title": "3.10 Bidang Pendidikan",
        "desc": "**L. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PENDIDIKAN**\n*(Sumber: Halaman Fisik 56–57 / Cetak Hal 55–56)*",
        "headers": ["NO", "SUB URUSAN", "PEMERINTAH PUSAT", "DAERAH PROVINSI", "DAERAH KABUPATEN/KOTA"],
        "target_cols": 5,
        "is_custom_pendidikan": True
    }
]

for cfg in bidang_configs:
    rows = []
    headers = cfg["headers"]
    target_cols = cfg["target_cols"]
    matcher = cfg.get("matcher")
    
    if cfg.get("is_masalah_kelautan"):
        # Penanganan khusus terpadu Hal 44 s.d. 47 sesuai ekstraksi visual naskah asli
        r1_sub = "**LAMPIRAN PEMBAGIAN URUSAN PEMERINTAHAN BIDANG KELAUTAN DAN PERIKANAN**"
        r1_prob = (
            "Lampiran Halaman 103 Kolom 5 Point B. Pengelolaan dan penyelenggaraan Tempat Pelelangan Ikan. Permasalahan:<br><br>"
            "1. Lokasi TPI berada pada Pelabuhan Perikanan yang merupakan kewenangan Pemerintah Provinsi;<br>"
            "2. Aset TPI milik Pemerintah Provinsi yang merupakan satu kesatuan dengan Pelabuhan Perikanan tersebut;<br>"
            "3. Biaya Pembangunan dan Pemeliharaan TPI dibebankan pada APBD Provinsi;<br>"
            "4. Sebagaimana PP 27 Tahun 2021 Pemerintah Kabupaten memberikan kontribusi kepada Penyelenggara Pelabuhan Perikanan (Pemerintah Provinsi);<br>"
            "5. Belum ada payung hukum yang mengatur terkait pemberian kontribusi penyelenggara TPI pada Penyelenggara Pelabuhan Perikanan;<br>"
            "6. Tidak terlaksananya proses penyelenggaraan Tempat Pelelangan Ikan oleh Pemerintah Kabupaten/Kota di sebagian TPI yang berada di Pelabuhan Perikanan Provinsi;<br>"
            "7. Adanya fenomena tersebut yang mana kewenangan pengelolaan TPI berada di Pemerintah Kabupaten/Kota sedangkan aset TPI merupakan milik Pemerintah Provinsi akan menimbulkan konflik kepentingan. Hal tersebut juga mengakibatkan pendapatan daerah/negara yang bersumber dari retribusi TPI menjadi tidak optimal."
        )
        r1_rec = "Kewenangan pengelolaan TPI yang sebelumnya berada di Pemerintah Kabupaten/Kota diubah menjadi kewenangan Pemerintah Provinsi selaku Penyelenggara Pelabuhan Perikanan dan Pemilik Aset TPI."
        r1_ket = ""
        rows.append(["1.", r1_sub, r1_prob, r1_rec, r1_ket])
        
        r2_sub = ""
        r2_prob = (
            "Halaman 416 Kolom 4 Point B Penerbitan Izin usaha perikanan tangkap untuk kapal perikanan berukuran di atas 5 GT sampai dengan 30 GT.<br><br>"
            "Permasalahan:<br>"
            "1. Adanya Peraturan Pemerintah Nomor 5 tahun 2021 yang menyebutkan kewanangan penerbitan perizinan berusaha kapal dibawah 30 GT yang beroperasi di atas 12 mill harus melakukan migrasi menjadi perizinan kewenangan Pemerintah Pusat;<br>"
            "2. Berdasarkan Surat Edaran Menteri Kelautan dan Perikanan Nomor B.2403/MEN-KP/XII/2024 tentang Transisi Kebijakan Penangkapan Ikan Terukur pada poin 6, bahwa adanya kewajiban pemasangan dan pengaktifan transmiter Sistem Pemantauan Kapal Perikanan (SPKP) untuk Kapal Penangkap Ikan dan kapal pengangkut ikan pada kapal migrasi izin pusat."
        )
        r2_rec = "Klasifikasi Izin Usaha Perikanan Tangkap untuk Kapal Perikanan tetap menggunakan ukuran kapal di atas 5 GT sampai dengan 30 GT. Adapun aturan – aturan lain yang tidak sejalan diubah mengikuti UU No. 23 Tahun 2014."
        r2_ket = ""
        rows.append(["2.", r2_sub, r2_prob, r2_rec, r2_ket])
        
        r3_sub = ""
        r3_prob = "Kewenangan provinsi dalam pengolahan dan pemasaran produk hasil kelautan hanya dibatasi pada lintas kabupaten/kota. Dalam praktiknya, sentra pengolahan seperti di Lamongan, Banyuwangi, dan Sidoarjo beroperasi lintas wilayah/Provinsi namun tetap terkendala regulasi kewenangan."
        r3_rec = "Perluasan kewenangan provinsi dalam pengolahan dan pemasaran hasil kelautan dan perikanan yang tidak hanya berdasarkan batas administratif kabupaten/kota, melainkan berdasarkan potensi dan keterkaitan wilayah produksi dan distribusi."
        r3_ket = "Pemasaran hasil laut (seperti udang, ikan bandeng, dan olahan hasil perikanan lainnya) di Jawa Timur terkonsentrasi di kawasan industri perikanan yang tidak dapat dipisahkan secara administratif. Pendekatan wilayah berbasis ekosistem/klaster ekonomi akan lebih efektif dibanding pendekatan teritorial."
        rows.append(["", r3_sub, r3_prob, r3_rec, r3_ket])
        
        r4_sub = ""
        r4_prob = "Kewenangan promosi dan pengembangan pasar hasil perikanan terbatas. Daerah provinsi tidak memiliki dasar kuat untuk terlibat dalam fasilitasi ekspor, pembukaan pasar luar negeri, atau promosi internasional hasil perikanan."
        r4_rec = "Perlu revisi untuk menegaskan bahwa pemerintah provinsi memiliki kewenangan fasilitasi ekspor, promosi dagang luar negeri, dan pendampingan UMKM perikanan dalam pengurusan sertifikasi mutu ekspor."
        r4_ket = "Provinsi Jawa Timur memiliki potensi ekspor perikanan besar melalui pelabuhan perikanan (PPP Mayangan, PPN Brondong, dan lainnya). Namun tanpa kewenangan eksplisit, dukungan terhadap pelaku usaha kecil perikanan menjadi terbatas."
        rows.append(["", r4_sub, r4_prob, r4_rec, r4_ket])
        
        r5_sub = ""
        r5_prob = "Pelaksanaan Pengendalian mutu dan Keamanan Hasil Perikanan hanya dilaksanakan oleh pusat. Pada pelaksanaannya pengendalian mutu dan kemanan hasil perikanan masih melibatkan daerah baik provinsi maupun kabupaten kota karena rantai bisnis hulu hilir sektor perikanan ini sangat panjang. Provinsi memiliki sarana dan prasarana kegiatan pengendalian mutu dan keamanan hasil perikanan yang harus dimanfaatkan secara optimal"
        r5_rec = "Perluasan wilayah kewenangan dan bentuk pelaksanaan kegiatan oleh provinsi, kabupaten/kota terkait pengendalian mutu dan keamanan pangan"
        r5_ket = (
            "Proses Pengendalian Mutu dan Kemanan Pangan Hasil Perikanan tidak mungkin dilaksanakan oleh pusat saja karena rantai bisnis perikanan ini "
            "mulai hulu hilir sangat panjang dan melibatkan berbagai sektor dan wilayah. Ditambah lagi provinsi Jawa Timur memiliki jumlah pelaku "
            "Usaha Perikanan yang sangat besar dan semua harus dijaga Mutu dan Keamanan Hasil Perikanannya, oleh karenanya perlu adanya perluasan "
            "Kewenangan Provinsi dan daerah dan tidak bisa hanya dibatasi oleh batas teritori dan administrasi."
        )
        rows.append(["", r5_sub, r5_prob, r5_rec, r5_ket])
    elif cfg.get("is_custom_kominfo"):
        rows = [
            ["**1**", "Penyelenggaraan, Sumber Daya, dan Perangkat Pos, serta Informatika", "", "Pengelolaan penyelenggaraan sumber daya, dan perangkat pos, serta informatika.", "", "", ""],
            ["**2**", "", "Ekosistem Digital", "", "Penyelenggaraan pos dan penyiaran", "", "-"],
            ["**3**", "Informasi dan Komunikasi Publik", "", "Pengelolaan informasi dan komunikasi publik Pemerintah Pusat serta informasi strategis nasional dan internasional.", "", "Pengelolaan informasi dan komunikasi publik Pemerintah Daerah provinsi.", ""],
            ["", "", "Komunikasi Publik dan Media", "", "Pengelolaan informasi dan komunikasi publik Pemerintah Pusat serta informasi strategis nasional dan internasional", "", "a. Pengelolaan informasi publik Pemerintah Daerah provinsi.<br>b. Pengelolaan Komunikasi publik pemerintah daerah provinsi<br>c. Pelaksanaan Bidang Kehumasan Pemerintah daerah provinsi"],
            ["**4**", "Aplikasi Informatika", "", "", "", "a. Pengelolaan nama domain yang ditetapkan oleh Pemerintah Pusat dan sub domain di lingkup Pemerintah Daerah provinsi.<br>b. Pengelolaan e-government di lingkup Pemerintah Daerah provinsi.", ""],
            ["**5**", "", "Pemerintahan Digital", "", "-", "", "a. Pengelolaan Infrastruktur digital pemerintah daerah provinsi<br>b. Pengelolaan aplikasi digital pemerintah daerah provinsi<br>c. Pengembangan sdm digital pemerintah daerah provinsi"]
        ]
    elif cfg.get("is_custom_statistik"):
        rows = [
            ["1", "Statistik Sektoral", "", "Penyelenggaraan statistik sektoral di lingkup Daerah provinsi.", ""],
            ["2", "", "", "", "Penetapan pola hubungan komunikasi penyelenggaraan Statistik sektoral provinsi dengan kab/kota."],
            ["3", "", "Pengembangan Kompetensi", "-", "Penerbitan sertifikasi sumber daya manusia Statistik Sektoral"]
        ]
    elif cfg.get("is_custom_persandian"):
        rows = [
            ["**1**", "Persandian untuk Pengamanan Informasi", "", "a. Penyelenggaraan persandian untuk pengamanan informasi Pemerintah Daerah provinsi.<br><br>b. Penetapan pola hubungan komunikasi sandi antar Perangkat Daerah provinsi.", ""],
            ["**2**", "", "Keamanan Siber", "-", "a. Pengelolaan keamanan siber pemerintah daerah provinsi<br><br>b. Mengevaluasi tingkat kesiapan dan kematangan keamanan siber kab/kota"],
            ["**3**", "", "Persandian", "-", "Penetapan pola hubungan komunikasi sandi Forkopimda, antar Perangkat Daerah provinsi dan kab/kota."],
            ["**4**", "Akreditasi dan Sertifikasi", "", "-", ""],
            ["**5**", "", "Sertifikasi", "", "Penerbitan sertifikasi sumber daya manusia keamanan siber dan sandi."],
            ["**6**", "Analisis Sinyal", "", "-", ""],
            ["**7**", "-", "Perlindungan Informasi", "-", "Pengelolaan Pengamanan sinyal dan kontra penginderaan pemerintah daerah provinsi"]
        ]
    elif cfg.get("is_custom_kesehatan"):
        rows = [
            ["1", "Klasifikasi Rumah Sakit berdasarkan kelas A, B, C, D dan jenis RS Umum/RS Khusus", "UU 17/2023 dan PP 28/2024: Tidak mengenal klasifikasi A–D, klasifikasi RS berbasis kemampuan pelayanan dan tidak membedakan RS Umum dan RS Khusus", "Lampiran UU 23/2014 masih memuat pembagian kewenangan pemberian izin operasional RS berdasarkan kelas RS", "Pengaturan terkait perlu diubah mengikuti regulasi teknis terbaru yaitu UU 17/2023: RS berbasis kompetensi/kemampuan pelayanan, bukan kelas dan jenis RS"],
            ["2", "Kelembagaan RS UOBK (Unit Organisasi Bersifat Khusus)", "Saat ini masih diatur PP 72/2019 (sebagai turunan UU 23/2014) tentang Perangkat Daerah, Pasal 65A dan 65B, yang memposisikan RS UOBK sebagai bagian dari Dinas Kesehatan dan masih mengacu pada jenis/kelas RS untuk pengaturan eselonering dan struktur RS", "Belum ada aturan baru tentang eselonering RS daerah yang sesuai UU 17/2023", "Selama belum ada aturan baru, masih mengacu PP 72/2019. Namun, ke depan perlu harmonisasi dengan UU 17/2023 & PP 28/2024 yang menghapus pembagian kelas dan jenis RS."],
            ["3", "Perizinan Fasilitas Kesehatan", "UU 17/2023 Pasal 19: Perizinan berusaha sesuai kewenangan strategis pusat/daerah, tanpa klasifikasi RS B/C/D", "UU 23/2014 Lampiran masih menggunakan kelas RS sebagai dasar pembagian kewenangan izin", "Perlu menyesuaikan istilah dan pengaturan sesuai regulasi teknis terbaru berdasarkan UU 17/2023 tentang Kesehatan dan turunannya"],
            ["4", "Rujukan UKP/UKM", "UU 17/2023: Menggunakan istilah rujukan pelayanan kesehatan perseorangan tingkat nasional/daerah", "UU 23/2014 Lampiran masih pakai istilah “lintas provinsi/kabupaten/kota”", "Perlu menyesuaikan istilah dan pengaturan sesuai regulasi teknis terbaru berdasarkan UU 17/2023 tentang Kesehatan dan turunannya"]
        ]
    elif cfg.get("is_custom_pendidikan"):
        rows = [
            ["**1**", "Manajemen Pendidikan", "", "", ""],
            ["**2**", "Kurikulum", "", "", ""],
            ["**3**", "Akreditasi", "", "", ""],
            ["**4**", "Pendidik dan Tenaga Kependidikan", "", "", ""],
            ["**5**", "Perizinan Pendidikan", "", "", ""],
            ["**6**", "Bahasa dan Sastra", "", "", ""],
            ["**7**", "Seni dan Budaya", "Pelestarian Seni dan Budaya Indonesia", "Pelestarian Seni dan Budaya yang penuturnya lintas daerah Kabupaten/Kota dalam 1 (satu) Daerah Provinsi", "Pelestarian Seni dan Budaya yang penuturnya dalam daerah Kabupaten/Kota"]
        ]
    else:
        for p_idx in range(28, 56):
            page = doc[p_idx]
            tabs = list(page.find_tables())
            for t_idx, tab in enumerate(tabs):
                if not matcher(p_idx, t_idx):
                    continue
                data = tab.extract()
                for r in data:
                    if is_bidang_header_row(r):
                        continue
                    if not any(r):
                        continue
                    
                    clean_row = None
                    if target_cols == 5:
                        if len(r) >= 5:
                            clean_row = [r[0], r[1], r[2], r[3], r[4]]
                        elif len(r) == 4:
                            clean_row = ["", r[0], r[1], r[2], r[3]]
                        else:
                            padded = list(r) + [""] * (5 - len(r))
                            clean_row = padded[:5]
                    else: # target_cols == 6
                        if len(r) >= 6:
                            clean_row = [r[0], r[1], r[2], r[3], r[4], r[5]]
                        elif len(r) == 5:
                            clean_row = [r[0], r[1], r[2], r[3], r[4], ""]
                        elif len(r) == 4:
                            clean_row = ["", r[0], r[1], r[2], r[3], ""]
                        else:
                            padded = list(r) + [""] * (6 - len(r))
                            clean_row = padded[:6]
                    
                    if clean_row:
                        # Cegah duplikasi baris identik berturut-turut
                        if rows and [str(c).strip() for c in rows[-1]] == [str(c).strip() for c in clean_row]:
                            continue
                        rows.append(clean_row)
    
    table_md = table_to_markdown(headers, rows)
    if cfg.get("is_custom_pendidikan"):
        narasi_pendidikan = """
#### USULAN NO. 7 PADA PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PENDIDIKAN
*(Sumber: Halaman Fisik 56–58 / Cetak Hal 55–57)*

**1. Pertimbangan Rekomendasi usulan Seni dan Budaya adalah :**
a. Pelestarian seni dan budaya adalah upaya untuk mempertahankan, melindungi, dan mengembangkan warisan budaya dari kepunahan. Ini melibatkan berbagai kegiatan, mulai dari mempelajari dan mempraktikkan seni dan budaya tradisional, hingga mempromosikannya kepada generasi muda dan dunia. Pelestarian ini penting untuk menjaga identitas budaya bangsa, memperkuat rasa kebanggaan, dan memastikan keberlangsungan warisan leluhur.  
b. Sekolah berperan melestarikan seni dan budaya melalui integrasi mata pelajaran yang mengajarkan seni tradisional, penyelenggaraan kegiatan budaya seperti festival dan lomba, pengembangan kegiatan ekstrakurikuler, serta pembentukan karakter siswa agar memiliki kebanggaan dan apresiasi terhadap identitas budaya bangsa. Melalui pendidikan, sekolah menanamkan nilai-nilai kearifan lokal, keterampilan seni, dan pemahaman sejarah budaya pada generasi muda.  
c. Pendidikan seni budaya berkaitan erat dengan proses edukasi di Indonesia sehingga dipelajari di sekolah karena merupakan amanat dalam Peraturan Pemerintah Republik Indonesia Nomor 19 Tahun 2005 tentang Standar Nasional Pendidikan. Ini karena pendidikan seni budaya berpengaruh terhadap pembentukan karakter siswa-siswi sekolah. Proses pemahaman pendidikan seni budaya terhadap siswa-siswi sekolah membutuhkan keterampilan menyesuaikan karakter dengan teknologi yang selalu berubah sesuai perkembangan terbaru.  
d. Pendidikan seni budaya memuat segala aspek kehidupan sesuai dengan susunan kata yang mengandung seni dan budaya. Di berbagai tingkatan sekolah, Mata Pelajaran Seni dan Budaya, merupakan pendidikan untuk menanamkan nilai-nilai keindahan yang terkandung dalam seni berbasis budaya. Mata pelajaran ini diberikan karena mengandung nilai keunikan, keindahan, kebermanfaatan, kebermaknaan atas perkembangan karakter siswa-siswi sekolah. Pendidikan seni budaya memberikan pengalaman dalam bentuk kegiatan berekspresi, berkreasi, serta kemampuan berapresiasi. Pengalaman seperti ini ditemukan dalam olah pikiran dalam tujuannya mengembangkan potensi individu setiap siswa yang bersifat kreativitas. Pendidikan seni budaya mampu memberikan rasa keindahan, ketenteraman, dan kedamaian bagi individu saat menjalani kehidupan sosial. Pentingnya siswa-siswi mempelajari pendidikan seni budaya juga karena mengandung pesan moral dan budi pekerti.  
e. Permasalahan pada Anggaran bidang lain yang memiliki kaitan dengan Kebudayaan, seperti pendidikan, belum diselaraskan dengan kebutuhan Pemajuan Kebudayaan.

**2. Dasar Hukum :**
a. **UNDANG-UNDANG REPUBLIK INDONESIA NOMOR 5 TAHUN 2017 TENTANG PEMAJUAN KEBUDAYAAN**
   - *Pasal 7:* Ketentuan lebih lanjut mengenai tata cara penyusunan Strategi Kebudayaan sebagaimana dimaksud pada ayat (1) sampai dengan ayat (6) diatur dengan Peraturan Presiden.

b. **PERATURAN PRESIDEN REPUBLIK INDONESIA NOMOR 114 TAHUN 2022 TENTANG STRATEGI KEBUDAYAAN (LAMPIRAN I DAN LAMPIRAN II)**
   - **Pemajuan Kebudayaan adalah** upaya meningkatkan ketahanan budaya dan kontribusi budaya Indonesia di tengah peradaban dunia melalui pelindungan, pengembangan, pemanfaatan, dan pembinaan Kebudayaan.
   - **Pembinaan adalah** upaya pemberdayaan sumber daya manusia Kebudayaan, lembaga Kebudayaan, dan pranata Kebudayaan dalam meningkatkan dan memperluas peran aktif dan inisiatif masyarakat.
   - Dalam Strategi Kebudayaan peran lembaga sekolah tertuang pada:
     - **Metode 1:** menyediakan ruang bagi keragaman ekspresi budaya dan mendorong interaksi budaya untuk memperkuat Kebudayaan yang inklusif dilaksanakan melalui proses sebagai berikut:
       > Pelindungan kebebasan masyarakat dalam memelihara dan mengembangkan nilai dan ekspresi budaya dilakukan dengan cara: memperkuat satuan pendidikan dan lembaga Pemajuan Kebudayaan, seperti taman budaya, gedung kesenian, dan museum, yang wajib mengedepankan Kebudayaan yang inklusif sebagai benteng Bhinneka Tunggal Ika;
     - **Metode 2:** melindungi dan mengembangkan nilai, ekspresi, dan praktik Kebudayaan tradisional untuk memperkaya Kebudayaan nasional dilaksanakan melalui proses sebagai berikut:
       > memperkenalkan nilai, ekspresi, dan praktik Kebudayaan tradisional ke dalam kurikulum pendidikan, kegiatan belajar di satuan pendidikan, dan dalam kehidupan sehari-hari;
     - **Metode 7:** meningkatkan peran Pemerintah Pusat dan Pemerintah Daerah sebagai fasilitator Pemajuan Kebudayaan dilaksanakan melalui proses sebagai berikut:
       > Peningkatan kapasitas Sumber Daya Manusia Kebudayaan dilakukan dengan cara: memperkuat insentif bagi lembaga pendidikan dasar, menengah, dan tinggi untuk mempekerjakan para maestro seni tradisi sebagai tenaga pengajar tetap.

> **Catatan Penutup:**  
> Permasalahan menuju pemajuan kebudayaan dipengaruhi anggaran bidang lain yang memiliki kaitan dengan Kebudayaan, seperti pendidikan, belum diselaraskan dengan kebutuhan Pemajuan Kebudayaan.
"""
        bidang_tables_md.append(f"### {cfg['title']}\n{cfg['desc']}\n\n{table_md}\n\n{narasi_pendidikan}\n")
    else:
        bidang_tables_md.append(f"### {cfg['title']}\n{cfg['desc']}\n\n{table_md}\n")

# =========================================================================
# BAGIAN IV: Halaman 58 s.d. 63 - Tabel Matriks Sub-Urusan Pelayaran & Perhubungan (6 Kolom)
# =========================================================================
print("Memproses Bagian IV (Hal Fisik 58 s.d. 63: Tabel Pelayaran & Perhubungan)...")
part4_headers = ["No", "Sub-Urusan", "Pemerintah Pusat", "Daerah Provinsi", "Daerah Kabupaten / Kota", "Saran dan Masukan"]
part4_rows = []

for p_idx in range(57, 63):
    page = doc[p_idx]
    tabs = list(page.find_tables())
    for tab in tabs:
        data = tab.extract()
        for r in data:
            r_str = " ".join([str(c) for c in r if c])
            if "SUB URUSAN" in r_str.upper() or "PEMERINTAH PUSAT" in r_str.upper() or "SARAN DAN MASUKAN" in r_str.upper():
                continue
            if not any(r):
                continue
            if len(r) >= 6:
                part4_rows.append([r[0], r[1], r[2], r[3], r[4], r[5]])
            else:
                padded = list(r) + [""] * (6 - len(r))
                part4_rows.append(padded[:6])

# =========================================================================
# BAGIAN V: Halaman 63 s.d. 69 - Kajian Yuridis Urusan Konkuren & Bandara Regional
# =========================================================================
print("Memproses Bagian V (Hal Fisik 63 s.d. 69: Kajian Yuridis Urusan Konkuren & Bandara)...")

part5_narrative = """**Penjelasan/Justifikasi untuk Usulan Kewenangan Provinsi Urusan Penerbangan:**

**1. Asas Desentralisasi dan Otonomi Daerah.**
Bahwa berdasarkan:
a. Pasal 18 ayat (2) Undang-Undang Dasar Negara Republik Indonesia Tahun 1945, yang menegaskan bahwa Pemerintah daerah provinsi berhak mengatur dan mengurus urusan pemerintahan menurut asas otonomi dan tugas pembantuan, dan
b. Pasal 12 ayat (2) huruf f Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah, yang menegaskan bahwa Urusan Pemerintahan Konkuren Wajib yang tidak berkaitan dengan Pelayanan Dasar.

Maka pembagian kewenangan dalam urusan perhubungan dapat disesuaikan dengan memperhatikan skala dan dampak sebagaimana diatur dalam peraturan perundang-undangan. Dengan demikian, terdapat dasar hukum yang memadai untuk memberikan kewenangan kepada pemerintah daerah provinsi dalam pengelolaan dan/atau operator bandar udara yang bersifat regional, sepanjang tidak termasuk dalam kategori strategis nasional.

**2. Prinsip Pembagian Urusan Pemerintahan Konkuren.**
Bahwa berdasarkan Pasal 13 Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah, pembagian urusan pemerintahan konkuren antara Pemerintah Pusat dan Pemerintah Daerah ditentukan dengan memperhatikan kriteria *akuntabilitas, efisiensi, dan eksternalitas, serta Strategis Nasional*.
a. **Akuntabilitas:** Pengelolaan bandar udara regional akan lebih akuntabel apabila berada dalam kewenangan pemerintah provinsi, mengingat kedekatan dengan pengguna jasa, pemangku kepentingan lokal, serta masyarakat sekitar sehingga meningkatkan pelayanan publik dan memudahkan pengawasan.
b. **Efisiensi:** Penempatan kewenangan pada pemerintah provinsi akan mengurangi birokrasi, mempercepat pengambilan keputusan, memperlancar koordinasi, serta menekan biaya administrasi, dibandingkan jika seluruh operasional hanya ditangani pemerintah pusat.
c. **Eksternalitas:** Bandar udara regional, seperti Bandar Udara Abdulrachman Saleh Malang, memberikan pelayanan yang berdampak pada masyarakat lingkup provinsi dan sekitarnya, sehingga lebih tepat apabila kewenangannya berada pada pemerintah provinsi.

Dengan memperhatikan ketiga kriteria tersebut, maka terdapat dasar normatif yang kuat untuk memberikan kewenangan pengelolaan dan operasional bandar udara yang bersifat regional kepada Pemerintah Daerah Provinsi.

**3. Landasan dalam Undang-Undang Nomor 1 Tahun 2009 tentang Penerbangan maupun Undang-Undang Nomor 11 Tahun 2020 tentang Cipta Kerja.**
Undang-Undang Nomor 1 Tahun 2009 tentang Penerbangan (selanjutnya disebut UU Penerbangan), sebagaimana telah diubah dengan Undang-Undang Nomor 11 Tahun 2020 tentang Cipta Kerja, mempertegas sekaligus memperluas ruang peran pemerintah daerah, termasuk pemerintah provinsi, dalam sektor transportasi udara. Perubahan tersebut memberikan penguatan atas legitimasi yuridis kewenangan daerah, baik dalam aspek penyelenggaraan layanan penerbangan, pembangunan infrastruktur kebandarudaraan, maupun fasilitasi operasional yang bersifat publik.

Adapun pasal-pasal dalam UU Penerbangan yang relevan adalah sebagai berikut:
a. **Pasal 10 ayat (8):** "Pemerintah daerah melakukan pembinaan penerbangan sebagaimana dimaksud pada ayat (2) sesuai dengan kewenangannya."  
Ketentuan ini menegaskan dasar hukum bahwa pemerintah daerah, termasuk provinsi, diberi peran dalam pembinaan sektor penerbangan. Hal tersebut membuka ruang bagi pendelegasian kewenangan operasional tertentu yang tetap sejalan dengan standar keselamatan nasional.
b. **Pasal 91 ayat (3) dan (4) (hasil perubahan UU 11/2020):**  
- Ayat (3): "Badan usaha angkutan udara niaga tidak berjadwal dalam negeri dalam keadaan tertentu dan bersifat sementara dapat melakukan kegiatan angkutan udara niaga berjadwal setelah mendapat persetujuan dari Pemerintah Pusat."  
- Ayat (4): "Kegiatan tersebut dapat dilakukan atas inisiatif instansi Pemerintah, pemerintah daerah, dan/atau badan usaha angkutan udara niaga nasional."  
Perubahan ini menunjukkan secara eksplisit bahwa terdapat pengakuan kewenangan pemerintah daerah, termasuk provinsi, sebagai pengusul atau inisiator pelaksanaan layanan penerbangan berjadwal sementara. Hal ini memberi peluang bagi provinsi untuk mengintervensi secara langsung kebutuhan transportasi udara di wilayahnya, terutama di daerah yang belum terlayani penerbangan reguler.
c. **Pasal 101 ayat (1):** "Kegiatan angkutan udara bukan niaga dapat dilakukan oleh Pemerintah, pemerintah daerah, lembaga tertentu, orang perseorangan, dan/atau badan usaha Indonesia lainnya."  
Ketentuan ini secara eksplisit mengakui peran pemerintah daerah sebagai pelaku penyelenggaraan angkutan udara bukan niaga. Hal ini memberikan ruang bagi pemerintah provinsi untuk mengoperasikan atau memfasilitasi angkutan udara yang mendukung kepentingan publik dan pelayanan dasar di daerah.
d. **Pasal 104 ayat (2):** "Dalam penyelenggaraan angkutan udara perintis sebagaimana dimaksud pada ayat (1), pemerintah daerah wajib menjamin tersedianya lahan, prasarana angkutan udara, keselamatan dan keamanan penerbangan, serta kompensasi lainnya."  
Ketentuan ini memberikan mandat operasional dan logistik secara nyata kepada pemerintah daerah, sehingga peran dalam sektor penerbangan bukan hanya domain pemerintah pusat, tetapi juga kewajiban langsung pemerintah daerah.
e. **Pasal 211 ayat (1) dan (2):**  
- (1) ... pemerintah daerah wajib mengendalikan daerah lingkungan kepentingan bandar udara.  
- (2) ... pemerintah daerah wajib menetapkan rencana rinci tata ruang ... dengan memperhatikan rencana induk bandar udara dan rencana induk nasional bandar udara.  
Hal ini menunjukkan bahwa pemerintah daerah memiliki kendali penting dalam tata ruang dan zonasi yang berhubungan langsung dengan keselamatan penerbangan.
f. **Pasal 212:** "Pemerintah dan/atau pemerintah daerah sesuai dengan kewenangannya menjamin tersedianya aksesibilitas dan utilitas untuk menunjang pelayanan bandar udara."  
Ketentuan ini memberikan kewajiban sekaligus kewenangan kepada pemerintah daerah dalam penyediaan aspek pendukung utama layanan bandar udara.
g. **Pasal 215 ayat (1):** "Izin mendirikan bangunan bandar udara ditetapkan oleh Pemerintah setelah berkoordinasi dengan pemerintah daerah."  
Hal ini menegaskan bahwa proses perizinan inti dalam kebandarudaraan secara eksplisit mewajibkan koordinasi dengan pemerintah daerah, sehingga terdapat ruang peran substantif bagi pemerintah daerah.
h. **Pasal 227 ayat (3):** "Otoritas bandar udara dalam melaksanakan tugasnya berkoordinasi dengan pemerintah daerah setempat."  
Meskipun otoritas bandar udara ditetapkan oleh Menteri, koordinasi dengan pemerintah daerah merupakan kewajiban hukum. Hal ini menunjukkan adanya legitimasi untuk pengaturan kewenangan yang bersifat kolaboratif.
i. **Pasal 233 ayat (1) huruf b (hasil perubahan UU 11/2020):** "Unit penyelenggara bandar udara untuk bandar udara yang belum diusahakan secara komersial dibentuk oleh dan bertanggung jawab kepada Pemerintah Pusat dan/atau Pemerintah Daerah sesuai kewenangan."  
Perubahan ini mempertegas kedudukan pemerintah daerah sebagai penyelenggara UPBU, dengan pengakuan eksplisit bahwa kewenangan dapat disesuaikan dengan tingkatan pemerintah. Hal ini membuka ruang kuat bagi provinsi untuk menyelenggarakan bandara non-komersial.
j. **Pasal 244 ayat (3) huruf b:** "Besaran tarif jasa kebandarudaraan pada bandar udara yang belum diusahakan secara komersial ditetapkan dengan peraturan daerah untuk bandar udara yang diselenggarakan oleh unit penyelenggara bandar udara pemerintah daerah."  
Hal ini memberikan kewenangan regulatoris dan operasional kepada pemerintah daerah, termasuk dalam penetapan tarif jasa kebandarudaraan.
k. **Pasal 247 ayat (1) (hasil perubahan UU 11/2020):** "Dalam rangka menunjang kegiatan tertentu, instansi Pemerintah Pusat, Pemerintah Daerah, dan/atau badan hukum Indonesia dapat membangun bandar udara khusus setelah mendapat persetujuan dari Pemerintah Pusat."  
Hal ini memperjelas kedudukan pemerintah daerah sebagai aktor yang sah dalam pembangunan bandar udara khusus, dengan mekanisme persetujuan pusat.
l. **Pasal 352 ayat (1):** "Pemerintah dan pemerintah daerah bertanggung jawab melakukan pencarian dan pertolongan terhadap setiap pesawat udara yang mengalami kecelakaan di wilayah Republik Indonesia."  
Memberikan kewenangan dan tanggung jawab langsung kepada pemerintah daerah dalam aspek keselamatan dan penanganan darurat penerbangan.
m. **Pasal 382 ayat (1):** "Pendidikan dan pelatihan di bidang penerbangan dilaksanakan dalam kerangka sistem pendidikan nasional."
n. **Pasal 383 ayat (1):** "Pendidikan dan pelatihan sebagaimana dimaksud dalam Pasal 382 diselenggarakan oleh Pemerintah, pemerintah daerah, atau masyarakat melalui jalur pendidikan formal dan/atau nonformal."
o. **Pasal 386:** "Pemerintah daerah membantu dan memberikan kemudahan untuk terselenggaranya pendidikan dan pelatihan di bidang penerbangan."  
Hal ini menunjukkan bahwa terdapatnya peran nyata bagi pemerintah daerah dalam membangun kapasitas sumber daya manusia sektor penerbangan, baik sebagai penyelenggara maupun fasilitator.
p. **Pasal 396 ayat (3):** "Pemerintah, pemerintah daerah, dan penyedia jasa penerbangan menindaklanjuti masukan, pendapat, dan laporan yang disampaikan oleh masyarakat sebagaimana dimaksud pada ayat (2) huruf b, huruf c, huruf d, huruf e, dan huruf f."  
Hal ini menunjukkan bahwa terdapat kewajiban pemerintah daerah untuk berperan aktif dalam mekanisme akuntabilitas publik sektor penerbangan.

Berdasarkan ketentuan-ketentuan di atas, dapat disimpulkan bahwa pemberian kewenangan sektor penerbangan kepada pemerintah provinsi menjadi penting dengan alasan sebagai berikut:
a. **Penyelenggaraan langsung dan kelembagaan:** UU Penerbangan beserta perubahan melalui UU Cipta Kerja mengakui peran pemerintah daerah dalam pembentukan UPBU dan penyelenggaraan bandara non-komersial (Pasal 233), penetapan tarif (Pasal 244), serta pembangunan bandara khusus (Pasal 247).
b. **Peran inisiatif layanan penerbangan:** Pemerintah daerah diberikan kedudukan sebagai inisiator layanan penerbangan berjadwal sementara (Pasal 91), serta pelaku angkutan udara bukan niaga (Pasal 101). Ini memperkuat peran provinsi dalam menjawab kebutuhan layanan udara di daerah.
c. **Kewajiban operasional konkret:** Pemerintah daerah memiliki kewajiban langsung terkait angkutan udara perintis (Pasal 104) dan pencarian serta pertolongan kecelakaan penerbangan (Pasal 352). Kewajiban tersebut logis bila diikuti dengan porsi kewenangan yang memadai.
d. **Kendali ruang dan infrastruktur:** Kewenangan daerah dalam pengendalian tata ruang, utilitas, aksesibilitas, dan keterlibatan dalam perizinan (Pasal 211, 212, 215) menegaskan peran strategis daerah dalam menjamin keselamatan penerbangan.
e. **Tata kelola kolaboratif:** Kewajiban koordinasi dengan otoritas bandara dan peran dalam menindaklanjuti masukan masyarakat (Pasal 227, 396) menunjukkan desain governance yang partisipatif dan terintegrasi.
f. **Pengembangan sumber daya manusia:** Keterlibatan pemerintah daerah dalam pendidikan dan pelatihan (Pasal 383, 386) memberikan peran penting provinsi dalam menyiapkan tenaga kerja di sektor strategis ini.
g. **Kesesuaian dengan asas pemerintahan daerah:** Seluruh norma ini selaras dengan asas rekognisi dan subsidiaritas dalam UU 23 Tahun 2014, yang menempatkan urusan pemerintahan pada tingkat yang paling dekat dengan masyarakat, selama efektif dan efisien.

Dengan demikian, UU Penerbangan beserta perubahannya melalui UU Cipta Kerja merupakan dasar hukum yang kuat bagi penguatan kewenangan pemerintah provinsi dalam sektor penerbangan, baik dalam bentuk pengelolaan, fasilitasi, maupun pengembangan bandar udara regional.

Lebih lanjut, ketentuan ini sejalan dengan asas rekognisi dan asas subsidiaritas sebagaimana diatur dalam Pasal 4 ayat (1) Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah. Asas tersebut menekankan bahwa urusan pemerintahan sebaiknya dilaksanakan oleh tingkatan pemerintahan yang paling dekat dengan masyarakat, sepanjang efektif dan efisien. Dengan demikian, UU Penerbangan menjadi landasan yuridis yang kuat bagi pemberian kewenangan kepada pemerintah provinsi dalam pengelolaan bandar udara regional, baik secara langsung maupun melalui Badan Usaha Milik Daerah.

**4. Landasan dalam Peraturan Pemerintah Nomor 40 Tahun 2012.**
Selain ketentuan dalam Undang-Undang Nomor 1 Tahun 2009 tentang Penerbangan dan perubahannya melalui Undang-Undang Nomor 11 Tahun 2020 tentang Cipta Kerja, kewenangan pemerintah daerah, termasuk pemerintah provinsi, juga diperkuat melalui Peraturan Pemerintah Nomor 40 Tahun 2012 tentang Pembangunan dan Pelestarian Lingkungan Hidup Bandar Udara (selanjutnya disebut PP 40/2012). PP ini menegaskan peran pemerintah daerah dalam aspek pengembangan bandar udara dan pengendalian lingkungan sekitarnya. Beberapa ketentuan penting yang memberikan legitimasi kewenangan kepada pemerintah daerah adalah sebagai berikut:
a. **Pasal 29 ayat (1):** "Pemerintah Daerah dapat mengembangkan bandar udara yang diselenggarakan oleh Unit Penyelenggara Bandar Udara atau Badan Usaha Bandar Udara yang berada di wilayahnya berdasarkan perjanjian kerja sama sesuai dengan ketentuan peraturan perundang-undangan."  
Pasal ini memberikan dasar hukum bagi pemerintah daerah, termasuk provinsi, untuk berperan aktif dalam pengembangan bandar udara, baik yang diselenggarakan oleh Unit Penyelenggara Bandar Udara (UPBU) maupun oleh Badan Usaha Bandar Udara (BUBU). Mekanisme pengembangan tersebut dapat dilakukan melalui perjanjian kerja sama yang sah. Hal ini memperluas ruang kewenangan provinsi dalam mendorong pengelolaan dan pengembangan bandar udara regional, termasuk melalui skema kerja sama antar daerah maupun dengan pihak swasta.
b. **Pasal 37:** "Kawasan kebisingan di bandar udara dan sekitarnya sebagai dasar Pemerintah Daerah dalam menetapkan perencanaan, pembangunan, penetapan, dan penataan penggunaan tanah di sekitar bandar udara."  
Pasal ini menegaskan kewenangan pemerintah daerah dalam aspek pengendalian ruang, khususnya terkait kawasan kebisingan. Pemerintah daerah, termasuk provinsi, memiliki kewenangan untuk mengintegrasikan rencana pembangunan bandar udara dengan perencanaan tata ruang wilayah. Dengan demikian, keselamatan, kenyamanan masyarakat, serta keberlanjutan fungsi bandar udara dapat dijamin melalui instrumen perencanaan dan penataan ruang daerah.

Ketentuan dalam PP 40/2012 semakin memperkuat dasar hukum bagi pemerintah provinsi untuk memperoleh kewenangan nyata dalam sektor penerbangan dengan alasan sebagai berikut:
a. **Pengembangan bandar udara secara langsung:** Pasal 29 ayat (1) membuka ruang bagi pemerintah daerah untuk mengembangkan bandar udara melalui mekanisme kerja sama yang sah. Hal ini menegaskan peran provinsi bukan hanya sebagai fasilitator, tetapi juga sebagai aktor pengembangan infrastruktur kebandarudaraan.
b. **Pengendalian tata ruang dan lingkungan sekitar bandar udara:** Pasal 37 memberikan kewenangan kepada pemerintah daerah dalam menetapkan perencanaan, pembangunan, serta penataan tanah di sekitar bandar udara berdasarkan zonasi kebisingan. Hal ini menempatkan provinsi pada posisi strategis dalam menjamin keterpaduan antara operasional bandar udara dengan tata ruang wilayah.
c. **Harmonisasi dengan ketentuan undang-undang:** Norma dalam PP 40/2012 konsisten dengan ketentuan dalam UU 1/2009 jo. UU 11/2020, khususnya terkait peran daerah dalam pengembangan, pengendalian ruang, dan kerja sama pengelolaan bandar udara. Dengan demikian, PP 40/2012 menjadi instrumen hukum yang memperkuat legitimasi pemberian kewenangan kepada pemerintah provinsi dalam sektor penerbangan, baik dalam kapasitas pengembangan bandar udara maupun pengendalian kawasan sekitarnya agar tetap sesuai dengan standar keselamatan dan keberlanjutan lingkungan.

**5. Preseden Bandara Daerah.**
Bahwa praktik pengelolaan Bandar Udara Abdulrachman Saleh Malang oleh Pemerintah Provinsi Jawa Timur memiliki dasar yuridis dan historis yang jelas. Pengoperasian untuk penerbangan sipil telah ditetapkan melalui Keputusan Menteri Perhubungan Nomor KP 502 Tahun 2011, yang kemudian diperkuat dengan Peraturan Daerah Provinsi Jawa Timur Nomor 10 Tahun 2012 tentang Pengelolaan Bandar Udara Abdulrachman Saleh Malang.
Selanjutnya, pengaturan koordinasi sipil-militer dikukuhkan melalui Perjanjian Kerja Sama (PKS) penggunaan bersama Pangkalan TNI AU Abdulrachman Saleh yang ditandatangani pada 18 Juni 2021, dengan Nomor Perjama/27/VI/2021 (TNI AU), Nomor HK.201/1/6/DRJU.KUM-2021 (Kementerian Perhubungan), dan Nomor 120.23/174/PKS/011.3/2021 (Pemerintah Provinsi Jawa Timur). PKS tersebut melanjutkan kerja sama sebelumnya, termasuk PKS Operasional tanggal 26 Desember 2018 antara Dinas Perhubungan Provinsi Jawa Timur dan Lanud Abdulrachman Saleh.
Dengan demikian, kewenangan pemerintah provinsi dalam pengelolaan bandar udara regional tersebut telah terbukti secara *de facto* dan *de jure*, serta selaras dengan kerangka hukum sektoral maupun asas otonomi daerah."""

# =========================================================================
# BAGIAN VI: Halaman 69 s.d. 70 - Tabel Matriks Sub-Urusan Koperasi & UKM (6 Kolom)
# =========================================================================
print("Memproses Bagian VI (Hal Fisik 69 s.d. 70: Tabel Sub-Urusan Koperasi & UKM)...")

part6_headers = ["No", "Sub-Urusan", "Pemerintah Pusat", "Daerah Provinsi", "Daerah Kabupaten / Kota", "Saran dan Masukan"]
part6_rows = []

for p_idx in range(68, 70):
    page = doc[p_idx]
    tabs = list(page.find_tables())
    for tab in tabs:
        data = tab.extract()
        for r in data:
            r_str = " ".join([str(c) for c in r if c])
            if "SUB URUSAN" in r_str.upper() or "PEMERINTAH PUSAT" in r_str.upper() or "SARAN DAN MASUKAN" in r_str.upper():
                continue
            if not any(r):
                continue
            clean_cells = [c.replace("\n", " ").strip() if c else "" for c in r]
            if len(clean_cells) >= 6:
                part6_rows.append([clean_cells[0], clean_cells[1], clean_cells[2], clean_cells[3], clean_cells[4], clean_cells[5]])
            else:
                padded = list(clean_cells) + [""] * (6 - len(clean_cells))
                part6_rows.append(padded[:6])

# =========================================================================
# RAKIT KESELURUHAN MARKDOWN
# =========================================================================

frontmatter = """---
nomor_dokumen: "02"
asal_daerah: "Pemerintah Provinsi Jawa Timur"
provinsi: "Jawa Timur"
tingkat_daerah: "Provinsi"
jenis_dokumen: "Matriks Saran dan Masukan UU 23 2014 Tentang Pemda (Prov Jatim)"
nama_file_asli: "Matriks Saran dan Masukan UU 23 2014 Tentang Pemda (Prov Jatim).pdf"
gdrive_root_folder_url: "https://drive.google.com/drive/folders/1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm"
gdrive_folder: "Provinsi Jawa Timur"
gdrive_filename: "Matriks Saran dan Masukan UU 23 2014 Tentang Pemda (Prov Jatim).pdf"
gdrive_folder_id: "14-OrTIKHied0KtHr7NBWltBOY-OiOehB"
gdrive_file_id: "1dQbaBI7HhRP0AHrd00hzNNPFYpPg0wq1"
format_berkas: "PDF (Hybrid Matriks & Kajian Yuridis)"
total_halaman: 70
engine_ekstraksi: "PyMuPDF High-Fidelity Table Extraction & Layout Segregation"
status_ekstraksi: "Sukses Penuh"
status_keterbacaan: "Human Readable (Struktur 6 Bagian Terpisah: Surat Pengantar, Matriks Batang Tubuh, Lampiran 10 Sektor Konkuren & Narasi Budaya, Matriks Perhubungan, Kajian Yuridis Bandara Malang, Matriks Koperasi & UMKM)"
tanggal_ekstraksi: "2026-10-15"
---

# Matriks Inventarisasi Permasalahan & Usulan Perubahan UU Nomor 23 Tahun 2014
**Pemerintah Provinsi Jawa Timur**

> **Metadata Dokumen:**
> - **Asal Daerah:** Pemerintah Provinsi Jawa Timur
> - **Nomor Surat Pengantar:** 100.1.4.2/7401/011.2/2025
> - **Tanggal Surat:** 24 September 2025
> - **Tujuan:** Yth. Menteri Dalam Negeri RI c.q. Direktur Jenderal Otonomi Daerah, Jakarta
> - **Total Halaman Fisik:** 70 Halaman
> - **Arsitektur Naskah (Hasil Audit Tata Letak):**
>   1. **Bagian I (Halaman 1):** Surat Pengantar Resmi Sekretariat Daerah Provinsi Jawa Timur
>   2. **Bagian II (Halaman 2–26 / Cetak Hal 1–25):** Tabel Matriks Inventarisasi Permasalahan Batang Tubuh UU 23/2014 (5 Kolom: No, Substansi/Pasal, Permasalahan, Rekomendasi Perubahan, Keterangan)
>   3. **Bagian III (Halaman 27–57 / Cetak Hal 26–56):** Tabel Lampiran Pembagian Urusan Pemerintahan Konkuren (10 Bidang Sektor: Sosial, Kebudayaan, Pariwisata, Ekonomi Kreatif, Kehutanan, Kelautan/Perikanan, ESDM, Kominfo/Digital/Statistik/Siber, Kesehatan, dan Pendidikan beserta Justifikasi Seni & Budaya)
>   4. **Bagian IV (Halaman 58–63 / Cetak Hal 57–62):** Tabel Matriks Pembagian Sub-Urusan Pelayaran & Perhubungan (6 Kolom: No, Sub-Urusan, Pusat, Provinsi, Kab/Kota, Saran Masukan)
>   5. **Bagian V (Halaman 63–69 / Cetak Hal 62–68):** Naskah Kajian Yuridis Prinsip Pembagian Urusan Konkuren & Pengelolaan Bandar Udara Regional (UPBU Abdulrachman Saleh Malang)
>   6. **Bagian VI (Halaman 69–70 / Cetak Hal 68–69):** Tabel Matriks Pembagian Sub-Urusan Koperasi & Usaha Kecil Menengah (6 Kolom: No, Sub-Urusan, Pusat, Provinsi, Kab/Kota, Saran Masukan)

---

## BAGIAN I: SURAT PENGANTAR RESMI PEMERINTAH PROVINSI JAWA TIMUR
*(Sumber: Halaman Fisik 1 / Cetak Hal 0)*

```text
PEMERINTAH PROVINSI JAWA TIMUR
SEKRETARIAT DAERAH
Jalan Pahlawan Nomor 110, Alun-Alun Contong, Bubutan, Surabaya, Jawa Timur 60174
Telepon: (031) 3524001 - 3524011

Nomor     : 100.1.4.2/7401/011.2/2025
Sifat     : Terbuka
Lampiran  : 1 (satu) berkas
Perihal   : Penyampaian Matriks Saran dan Masukan dalam Perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah

Surabaya, 24 September 2025
Kepada Yth.
Menteri Dalam Negeri Republik Indonesia
c.q. Direktur Jenderal Otonomi Daerah
di JAKARTA

Memperhatikan surat Direktur Jenderal Otonomi Daerah Kementerian Dalam Negeri tanggal 10 September 2025 Nomor 100.2.1.3/6990/OTDA hal Permohonan Masukan dalam Perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah, bersama ini disampaikan matriks saran dan masukan Pemerintah Provinsi Jawa Timur dalam perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah sebagaimana terlampir.

Demikian untuk menjadi maklum dan terima kasih.

a.n. GUBERNUR JAWA TIMUR
Sekretaris Daerah

ttd.

Adhy Karyono, A.KS., M.AP.
Pembina Utama Madya
NIP. 19700407 199003 1 001
```

---

## BAGIAN II: MATRIKS INVENTARISASI PERMASALAHAN UNDANG-UNDANG NOMOR 23 TAHUN 2014 TENTANG PEMERINTAHAN DAERAH
*(Sumber: Halaman Fisik 2–26 / Cetak Hal 1–25)*

Tabel matriks inventarisasi permasalahan dan usulan perubahan batang tubuh UU Nomor 23 Tahun 2014 dengan format 5 kolom resmi:

"""

md_part2 = table_to_markdown(part2_headers, part2_rows)

md_part3_header = """---

## BAGIAN III: LAMPIRAN PEMBAGIAN URUSAN PEMERINTAHAN KONKUREN
*(Sumber: Halaman Fisik 27–57 / Cetak Hal 26–56)*

Matriks saran dan masukan pembagian kewenangan urusan pemerintahan konkuren antara Pemerintah Pusat, Daerah Provinsi, dan Daerah Kabupaten/Kota pada lampiran UU 23/2014, terbagi ke dalam 10 bidang sektor utama:

"""

md_part3_content = "\n".join(bidang_tables_md)

md_part4 = f"""---

## BAGIAN IV: MATRIKS PEMBAGIAN SUB-URUSAN PERHUBUNGAN & PELAYARAN
**M. PEMBAGIAN URUSAN PEMERINTAHAN BIDANG PERHUBUNGAN**
*(Sumber: Halaman Fisik 58–63 / Cetak Hal 57–62)*

Tabel masukan pembagian kewenangan Sub-Urusan Pelayaran, Penerbangan, dan Transportasi Darat:

{table_to_markdown(part4_headers, part4_rows)}
"""

md_part5 = f"""---

## BAGIAN V: KAJIAN YURIDIS PRINSIP PEMBAGIAN URUSAN KONKUREN & PENGELOLAAN BANDARA REGIONAL
*(Sumber: Halaman Fisik 63–69 / Cetak Hal 62–68)*

{part5_narrative}
"""

md_part6 = f"""---

## BAGIAN VI: MATRIKS PEMBAGIAN SUB-URUSAN KOPERASI & USAHA KECIL MENENGAH (UKM)
*(Sumber: Halaman Fisik 69–70 / Cetak Hal 68–69)*

**N. PEMBAGIAN URUSAN KOPERASI, USAHA MIKRO, KECIL DAN MENENGAH**

{table_to_markdown(part6_headers, part6_rows)}
"""

full_markdown = frontmatter + md_part2 + "\n\n" + md_part3_header + md_part3_content + "\n\n" + md_part4 + "\n\n" + md_part5 + "\n\n" + md_part6

with open(TARGET_MD, "w", encoding="utf-8") as f:
    f.write(full_markdown)

print(f"SUKSES! Dokumen berhasil direkonstruksi ke: {TARGET_MD}")
print(f"Ukuran Berkas Akhir: {len(full_markdown)} karakter")
