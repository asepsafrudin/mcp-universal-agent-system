# TASK-274: Pelengkapan Registry Hukum — UU 1/2022 (HKPD) & UUD 1945

**Dibuat:** 2026-10-23
**Status:** SELESAI — 2026-10-23
**Priority:** HIGH (memblokir verifikasi rujukan hukum di L3)
**Assignee:** Command Code (sesi 2026-10-23)
**Inisiatif:** Pipeline Paparan UU 23/2014 (L0–L4)
**Terkait:** TASK-136, `workspace/paparan-uu23-2026`
**Prompt sesi baru:** `workspace/paparan-uu23-2026/docs/prompt-sesi-2026-10-23-lanjutan.md`

**Target Komponen:**
- `workspace/paparan-uu23-2026/storage/legal/registry.json`
- `workspace/paparan-uu23-2026/scripts/build_legal_registry.py`
- `workspace/paparan-uu23-2026/scripts/legal_registry.py`
- `storage/raw_documents/legal/` (sumber resmi yang diimpor)

---

## 1. Latar Belakang

Registry deterministik sudah ada: **411 pasal UU 23/2014**, katalog **541 entri BPK**, dan
whitelist konstitusional. Namun teks **UU 1/2022 (HKPD)**, **UUD 1945**, UU 12/2011, dan
UU 13/2022 **tidak tersedia** di workspace, sehingga rujukan ke sana hanya berstatus
`TIDAK_TERDAFTAR` (WARNING). Contoh nyata: halaman 13 *Bahan Sekretaris* memuat rujukan
“UU No. 1 Tahun 2022” yang belum bisa diverifikasi isi/pasalnya.

Dampak: L3 tidak bisa naik dari "belum terverifikasi" menjadi terverifikasi untuk rujukan
hukum yang justru paling sering muncul dalam paparan revisi UU 23/2014.

## 2. Ruang Lingkup

Fase A — Impor sumber resmi (WAJIB):
- UUD 1945 (naskah konsolidasi pasca-amandemen I–IV) — pasal-level.
- UU Nomor 1 Tahun 2022 tentang Hubungan Keuangan antara Pemerintah Pusat dan Pemerintahan
  Daerah (HKPD) — pasal-level + daftar pasal yang dicabut.

Fase B — Opsional (bila sumber tersedia):
- UU 12/2011 (Pembentukan Peraturan Perundang-undangan) dan UU 13/2022 (perubahannya).

Di luar ruang lingkup: scraping massal baru, vector DB, L4 pointer paparan (task terpisah).

## 3. Langkah

1. Simpan berkas resmi (PDF/HTML resmi JDIH/BPK) ke `storage/raw_documents/legal/` dan catat
   `sha256` + URL + tanggal unduh di `storage/legal/sources.json`.
2. Ekstrak teks (`pdftotext`/PyMuPDF; bila hasil scan → OCR RunPod sesuai Protokol §13) dan
   simpan markdown bersih di tempat yang sama; **jangan** menyalin teks tanpa sumber.
3. Perluas `build_legal_registry.py`: parser pasal generik (termasuk pola “Pasal 18A/18B” untuk
   UUD), dan entri `laws` baru: `UUD-1945`, `UU-1-2022`.
4. Untuk HKPD: ekstrak pasal pencabutan (frasa “dicabut dan dinyatakan tidak berlaku”) menjadi
   `revocations` yang bisa di-query — menggantikan dugaan dari teks paparan.
5. Perbarui `coverage.missing_texts` (hapus yang sudah lengkap) dan `verify_output.py`
   (wajib `UUD-1945` ≥37 pasal dan `UU-1-2022` pasal_level).
6. Jalankan ulang verifikasi L3 (`run_semantic.py --merge-only`) pada 9 kartu pilot; rujukan
   HKPD harus berubah dari WARNING menjadi tervalidasi (pasal ada/tidak ada).

## 4. Kriteria Selesai

- [x] `storage/legal/sources.json` memuat sumber resmi + sha256 + URL + tanggal.
- [x] `storage/legal/registry.json` memuat `UUD-1945` (pasal 1–37 + 18A/18B) dan `UU-1-2022`
      (seluruh pasal), masing-masing dengan `pasal_count`.
- [x] `revocations` HKPD memuat daftar pasal UU 23/2014 yang dicabut, dengan rujukan pasal HKPD.
- [x] `run_semantic.py --merge-only` tidak lagi menghasilkan `TIDAK_TERDAFTAR` untuk
      “UU 1/2022”; pasal yang tidak ada terdeteksi sebagai ERROR.
- [x] `pytest tests -q` hijau dan `verify_output.py` lolos dengan pemeriksaan registry baru.
- [x] README/AGENTS diperbarui (cakupan & perintah).

## 5. Risiko

- **Otentisitas sumber**: hanya terima naskah resmi (JDIH/BPK/LNRI); catat URL & hash.
- **Amandemen UUD**: gunakan naskah konsolidasi; bedakan pasal asli vs hasil amandemen.
- **Kualitas ekstraksi**: PDF scan bisa menghasilkan salah baca pasal/angka; gunakan gerbang
  token (seperti konversi PPTX) dan tinjau manual pada pasal kunci.
- **Scope creep**: L4 (pointer paparan) tidak dikerjakan di task ini.

## 6. Bukti Penyelesaian (2026-10-23)

**Sumber resmi** (`storage/raw_documents/legal/`, provenance di `storage/legal/sources.json`):

| Hukum | Berkas | Halaman | sha256 | URL |
| :--- | :--- | ---: | :--- | :--- |
| UUD-1945 | `uud-1945-konsolidasi.pdf` | 28 | `6d629da7bdbec439629899c30ffea9df0aba842bf2406fad8ff6cc393edd3854` | `https://peraturan.bpk.go.id/Download/92288/UUD45_SatuNaskah.pdf` (detail `Details/101646`) |
| UU-1-2022 | `uu-1-2022-hkpd.pdf` | 143 | `f16e323bef2c05a5185f437026618b0105ed2ff415cc1a9a4524883138101854` | `https://peraturan.bpk.go.id/Download/189520/UU%20Nomor%201%20Tahun%202022.pdf` (detail `Details/195696`) |

**Registry** (`storage/legal/registry.json`):
- `UU-23-2014` 411 pasal (tidak berubah), `UUD-1945` **72 pasal** (37 + 35 hasil amandemen,
  termasuk 18A/18B), `UU-1-2022` **193 pasal**, katalog BPK 541 entri.
- `UU-1-2022.revocations` (Pasal 189 ayat (1)) mencabut: UU 33/2004, UU 28/2009, ketentuan
  UU 11/2020, dan **12 pasal UU 23/2014** — 1 (angka 30, 38, 47–49), 245, 279, 285 ayat (2)
  huruf a angka 1–4, 288–291, 296, 302, 324, 325 — plus kutipan verbatim.
- `parse_audit.heading_ocr_variants` HKPD mencatat 8 varian OCR yang dinormalisasi
  (`Pasa1 10`, `Pasal 2 1`, `PasaL 27`, `Pasal 3 1`, `Pasa1 32`, `pasal 52`, `Pasal T2`,
  `Pasal L77`); `missing_numeric` kosong untuk kedua naskah.

**Gerbang:**
- `pytest tests -q` → **91 passed** (82 lama + 9 baru: parser OCR, batas Penjelasan,
  pencabutan, atribusi multi-UU, status pencabutan).
- `verify_output.py` → `✅ Verifikasi lolos: 17 dokumen, manifest, INDEX, dan verdict konsisten`
  (termasuk gerbang baru UUD ≥37/18A/18B, HKPD 193 + revocations, hash sumber).
- `run_semantic.py --merge-only` → `9 kartu, 14 temuan`; peringatan
  `UU No. 1 Tahun 2022 tidak terdaftar` hilang dari kartu hlm 13. Temuan yang tersisa adalah
  kutipan/angka model yang memang tidak verbatim.

**Tindak lanjut 2026-10-24:** UU 15/2019 (BPK 121716) dan UU 13/2022 (BPK 212810)
diimpor pasal-level lewat spec — masing-masing **2 pasal** (Pasal I–II, pola Romawi);
pasal bernomor di dalam Pasal I adalah kutipan UU 12/2011. Registry kini 8 hukum dan
`coverage.missing_texts` **kosong**. Rincian: `workspace/paparan-uu23-2026/storage/reports/reference-triage.md` §13.
