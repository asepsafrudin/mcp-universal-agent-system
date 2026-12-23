# Proposal: Modal Indeks & *Workbench* Verifikasi Visual Diff OCR `produk_hukum_bangda` pada `korespondensi-server`

> **Versi:** 1.0.0  
> **Tanggal:** 22 Desember 2026 (Selesai: 23 Desember 2026)  
> **Status:** Selesai Diimplementasikan (`TASK-362` — lihat [Laporan Implementasi](../../storage/reports/LAPORAN-IMPLEMENTASI-TASK-362-WORKBENCH-OCR-BANGDA-20261223.md))  
> **Target Aplikasi:** `workspace/korespondensi-server` (FastAPI `:8082` + React/Vite `:3005`) & Pipeline `apps/gdrive-index/`  
> **Task Terkait:** [`TASK-362`](../../tasks/02_completed/TASK-362-workbench-verifikasi-visual-ocr-produk-hukum-bangda.md) · [`TASK-363`](../../tasks/04_backlog/TASK-363-perbaikan-deteksi-baris-lebar-oar-ocr.md)  
> **Dokumen Terkait:** [`AGENTS.md`](../../AGENTS.md) · [`docs/04-operations/12-namespace-korpus-knowledge.md`](../04-operations/12-namespace-korpus-knowledge.md) · [`config/knowledge-namespaces.json`](../../config/knowledge-namespaces.json)

---

## 1. Latar Belakang & Tujuan

Pipeline `apps/gdrive-index/` telah mengekstrak 85 berkas PDF peraturan/kebijakan Google Drive (`storage/admin_data/gdrive_index/files/`, ~607 MB) menjadi indeks teks per halaman di `storage/admin_data/gdrive_index/ocr_text/*.json` (~3,8 MB) dan korpus Markdown siap-indeks di `storage/datasets/produk_hukum_bangda/*.md` (~3,7 MB, terdaftar pada namespace `puu:produk-hukum:ocr` di `knowledge_v2.db`).

Saat proses OCR dilengkapi ke seluruh halaman dokumen pindai (*scan*), muncul dua kebutuhan operasional:

1. **Akses UI Terpusat:** Pengguna `korespondensi-server` memerlukan modal indeks `Produk Hukum Bangda` untuk menelusuri dokumen, nomor peraturan, keterlibatan unit/jabatan Ditjen Bina Bangda, dan tautan Google Drive.
2. **Mitigasi *Noise* OCR & Gerbang Integritas (*HITL Gate*):** Halaman pindai yang buram atau bertabel rapat menghasilkan *typo* OCR yang dapat menurunkan presisi pencarian vektor di `knowledge_v2.db`. Selain itu, aturan proyek (`AGENTS.md`) melarang *ingestion* teks OCR ke PostgreSQL `knowledge_documents` sebelum konten Markdown diverifikasi integritasnya dan disetujui manusia.

Proposal ini merancang **Modal Indeks + *Workbench* Verifikasi Visual & Diff OCR** di `korespondensi-server` sebagai mekanisme kurasi *Human-in-the-Loop* (HITL) yang stabil, ringan, dan tahan *re-sync*.

---

## 2. Arsitektur Aliran Data & Isolasi Kurasi

Prinsip utama desain ini adalah **memisahkan hasil OCR mesin dari hasil kurasi manusia** agar tidak tertimpa ketika `apps/gdrive-index/ocr_scan_pdfs.py` dijalankan ulang (termasuk dengan `--force`).

```mermaid
flowchart LR
    PDF["storage/admin_data/gdrive_index/files/*.pdf<br/>(Sumber PDF Asli)"] --> OCR["ocr_scan_pdfs.py<br/>→ ocr_text/<file_id>.json"]
    PDF -- "Render 1 halaman PNG (fitz)" --> API["korespondensi-server FastAPI<br/>/api/produk-hukum/*"]
    OCR -- "Metadata + raw_ocr" --> API
    README["workspace/Gdrive-sync/.../README.md<br/>(Judul & Tautan Drive)"] --> API
    API <-- "Baca/Simpan kurasi per halaman" --> VER["storage/admin_data/gdrive_index/verified/<file_id>.json<br/>(Layer Kurasi HITL)"]
    OCR --> EXP["export_knowledge_corpus.py"]
    VER -- "Override teks halaman terverifikasi" --> EXP
    EXP --> DS["storage/datasets/produk_hukum_bangda/*.md"]
    DS --> KDB["knowledge_v2.db<br/>(namespace: puu:produk-hukum:ocr)"]
```

### Kontrak Layer Kurasi (`verified/<file_id>.json`)

Setiap berkas yang dikurasi menyimpan metadata terpisah di `storage/admin_data/gdrive_index/verified/<file_id>.json`:

- `schema_version`: `1`
- `file_id`: ID berkas GDrive (`^[A-Za-z0-9_-]{5,128}$`)
- `source_sha256`: Hash SHA-256 berkas PDF saat verifikasi dilakukan (jika PDF di Drive berubah, status verifikasi otomatis ditandai `stale` / perlu verifikasi ulang).
- `status`: `"unverified"` | `"in_progress"` | `"verified"` | `"stale"`
- `pages`: Peta nomor halaman → `{ "verified_text": "...", "raw_hash": "...", "verified_by": "...", "verified_at": "..." }`

---

## 3. Rancangan Backend (`workspace/korespondensi-server/src/`)

Menambahkan router baru `src/routers/produk_hukum.py` dan mendaftarkannya di `src/web_app.py`:

| Endpoint | Metode | Fungsi | Catatan Stabilitas & Keamanan |
|---|---|---|---|
| `/api/produk-hukum` | `GET` | Daftar ringkas indeks dokumen (nomor, judul, tanggal, unit Bangda, progres verifikasi) | *Pagination*, filter pencarian, filter status verifikasi; **tidak** mengirim isi teks penuh agar payload tetap kecil (<50 KB). Cache metadata di memori berbasis `mtime`. |
| `/api/produk-hukum/{file_id}` | `GET` | Detail dokumen + daftar halaman (`page`, `source`: `digital`/`ocr`, `raw_text`, `verified_text`, `status`) | Validasi `file_id` ketat (`^[A-Za-z0-9_-]{5,128}$`) dan `resolve_safe_path` untuk mencegah *path traversal*. |
| `/api/produk-hukum/{file_id}/page/{page}/image` | `GET` | Render 1 halaman PDF asli menjadi PNG (150 DPI) via PyMuPDF (`fitz`) | *On-demand* per 1 halaman saja (jauh lebih ringan daripada memuat seluruh PDF di `<iframe>`). |
| `/api/produk-hukum/{file_id}/page/{page}/verify` | `POST` | Simpan teks hasil koreksi user (`verified_text`) + status verifikasi halaman ke `verified/<file_id>.json` | Memerlukan auth/RBAC `korespondensi-server`; penulisan atomik (`.tmp` → `os.replace`). |
| `/api/produk-hukum/{file_id}/page/{page}/reocr` | `POST` | Jalankan ulang OCR untuk 1 halaman spesifik dengan engine pilihan (`oar` / `tesseract` / `doctr`) | Tidak menimpa `ocr_text/` utama; hasil dikembalikan ke UI sebagai kandidat pembanding (*diff*). |

Konfigurasi path sumber (`GDRIVE_INDEX_DIR`, `PRODUK_HUKUM_CORPUS_DIR`) dibaca melalui environment variable di `src/config.py` dengan fallback default ke `storage/admin_data/gdrive_index` dan `storage/datasets/produk_hukum_bangda`.

---

## 4. Rancangan Frontend (`workspace/korespondensi-server/frontend/src/`)

1. **Menu Tools & Modal Indeks (`ProdukHukumModal.tsx`):**
   - Dapat dibuka dari menu Tools / tombol khusus di UI `korespondensi-server`.
   - Kolom tabel ringkas: **No**, **Nomor**, **Judul / Nama Berkas**, **Tanggal** (tanggal penetapan peraturan), **Unit / Jabatan Bangda**, **Status Verifikasi**, dan **Aksi** (`Drive` & `Verifikasi / Detail`).
   - Menggunakan `@tanstack/react-query` dengan `enabled: isOpen` (lazy fetch hanya saat modal dibuka) dan pola kontainer *scrollable* (`ScrollableTableCard.tsx`, `max-h-[80vh]`, *sticky header*).
   - Menyediakan filter cepat: **"Semua"**, **"Belum Terverifikasi"**, **"Hanya Dokumen dengan Halaman OCR"**, dan **"Duplikat Hash (`sha256`)"** (untuk membantu mengaudit file yang salah penempatan/terduplikasi antar folder Google Drive).

2. ***Visual Verification & Diff Workbench* (Modal/Drawer Detail per Dokumen):**
   - **Navigasi Halaman Cerdas:** Tombol lompat langsung antar halaman bertanda `source: "ocr"` (`Prev OCR / Next OCR`) agar reviewer tidak membuang waktu pada halaman digital yang sudah bersih.
   - **Panel Kiri (Visual Asli):** Menampilkan gambar PNG halaman PDF dari endpoint `/image` dengan kontrol *zoom* dan *pan*.
   - **Panel Kanan (Editor + Diff View):**
     - **Mode Edit:** Editor teks untuk memperbaiki *typo* OCR (nomor surat, tahun, nama jabatan, tabel).
     - **Mode Diff:** Menampilkan *inline diff* antara `raw_ocr` (hasil mesin) dan `verified_text` (hasil koreksi user) atau hasil *re-OCR* engine alternatif.
   - **Keamanan Render (XSS & Prompt Injection Defense):** Seluruh teks OCR diperlakukan sebagai data pasif dan dirender sebagai teks/komponen React yang aman (tanpa `dangerouslySetInnerHTML` mentah).

---

## 5. Rencana Implementasi Bertahap

* **Fase 1 — Backend API & Layer Kurasi (`verified/`):**
  * Tambah konfigurasi path di `src/config.py`, router `src/routers/produk_hukum.py`, validasi `file_id`, renderer halaman PNG (`fitz`), dan penyimpanan atomik `verified/<file_id>.json`.
* **Fase 2 — Integrasi `export_knowledge_corpus.py`:**
  * Perbarui `apps/gdrive-index/export_knowledge_corpus.py` agar menggabungkan `verified/<file_id>.json` saat mengekspor ke `storage/datasets/produk_hukum_bangda/*.md`, serta menandai status verifikasi pada matriks.
* **Fase 3 — Frontend Modal Indeks & *Visual Diff Workbench*:**
  * Tambah komponen modal daftar + *workbench* *side-by-side* di `frontend/src/`, lengkapi dengan RBAC menu Tools dan *lazy fetch* React Query.
* **Fase 4 — Pengujian & Gate:**
  * Tambah unit/smoke test router (`tests/test_produk_hukum_router.py`), uji *path traversal* & sanitasi, uji `tsc --noEmit` + `vite build`, serta verifikasi `make gate`.

---

## 6. Risiko & Mitigasi

| Risiko | Dampak | Mitigasi |
|---|---|---|
| Hasil kurasi user tertimpa saat `ocr_scan_pdfs.py --force` | Hilangnya koreksi manual | Kurasi disimpan terpisah di `verified/<file_id>.json`, tidak pernah di `ocr_text/`. |
| PDF di Google Drive diperbarui setelah diverifikasi | Teks kurasi tidak cocok dengan PDF baru | Simpan `source_sha256` di `verified/<file_id>.json`; tandai `stale` otomatis bila hash berubah. |
| Duplikat berkas lintas folder Drive (`sha256` identik, `file_id` beda) | Kebingungan di tabel & verifikasi ganda | Deteksi grup `sha256` identik di backend, tampilkan badge `Duplikat Hash` untuk audit penempatan folder Drive. |
| 64 dokumen tidak ada di `README.md` / tanggal penetapan ganda | Judul generik (`SALINAN...`) atau salah tanggal lampiran | *Parser* judul melompati header kop menuju `TENTANG`; *parser* tanggal memprioritaskan blok penetapan sebelum `LAMPIRAN` dengan fallback tanggal Drive (`cache.json`) + normalisasi ISO untuk *sorting*. |
| PDF di `files/` belum punya JSON di `ocr_text/` | Endpoint `/api/produk-hukum` gagal (`FileNotFoundError`) | Tangani *graceful* dengan menampilkan status `"Belum di-OCR"`. |
| Payload modal berat saat korpus membesar | UI lambat / lag | Endpoint daftar hanya mengirim ringkasan metadata dengan *pagination*; gambar dan teks dimuat per dokumen/halaman. |
| XSS dari karakter/HTML di teks OCR | Eksekusi skrip di browser | Render teks/diff tanpa `dangerouslySetInnerHTML` mentah; sanitasi ketat di frontend. |

---

## 7. Pipeline Pembersihan Data (*Data Cleaning*) & Normalisasi Struktur Teks untuk Diff

Sebelum data ditampilkan ke modal frontend, skrip `apps/gdrive-index/build_clean_catalog.py` membangun katalog siap-tampil `storage/admin_data/gdrive_index/catalog_clean.json` dengan alur:

1. **Merge Prioritas Sumber:** `verified/<file_id>.json` (bila `source_sha256` cocok) → `ocr_text/<file_id>.json` → `README.md` → `cache.json`.
2. **Ekstraksi Field Kanonik:**
   - `jenis_produk` & `hierarki_level` (memprioritaskan pola nomor `/SJ`, `/ST`, `/KEP/BANGDA` dan header resmi sebelum mencocokkan sitasi `UNDANG-UNDANG`).
   - `nomor` (perbaikan *typo* OCR tahun seperti `202s` → `2025`).
   - `tentang` *(perihal)* (dari `README.md`, frasa `TENTANG`, atau `PERIHAL`, bebas kop `SALINAN MENTERI...`).
   - `tanggal_pengesahan`, `tanggal_iso`, `tanggal_sumber` (blok penetapan sebelum `LAMPIRAN` + fallback `cache.json`).
   - `pejabat_penandatangan` (ekstraksi jabatan & nama penandatangan pada blok akhir batang tubuh sebelum `LAMPIRAN`).
   - `unit_bangda`, `status_verifikasi`, `duplicate_of`, dan `quality_flags`.
3. **Normalisasi Struktur Teks untuk Tampilan & Diff:**
   - Konversi karakter *full-width* OCR via `NFKC` (mis. `ＳＡＬＩＮＡＮ` → `SALINAN`).
   - *Unwrap* baris terputus di tengah kalimat akibat tata letak PDF, serta pemformatan paragraf/indentasi konsisten pada *anchor* struktur (`TENTANG`, `Menimbang`, `Mengingat`, `MEMUTUSKAN`, `KESATU/KEDUA`, `Pasal`, `Ditetapkan di`, `LAMPIRAN`).
   - Di *Workbench* frontend, sediakan tombol **"Rapikan Struktur Teks"** dan gunakan algoritma *diff* berbasis LCS (*Longest Common Subsequence*) agar *Diff View* hanya menyorot perubahan substantif, bukan pergeseran nomor baris.

