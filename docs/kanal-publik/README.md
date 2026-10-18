# Kanal Publik — Spesifikasi & Kebijakan

> Dokumentasi ini menjelaskan **batas publik vs internal** dan cara mengelola materi
> yang tampil ke pihak luar ("keluar"). Artefak publik itu sendiri berada di
> **`public/`** (lihat [`public/README.md`](../../public/README.md)).

## Prinsip

1. **Single public surface** — satu tempat (`public/`) untuk semua materi keluar.
2. **Manifest sebagai sumber kebenaran** — daftar artefak publik = `public/manifest.json`; bukan tautan yang tersebar.
3. **Batas tegas** — materi internal tidak boleh bocor ke `public/`; materi publik tidak disimpan di folder internal.
4. **Tanpa data pribadi (PII)** — divalidasi otomatis oleh generator.
5. **Idempoten** — generator deterministik; aman dijalankan berulang.

## Publik vs Internal

| Klasifikasi | Lokasi | Contoh |
|---|---|---|
| Publik (keluar) | `public/` | laporan, dashboard, policy brief, hasil build yang dipublikasikan |
| Narasi/spesifikasi publik | `docs/kanal-publik/` | dokumen ini |
| Internal | `scripts/`, `configs/`, `core/`, `servers/`, `services/`, `storage/`, `infrastructure/`, `tasks/` | kode, konfigurasi, data mentah, kredensial |

## Alur Publikasi

1. Hasilkan/letakkan artefak (mis. `scripts/generate_satria_dashboard.py`, `scripts/render_formal_report.py`).
2. Daftarkan di `public/manifest.json` (isi `publish_to` bila berkas harus disalin ke `public/assets/`).
3. Jalankan:

   ```bash
   python3 scripts/publish_public.py
   ```

   → menyalin aset, merender `public/index.html`, memvalidasi PII, dan menandai sumber yang hilang.
4. Tinjau peringatan, lalu commit.

## Sumber Artefak (generator)

| Artefak | Generator | Kanal |
|---|---|---|
| Dashboard SATRIA | `scripts/generate_satria_dashboard.py` | `public/assets/satria-dashboard.html` |
| Matriks Komparasi UU23 | `scripts/build_matriks_komparasi_uu23.py` (+ pipeline) | `public/assets/matriks-komparasi-uu23.html` |
| Matriks Komparasi Perubahan UU23 (redline v4) | `scripts/enrich_sarmak_bidang.py` → `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py` → `scripts/render_matriks_html.py` (lihat `workspace/korespondensi-server/docs/PIPELINE_MATRIKS_KOMPARASI_REDLINE.md`) | `public/assets/matriks-komparasi-perubahan-uu23-redline.html` |
| Policy brief / laporan | `scripts/render_formal_report.py` | `public/assets/*.html` |

## Verifikasi

- Setiap `path` di manifest ada (generator gagal bila sumber hilang).
- Semua tautan di `public/index.html` resolve.
- PII scan bersih (atau peringatan ditinjau).
- `publish_public.py` idempoten.
