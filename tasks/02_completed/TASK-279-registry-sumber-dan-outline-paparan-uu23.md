# TASK-279: Registry Sumber & Outline Paparan — Rekonstruksi Bahan Bertanda [SRC-xxx]

**Dibuat:** 2026-10-25
**Status:** SELESAI 2026-10-25 (F0–F3); D1–D9 = A
**Priority:** MEDIUM (lapisan turunan; tidak mengubah bukti)
**Assignee:** Command Code (sesi 2026-10-25)
**Inisiatif:** Pipeline Paparan UU 23/2014 (L0–L6)
**Terkait:** TASK-277 (L4, selesai), TASK-278 (L5, selesai)
**Prompt sesi:** `workspace/paparan-uu23-2026/docs/prompt-sesi-2026-10-25-l6-registry-sumber-dan-outline.md`
**Input kanonik:** `storage/pointers/*.jsonl`, `storage/reports/rangkuman-pointer.md`,
`storage/extracted/_meta/*.meta.json`, `manifests/sumber.json`

---

## 1. Latar Belakang

L5 sudah menghadirkan bukti per dokumen/halaman, tetapi belum menjawab kebutuhan penyusunan
bahan paparan baru: **penandaan sumber** (`[SRC-001]`), **identitas pemilik**, dan **bagian
spesifik** (slide/halaman) agar setiap kutipan dapat dikreditkan dan diverifikasi.

Audit sesi 2026-10-25 menemukan tiga kenyataan yang membatasi desain:

1. **Identitas pemilik tidak terstruktur.** `asal_instansi` pada frontmatter L0 bernilai
   `Tidak Disebutkan` untuk **17/17** dokumen. Nama penulis/institusi hanya muncul sebagai
   teks bebas di halaman 1 (mis. `evaluasi-uu-23-tahun-2014` hlm 1 memuat
   "Febriany Triwijayanti, S.H., M.H. — Direktorat Jenderal Peraturan Perundang-undangan";
   `materi-fitra-fgd-dagri-uu-23-tahun-2014` hlm 1 memuat "Oleh: Gurnadi Ridwan, Seknas FITRA").
2. **Presisi spasial hanya 42%.** `OK` 414 (punya region/bbox) vs `NO_REGION` 557 (halaman saja).
3. **Residual bukan bukti.** 23 butir (`L0_GAP` 11, `TIDAK_LITERAL` 8, `PARAFRASE` 3,
   `TURUNAN` 1) tidak boleh masuk slide.

L6 menutup jarak itu **tanpa menambah klaim**: registry sumber + outline kandidat slide yang
setiap butirnya menunjuk pointer L4 dan SRC yang dapat diaudit.

## 2. Fakta Baseline (2026-10-25)

| Metrik | Nilai |
| :-- | --: |
| Dokumen / kartu / pointer | 17 / 231 / 994 |
| Kartu dengan butir / tanpa butir | 215 / 16 |
| Bukti (`OK` + `NO_REGION`) | 971 (414 + 557) |
| Residual | 23 (`L0_GAP` 11, `TIDAK_LITERAL` 8, `PARAFRASE` 3, `TURUNAN` 1) |
| Catatan audit | 266 (angka 155, halaman 54, ganda 57) |
| Format sumber | 13 PDF, 4 PPTX (`SRC-004`, `SRC-008`, `SRC-009`, `SRC-010`) |
| `asal_instansi` terisi | 0/17 |
| Rujukan hukum per butir | `BERLAKU` 16, `SEBAGIAN` 1, `INFO` 2 (15 butir) |
| Rujukan hukum per kartu (L3) | 19 temuan (`DICABUT` 7, `SEBAGIAN` 9, `ERRATA` 3) — **tidak** direkonsiliasi di L6 |
| sha256 L5 | `219ba4fc06939e684d17543522416841a8003cb1805c1a38c135c4800cfde763` |

**Catatan penting:** untuk 4 PPTX, `page` pada pointer adalah **nomor slide**; `pages` di
`manifests/sumber.json` bernilai `0` untuk PPTX, sehingga jumlah slide harus diambil dari
`total_halaman` frontmatter atau `model_cards` (dan selisihnya dilaporkan).

## 3. Definisi Operasional

L6 = **lapisan atribusi & kandidat slide**, bukan deck final:

- **ID Sumber** `SRC-001`…`SRC-017`: urut slug, dipatok ke `sha256` berkas sumber agar tidak
  bergeser saat ada dokumen baru.
- **Pemilik**: kandidat dari halaman 1 + `flag terverifikasi: false`; wajib dikonfirmasi owner.
- **Bagian spesifik**: `hlm <N> · <card_path> · <region/role>`; bbox hanya untuk `OK`.
- **Slide kandidat** = satu halaman kartu yang punya ≥1 bukti. Judul memakai `judul` kartu
  L3 dengan label "draft".
- **Bukti** = butir `OK`/`NO_REGION`; residual dilaporkan di blok terpisah dan tidak boleh
  muncul sebagai bullet slide.
- `inti_pesan`/`poin` hanya konteks berlabel "tanpa pointer".

**Bukan L6:** seleksi editorial (memilih 8–15 slide final), sintesis narasi, perubahan kartu,
impor hukum, OCR/vision, pembuatan PPTX.

## 4. Ruang Lingkup

**Dikerjakan:**

- `scripts/build_source_manifest.py` — registry 17 sumber + kandidat pemilik + sha256
  (deterministik, `--dry-run` default, `--apply`).
- `scripts/build_deck_outline.py` — outline kandidat slide dari pointer L4 + registry
  (deterministik, `--dry-run` default, `--only`, `--preview`, `--apply`).
- Keluaran `storage/reports/sumber-paparan.json` dan `storage/reports/outline-paparan.md`.
- Tes unit + gate proyek.

**Tidak dikerjakan:**

- Mengubah `storage/{extracted,normalized,semantic,pointers,geometry,layout}`.
- Membuat `.pptx`/HTML final, memilih slide final, atau menulis narasi baru.
- Menutup residual atau merekonsiliasi 19 temuan hukum level-kartu.
- Memanggil model bahasa/vision.

## 5. Fase & Gate

| Fase | Isi | Gate terukur |
| :-- | :-- | :-- |
| **F0** | Read-only: petakan kandidat pemilik 17 dokumen dari halaman 1; usulkan format registry + 3 contoh slide | Tabel kandidat + 3 contoh; 0 mutasi |
| **F1** | `build_source_manifest.py` + tes | 17 SRC unik, sha256 cocok manifest, 17 baris status verifikasi eksplisit |
| **F2** | `build_deck_outline.py` + produksi | 215 halaman kandidat / 971 bukti ber-ID; residual 23 terpisah; deterministik |
| **F3** | Integrasi & tutup | README §L6, `pytest`, `verify_output.py`, `tasks-check`, 0 mutasi |

## 6. Keputusan Owner (D1–D9)

Rincian opsi + alasan ada di brief sesi §5. Ringkas:

| Kode | Pertanyaan | Rekomendasi |
| :-- | :-- | :-- |
| D1 | Cakupan L6 | **A** registry sumber + outline kandidat slide (2 keluaran) |
| D2 | Format ID sumber | **A** `SRC-001`…`SRC-017` urut slug, dipatok sha256 |
| D3 | Identitas pemilik | **A** kandidat dari halaman 1 + `terverifikasi:false` + tabel konfirmasi |
| D4 | Penanda bagian | **A** `hlm N · card_path · region/role`; bbox hanya `OK` |
| D5 | Aturan bukti slide | **A** `OK`+`NO_REGION`; residual terpisah |
| D6 | Judul slide | **A** judul kartu L3 berlabel draft |
| D7 | Bentuk keluaran | **A** `sumber-paparan.json` + `outline-paparan.md` |
| D8 | Seleksi slide | **A** semua halaman berbukti (214; 215 kartu berbutir) sebagai kandidat, tanpa seleksi editorial |
| D9 | Kredit & hak cipta | **A** blok atribusi per sumber + disclaimer verifikasi lisensi |

## 7. Acceptance Criteria

- [x] 17 entri `SRC-xxx` unik; setiap `sha256` sama dengan `manifests/sumber.json`.
- [x] Setiap slide kandidat punya `[SRC-xxx · hlm N · card_path]`; 0 bullet tanpa ID
      (971/971 bullet bukti ber-ID).
- [x] 971 bukti tercakup; residual **23** dilaporkan terpisah dan **0** muncul di bullet.
- [x] Pemilik: 17 baris dengan status eksplisit; **0** ditandai terverifikasi tanpa bukti
      halaman 1 (14 kandidat · 3 tidak teridentifikasi · 0/17 terverifikasi).
- [x] Tidak ada bbox yang diklaim untuk `NO_REGION` (0 baris `NO_REGION` memuat bbox).
- [x] Dua kali produksi menghasilkan sha256 identik untuk kedua berkas.
- [x] 0 mutasi `storage/{extracted,normalized,semantic,pointers,geometry,layout}`.
- [x] `pytest tests -q` (305 passed), `verify_output.py`, dan
      `make -C /home/aseps/MCP tasks-check` hijau.

**Koreksi angka AC:** rencana menyebut “215 halaman kandidat”. Angka 215 adalah **kartu
berbutir**; halaman yang benar-benar punya ≥1 bukti adalah **214**. Selisih 1 berasal dari
`SRC-009 · hlm 11` yang hanya berisi 3 residual `L0_GAP`. Sesuai D5 halaman itu tidak menjadi
slide, sehingga keluaran memakai **214 slide kandidat** dan selisihnya dilaporkan eksplisit.

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :-- | :-- |
| Pemilik salah tebak | `terverifikasi:false` wajib; tabel konfirmasi per dokumen; tidak dipakai di kredit final |
| Outline dianggap deck final | Label "KANDIDAT" di kepala berkas + peringatan di setiap blok dokumen |
| Slide menambah klaim | Judul = judul kartu berlabel draft; bullet = kutipan verbatim ber-ID |
| Duplikasi fakta lintas dokumen | Tidak didedupe otomatis (D8); dicatat sebagai pekerjaan editorial terpisah |
| Bbox diklaim untuk halaman | Kolom presisi wajib; tes menolak bbox pada `NO_REGION` |
| Selisih jumlah slide PPTX | Laporkan `model_cards` vs `total_halaman` per dokumen PPTX |

## 9. Dependensi

- Depends on: TASK-277, TASK-278 (selesai). Blocks: tidak ada.

## 10. Catatan Operasional

- Interpreter `/home/aseps/MCP/.venv/bin/python`; dilarang `sudo`.
- Keluaran hanya di `storage/reports/`.
- Baca `README.md` §L5 dan brief sesi sebelum mulai.
- Jangan merekonsiliasi 19 temuan hukum level-kartu di sesi ini; catat sebagai backlog terpisah.

## 11. Bukti Eksekusi (2026-10-25)

**Kode & tes**

- `scripts/build_source_manifest.py` — registry 17 SRC, kandidat pemilik halaman 1,
  `--dry-run` default, `--apply`, `--preview`.
- `scripts/build_deck_outline.py` — outline 214 slide kandidat, `--dry-run` default,
  `--only` (pratinjau), `--preview`, `--apply`.
- `tests/test_source_manifest.py` (8 tes) + `tests/test_deck_outline.py` (7 tes).

**Keluaran**

| Berkas | Isi | sha256 |
| :-- | :-- | :-- |
| `storage/reports/sumber-paparan.json` | 17 SRC · 311 halaman/slide · 971 bukti · 23 residual · 0/17 pemilik terverifikasi | `d0718533dbe2bb47f196e0a5510572b71b5c2685c4371ae16c25c7b6095c5b96` |
| `storage/reports/outline-paparan.md` | 214 slide kandidat · 971 bullet ber-ID · 23 residual terpisah · 16 kartu tanpa butir | `c30b72227dfccffd3b8207d88052341c68ccaec13c590f8de8d5ffa7bdbeb0dd` |

**Pemilik kandidat:** 14 `kandidat` · 3 `tidak_teridentifikasi` (SRC-008, SRC-010,
SRC-012) · 0 terverifikasi. Empat dokumen memakai teks Lampiran OCR halaman 1 dengan label
`sumber_bukti: l0_lampiran_ocr_halaman_1` (SRC-006, SRC-010, SRC-014, SRC-015); tiga di
antaranya menghasilkan kandidat.

**PPTX (pages manifest = 0):** SRC-004 22 slide/19 kartu · SRC-008 51/44 · SRC-009 12/9 ·
SRC-010 10/8.

**Gate**

- `pytest tests -q` → **305 passed**.
- `scripts/verify_output.py` → hijau (17 dokumen, manifest, INDEX, verdict konsisten).
- `make -C /home/aseps/MCP tasks-check` → hijau.
- Determinisme: dua kali `--apply` menghasilkan sha256 identik untuk kedua berkas.
- Mutasi: 0 pada `storage/{extracted,normalized,semantic,pointers,geometry,layout}`;
  mtime seluruh masukan lebih lama daripada kedua keluaran.

**Temuan angka:** 215 kartu berbutir vs 214 halaman berbukti. `SRC-009 · hlm 11` hanya
berisi 3 `L0_GAP`; sesuai D5 tidak menjadi slide. Tidak ada perubahan definisi bukti.

**Backlog terpisah:** 19 temuan hukum level-kartu (7 `DICABUT`, 9 `SEBAGIAN`, 3 `ERRATA`)
tetap tidak direkonsiliasi di L6.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-25 | BACKLOG | Command Code (sesi persiapan L6) | Task + brief sesi + 9 keputusan (rekomendasi A) dibuat dari audit L5 dan frontmatter L0; belum ada kode atau mutasi data |
| 2026-10-25 | SELESAI | Command Code (sesi eksekusi L6) | F0–F3 selesai: 2 skrip + 15 tes, registry 17 SRC, outline 214 slide/971 bukti/23 residual, 0/17 pemilik terverifikasi, deterministik; 305 tes + verify_output + tasks-check hijau |
