---
name: docx-diff-harness
description: >-
  Bandingkan dua versi DOCX lalu hasilkan laporan diff teks utuh, Matriks
  Penyandingan Rancangan Peraturan (MD/DOCX), dokumen hasil merge bersih, dan
  DOCX redline tracked changes. Dipakai saat diminta diff dokumen, matriks
  semula-menjadi, laporan perubahan naskah, atau merge dua versi DOCX.
---
# SKILL: DOCX Diff Harness (Diff → Matriks → Merge → Redline)

> **Tool MCP:** `docx_diff` (Office Server `:8017`, capability `office_arsip_internal`)
> **Harness CLI:** `scripts/ops/docx_diff_harness.py`
> **Uji:** `pytest tests/test_docx_diff_harness.py servers/tests/test_office_docx_tools.py -q`

## 1. Kapan dipakai

- Pengguna meminta perbandingan dua versi DOCX (naskah dinas, rancangan peraturan, DIM).
- Pengguna meminta **Matriks Penyandingan** kolom `Ketentuan Semula | Ketentuan Menjadi | Keterangan`.
- Pengguna meminta **merge dokumen** atau **redline** untuk ditinjau di Word.

## 2. Jalur cepat (harness satu perintah)

```bash
.venv/bin/python scripts/ops/docx_diff_harness.py \
  "/abs/versi-lama.docx" "/abs/versi-baru.docx" \
  --out storage/reports/docx_diff_harness/<slug> \
  --judul "MATRIKS PENYANDINGAN RANCANGAN PERATURAN ..." \
  --label-a "Versi A (Ketentuan Semula)" \
  --label-b "Versi B (Ketentuan Menjadi)"
```

Keluaran:

| Berkas | Isi |
|---|---|
| `docx_diff_full.json` | Metadata SHA-256, ringkasan, item selisih teks utuh + format, part XML berubah |
| `laporan_diff.md` | Laporan gabungan lengkap |
| `matriks_penyandingan.md/.docx` | Matriks penyandingan (A4 portrait, tanpa garis vertikal, tambahan teks bold) |
| `merged_clean.docx` | Salinan byte-identik Versi B (kanon terbaru) |
| `redline_tracked_changes.docx` | Berbasis Versi A dengan `w:ins`/`w:del`; accept-all = Versi B |
| `verifikasi.json` | Bukti `merged_sha == sha(B)`, accept-all redline = B, uji ZIP |

Kode keluar `0` hanya bila verifikasi merge + redline lulus.

## 3. Aturan penting

1. **Teks utuh:** `docx_diff` kini mengembalikan teks paragraf utuh (tanpa potong 200
   karakter); `docx_inspect` tetap membatasi 200 karakter untuk tampilan.
2. **Versi B harus kanon terbaru.** Jika ada konten A yang tidak ada di B di luar
   penggantian/penghapusan, laporkan sebagai konflik sebelum mengklaim merge bersih.
3. **Matriks kurasi:** harness menghasilkan baris per paragraf. Untuk matriks resmi
   per Pasal/ayat dengan penanda `Tetap.` dan `(Belum diatur)`, susun baris terkurasi
   (lihat format: `No. | Ketentuan Semula | Ketentuan Menjadi | Keterangan / Alasan Perubahan`).
4. **Catatan redaksional wajib dilaporkan:** paragraf baru tanpa penomoran, verba ganda,
   atau istilah tidak konsisten (mis. `KERJASAMA` vs `KERJA SAMA`) ditulis di kolom
   Keterangan, bukan diperbaiki diam-diam pada naskah.
5. **Tanpa menimpa berkas sumber:** keluaran selalu di bawah `storage/reports/`.
6. **Server HTTP** `:8017` perlu di-restart agar `docx_diff` versi baru aktif; jalur
   CLI/direct Python langsung membaca kode terbaru.

## 4. Verifikasi selesai

```bash
.venv/bin/python -m pytest tests/test_docx_diff_harness.py servers/tests/test_office_docx_tools.py -q
.venv/bin/python scripts/ops/docx_diff_harness.py <A> <B> --out <dir>
cat <dir>/verifikasi.json   # merged_sama_dengan_b + accept_semua_sama_dengan_b = true
```
