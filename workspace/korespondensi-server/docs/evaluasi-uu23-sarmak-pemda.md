# Modul Sarmak Pemda & Matriks DIM Daerah (`evaluasi-uu23`) — Panduan Handover

**Cakupan:** Modul "Sarmak Pemerintah Daerah" — 16 Pemda / 19 berkas otentik + Matriks DIM Daerah 201 butir —
beserta konsumennya di aplikasi **Korespondensi Server** (backend FastAPI + frontend React/Vite).
**Status:** Aktif (Fase 2 selesai) · **Tanggal:** 2026-10-12
**Tujuan:** Agar agent/pengembang lain dapat memahami, menjalankan, dan memodifikasi modul ini tanpa menebak.

> [!IMPORTANT]
> Direktori `workspace/` **digitignore** pada repo root `/home/aseps/MCP`. Perubahan kode di sini **tidak muncul**
> di `git status` root. Dokumen ini adalah sumber pengetahuan durable untuk area tersebut.

---

## 1. Ringkasan Fungsional

Modul ini menyajikan **Saran & Masukan (Sarmak) dari 16 Pemerintah Daerah** terkait revisi UU No. 23/2014 dalam dua bentuk:

1. **Intelijen Korespondensi** — tab **🏢 Sarmak Pemda (Daerah)** pada halaman Korespondensi. Menampilkan **16 baris**
   (satu per Pemda, dikonsolidasikan dari 19 berkas otentik) dengan modal detail berisi butir usulan, pasal terdampak,
   daftar seluruh berkas, ukuran, SHA-256, dan tautan unduh Google Drive.
2. **Matriks DIM Daerah** — halaman mandiri berisi **201 butir** Daftar Inventarisasi Masalah (Taksonomi 7 Pilar DIM v2.0),
   dapat difilter per daerah / pilar / disposisi, dan di-deep-link dari setiap baris Korespondensi.

Angka acuan (jangan tertukar):

| Kuantitas | Nilai | Sumber |
| :--- | :---: | :--- |
| Entitas Pemda unik | **16** | `master_dim_pemda_uu23.json :: total_daerah` |
| Berkas otentik | **19** | `index_sarmak_daerah.json :: total` |
| Butir DIM Daerah | **201** | `master_dim_pemda_uu23.json :: total_seluruh_dim` |
| Butir DIM K/L (pembanding) | 109 | `master_dim_24_kl_uu23.json :: total_seluruh_dim` |

> Index bersifat **per-berkas (19)**; konsolidasi ke **16 baris** dilakukan di **layer API**, bukan di berkas index.

---

## 2. Peta File & Data

### 2.1 Kode

| Peran | Path | Baris |
| :--- | :--- | ---: |
| Backend router (semua endpoint UU23, termasuk Sarmak Pemda) | `workspace/korespondensi-server/src/routers/evaluasi_uu23.py` | 1563 |
| Frontend — halaman Korespondensi (tab Sarmak Pemda) | `frontend/src/pages/evaluasi-uu23/KorespondensiPage.tsx` | 623 |
| Frontend — halaman Matriks DIM Daerah | `frontend/src/pages/evaluasi-uu23/DimDaerahPage.tsx` | 653 |
| Frontend — registrasi route | `frontend/src/App.tsx` | 68 |
| Frontend — menu sidebar | `frontend/src/components/Sidebar.tsx` | 328 |
| Generator index relasi + korespondensi | `/home/aseps/MCP/scripts/build_pemda_gdrive_relational_index.py` | 571 |
| Generator Grand Master DIM | `/home/aseps/MCP/scripts/generate_all_pemda_dim_master.py` | 424 |
| Uji integrasi | `/home/aseps/MCP/scripts/test_pemda_audit_and_dim.py` | 92 |

### 2.2 Data

| Artefak | Path | Catatan |
| :--- | :--- | :--- |
| Berkas otentik (PDF/DOCX) | `storage/reports/gdrive_materi_uu23/Sarmak Pemerintah Daerah/` | 19 berkas, 14.09 MB, SHA-256 terverifikasi |
| Master relasi GDrive | `storage/reports/master_index_relasi_pemda_gdrive.json` | `metadata.terakhir_sinkronisasi` dipakai untuk staleness |
| Index korespondensi | `storage/reports/index_sarmak_daerah.json` | `{total:19, records:[…]}` — konsumen backend |
| Legacy index | `storage/reports/index_sarmak_pemda_gdrive.json` | array `enriched_items` (kompatibilitas) |
| Grand Master DIM | `storage/reports/master_dim_pemda_uu23.json` (+ `.md`) | 201 butir, 16 daerah |
| Input manual DIM | `storage/reports/sarmak_manual_parsed.json` | dipakai generator DIM |

### 2.3 Alur Data

```mermaid
flowchart TD
    RAW["Berkas PDF/DOCX otentik<br/>gdrive_materi_uu23/Sarmak Pemerintah Daerah/"]
    REG["MASTER_REGISTRY (19 entri)<br/>build_pemda_gdrive_relational_index.py"]
    REL["master_index_relasi_pemda_gdrive.json<br/>(+ metadata.terakhir_sinkronisasi)"]
    KOR["index_sarmak_daerah.json<br/>{total:19, records}"]
    MPARSED["sarmak_manual_parsed.json"]
    DIM["master_dim_pemda_uu23.json<br/>(201 butir, 16 daerah)"]

    RAW --> REG
    REG --> REL
    REG --> KOR
    REL --> DIMG["generate_all_pemda_dim_master.py"]
    MPARSED --> DIMG
    DIMG --> DIM

    KOR --> BE["Backend: evaluasi_uu23.py<br/>/api/uu23/korespondensi (grouping 16)"]
    DIM --> BE2["Backend: /api/uu23/dim-daerah/*"]
    BE --> FE["KorespondensiPage.tsx (tab Sarmak Pemda)"]
    BE2 --> FE2["DimDaerahPage.tsx"]
    BE -. deep-link .-> FE2
```

---

## 3. Pipeline Data (Generator)

### 3.1 `build_pemda_gdrive_relational_index.py`

- **Input:** `MASTER_REGISTRY` (hardcoded 19 entri: daerah, file_id, nomor_surat, tanggal, penandatangan, hal, lokus_utama, pasal_terdampak) + berkas lokal untuk SHA-256.
- **Output:** `master_index_relasi_pemda_gdrive.json`, `index_sarmak_pemda_gdrive.json`, `index_sarmak_daerah.json`, dan **regenerasi** `docs/00-meta/index-sarmak-pemda-uu23.md`.
- **`split_annotation()`** memisah anotasi `(...)` dari `nomor_surat` menjadi field `catatan` (mis. `100/1108` + `"Lampiran Matriks"`).
- Tiap record `index_sarmak_daerah.json` membawa: `daerah`, `id_pemda`, `filename`, `format`, `nomor_surat`, `catatan`, `dim_link`, `butir_usulan`, `pasal_terdampak`, `file_url`, `file_download_url`, `file_sha256`, `size`.

### 3.2 `generate_all_pemda_dim_master.py`

- **Input:** `master_index_relasi_pemda_gdrive.json` (lookup metadata) + `sarmak_manual_parsed.json` (butir usulan mentah).
- **Output:** `master_dim_pemda_uu23.json` + `master_dim_pemda_uu23.md` (201 butir; klasifikasi 7 Pilar + disposisi rule-based).
- `nomor_surat` bersumber dari master relasi (sudah bersih) dan `catatan` ikut dipropagasikan.

### 3.3 Cara Menjalankan (urutan penting)

```bash
cd /home/aseps/MCP
python3 scripts/build_pemda_gdrive_relational_index.py   # 1. index relasi + korespondensi
python3 scripts/generate_all_pemda_dim_master.py          # 2. Grand Master DIM (butuh output langkah 1)
```

> [!WARNING]
> Langkah 1 **menimpa** `docs/00-meta/index-sarmak-pemda-uu23.md` (generated). Dokumentasi frontend/kontrak tinggal di
> `docs/02-architecture/19-korespondensi-dim-daerah-frontend.md` (root repo) — dokumen itu tidak di-generate.

---

## 4. Kontrak API Backend

Semua di `src/routers/evaluasi_uu23.py` (prefix `/api/uu23`).

### 4.1 `GET /korespondensi`

Response (potongan):

```jsonc
{
  "status": "success",
  "total": 72,                        // KL 26 + Daerah 16 + Eksternal 30
  "total_sarmak_kl": 26,
  "total_sarmak_daerah": 16,          // SUDAH terkonsolidasi per Pemda
  "total_surat_eksternal": 30,
  "sarmak_daerah_meta": { /* lihat 4.3 */ },
  "data": [ /* SARMAK_KL | SARMAK_DAERAH | SURAT_EKSTERNAL */ ]
}
```

Record `SARMAK_DAERAH` (hasil grouping) `_load_sarmak_daerah_index()` → grouping:

- Grup per `daerah` (fallback: `dari` tanpa prefix `"Pemerintah "`).
- Field: `daerah, id, unique_id, kategori, kategori_label, dari, nomor_surat, catatan, tanggal_surat, tahun_arsip,
  penandatangan, hal, disposisi, total_files, file_url, file_download_url, file_sha256, size, dim_link,
  butir_usulan[] (union), pasal_terdampak[] (union),
  all_files[] = [{filename, tipe, size, gdrive_url, gdrive_download_url}]`.
- 3 Pemda ber-berkas ganda: **Kab. Kulon Progo**, **Prov. Kalimantan Barat**, **Prov. Jawa Timur**.

### 4.2 `GET /dim-daerah/*`

| Endpoint | Response ringkas |
| :--- | :--- |
| `/dim-daerah/summary` | `{status, judul, total_daerah:16, total_seluruh_dim:201, daftar_daerah[], ringkasan_disposisi{APPROVED:176, PARKING_LOT:25}, gdrive_folder_url}` |
| `/dim-daerah/items?daerah=&pilar=&disposisi=&search=&page=&page_size=` | `{status, total, page, page_size, data[]}` — `page_size=0` = seluruh 201 |
| `/dim-daerah/export/json` | unduh `master_dim_pemda_uu23.json` |
| `/dim-daerah/export/markdown` | unduh `master_dim_pemda_uu23.md` |

### 4.3 Kontrak `sarmak_daerah_meta` (validasi + staleness)

Dibuat oleh `_load_sarmak_daerah_index()`. Validasi tiap record terhadap `SARMAK_DAERAH_REQUIRED_KEYS`
(`id, unique_id, kategori, dari, nomor_surat, tanggal_surat, hal, dim_link, butir_usulan, pasal_terdampak, file_url`).

```json
{
  "status": "ok",                 // ok | warning (ada record invalid) | error (file hilang/korup)
  "total_records": 19,
  "invalid_records": 0,
  "terakhir_sinkronisasi": "2026-10-12 13:22:32",  // dari metadata master relasi; fallback mtime berkas
  "is_stale": false,              // true bila usia > staleness_days
  "staleness_days": 30,           // konstanta SARMAK_DAERAH_STALENESS_DAYS
  "age_days": 0,
  "source_file": "/home/aseps/MCP/storage/reports/index_sarmak_daerah.json"
}
```

File hilang / JSON korup **tidak lagi gagal senyap** — mengembalikan `status: "error"` + `message`.

---

## 5. Frontend

Dev port **3005** (`npm run dev`), proxy Vite `/api` → `http://localhost:8082` (`frontend/vite.config.ts`).

### 5.1 Route

| Route | Komponen | Endpoint | Fungsi |
| :--- | :--- | :--- | :--- |
| `/evaluasi-uu23/korespondensi` | `KorespondensiPage.tsx` | `GET /api/uu23/korespondensi` | Tab **🏢 Sarmak Pemda** + tab K/L & Register |
| `/evaluasi-uu23/dim-daerah` | `DimDaerahPage.tsx` | `/api/uu23/dim-daerah/summary` + `/items` | Matriks 201 butir |

Registrasi route di `App.tsx` (baris ~45), menu sidebar di `Sidebar.tsx` ("8. Matriks DIM Daerah").

### 5.2 Perilaku yang perlu diketahui

- **Badge tab Sarmak Pemda:** `{countDaerah} Pemda • {totalBerkasDaerah} Berkas` → **16 • 19**.
- **Badge baris:** `{total_files} berkas` muncul pada Pemda dengan berkas > 1.
- **Badge sinkronisasi (header):** 🟢 `Sinkron: <tanggal>` · 🟡 `⚠️ Data mungkin basi` / `status: warning` · 🔴 `Index Daerah gagal dimuat`
  (dibaca dari `sarmak_daerah_meta`).
- **Modal detail:** menampilkan butir_usulan (chips), pasal_terdampak (chips), `catatan`, blok "Berkas Otentik"
  (jumlah berkas, ukuran berkas utama, SHA-256, tombol Unduh), dan daftar `all_files` dengan ikon buka/unduh per berkas.
- **Deep-link:** `DimDaerahPage` membaca `?daerah=<nama>` dan langsung mengaktifkan filter. `dim_link` di setiap record
  di-generate sebagai `/evaluasi-uu23/dim-daerah?daerah=<daerah>`. 16/16 parameter tervalidasi cocok dengan `daftar_daerah`.

Tipe data frontend: `ExtendedKorespondensiItem` + `SarmakDaerahMeta` di `KorespondensiPage.tsx`.

---

## 6. Cara Memodifikasi dengan Aman

1. **Menambah / mengubah berkas Pemda** → edit `MASTER_REGISTRY` di `build_pemda_gdrive_relational_index.py`,
   lalu jalankan **kedua** generator (Bagian 3.3). Jangan mengedit `index_sarmak_daerah.json` manual (generated).
2. **Mengubah aturan konsolidasi** (grouping, field `all_files`, union butir/pasal) → edit `get_korespondensi_uu23`
   (± baris 698–745 di `evaluasi_uu23.py`). **Pertahankan index tetap 19**; konsolidasi hanya di API.
3. **Menambah pilar / disposisi DIM** → sesuaikan `PILAR_OPTIONS` / `DISPOSISI_OPTIONS` di `DimDaerahPage.tsx`
   dan `getPilarBadge`/`getDisposisiBadge`.
4. **Mengubah ambang staleness** → konstanta `SARMAK_DAERAH_STALENESS_DAYS` di header `evaluasi_uu23.py`.
5. **Backend auto-reload:** `src/main.py` menjalankan uvicorn dengan `reload=True` → perubahan router langsung aktif
   tanpa restart manual. Untuk restart paksa: `sudo systemctl restart korespondensi-server.service`.

---

## 7. Verifikasi & Pengujian

```bash
cd /home/aseps/MCP

# 1. Uji integritas data & DIM (5 tes)
python3 scripts/test_pemda_audit_and_dim.py         # harap: 5/5 PASSED (index tetap 19)

# 2. Kontrak API (backend harus hidup di :8082)
curl -s localhost:8082/api/uu23/korespondensi | python3 -m json.tool | head
curl -s localhost:8082/api/uu23/dim-daerah/summary
curl -s "localhost:8082/api/uu23/dim-daerah/items?page_size=0"

# 3. Frontend
cd workspace/korespondensi-server/frontend
npx tsc --noEmit && npm run build
```

Ekspektasi: `total_sarmak_daerah == 16`, `sarmak_daerah_meta.status == "ok"` & `invalid_records == 0`,
`total_daerah == 16`, `total_seluruh_dim == 201`, tsc exit 0, build sukses.

---

## 8. Riwayat Perubahan (Change Log)

### Fase 1 — Fungsional

| Perubahan | Alasan | Bukti |
| :--- | :--- | :--- |
| Tambah `DimDaerahPage.tsx`, route `dim-daerah` (`App.tsx`), menu `Sidebar.tsx` | `dim_link` 19 record menuju route tak terdaftar → tombol DIM nyasar ke `/dashboard`; `/api/uu23/dim-daerah/*` endpoint yatim | tsc exit 0; build sukses; curl summary/items 200 |
| Extend `ExtendedKorespondensiItem` + modal (butir_usulan, pasal_terdampak, ukuran, SHA-256, unduh) | enrichment sudah dikirim API tetapi belum dirender | 19/19 record lengkap field |

### Fase 2 — Konsolidasi & Hardening

| Perubahan | Alasan | Bukti |
| :--- | :--- | :--- |
| Konsolidasi API 19 berkas → 16 baris (`all_files` ala K/L) | hilangkan kesan duplikat (Kulon Progo/Kalbar/Jatim 2 baris) | curl → `total_sarmak_daerah == 16`; index tetap 19 |
| Validasi skema + `sarmak_daerah_meta` + badge staleness UI | cegah kegagalan senyap & deteksi index basi | curl → `meta.status == "ok"` |
| Pisah `nomor_surat` → `catatan` (`split_annotation`) | metadata bersih untuk pencocokan; anotasi tetap tampil | 3 record beranotasi terpisah; DIM `nomor_surat` bebas kurung |
| Regenerasi index & DIM master | sinkronkan generator dengan skema baru | `test_pemda_audit_and_dim.py` → 5/5 PASSED |

---

## 9. Catatan Penting (Gotchas)

- **`workspace/` gitignored** di repo root → perubahan di sini tidak masuk version control root.
- **Index tetap 19** — jangan "memperbaiki" `index_sarmak_daerah.json` agar 16; konsolidasi ada di API.
- **Doc generated** `docs/00-meta/index-sarmak-pemda-uu23.md` ditimpa tiap regenerasi; dokumentasi durable ada di
  `docs/02-architecture/19-korespondensi-dim-daerah-frontend.md`.
- **Urutan generator penting** — DIM master bergantung pada output master relasi.
- **`page_size=0`** pada `/dim-daerah/items` = ambil seluruh 201 butir (dipakai frontend untuk filter client-side).
- **Multiple worker:** proses `main.py --mode web` berjalan dengan relasi uvicorn reloader; jangan bingung melihat 2 PID
  (`813` parent, `79522` worker) — itu normal.

## Referensi

- Arsitektur portal (root repo): `docs/02-architecture/15-sistem-evaluasi-uu23-portal.md`
- Kontrak frontend (root repo): `docs/02-architecture/19-korespondensi-dim-daerah-frontend.md`
- Registry data (generated): `docs/00-meta/index-sarmak-pemda-uu23.md`
- README backend: `workspace/korespondensi-server/README.md`

---

*Last Updated: 2026-10-12*
