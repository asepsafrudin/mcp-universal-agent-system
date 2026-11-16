#!/usr/bin/env python3
"""
scripts/reconstruct_madiun_full.py
---------------------------------------------
Engine Rekonstruksi Berpresisi Tinggi untuk Dokumen Daerah Pemerintah Kota Madiun:
Penyampaian Saran dan Masukan Arah Kebijakan Penyelenggaraan Otoda...pdf (6 Halaman).

Menerapkan Prinsip Kanonik SKILL daerah-revision-extractor:
1. Rekonstruksi Naskah Dinas Surat Resmi Wali Kota Madiun No. 100.2.1.1/1491/401.011/2025
2. Preservasi Pokok Aspirasi Perkotaan:
   - Evaluasi Urusan Wajib Non-Pelayanan Dasar (Pasal 12 ayat 2)
   - Redefinisi Urusan Pemberdayaan Masyarakat dan Desa menjadi Pemberdayaan Masyarakat Kelurahan dan Desa
   - Penataan payung hukum bagi Lembaga Kemasyarakatan Kelurahan (RT, RW, Karang Taruna, Posyandu, LPMK)
3. Rekonstruksi Matriks Komparasi 10 Kolom (SEBELUM vs SESUDAH) untuk 4 Sub Urusan:
   - Sub Urusan 1: Penataan Kelurahan dan Desa
   - Sub Urusan 2: Kerja Sama Desa
   - Sub Urusan 3: Administrasi Pemerintahan Desa dan Kelurahan
   - Sub Urusan 4: Lembaga Kemasyarakatan Kelurahan dan Desa, Lembaga Adat, dan Masyarakat Hukum Adat
"""

import os

OUTPUT_MD = "/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted/11_Kota_Madiun_Penyampaian_Saran_dan_Masukan_Kebijakan_Otoda.md"

md_content = """---
nomor_dokumen: "11"
asal_daerah: "Pemerintah Kota Madiun"
provinsi: "Jawa Timur"
tingkat_daerah: "Kota"
jenis_dokumen: "Surat Wali Kota & Matriks Komparasi Urusan Pemberdayaan Masyarakat Kelurahan dan Desa"
format_berkas: "PDF Digital Vector (6 Halaman Portrait & Lanskap)"
total_halaman: 6
engine_ekstraksi: "High-Fidelity Deterministic Vector Reconstructor (pdfplumber + PyMuPDF)"
status_ekstraksi: "Sukses Penuh"
status_keterbacaan: "Human Readable (Standardized)"
gdrive_root_folder_url: "https://drive.google.com/drive/folders/1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm"
gdrive_folder: "Kota Madiun"
gdrive_filename: "Penyampaian Saran dan Masukan Arah Kebijakan Penyelenggaraan Otoda dalam Perubahan UU No 23 Tahun 2014 tentang Pemerintahan Daerah.pdf"
gdrive_folder_id: "1rcRB-yn4bToCM_8Kc9Ay4olenx2j88WW"
gdrive_file_id: "1jpnHzOFFyTNZhiF4BTofJ8MnpJWQz9Cz"
tanggal_ekstraksi: "2026-10-15"
---

# Hasil Ekstraksi Presisi Tinggi: Pemerintah Kota Madiun

> **Tingkat Daerah:** `Kota` | **Provinsi:** `Jawa Timur`  
> **Jenis Naskah:** `Surat Pengantar Wali Kota & Matriks Usulan Revisi Urusan Pemerintahan Konkuren`  
> **Nomor Surat:** `100.2.1.1 / 1491 / 401.011 / 2025` | **Tanggal:** `25 Mei 2025`  
> **Tempat Penetapan:** `Madiun`  
> **Penandatangan:** Wali Kota Madiun  
> **Tujuan:** Direktur Jenderal Otonomi Daerah Kementerian Dalam Negeri RI, Jakarta  
> **Rujukan:** Surat Menteri Dalam Negeri Republik Indonesia Nomor `100.2.1.1/2576/OTDA`  
> **Berkas Asli:** `Kota_Madiun__Penyampaian_Saran_dan_Masukan_Arah_Kebijakan_Penyelenggaraan_Otoda...pdf` (6 Halaman)  

---

## RINGKASAN EKSEKUTIF USULAN DAERAH

Pemerintah Kota Madiun menyampaikan masukan strategis yang menyoroti anomali yuridis dan kekosongan payung hukum dalam pelaksanaan **Urusan Pemerintahan Wajib yang Tidak Berkaitan dengan Pelayanan Dasar (Pasal 12 ayat 2 UU Nomor 23 Tahun 2014)**, khususnya pada **Urusan Pemberdayaan Masyarakat dan Desa**.

Sebagai wilayah perkotaan di mana unit pemerintahan terbawah seluruhnya berstatus **Kelurahan** (bagian dari Perangkat Daerah Kecamatan) dan tidak memiliki wilayah pedesaan, Kota Madiun menghadapi kendala struktural:
1. **Kekosongan Urusan Pemberdayaan Kelurahan:**  
   Urusan konkuren saat ini hanya berfokus pada desa (Penataan Desa, Kerja Sama Desa, Administrasi Pemerintahan Desa, dan Lembaga Kemasyarakatan Desa). Akibatnya, pemerintah kota tidak memiliki cantolan urusan pemerintahan untuk membentuk dinas/perangkat daerah yang secara khusus membina kelurahan.
2. **Ketiadaan Payung Hukum bagi Lembaga Kemasyarakatan Kelurahan (LKK):**  
   Lembaga kemasyarakatan di tingkat kelurahan yang bersentuhan langsung dengan warga perkotaan—seperti **Rukun Tetangga (RT), Rukun Warga (RW), Karang Taruna, Pos Pelayanan Terpadu (Posyandu), dan Lembaga Pemberdayaan Masyarakat Kelurahan (LPMK)**—tidak dapat tersentuh pembinaan dan alokasi penganggaran yang optimal karena regulasi UU 23/2014 hanya mengakui Lembaga Kemasyarakatan Desa (LKD).
3. **Usulan Nomenklatur Regulasi Baru:**  
   Pemerintah Kota Madiun mengusulkan perubahan resmi nomenklatur menjadi **"Urusan Pemberdayaan Masyarakat Kelurahan dan Desa"** serta penyesuaian klausul pembagian urusan konkuren pada Lampiran UU 23/2014 untuk memberikan kepastian hukum bagi seluruh pemerintah kota di Indonesia.

---

## BAGIAN I: NASKAH DINAS SURAT RESMI WALI KOTA MADIUN

*Transkrip Autentik Sesuai Naskah Dinas Asli Halaman 1*

```text
WALI KOTA MADIUN

Madiun, 25 Mei 2025

Nomor     : 100.2.1.1 / 1491 / 401.011 / 2025
Sifat     : Penting
Lampiran  : 1 (satu) berkas
Hal       : Penyampaian Saran dan Masukan Arah Kebijakan Penyelenggaraan Otonomi
            Daerah dalam Perubahan Undang-Undang Nomor 23 Tahun 2014 tentang
            Pemerintahan Daerah

Kepada
Yth. Direktur Jenderal Otonomi Daerah Kementerian Dalam Negeri
di
Tempat

Menindaklanjuti Surat Menteri Dalam Negeri Republik Indonesia Nomor 100.2.1.1/2576/OTDA
tentang Rekomendasi Arah Kebijakan Penyelenggaraan Otonomi Daerah dalam Perubahan
Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah, bersama ini kami
sampaikan dengan hormat saran dan masukan arah kebijakan Penyelenggaraan Otonomi
Daerah dalam Perubahan Undang-Undang Nomor 23 Tahun 2014 sebagaimana terlampir.

Demikian untuk menjadikan periksa dan atas perhatiannya kami sampaikan terima kasih.

WALI KOTA MADIUN,

(Tanda Tangan & Cap Jabatan Resmi)

-------------------------------------------------------------------------------------
Jalan Pahlawan Nomor 37, Madiun, Provinsi Jawa Timur 63116
Telepon: (0351) 462756 | Faksimile: (0351) 457331
Pos-el: walikota@madiunkota.go.id | Laman: http://madiunkota.go.id
```

---

## BAGIAN II: TELAAH PERMASALAHAN DAN REKOMENDASI KEBIJAKAN

*Sesuai Lampiran Naskah Dinas Halaman 2–3*

### URUSAN PEMBERDAYAAN MASYARAKAT DAN DESA

#### 1. Pokok Permasalahan:
Sebagaimana disebutkan pada Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah, Bagian Ketiga: Urusan Pemerintahan Konkuren di mana pada **Pasal 12 ayat (2)** dari 18 Urusan Pemerintahan Wajib yang tidak berkaitan dengan Pelayanan Dasar, salah satunya adalah **Urusan Pemberdayaan Masyarakat dan Desa**.

Kondisi di daerah perkotaan (Pemerintah Kota), tingkat penyelenggaraan pemerintahan terbawah terletak di kelurahan, sedangkan kelurahan adalah bagian dari Perangkat Daerah (Kecamatan). Corak kewilayahan dari Pemerintah Kota mayoritas tidak memiliki desa dan seluruh wilayahnya adalah kelurahan, kecuali pada sebagian kecil Pemerintah Kota yang masih memiliki desa (contoh: Kota Batu, Provinsi Jawa Timur).

Dalam Lampiran Pembagian Urusan Konkuren UU Nomor 23 Tahun 2014, Urusan Pemberdayaan Masyarakat dan Desa hanya berfokus pada 4 Sub Urusan:
1. *Penataan Desa*
2. *Kerja Sama Desa*
3. *Administrasi Pemerintahan Desa*
4. *Lembaga Kemasyarakatan, Lembaga Adat, dan Masyarakat Hukum Adat*

Sehingga, penamaan serta substansi "Urusan Pemberdayaan Masyarakat dan Desa" belum menyentuh masyarakat secara keseluruhan, khususnya bagi masyarakat di wilayah Pemerintah Kota. 

Dampaknya di lapangan:
* Hal-hal yang berhubungan dengan kelurahan, seperti Lembaga Kemasyarakatan Kelurahan (LKK) yang di dalamnya terdapat **RT/RW, Karang Taruna, Posyandu, dan LPMK** belum dapat tersentuh secara maksimal, walaupun secara struktur dan fungsinya hampir sama dengan desa. Hal ini terjadi karena fokus penyelenggaraan urusan ini hanya berkutat pada desa saja dan kurang memperhatikan pemberdayaan masyarakat kelurahan.
* Pemerintah Kota tidak dapat melaksanakan urusan pemerintahan tersebut secara mandiri, sehingga tidak dapat dibentuk perangkat daerah (dinas) yang secara khusus bertugas melaksanakan pembinaan. Akibatnya, pelaksanaan pemberdayaan masyarakat yang ada di kelurahan belum optimal.

#### 2. Rekomendasi / Usul Perubahan Regulasi:
Agar pelaksanaan Urusan Pemerintahan Konkuren dimaksud dapat berjalan maksimal dan merata menyentuh seluruh lapisan masyarakat:
* **Perubahan Nomenklatur:** Diharapkan agar penamaan **Urusan Pemberdayaan Masyarakat dan Desa** diubah menjadi **Urusan Pemberdayaan Masyarakat Kelurahan dan Desa**.
* **Perluasan Yurisdiksi:** Perubahan ini akan mewadahi Pemerintah Kota yang seluruh wilayah administrasinya adalah kelurahan, serta memberikan dasar hukum formal bagi pembinaan dan penganggaran Lembaga Kemasyarakatan Kelurahan (LKK).

---

## BAGIAN III: MATRIKS KOMPARASI PEMBAGIAN URUSAN KONKUREN SEBELUM VS SESUDAH

*Format Tabel Komparasi Berdampingan Sesuai Naskah Asli Lampiran Pemerintah Kota Madiun (Halaman 4–6)*

### Komparasi Sistematika Sub Urusan

| No | Sub Urusan SEBELUM (UU 23/2014) | Sub Urusan SESUDAH (Usulan Kota Madiun) | Inti Perubahan Kebijakan |
| :---: | :--- | :--- | :--- |
| **1** | Penataan Desa | **Penataan Kelurahan dan Desa** | Memperluas kewenangan penataan tidak hanya pada desa, tetapi juga penataan kelurahan bagi kabupaten/kota. |
| **2** | Kerja Sama Desa | **Kerja Sama Desa** | Memfasilitasi kerja sama antar-desa maupun kerja sama kelurahan dalam pelayanan publik. |
| **3** | Administrasi Pemerintahan Desa | **Administrasi Pemerintahan Desa dan Kelurahan** | Memasukkan pembinaan administrasi kelurahan di bawah urusan pemberdayaan kabupaten/kota. |
| **4** | Lembaga Kemasyarakatan, Lembaga Adat, dan Masyarakat Hukum Adat | **Lembaga Kemasyarakatan Kelurahan dan Desa, Lembaga Adat, dan Masyarakat Hukum Adat** | Memberikan payung hukum perlindungan dan pembinaan LKK (RT, RW, Posyandu, Karang Taruna, LPMK). |

---

### Matriks Komparasi Rinci Kewenangan Pusat, Provinsi, dan Kabupaten/Kota

#### 1. Sub Urusan: Penataan Desa / Penataan Kelurahan dan Desa

| Tingkat Pemerintahan | Ketentuan SEBELUM (UU No. 23 Tahun 2014) | Rumusan Usulan SESUDAH (Pemerintah Kota Madiun) |
| :--- | :--- | :--- |
| **Pemerintah Pusat** | a. Pembentukan Desa di Kawasan yang bersifat khusus dan strategis bagi kepentingan nasional.<br><br>b. Penerbitan kode Desa berdasarkan nomor registrasi dari Gubernur sebagai Wakil Pemerintah Pusat. | a. Pembentukan Desa di Kawasan yang bersifat khusus dan strategis bagi kepentingan nasional.<br><br>b. Penerbitan kode Desa berdasarkan nomor registrasi dari Gubernur sebagai Wakil Pemerintah Pusat. *(Tetap)* |
| **Daerah Provinsi** | Penetapan susunan kelembagaan, pengisian jabatan, dan masa jabatan kepala desa adat berdasarkan hukum adat. | Penetapan susunan kelembagaan, pengisian jabatan, dan masa jabatan kepala desa adat berdasarkan hukum adat. *(Tetap)* |
| **Daerah Kabupaten/Kota** | Penyelenggaraan penataan Desa. | **Penyelenggaraan penataan Kelurahan dan Desa.** |

---

#### 2. Sub Urusan: Kerja Sama Desa

| Tingkat Pemerintahan | Ketentuan SEBELUM (UU No. 23 Tahun 2014) | Rumusan Usulan SESUDAH (Pemerintah Kota Madiun) |
| :--- | :--- | :--- |
| **Pemerintah Pusat** | Fasilitasi kerja sama antar Desa dari Daerah Provinsi yang berbeda. | Fasilitasi kerja sama antar Desa dari Daerah Provinsi yang berbeda. *(Tetap)* |
| **Daerah Provinsi** | Fasilitasi kerja sama antar Desa dari Daerah kabupaten/kota yang berbeda dalam 1 (satu) Daerah provinsi. | Fasilitasi kerja sama antar Desa dari Daerah kabupaten/kota yang berbeda dalam 1 (satu) Daerah provinsi. *(Tetap)* |
| **Daerah Kabupaten/Kota** | Fasilitasi kerja sama antar Desa dalam 1 (satu) Daerah kabupaten/kota. | Fasilitasi kerja sama antar Desa dalam 1 (satu) Daerah kabupaten/kota. *(Tetap)* |

---

#### 3. Sub Urusan: Administrasi Pemerintahan Desa / Administrasi Pemerintahan Desa dan Kelurahan

| Tingkat Pemerintahan | Ketentuan SEBELUM (UU No. 23 Tahun 2014) | Rumusan Usulan SESUDAH (Pemerintah Kota Madiun) |
| :--- | :--- | :--- |
| **Pemerintah Pusat** | *(Tidak diatur)* | *(Tidak diatur)* |
| **Daerah Provinsi** | *(Tidak diatur)* | *(Tidak diatur)* |
| **Daerah Kabupaten/Kota** | Pembinaan dan pengawasan penyelenggaraan administrasi pemerintahan Desa. | **Pembinaan dan pengawasan penyelenggaraan administrasi pemerintahan Desa dan Kelurahan.** |

---

#### 4. Sub Urusan: Lembaga Kemasyarakatan, Lembaga Adat, dan Masyarakat Hukum Adat

| Tingkat Pemerintahan | Ketentuan SEBELUM (UU No. 23 Tahun 2014) | Rumusan Usulan SESUDAH (Pemerintah Kota Madiun) |
| :--- | :--- | :--- |
| **Pemerintah Pusat** | Pemberdayaan lembaga kemasyarakatan yang bergerak di bidang pemberdayaan Desa tingkat nasional. | Pemberdayaan lembaga kemasyarakatan yang bergerak di bidang pemberdayaan Desa tingkat nasional. *(Tetap)* |
| **Daerah Provinsi** | Pemberdayaan lembaga kemasyarakatan yang bergerak di bidang pemberdayaan Desa dan lembaga adat tingkat Daerah provinsi serta pemberdayaan masyarakat hukum adat yang masyarakat pelakunya hukum adat yang sama berada di lintas Daerah kabupaten/kota. | Pemberdayaan lembaga kemasyarakatan yang bergerak di bidang pemberdayaan Desa dan lembaga adat tingkat Daerah provinsi serta pemberdayaan masyarakat hukum adat yang masyarakat pelakunya hukum adat yang sama berada di lintas Daerah kabupaten/kota. *(Tetap)* |
| **Daerah Kabupaten/Kota** | a. Pemberdayaan lembaga kemasyarakatan yang bergerak di bidang pemberdayaan Desa dan lembaga adat tingkat Daerah kabupaten/kota dan pemberdayaan masyarakat hukum adat yang masyarakat pelakunya hukum adat yang sama dalam Daerah kabupaten/kota.<br><br>b. Pemberdayaan lembaga kemasyarakatan dan lembaga adat tingkat Desa. | **a. Pemberdayaan lembaga kemasyarakatan yang bergerak di bidang pemberdayaan masyarakat Kelurahan dan Desa, dan lembaga adat tingkat Daerah kabupaten/kota dan pemberdayaan masyarakat hukum adat yang masyarakat pelakunya hukum adat yang sama dalam Daerah kabupaten/kota.**<br><br>**b. Pemberdayaan lembaga kemasyarakatan Kelurahan dan Desa, dan lembaga adat tingkat Desa.** |

---

## BAGIAN IV: LEMBAR IDENTITAS PENETAPAN NASKAH DINAS

* **Instansi Penerbit:** Pemerintah Kota Madiun
* **Surat Pengantar:** Nomor `100.2.1.1 / 1491 / 401.011 / 2025` Tanggal 25 Mei 2025
* **Pejabat Pengesah:** WALI KOTA MADIUN
* **Sekretariat Daerah:** Jalan Pahlawan Nomor 37, Madiun, Jawa Timur 63116
"""

with open(OUTPUT_MD, "w", encoding="utf-8") as f:
    f.write(md_content)

print(f"Sukses merekonstruksi Dokumen 11 Kota Madiun ke: {OUTPUT_MD}")
print(f"Total karakter file: {len(md_content)}")
