# DESIGN — Alat Review Visual `storage/diff`

**Tanggal:** 2026-10-24
**Status:** implementasi + gate detektor lolos
**Bukan** halaman publikasi: artefak lokal, `storage/raw_documents/` dan citra halaman
tidak untuk tayang.

## 1. Brief

| Aspek | Keputusan |
| :--- | :--- |
| Persona | Analis/staf PUU yang memeriksa 17 bahan paparan halaman demi halaman. |
| Tujuan | Menemukan halaman bermasalah cepat; membandingkan citra sumber ↔ teks ekstraksi ↔ kartu L3 ↔ temuan. |
| Non-tujuan | Bukan pembaca dokumen final, bukan bahan rapat, bukan publikasi. |
| Tone | Alat kerja: tenang, padat, tanpa dekorasi berlebih. |
| Arah visual | “Cool paper”: latar hijau-abu tinted, aksen teal, tipografi serif untuk judul + sans untuk data. |

## 2. Arsitektur Informasi

1. **Indeks** (`index.html`) — ringkasan 17 dokumen, filter (cari, verdict, hanya bertemuan,
   cakupan lemah), tabel: halaman, verdict, E/W/I, cakupan, halaman lemah, OCR/Vision.
2. **Halaman dokumen** (`<slug>.html`) — topbar lengket: kembali, pilih dokumen, lompat
   halaman, prev/next, filter, jumlah tampil.
3. **Blok halaman** — satu kartu per halaman:
   - kiri: citra sumber (sticky, lazy, zoom −/+/pas, buka penuh);
   - kanan: tab Teks ekstraksi / Kartu L3 / Temuan;
   - kepala: jumlah temuan, arketipe, kata/karakter, penanda cakupan lemah.
4. **Temuan** — digabung dari sidecar L3 dan laporan rujukan, dideduplikasi berdasarkan
   (severity, kode, pesan); asal ditandai “halaman”/“kartu”. Setiap temuan menampilkan
   snippet konteks dan tombol **“Sorot di teks”** (menyorot sitasi di tab teks). Filter
   severity/asal tersedia di strip atas.
5. **Indeks actionable** — chip halaman “perlu dilihat” (temuan/cakupan lemah/OCR/vision)
   menaut langsung ke `#pgN`; sortir berdasarkan warning, jumlah halaman, atau cakupan.
   OCR/Vision dibaca dari `pdf_pages` maupun `slides`.
6. **Sanitasi tampilan** — `clean_display_text` membuang `<script>/<style>`, komentar HTML,
   tag inline (`<span>`, `<div>`, `<br>`, dst.), mengubah `<br>` menjadi baris, dan
   menghapus `**` lintas-baris yang tidak dirender. Data sumber tidak diubah; hanya
   lapisan tampilan diff.
7. **Sumber citra PPTX** — bila ada PDF pasangan bernama sama di folder sumber, citra
   diambil dari PDF itu (ekspor PowerPoint lebih rapi daripada konversi soffice).
   Pipeline L0 tetap memakai PPTX; PDF pasangan diabaikan `discover_sources`.

## 3. Token

| Token | Nilai | Catatan |
| :--- | :--- | :--- |
| `--bg` | `#e9efec` | hijau-abu tinted, bukan krem |
| `--surface` | `#fbfdfc` | kartu |
| `--surface-2` | `#f1f6f4` | kepala halaman/tab |
| `--ink` | `#1c2529` | teks utama (bukan hitam murni) |
| `--muted` | `#54656a` | kontras ≥5,6:1 pada surface |
| `--accent` | `#0d6b63` | teal |
| `--line` | `#ccd8d4` | garis |
| `--warn` | `#8a5300` | di atas `--warn-soft` |
| `--error` | `#9c2027` | di atas `--error-soft` |
| `--info` | `#2f5d8a` | di atas `--info-soft` |
| Radius | 8px kartu, 5px kontrol | satu skala |
| Spacing | 8/12/14/16/22/28 | ritme konsisten |
| Sentuh | ≥44px untuk tombol/select | WCAG |

Tipografi: judul `"Iowan Old Style","Palatino Linotype",Georgia,serif`; badan
`"IBM Plex Sans","Noto Sans","DejaVu Sans",sans-serif`. Tanpa font jaringan.

## 4. State

- **Kosong** — halaman tanpa teks: notice + ajakan periksa citra.
- **OCR/Vision** — label sumber dan peringatan “belum diverifikasi manusia”.
- **Temuan** — badge error/warning/info/bersih; daftar di tab Temuan.
- **Filter** — “hanya bertemuan” menyembunyikan halaman bersih; jumlah tampil diperbarui.
- **Responsif** — ≤1080px split menjadi satu kolom; ≤720px statistik membungkus,
  tabel indeks dapat digeser horizontal (dengan petunjuk).
- **Cetak** — topbar, toolbar, media tools, dan tab disembunyikan; kartu tidak terpotong.

## 5. Aksesibilitas

- Hierarki heading: `h2` halaman → heading ekstraksi dinomori ulang mulai `h3` tanpa lompatan.
- Tab memakai `role=tab`/`aria-selected`; tombol punya label.
- Kontras teks ≥ WCAG AA; target sentuh ≥44px.
- Navigasi keyboard: `←`/`→` pindah halaman, `f` filter.

## 6. Gate & bukti

- `frontend_detect` `index.html`: **exit 0, 0 temuan**.
- `frontend_detect` halaman dokumen: **exit 0**; hanya advisory `em-dash-overuse`
  dari teks sumber (bukan copy UI).
- Screenshot: `storage/reports/review-diff-shots/`
  (`index-desktop.png`, `index-mobile.png`, `doc-desktop.png`, `doc-page6.png`).

## 7. Batasan yang diketahui

- Tabel indeks butuh geser horizontal di layar <720px (disengaja; petunjuk ditampilkan).
- Advisory em-dash berasal dari kutipan sumber, bukan gaya tulisan UI.
- Citra halaman ±118 MB; gunakan `--reuse-images` saat hanya mengubah HTML.
