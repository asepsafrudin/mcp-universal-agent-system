# Dokumentasi Integrasi Elegan Matriks Redline pada Landing Page (TASK-298)

## 1. Ringkasan Implementasi

Dalam rangka memperkuat nilai strategis portal dan memberikan aksesibilitas langsung kepada pimpinan maupun analis legislatif terhadap dokumen komparasi norma hukum UU No. 23/2014 (~3,4 MB), telah diimplementasikan arsitektur **Executive Instrument Showcase Card & Contextual Deep-Linking** pada `design/landing-enduser.html`:

1. **Executive Instrument Showcase Card (`#matriks-redline`):**
   - Ditempatkan secara harmonis di antara seksi Sistematika Bab dan Peta Spasial Matriks Pasal.
   - Menampilkan badge institusional: `INSTRUMEN KOMPARASI LEGISLATIF · STRUKTUR STRICT (I/II + K1–K4)`.
   - Menguraikan fungsi metodologis matriks 5 kolom (Batang Tubuh, Lampiran Klaster 1–3, dan Residu Makro).
   - Menyediakan tombol panggilan aksi (*Call-to-Action*) primer: `Buka Matriks Komparasi Penuh (3,4 MB) ↗` dan `Navigasi Daftar Isi ↗`.

2. **Miniatur Cuplikan Interaktif (Sample Redline Snippet):**
   - Menampilkan sampel komparasi riil 5 kolom (Pasal 12 Pemajuan Kebudayaan & Keamanan Siber BSSN, serta Pasal 27 Pengelolaan Ruang Laut Jawa Timur).
   - Dilengkapi styling tag `<ins>` (teks usulan baru) dan `<del>` (teks yang disempurnakan/dihapus) dengan kontras tinggi yang ramah pembaca dan bebas dari beban render berat di browser.

3. **Contextual Deep-Linking:**
   - Menambahkan menu `Matriks Redline ↗` dengan gaya visual eksternal pada bilah navigasi atas (`.topnav`).
   - Menyematkan tautan presisi pada kartu 5 pasal prioritas (`#pasalCards`) menuju bagian naskah komparasi di dokumen redline (`matriks-komparasi-perubahan-uu23-redline.html`).
   - Melindungi interaksi drawer klik agar tautan pembuka tab baru (`target="_blank"`) tidak bentrok dengan drawer offcanvas.

## 2. Pemetaan Anchor Kontrak (Naskah Matriks Redline)

| Lokus / Konteks | Target Anchor ID | Keterangan |
|---|---|---|
| Bagian I Batang Tubuh | `#bagian-i-matriks-komparasi-perubahan-batang-tubuh-pasal-per-pasal` | Header Bagian I Pasal per Pasal |
| Bagian II Lampiran | `#bagian-ii-matriks-komparasi-perubahan-lampiran-pembagian-urusan-konkuren` | Matriks Urusan Konkuren |
| Pasal 12 (Persandian/Siber) | `#huruf-u-urusan-pemerintahan-bidang-persandian-5-butir-usulan` | Rujukan Lampiran U BSSN |
| Pasal 27 (Kelautan/Perikanan) | `#huruf-y-urusan-pemerintahan-bidang-kelautan-dan-perikanan-17-butir-usulan` | Rujukan Lampiran Y Jatim |
| Daftar Isi | `#toc` | Bilah navigasi dokumen |

## 3. Hasil Pengujian

- `tests/test_insight.py`: **9 passed (100% HIJAU)**.
- Desain bebas dari regresi tampilan mobile dan mematuhi prinsip *anti-AI slop*.
