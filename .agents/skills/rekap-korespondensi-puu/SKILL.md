---
name: rekap-korespondensi-puu
description: SOP kanonik menyusun, memverifikasi secara idempoten, menormalisasi metadata SRIKANDI (tanpa nama pribadi), dan mengekspor Rekapitulasi Data Korespondensi PUU (Markdown, DOCX A4 Lanskap proporsional, PDF dengan tautan Google Drive aktif). Dipakai saat pengguna meminta rekapitulasi/indeks regulasi UU–SEB lintas sumber PG + SRIKANDI + PDF inventarisasi.
---

# Rekapitulasi Korespondensi PUU (Idempoten)

Gunakan skill ini saat menyusun atau memutakhirkan laporan rekapitulasi regulasi/korespondensi PUU lintas tahun (mis. `2026`) dari PostgreSQL (`:5433`), SQLite SRIKANDI (`storage/admin_data/srikandi_korespondensi.db`), dan inventarisasi PDF lokal.

## Alat Kanonik

- **CLI utama:** `scripts/ops/rekap_korespondensi_puu.py`
- **Unit test:** `tests/test_rekap_korespondensi_puu.py`
- **Lokasi keluaran (storage isolation):** `storage/reports/`

## Norma Wajib

1. **Idempotensi (`1 baris = 1 regulasi unik`):**
   - Gabungkan seluruh surat tindak lanjut yang merujuk pada regulasi yang sama menjadi **1 baris**, berpatokan pada **awal surat masuk** (jika ada surat masuk luar Bangda → masuk bagian *Regulasi dari Luar Bangda*, surat internal Bangda dicatat di kolom `Rujukan` dengan badge `*(+N surat terkait)*`).
   - **Pengecualian:** regulasi yang **sudah jadi dan bernomor resmi** (mis. `Permendagri No. 14 Tahun 2026`, `Kepmendagri ...`, `SE ...`, `SEB ...`) tetap berdiri sendiri dan **tidak** digabung dengan drafnya.
   - Uji selalu titik tetap dengan `--verify-idempotent` (`f(f(x)) == f(x)`).
2. **Anonimisasi Nama Pribadi SRIKANDI:**
   - Pada kolom `Pengirim/Substansi`, **jangan** cantumkan nama pribadi pegawai dari `srikandi_surat.pengirim`.
   - Gunakan `strip_srikandi_personal_name()` untuk mengambil hanya jabatan/unit kerja/substansi resmi (atau jabatan penanda tangan bila `penandatangan_json` sudah terisi).
3. **Penyisiran Tematik & Pengendalian Cakupan:**
   - Pastikan selalu memeriksa klaster tematik musiman/lintas K/L: **RUU** (termasuk Daerah Kepulauan & SDI), **SKB**, **SEB**, **Inmendagri**, **Nataru**, **Lebaran/Mudik**, **Ramadhan**, dan **Rencana Induk Pascabencana**.
   - Saring surat administratif murni (`cuti`, `perjadin`, `magang`, `pensiun`, `absensi`, dsb.).
4. **Ekspor A4 Lanskap Proporsional:**
   - Lebar kolom OOXML eksplisit (`w:tblGrid` + `w:tcW` dxa) untuk total **27.3 cm** (`[1.1, 5.2, 10.0, 4.8, 6.2]` cm).
   - Pertahankan seluruh tautan Google Drive sebagai **hyperlink aktif** di DOCX maupun PDF.

## Perintah Siap Pakai

### 1. Verifikasi idempotensi laporan Markdown yang sudah ada
```bash
.venv/bin/python scripts/ops/rekap_korespondensi_puu.py \
  --tahun 2026 --verify-idempotent --dry-run \
  --input-md storage/reports/rekapitulasi_data_korespondensi_puu_2026.md
```

### 2. Ekspor ulang DOCX & PDF dari Markdown terverifikasi
```bash
.venv/bin/python scripts/ops/rekap_korespondensi_puu.py \
  --tahun 2026 --format pdf \
  --input-md storage/reports/rekapitulasi_data_korespondensi_puu_2026.md
```

### 3. Tarik & bangun laporan baru langsung dari PG + SRIKANDI (read-only)
```bash
bash -c 'set -a; source config/env/.env.core; set +a; \
  .venv/bin/python scripts/ops/rekap_korespondensi_puu.py \
    --tahun 2026 --source all --format all --verify-idempotent'
```

## Batasan yang Harus Diketahui Agen

- `srikandi_korespondensi.db` sering memiliki `penandatangan_json` kosong; fallback resmi adalah unit kerja/substansi dari segmen terakhir kolom `pengirim`.
- Berkas lampiran SRIKANDI lokal kadang berukuran kecil (<5 KB) berisi halaman HTML redirect; selalu verifikasi dengan PyMuPDF sebelum mengekstrak teks PDF.
- Jangan menimpa berkas laporan final tanpa terlebih dahulu menjalankan `--verify-idempotent` dan memeriksa paritas jumlah tautan Google Drive (MD vs PDF).
