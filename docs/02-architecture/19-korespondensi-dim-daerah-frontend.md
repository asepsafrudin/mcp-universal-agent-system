# 19. Korespondensi & Matriks DIM Daerah — Integrasi Frontend

> Kontrak route ↔ komponen ↔ API untuk modul Sarmak Pemda (`evaluasi-uu23`): konsolidasi 19 berkas → 16 baris, validasi skema, dan penanda index basi.

---

## Overview

Modul **Sarmak Pemerintah Daerah** (16 Pemda, 19 berkas otentik) memiliki dua konsumen di aplikasi
`workspace/korespondensi-server` (React + Vite; dev port `3005`; proxy `/api` → `http://localhost:8082`):

1. Tab **🏢 Sarmak Pemda** pada halaman Korespondensi.
2. Halaman **Matriks DIM Daerah** (201 butir, Taksonomi 7 Pilar).

> Catatan: direktori `workspace/` bersifat *gitignored* pada repo root, sehingga perubahan kode
> backend/frontend tidak muncul di `git status` root. Dokumen ini adalah sumber durable — berkas
> `docs/00-meta/index-sarmak-pemda-uu23.md` **di-generate ulang** oleh
> `scripts/build_pemda_gdrive_relational_index.py` dan hanya menautkan ke dokumen ini.

## 🗺️ Route & Komponen

| Route | Komponen | Endpoint API | Fungsi |
| :--- | :--- | :--- | :--- |
| `/evaluasi-uu23/korespondensi` | `pages/evaluasi-uu23/KorespondensiPage.tsx` | `GET /api/uu23/korespondensi` | Tab Sarmak Pemda: **16 baris** (satu per Pemda) + modal seluruh berkas & butir/pasal |
| `/evaluasi-uu23/dim-daerah` | `pages/evaluasi-uu23/DimDaerahPage.tsx` | `GET /api/uu23/dim-daerah/summary`, `GET /api/uu23/dim-daerah/items` | Matriks 201 butir DIM (filter daerah / 7 Pilar / disposisi, paginasi 15/hal) |
| `/evaluasi-uu23/dim-daerah/export/json` | — (unduhan) | `GET /api/uu23/dim-daerah/export/json` | Unduh `master_dim_pemda_uu23.json` |

Registry route: `frontend/src/App.tsx`; menu sidebar: `frontend/src/components/Sidebar.tsx`.

## 🔗 Deep-Link

Setiap record `storage/reports/index_sarmak_daerah.json` membawa
`dim_link = /evaluasi-uu23/dim-daerah?daerah=<nama>`. `DimDaerahPage` membaca
`useSearchParams().get('daerah')` dan mengaktifkan filter Pemda secara otomatis.
Seluruh parameter `?daerah=` tervalidasi **cocok persis** dengan `daftar_daerah` pada
`storage/reports/master_dim_pemda_uu23.json`.

## 🧮 Aturan Konsolidasi (19 berkas → 16 baris)

Dilakukan di **layer API** (`get_korespondensi_uu23`, bukan pada berkas index — index tetap 19 record):

- Record dikelompokkan per `daerah` (fallback: `dari` tanpa prefix `"Pemerintah "`).
- Satu baris per Pemda dengan `all_files = [{filename, tipe, size, gdrive_url, gdrive_download_url}]`.
- `butir_usulan` & `pasal_terdampak` per-Pemda digabung (union unik, terurut).
- `total_files` = jumlah berkas; `nomor_surat`/`tanggal_surat`/`penandatangan` dari berkas utama (pertama).
- 3 Pemda ber-berkas ganda: Kab. Kulon Progo, Prov. Kalimantan Barat, Prov. Jawa Timur.

Frontend menampilkan badge `{countDaerah} Pemda • {totalBerkasDaerah} Berkas` (16 • 19) dan badge
`{total_files} berkas` pada baris Pemda ber-berkas >1.

## 🛡️ Validasi Skema & Penanda Staleness

Helper `_load_sarmak_daerah_index()` memvalidasi setiap record terhadap
`SARMAK_DAERAH_REQUIRED_KEYS` (`id, unique_id, kategori, dari, nomor_surat, tanggal_surat, hal, dim_link, butir_usulan, pasal_terdampak, file_url`).
File hilang / JSON korup tidak lagi gagal senyap, melainkan mengembalikan `status: error`.

Response `GET /api/uu23/korespondensi` menyertakan objek `sarmak_daerah_meta`:

```json
{
  "status": "ok",                     // ok | warning (ada record invalid) | error (file hilang/korup)
  "total_records": 16,
  "invalid_records": 0,
  "terakhir_sinkronisasi": "2026-10-12 13:xx:xx",  // dari metadata master_index_relasi (fallback mtime berkas)
  "is_stale": false,                  // true bila umur > staleness_days
  "staleness_days": 30,
  "age_days": 0,
  "source_file": "…/index_sarmak_daerah.json"
}
```

Frontend menampilkan badge di header: 🟢 `Sinkron: <tanggal>` · 🟡 `⚠️ Data mungkin basi` /
`status: warning` · 🔴 `Index Daerah gagal dimuat`.

## 🧾 Nomor Surat & Catatan

`scripts/build_pemda_gdrive_relational_index.py` memisahkan anotasi dalam tanda kurung dari nomor
surat otentik (`split_annotation`) menjadi field `catatan`. Contoh:

| Sebelum | `nomor_surat` | `catatan` |
| :--- | :--- | :--- |
| `100/1108 (Lampiran Matriks)` | `100/1108` | Lampiran Matriks |
| `100.2.1/180/RO-PEM (Matriks Revisi)` | `100.2.1/180/RO-PEM` | Matriks Revisi |
| `100.1.4.2/4014/011.2/2025 (Matriks)` | `100.1.4.2/4014/011.2/2025` | Matriks |

`catatan` dipropagasikan ke `index_sarmak_daerah.json` (via API) dan `master_dim_pemda_uu23.json`
(via `generate_all_pemda_dim_master.py`, dibaca dari `master_index_relasi_pemda_gdrive.json`).

## 🧭 Traceability Log

| Tanggal | Perubahan | Alasan | Bukti |
| :--- | :--- | :--- | :--- |
| 2026-10-12 | **Fase 1** — tambah `DimDaerahPage.tsx`, route `dim-daerah` (`App.tsx`), menu `Sidebar.tsx` | `dim_link` 19 record menuju route tak terdaftar → tombol DIM nyasar ke `/dashboard`; `/api/uu23/dim-daerah/*` endpoint yatim | `npx tsc --noEmit` exit 0; `npm run build` sukses; `curl` summary/items 200 |
| 2026-10-12 | **Fase 1** — extend `ExtendedKorespondensiItem` + modal (butir_usulan, pasal_terdampak, ukuran, SHA-256, unduh) | enrichment sudah dikirim API tetapi belum dirender | 19/19 record lengkap field |
| 2026-10-12 | **Fase 2** — konsolidasi API 19 berkas → 16 baris (`all_files` ala K/L) | hilangkan kesan duplikat (Kulon Progo/Kalbar/Jatim 2 baris) | `curl` → `total_sarmak_daerah == 16`; index tetap 19 |
| 2026-10-12 | **Fase 2** — validasi skema + `sarmak_daerah_meta` (staleness) + badge UI | cegah kegagalan senyap & deteksi index basi | `curl` → `sarmak_daerah_meta.status == "ok"` |
| 2026-10-12 | **Fase 2** — pisah `nomor_surat` → `catatan` di generator | metadata bersih untuk pencocokan; anotasi tetap tampil | 3 record beranotasi terpisah; DIM `nomor_surat` bebas kurung |
| 2026-10-12 | **Fase 2** — regenerasi `master_index_relasi`, `index_sarmak_*`, `master_dim_pemda_uu23` | sinkronkan generator dengan skema baru | `scripts/test_pemda_audit_and_dim.py` → 5/5 PASSED |

## Referensi

- Registry data: [`00-meta/index-sarmak-pemda-uu23.md`](../00-meta/index-sarmak-pemda-uu23.md) (generated)
- Arsitektur portal: [`15-sistem-evaluasi-uu23-portal.md`](./15-sistem-evaluasi-uu23-portal.md)
- Generator: `scripts/build_pemda_gdrive_relational_index.py`, `scripts/generate_all_pemda_dim_master.py`
- Uji: `scripts/test_pemda_audit_and_dim.py`

---

*Last Updated: 2026-10-12*
