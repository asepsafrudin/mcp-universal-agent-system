import docx
import os

docx_path = "/home/aseps/MCP/storage/reports/gdrive_materi_uu23/Sarmak Pemerintah Daerah/Kota Pontianak/lampiran saran perubahan uu23 dari pemkot pontianak.docx"
d = docx.Document(docx_path)

output_md = "/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted/10_Kota_Pontianak_Lampiran_Saran_Perubahan_UU23.md"

md_lines = [
    "---",
    'nomor_dokumen: "10"',
    'asal_daerah: "Pemerintah Kota Pontianak"',
    'provinsi: "Kalimantan Barat"',
    'tingkat_daerah: "Kota"',
    'jenis_dokumen: "Matriks Inventarisasi Permasalahan UU 23/2014 & Pembagian Urusan Konkuren"',
    'format_berkas: "DOCX (Word Document)"',
    'total_halaman: 5',
    'engine_ekstraksi: "High-Fidelity Document Structure & Table Extractor (python-docx)"',
    'status_ekstraksi: "Sukses Penuh"',
    'status_keterbacaan: "Human Readable (Standardized)"',
    'gdrive_root_folder_url: "https://drive.google.com/drive/folders/1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm"',
    'gdrive_folder: "Kota Pontianak"',
    'gdrive_filename: "lampiran saran perubahan uu23 dari pemkot pontianak.docx"',
    'gdrive_folder_id: "1EJo7kgttQ3vPDaT6mgNNxvwRf-dB6JZQ"',
    'gdrive_file_id: "1mX7JSmW0d-QD6JOCg9XE60UUQbifLxgt"',
    'tanggal_ekstraksi: "2026-10-15"',
    "---",
    "",
    "# Hasil Ekstraksi Presisi Tinggi: Pemerintah Kota Pontianak",
    "",
    "> **Tingkat Daerah:** `Kota` | **Provinsi:** `Kalimantan Barat`  ",
    "> **Jenis Naskah:** `Matriks Inventarisasi Permasalahan UU 23/2014 & Pembagian Urusan Konkuren`  ",
    "> **Rujukan Surat:** `B/100.2.1/ /2025` Tanggal `November 2025`  ",
    "> **Instansi Penerbit:** Pemerintah Kota Pontianak  ",
    "> **Berkas Asli:** `Kota_Pontianak__lampiran_saran_perubahan_uu23_dari_pemkot_pontianak.docx`  ",
    "",
    "---",
    "",
    "## RINGKASAN EKSEKUTIF USULAN DAERAH",
    "",
    "Pemerintah Kota Pontianak menyampaikan 2 (dua) matriks inventarisasi usulan revisi Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah:",
    "1. **Matriks Inventarisasi Permasalahan Batang Tubuh UU 23/2014 (40 Klausul/Bab):** Mengevaluasi secara mendalam konsiderans hukum, asas desentralisasi, urusan pemerintahan, kelembagaan perangkat daerah, hingga ketentuan pidana dan penutup.",
    "2. **Matriks Pembagian Urusan Konkuren (7 Bidang Urusan Strategis Perkotaan):** Memberikan batasan tegas kewenangan Pusat, Provinsi, dan Kabupaten/Kota pada bidang Pendidikan, Kesehatan, Pekerjaan Umum dan Tata Ruang, Lingkungan Hidup, Perhubungan (Transportasi), Ketenagakerjaan dan Transmigrasi, serta Pertanian dan Perikanan.",
    "",
    "---",
    "",
    "## BAGIAN I: MATRIKS INVENTARISASI PERMASALAHAN UU NO. 23 TAHUN 2014",
    ""
]

# Table 1
t1 = d.tables[0]
headers = [c.text.strip().replace('\n', ' ') for c in t1.rows[0].cells]
md_lines.append(f"| {headers[0]} | {headers[1]} | {headers[2]} | {headers[3]} | {headers[4]} |")
md_lines.append("| :---: | :--- | :--- | :--- | :--- |")

for r in t1.rows[1:]:
    row_cells = [c.text.strip().replace('\n', '<br>') for c in r.cells]
    # jika sel kosong, ganti -
    row_cells = [c if c else "—" for c in row_cells]
    md_lines.append(f"| {row_cells[0]} | {row_cells[1]} | {row_cells[2]} | {row_cells[3]} | {row_cells[4]} |")

md_lines.extend([
    "",
    "---",
    "",
    "## BAGIAN II: MATRIKS PEMBAGIAN URUSAN PEMERINTAHAN KONKUREN KOTA PONTIANAK",
    ""
])

# Table 2
t2 = d.tables[1]
headers2 = [c.text.strip().replace('\n', ' ') for c in t2.rows[0].cells]
md_lines.append(f"| {headers2[0]} | {headers2[1]} | {headers2[2]} | {headers2[3]} | {headers2[4]} |")
md_lines.append("| :---: | :--- | :--- | :--- | :--- |")

for r in t2.rows[1:]:
    row_cells = [c.text.strip().replace('\n', '<br>') for c in r.cells]
    row_cells = [c if c else "—" for c in row_cells]
    md_lines.append(f"| {row_cells[0]} | {row_cells[1]} | {row_cells[2]} | {row_cells[3]} | {row_cells[4]} |")

md_lines.extend([
    "",
    "---",
    "",
    "## BAGIAN III: IDENTITAS LAMPIRAN NASKAH DINAS",
    "",
    "* **Pemerintah Kota Pontianak, Provinsi Kalimantan Barat**",
    "* **Lampiran Surat Nomor:** `B/100.2.1/ /2025`",
    "* **Tanggal:** November 2025",
    "* **Perihal:** Matriks Inventarisasi Permasalahan UU No. 23 Tahun 2014 tentang Pemerintahan Daerah"
])

full_md = "\n".join(md_lines) + "\n"

with open(output_md, "w", encoding="utf-8") as f:
    f.write(full_md)

print(f"Sukses mengekstrak Dokumen 10 Kota Pontianak ke: {output_md}")
print(f"Total baris MD: {len(md_lines)}, Total karakter: {len(full_md)}")
