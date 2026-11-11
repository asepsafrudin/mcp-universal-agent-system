# Prompt Sesi Baru — Perbaikan Verifier Angka L3

Dibuat: 2026-10-25 · Proyek: `/home/aseps/MCP/workspace/paparan-uu23-2026`
Pendahulu: `storage/reports/keputusan-angka-l3.md` (37 baris diputuskan, 2 kartu dikoreksi).

## Prompt awal (salin apa adanya)

> Lanjutkan pekerjaan kualitas kartu L3 paparan UU 23/2014 di
> `workspace/paparan-uu23-2026`. Baca `storage/reports/keputusan-angka-l3.md` dan
> `docs/prompt-sesi-2026-10-25-verifier-angka.md`. Tugas sesi ini **hanya** memperbaiki
> normalisasi angka di `scripts/semantic_lib.py`, bukan mengubah kartu/L0/engine.
> Jangan menyentuh `storage/semantic/` sampai audit read-only menunjukkan hasil yang
> diharapkan. Gate: `pytest tests -q` dan tidak ada WARNING baru pada halaman teks.

## 1. Status awal (baseline, jangan diubah tanpa alasan)

- 231 kartu L3: **161 `terverifikasi` · 70 `draft`**.
- **169 temuan**: 0 ERROR, **75 WARNING**, 94 INFO.
- 37 baris `perlu_review` sudah diputuskan:
  **10** `FP_NORMALISASI` · **15** `L0_GAP` · **3** `ARTEFAK_TOKEN` ·
  **1** `TURUNAN` · **8** `TIDAK_LITERAL`.
- Dua kartu sudah dikoreksi dari citra: `fgd-revisi-uu-23-2014-copy` hlm 19 & 20
  (backup `storage/semantic/fgd-revisi-uu-23-2014-copy.json.bak-20261025T212018`).
  Keduanya tetap `draft` karena nilai tabel berada di **gambar** (L0 hlm 19/20 hanya
  memuat tick sumbu).

## 2. Ruang lingkup sesi ini

**Kerjakan:** normalisasi angka verifier. Ini deterministik dan tidak mengubah data kartu.

**Jangan kerjakan:** koreksi kartu, OCR/vision, perubahan L0/extracted, engine, UI panel,
atau `run_semantic.py --merge-only` penuh sebelum audit read-only cocok.

## 3. Akar masalah yang harus diperbaiki

Berkas: `scripts/semantic_lib.py`.

| Lokasi | Masalah |
| :-- | :-- |
| `NUMBER_RE` (baris ~15) | `\d+(?:[.,]\d+)?` hanya menangkap **satu** pemisah; `506.560,74` pecah jadi `506560` + `74` |
| `normalize_number` (baris ~143) | `replace(".", "")` memperlakukan **semua titik** sebagai pemisah ribuan; `14.8` jadi `148`, `0.379` jadi `379` |
| `extract_content_numbers` (baris ~157) | belum membuang **nomor dokumen** (`100.2.1.1/2577/OTDA`) |
| `allowed_numbers` (baris ~193) | memakai hasil tokenisasi halaman; harus superset dari sisi kartu |

### Aturan normalisasi yang diinginkan

1. Token angka boleh punya **banyak** grup: `\d+(?:[.,]\d+)*`.
2. Jika ada **dua jenis** pemisah (`506.560,74`), pemisah **terakhir** = desimal,
   sisanya ribuan → `506560.74`.
3. Jika hanya satu jenis dan muncul **berulang** (`11.682.353.912.048`), semuanya ribuan.
4. Jika hanya satu pemisah:
   - 1–2 digit di belakang → desimal (`14,8`, `14.8`, `278,7`, `0,41`);
   - 3 digit di belakang **dan** bagian depan bukan `0` → ribuan (`42.000`, `17.508`, `1.340`);
   - bagian depan `0` → desimal (`0.379`, `0,377`).
5. Format kanonik **tanpa kehilangan presisi**: jangan pakai `f"{value:g}"` (hanya
   6 digit signifikan → `506560.74` menjadi `506561`). Gunakan `Decimal` (atau
   format desimal penuh lalu buang nol di ekor); bilangan bulat → string tanpa `.0`.
6. Bandingkan hasil **kanonik** di kedua sisi (kartu dan halaman), bukan string mentah.
7. `extract_content_numbers` harus membuang `DOCNUM_RE` sebelum tokenisasi, agar
   `100.2.1.1/2577/OTDA` tidak menghasilkan `1002` / `11`.
8. `URL_RE` dan rujukan hukum tetap diabaikan seperti sekarang.
9. **Jangan** mengubah arti `42.000` → `42000`; tes lama
   `test_extract_numbers_lima_digit_dan_url` harus tetap lolos.
10. `74th` **bukan** kasus verifier: teksnya tidak ada di L0 (`L0_GAP`). Jangan
    menambahkan penanganan ordinal untuk menutupi temuan itu.

## 4. Target yang harus hilang (10 + 3 WARNING)

`FP_NORMALISASI` (10 baris):
- `bahan-sekretaris-29-april-2026` hlm 10: `1002`, `11`
- `materi-fitra-fgd-dagri-uu-23-tahun-2014` hlm 7: `274`, `479`, `649`, `562`, `148`
- `menyoal-otonomindaerah-setelah-13-tahun-uu-pemda` hlm 4: `19`, `2787`
- `revisi-peningkatan-kapasitas-pemda-dalam-revisi-uu-23-tahin-2014` hlm 9: `0.379`

`ARTEFAK_TOKEN` (3 baris):
- `materi-fitra-fgd-dagri-uu-23-tahun-2014` hlm 11: `0`, `147`, `48`

**Harus tetap muncul** (jangan “diperbaiki” dengan normalisasi):
- 15 `L0_GAP`: `bahan-sekretaris` hlm 6; `fgd` hlm 11/16/19/20;
  `materi-fitra` hlm 11 (`353912`, `11682`, `254075`, `5967`, `851004`, `281029`).
- 1 `TURUNAN`: `fgd` hlm 11 `1700`.
- 8 `TIDAK_LITERAL`: `pengantar` hlm 5 (`32`–`41`).

## 5. Tes yang harus ditambah

Berkas: `tests/test_semantic_lib.py`.

```python
assert sl.normalize_number("14,8") == sl.normalize_number("14.8") == "14.8"
assert sl.normalize_number("0,379") == sl.normalize_number("0.379") == "0.379"
assert sl.normalize_number("506.560,74") == "506560.74"  # bukan 506561
assert sl.normalize_number("42.000") == "42000"
assert sl.normalize_number("17.508") == "17508"
assert sl.normalize_number("11.682.353.912.048,00") == "11682353912048"
assert sl.extract_numbers("Rp506.560,74") == {"506560.74"}
assert sl.extract_numbers("Rp11.682.353.912.048,00") == {"11682353912048"}
assert sl.extract_content_numbers("Surat 100.2.1.1/2577/OTDA") == set()
```

Jalankan juga seluruh suite: `pytest tests -q` (baseline **260 passed**).

## 6. Verifikasi (read-only dulu)

1. Buat util sekali pakai di `scratch/` atau scratchpad: muat semua
   `storage/semantic/*.json`, ambil teks halaman via `common.page_segments`, hitung
   ulang `verify_card` **tanpa menulis apa pun**.
2. Bandingkan jumlah WARNING/INFO per gate dan per halaman dengan baseline 75/94.
   Ekspektasi: **13 WARNING hilang** → sekitar **62 WARNING**, **156 temuan**,
   tanpa WARNING baru di halaman lain.
3. Periksa khusus: `materi-fitra` hlm 7 bersih; `menyoal` hlm 4 bersih;
   `revisi-peningkatan` hlm 9 bersih; `bahan-sekretaris` hlm 10 bersih;
   `materi-fitra` hlm 11 hanya menyisakan 6 `L0_GAP`.
4. Baru setelah cocok: `run_semantic.py --merge-only --only <slug> --pages <hlm>`
   per dokumen terdampak (jangan `--merge-only` penuh tanpa persetujuan).
5. Perbarui `storage/reports/keputusan-angka-l3.md` §6 dengan angka sebelum/sesudah
   dan jalankan `pytest tests -q`.

## 7. Batasan

- Dilarang `sudo`; interpreter `/home/aseps/MCP/.venv/bin/python`.
- `inputs/` dan `storage/extracted/` beku; jangan menyunting L0 atau kartu di sesi ini.
- Mutasi `storage/semantic/` wajib backup + `--apply` + persetujuan eksplisit.
- `storage/semantic/` saat ini tanpa jaring VCS; andalkan backup dan audit read-only.
- Setelah verifier bersih, sesi berikutnya: putuskan 15 `L0_GAP` (OCR/vision vs allowlist
  `human_verified`) dan koreksi 9 baris kartu (`1 TURUNAN` + `8 TIDAK_LITERAL`).
