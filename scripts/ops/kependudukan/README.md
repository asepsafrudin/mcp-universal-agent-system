# Modul Kependudukan — Arsitektur Harness

Modul ini mengubah pengalaman satu sesi ekstraksi (text layer → easyocr → docTR →
VLM Gemini/RunPod → KTP → konsolidasi → audit → ekspor) menjadi **harness
pipeline** yang dapat dijalankan ulang, diuji, dan diperluas.

## Alur

```
ingest/cache ─► text_layer ─► ocr_local ─► doctr ─► vlm ─► vlm_header ─► ktp
                                                                         │
        ekspor ◄─ teks ◄─ mutu ◄─ konsolidasi ◄──────────────────────────┘
                                   │
                                   └─ gate dataset (NIK unik, nama unik, header)
```

## Registry tahap

| Tahap | Fungsi | Kritis | Keluaran |
|---|---|---|---|
| `text_layer` | `tier0.jalankan` | ya | `dokumen`, `ekstraksi_raw` |
| `ocr_local` | `tier2.jalankan` (easyocr) | tidak | `ekstraksi_raw` (`ocr_easyocr`) |
| `doctr` | `tier_doctr.jalankan` | tidak | `ekstraksi_raw` (`ocr_doctr`), cache 150/220 dpi + rotasi |
| `vlm` | `tier3.jalankan(target="lemah")` | tidak | `ekstraksi_raw` (`ocr_gemini`/`ocr_runpod`) |
| `vlm_header` | `tier3.jalankan(target="header")` | tidak | header KK dari halaman sumber |
| `ktp` | `ktp_scan.jalankan` | tidak | payload KTP → tabel `ktp` |
| `konsolidasi` | `konsolidasi.jalankan` | ya | `kk`, `anggota`, `kk_sumber`, `ktp`, `temuan_kualitas` |
| `mutu` | `mutu.tulis_laporan` | tidak | fidelity per halaman |
| `teks` | `teks.tulis_laporan` | tidak | audit karakter/format/kosakata |
| `ekspor` | `ekspor.jalankan` | ya | `ekspor/kependudukan.xlsx` |

## Profil

| Profil | Tahap |
|---|---|
| `cepat` | text_layer, konsolidasi, mutu, teks, ekspor |
| `standar` | cepat + ocr_local, doctr, vlm |
| `lengkap` | standar + vlm_header, ktp |
| `pemeliharaan` | konsolidasi, mutu, teks, ekspor |
| `audit` | mutu, teks |

Konfigurasi default dapat disimpan di `storage/admin_data/kependudukan/harness.json`:

```json
{"profil": "pemeliharaan", "backend": "gemini"}
```

## Perintah

```bash
# pratinjau rencana
python -m scripts.ops.kependudukan harness --profil lengkap --dry-run

# jalankan pemeliharaan (konsolidasi + audit + ekspor)
python -m scripts.ops.kependudukan harness --profil pemeliharaan

# jalankan sebagian
python -m scripts.ops.kependudukan harness --profil lengkap --dari doctr --hingga konsolidasi
python -m scripts.ops.kependudukan harness --profil standar --lewati ocr_local,doctr
```

Setiap eksekusi menulis `storage/reports/harness-YYYYmmdd-HHMMSS.json` berisi
status, durasi, ringkasan tiap tahap, dan hasil gate dataset.

## Gate dataset (`verifikasi_dataset`)

| Aturan | Tingkat | Aksi |
|---|---|---|
| NIK unik | kritis | pipeline berhenti |
| Nama unik lintas-KK | peringatan | tinjauan |
| Semua anggota punya NIK | peringatan | tinjauan |
| KK punya kepala keluarga | peringatan | tinjauan |

## Keputusan data yang mengikat

- **Tanggal lahir KK = acuan resmi**; perbedaan 6 digit tengah NIK dicatat
  `info`, bukan dikoreksi.
- **Nomor KK**: 6 digit wilayah + 6 digit tanggal terbit pertama (DDMMYY) +
  4 digit urut. Tanggal dokumen boleh berbeda karena cetak ulang.
- **Wilayah NIK** tidak dibandingkan dengan alamat KK (NIK menyimpan wilayah
  pertama didata).
- **Provenance** field: `dokumen`, `verifikasi manual`, `NIK (sekunder)`.
  NIK hanya mengisi field kosong.
- **Duplikat**: kandidat dengan skor/anggota/header lebih baik menang; header
  kosong diisi dari salinan lain; keanggotaan lama dapat dihapus lewat
  `verifikasi_manual.json` (data mentah tetap tersimpan).

## Menambah kemampuan

1. **Backend baru**: tambahkan fungsi ke `TAHAP` (atau cabang di `tier3`) dan
   daftarkan nama metode pada CHECK `dokumen.metode_ekstraksi`.
2. **Tahap baru**: daftarkan di `TAHAP` dan masukkan ke `PROFIL`.
3. **Aturan gate baru**: tambahkan pemeriksaan di `verifikasi_dataset`.
4. **Cache**: semua tahap OCR menyimpan hasil per halaman; menjalankan ulang
   tidak memanggil model lagi.

## Uji

```bash
.venv/bin/python -m pytest tests/test_kependudukan_*.py -q
```
