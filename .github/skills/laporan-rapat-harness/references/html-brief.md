# Spesifikasi Brief HTML Satu Berkas

Brief HTML adalah pendamping visual Nota Dinas untuk pimpinan. Satu berkas, tanpa
dependensi eksternal, dapat dibuka luring dan dicetak.

## Struktur Wajib

1. **Hero** — judul laporan, subjudul wilayah/kegiatan, meta (tanggal rapat dan
   penerima), empat angka kunci.
2. **Dasar dan pelaksanaan** — nomor undangan, hari/tanggal/waktu, media, agenda,
   pihak yang hadir.
3. **Pokok-pokok hasil** — tiga ringkasan temuan utama.
4. **Perbandingan** — tiga grafik: pendapatan vs belanja, komposisi belanja, dan
   porsi prioritas nasional (atau indikator yang setara).
5. **Hasil per bagian/provinsi** — tab atau panel; angka utama, temuan, catatan.
6. **Temuan lintas bagian** — accordion; setiap temuan memuat `Uraian`, `Catatan`,
   dan `Hal yang perlu dikonfirmasi`.
7. **Rekapitulasi angka** — tabel rujukan.
8. **Rekomendasi dan tindak lanjut** — rekomendasi resmi dan usulan tindak lanjut.
9. **Sumber** — berkas, nomor undangan, tanggal, catatan pembulatan.

Jangan menambahkan kuis, glosarium, “cara membaca”, atau ajakan mempelajari.

## Nada Bahasa

Ikuti `bahasa-laporan-netral.md`. Ringkas, pasif-formal, tanpa menyapa pembaca.
Semua label bagian memakai bahasa laporan.

## Token Desain

| Token | Nilai | Catatan |
|---|---|---|
| `--paper` | `#f7f3ea` | kertas hangat, bukan putih murni |
| `--ink` | `#1e2a28` | tinta tinted, bukan hitam murni |
| `--teal` | `#0f4c4c` | warna utama |
| `--ochre` | `#8a5c1c` | aksen; lolos AA di atas putih dan kertas |
| `--rust` | `#9a3b2a` | temuan/negatif |
| `--blue` | `#2c5a78` | kategori kedua |
| Display | Constantia/Palatino/Georgia | judul |
| Body | Charter/Cambria/Georgia | isi |
| Label | Franklin Gothic/Candara | label kecil |
| Angka | Consolas/monospace, tabular-nums | angka |

Larangan: gradien ungu-indigo, Inter/Arialuntuk semuanya, kartu bersarang,
icon-tile di atas heading, easing bounce, teks abu di atas warna, radius besar.

## Interaksi dan Aksesibilitas

- Tab memakai `role="tablist"`, `aria-selected`, `aria-controls`; panah kiri/kanan,
  Home, End.
- Filter memakai `aria-pressed`.
- Accordion memakai `<details>` native.
- Target sentuh minimal 44 × 44 px.
- Kontras minimal WCAG AA (4,5:1 teks isi).
- Fokus terlihat (`outline` 3 px).
- Tanpa `localStorage`, cookie, atau navigasi top window.

## Grafik

- SVG inline, dibuat dari data JavaScript.
- Setiap batang memiliki `<title>` untuk tooltip.
- Label sumbu memakai angka dan satuan yang jelas.
- Sertakan `role="img"` dan `aria-label`.
- Jangan mengandalkan warna saja; sertakan label atau legenda.

## Cetak

- `@media print`: sembunyikan TOC/filter, buka semua `<details>` lewat
  `beforeprint`, hindari `page-break-inside` pada bagian pendek.
- PDF hasil cetak harus terbaca hitam-putih.

## Gate

```bash
DO_NOT_TRACK=1 vendor/impeccable/bin/impeccable detect brief.html --json
# wajib exit 0; advisory boleh

.venv/bin/python .agents/skills/laporan-rapat-harness/scripts/render_check.py \
  brief.html --screenshots storage/tmp/rapat-<slug>
# wajib: 0 error konsol, 0 overflow horizontal, tab/filter berfungsi
```

Opsional: publikasikan sebagai artifact agar pimpinan dapat membuka tautan:

```text
artifact_publish(file_path="…/brief.html", title="Laporan Hasil …", visibility="private")
```

Artifact menghapus berkas 7 hari setelah publikasi terakhir; simpan berkas HTML di
folder laporan.

## Data Model (contoh)

```js
const data = {
  provinsiA: {nama:"…", pendapatan:0, belanja:0, padPct:0, prioritasPct:0,
              komposisi:[operasi,transfer,modal,tidakTerduga]},
  // …
};
```

Angka di prosa, tabel, dan grafik harus berasal dari satu sumber yang sama. Jika
angka berubah, ubah data dan prosa sekaligus; jangan hanya grafik.
