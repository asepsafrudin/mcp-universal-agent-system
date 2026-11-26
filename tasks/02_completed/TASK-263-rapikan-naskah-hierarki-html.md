# TASK-263: Rapikan Naskah Matriks — Reflow, Hierarki, dan Hanging Indent

**Dibuat:** 2026-10-22
**Status:** DONE — diterapkan & terbit
**Priority:** MEDIUM
**Inisiatif:** Evaluasi UU 23/2014 — Keterbacaan Matriks
**Terkait:** TASK-238 (renderer strict), TASK-260/261 (keterbacaan & rujukan), TASK-262 (gate Bagian I)

---

## 1. Latar belakang

Reviewer menemukan baris naskah terpotong bukan karena margin, misalnya:

```
Ketentuan umum harus berisi:
a. batasan pengertian atau
definisi;
b. singkatan atau akronim yang
dituangkan dalam batasan
pengertian atau definisi;
dan/atau
```

Akar masalah: *soft-wrap* saat ekstraksi PDF/DOCX membeku sebagai `<br>` di
`saran_masukan_daerah_extracted/*.md` → `sarmak_master_atomik.json` →
`matriks-komparasi-perubahan-uu23-redline.md` → HTML. Audit baseline mencatat
**9.768 baris artefak** pada 394 record (5 kolom naratif).

## 2. Perubahan

| Berkas | Perubahan |
| :--- | :--- |
| `scripts/naskah_hukum.py` (baru) | Normalizer bersama: sambung soft-wrap, jaga markup redline, klasifikasi hierarki (`bab`, `pasal`, `ayat`, `huruf`, `angka`, `huruf-kurung`, `angka-kurung`, `label`, `aktor`), **titik koma/bullet sebagai pemisah butir**, **peta glyph Wingdings** (`U+F0B7`/`U+F0A7` -> `•`), **pisah label dari butir pertama** (`Pusat: a. …`), **label dari prosa** (`Pusat: Pengawasan …`), **aktor tanpa titik dua** (`Pusat berwenang …`), dan **nomor dokumen tidak dianggap marker** (`Nomor: 500.4.7.14/911/LHK.RPM`), render `<span class="nk …">`. |
| `scripts/audit_naskah_layout.py` (baru) | Audit read-only ke `storage/reports/audit_layout_naskah.md`. |
| `generate_matriks_komparasi_redline_v4.py` | I/II, kolom K1–K4, teks pasal eksisting, sel lokus, **panel lipat “Kolom asli”**, butir eksisting, dan preamble memakai normalizer; kutipan dipadatkan dipotong per blok agar markup tetap seimbang. |
| `scripts/render_matriks_html.py` | Tipografi naskah: marker dan isi dipisah dua kolom grid (`2,4em` + `1fr`) sehingga baris lanjutan segaris vertikal; indentasi level 1,9em/3,8em/5,7em/7,6em; tajuk BAB/Pasal terpusat; jarak paragraf; aturan cetak; penyesuaian mobile. |
| `tests/test_task_263_naskah_hukum.py` (baru) | 26 tes: reflow kasus nyata, hyphen/slash, paragraf, hierarki, markup redline lintas blok, label, label+butir (termasuk marker bold `**a.**`), label+prosa, placeholder `-`, aktor tanpa titik dua (`Pusat berwenang …`), nomor dokumen (`Nomor: 500.4.7.14/…`), glyph Wingdings & bullet inline, titik koma (termasuk dalam kurung & entitas), batas kutipan, idempoten. |

Prinsip: teks tidak ditulis ulang, hanya pemenggalan baris dan struktur tampilan.
Markup redline (`color`, strikethrough) dipertahankan dan ditutup/buka ulang saat
menyeberangi blok.

## 3. Bukti

| Pemeriksaan | Hasil |
| :--- | :--- |
| Rekonsiliasi | 778 = 778 (I 83 · II 224 · K1 75 · K2 196 · K3 99 · K4 101) |
| Blok naskah di HTML | 12.542 `span.nk`; 434 butir; `<span>` seimbang |
| Perataan vertikal | Playwright: seluruh baris `.nk-body` pada satu blok ber-`left` identik (901/901/901); level 0/1/2 = 877/901/925 px; `SARM-KL-19-003` semua butir a/b = 1188 px |
| Label + butir | `Pusat: a. …` -> label `Pusat:` lalu butir `a.`/`b.` dalam grid yang sama |
| Aktor tanpa titik dua | `Pusat berwenang …` -> marker tebal `Pusat`/`Provinsi`/`Kab/Kota`, body semua di left 1220 px; aktor panjang (mis. `Pemerintah Daerah Kabupaten/Kota`) tampil satu baris sendiri |
| Titik koma | `SARM-KL-01-003` (Puskesos) tampil 3 baris; `;` di dalam kurung/entitas tidak memecah |
| Sisa soft-wrap di kolom naratif | 0 (sisa 26 hanya di “Kolom asli” verbatim) |
| Jangkar I/II | 307 (83 + 224) utuh |
| Rujukan internal | 4 tautan `ref-internal` |
| Markup redline | 122 `color:#d93025` + 1 strikethrough |
| Integritas teks | 0 kehilangan konten (2 selisih = escape `<6000>` artefak sumber) |
| Label + prosa | `Pusat: Pengawasan …` -> label `Pusat:` satu baris, prosa di bawahnya (`SARM-KL-24-011/012/013`); placeholder `-` tetap satu baris |
| Nomor dokumen | `SARM-DAERAH-06-124`: `Nomor: 500.4.7.14/911/LHK.RPM tanggal 30 Agustus 2024` utuh dalam satu paragraf; tidak ada marker palsu `500.` |
| Panel lipat | `SARM-DAERAH-06-055` “Kolom asli · 999 karakter”: 5 paragraf rapi, 0 `<br>`, `Perusahaan besar: 562 perusahaan` tidak terpotong |
| Glyph Wingdings | `SARM-DAERAH-06-056`: `U+F0B7`/`U+F0A7` -> `•`; 6 butir tampil rapi, 0 karakter kotak tersisa |
| Tes normalizer | 26 passed |
| Ruff | bersih |
| Gate Bagian I | LULUS strict — 33 WARN sesuai baseline |
| Kanal | `/arsip/` HTTP 200; PII 0; manifest sha disegarkan |

## 4. Catatan

- Sisa baris terpotong hanya berada di panel “Kolom asli” yang memang verbatim.
- Perbaikan spasi OCR (`memegan g`, `D aerah`) **tidak** dilakukan di sini; kandidat
  TASK lanjutan di hulu ekstraksi.
- Pemuatan normalizer dari generator memakai `importlib` (path `scripts/naskah_hukum.py`),
  bukan duplikasi logika.

## 5. Referensi

- HTML: `public/assets/matriks-komparasi-perubahan-uu23-redline.html`
- Arsip: `storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html`
- Backup sebelum perubahan: `storage/backups/task-263-layout-20261022_115916`

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
