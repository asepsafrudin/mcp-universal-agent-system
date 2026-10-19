# TASK-226: Rekonsiliasi Matriks–Catatan Permasalahan (Anti-Double-Counting) UU 23/2014

**Dibuat:** 2026-10-19
**Status:** COMPLETED
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Tindak Lanjut TASK-225
**Terkait:** [TASK-225](../02_completed/TASK-225-audit-regenerasi-html-klaster2-huruf-g-uu23.md), [TASK-224](../02_completed/TASK-224-penerapan-pdo-dan-publikasi-matriks-uu23.md), [TASK-212](../02_completed/TASK-212-investigasi-record-ganda-dataset-atomik.md), [TASK-215](../02_completed/TASK-215-arah-pindah-enum-relokasi.md)

**Target Komponen:**
- Master kanonik (READ-ONLY sampai Gate 0): `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json`
- JSONL kanonik: `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl`
- Batch sumber: `storage/processed/saran_masukan_atomik/json/batch_daerah_squad1.jsonl` (READ-ONLY)
- Atomizer: `scripts/atomize_saran_daerah_squad1.py` (baris 526–560)
- Compiler: `scripts/compile_master_dataset.py`
- Linter: `scripts/lint_sarmak_atomik.py`
- Skema: `workspace/evaluasi-uu23-2014/inputs/schema/sarmak_atomik.schema.json`
- Generator Markdown: `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py`
- Pipeline HTML: `scripts/render_matriks_html.py`, `scripts/publish_public.py`
- Preaudit: `storage/reports/task-226_preaudit_pairs.json`
- Brief sesi: `workspace/evaluasi-uu23-2014/docs/prompt-sesi-226-rekonsiliasi-matriks-catatan.md`

---

## 1. Latar Belakang

TASK-225 menutup masalah HTML stale, tetapi audit lanjutan menemukan masalah **struktural pada
dataset**: atomizer memperlakukan setiap butir “Catatan Permasalahan & Kajian Sektoral” sebagai
record usulan baru, padahal pada seksi tertentu catatan itu adalah **pasangan naratif** dari baris
matriks yang sudah ada.

Akar masalah ada di `scripts/atomize_saran_daerah_squad1.py:526–560`:

```python
"substansi_sumber": nit["title"],
"pokok_masalah": nbody,
"bunyi_rekomendasi_saran": nbody,
"usulan_norma_baru": nbody,
```

Untuk setiap catatan, tiga field sekaligus diisi teks yang sama dan `kewenangan_*` dibiarkan
`None`. Akibatnya:

- Catatan tampil di kolom **Rumusan Usulan Perubahan**, bukan sebagai `pokok_masalah`.
- Record catatan menjadi **usulan kedua** atas proposal yang sama (double counting).
- Baris matriks yang menjadi pasangannya justru memiliki `pokok_masalah = None`.

Contoh paling bersih adalah Huruf G (Tenaga Kerja) pada dokumen 08 Sulawesi Selatan:

| Matriks | Record matriks | Catatan | Record catatan |
| :--- | :--- | :--- | :--- |
| Baris 1 Pelatihan | `SARM-DAERAH-08-067` | butir 4) Pelatihan | `SARM-DAERAH-08-160` |
| Baris 2 Penempatan | `SARM-DAERAH-08-068` | butir 5) Penempatan | `SARM-DAERAH-08-161` |
| Baris 3 Hubungan Industrial (`Tidak Ada`) | — | — | — |
| Baris 4 Pengawasan | `SARM-DAERAH-08-069` | butir 6) Pengawasan | `SARM-DAERAH-08-162` |

Pada record matriks (`08-067/068/069`), `pokok_masalah = None` dan `kewenangan_provinsi` terisi.
Pada record catatan (`08-160/161/162`), `pokok_masalah == bunyi_rekomendasi_saran ==
usulan_norma_baru` dan `kewenangan_* = None`.

### Baseline terverifikasi (preaudit read-only)

- Master: **787** record; SHA256 `9dcf195cec1927c2f9e301672d52363476d739942e05406461c1437f3b66e1f8`.
- Distribusi target: **444** batang tubuh, **274** lampiran urusan, **69** kajian naratif.
- **285** record punya minimal satu `kewenangan_*`; **188** di antaranya `LAMPIRAN_URUSAN` tanpa `pokok_masalah`.
- **91** record `pokok_masalah == usulan_norma_baru`; **98** record `pokok_masalah == bunyi_rekomendasi_saran`.
- **37** record `LAMPIRAN_URUSAN` tanpa `kewenangan_*`.
- Pasangan ketat (dokumen + sub-urusan sama, satu punya `kewenangan_*`, satu naratif): **3**, yaitu trio G.
- Snapshot beku `workspace/evaluasi-uu23-2014/inputs/master/` masih **stale**: 787 ID sama, tetapi **35 record** berbeda pada `bidang_urusan`/`sub_bidang_urusan`/`sub_urusan_multi` (belum memuat remap TASK-222/223/224).

### Struktur sumber yang relevan

Dokumen 08 Sulawesi Selatan memakai dua payload berbeda per urusan: matriks kewenangan dan
catatan permasalahan. Dari 32 seksi A–FF: 8 matriks+catatan, 4 matriks saja, 8 catatan saja,
10 menyatakan catatan di bawah tetapi bloknya hilang/tergabung, dan 2 tanpa usulan. Catatan
bernomor **tingkat dokumen** (F: 1–3, G: 4–6), bukan per seksi, dan nomor catatan tidak sejajar
dengan nomor baris matriks.

---

## 2. Tujuan

1. Mengaudit seluruh 787 record dan menetapkan disposisi tertutup untuk setiap record.
2. Mengidentifikasi pasangan matriks–catatan yang sah, dimulai dari trio G.
3. Memindahkan teks catatan ke `pokok_masalah` record matriks tanpa kehilangan teks verbatim.
4. Mencegah double counting tanpa menghapus jejak: record catatan ditandai `DIGABUNG`, bukan hilang diam-diam.
5. Memperbaiki akar masalah di atomizer dan menambahkan tahap merge deterministik yang idempoten.
6. Meregenerasi Markdown/HTML/publikasi/arsip/manifest setelah jumlah record aktif berubah.

## 3. Ruang Lingkup

**Termasuk:**
- Audit pairing 787/787 record (read-only).
- Pilot apply 3 pasangan G: `08-160→08-067`, `08-161→08-068`, `08-162→08-069`.
- Field/provenance baru (mis. `status_record`, `digabung_ke`, `pokok_masalah_sumber`, `catatan_butir`).
- Perbaikan atomizer + merge deterministik pasca-compile.
- Regenerasi Markdown, HTML, publikasi, arsip, manifest, dan rekonsiliasi angka turunan.
- Laporan audit + manifest merge per record.

**Di luar lingkup:**
- Mengubah teks norma/rekomendasi di luar pemindahan catatan ke `pokok_masalah`.
- Menambah sub-urusan baru ke Lampiran.
- Menerapkan pasangan di luar G tanpa keputusan owner (diparkir sebagai kandidat).
- Membuka kembali TASK-221/222/223/224/225.
- Publikasi tanpa token owner.

---

## 4. Rencana Kerja Bertahap

### Fase 0 — Audit pairing & katalog keputusan (read-only)
- [x] 0.1 Verifikasi hash master/JSONL/Markdown/HTML dan baseline 787.
- [x] 0.2 Klasifikasikan 787/787 record: `MERGE_INTO_MATRIX`, `KEEP_MATRIX`, `KEEP_NOTE`, `FIX_FIELDS`, `AMBIGUOUS`.
- [x] 0.3 Susun katalog pasangan dengan bukti kutipan + baris sumber + halaman.
- [x] 0.4 Susun manifest keputusan per record (old → new, alasan, disposisi).
- [x] 0.5 Petakan drift snapshot `inputs/master` dan putuskan refresh.
- **Gate 0:** owner menjawab D1–D6 + token; 0 record tanpa disposisi.

### Fase 1 — Skema, merge script, dan perbaikan atomizer
- [x] 1.1 Perbarui skema + linter untuk field provenance/status.
- [x] 1.2 Buat `merge_matriks_catatan.py` (dry-run default, `--apply`, idempoten).
- [x] 1.3 Perbaiki `atomize_saran_daerah_squad1.py` agar catatan tidak mengisi `usulan_norma_baru`/`bunyi_rekomendasi_saran` secara buta.
- [x] 1.4 Tambahkan tahap merge deterministik ke `compile_master_dataset.py` (atau pipeline setara).
- [x] 1.5 Jalankan dry-run; diff harus sama dengan manifest Fase 0.
- **Gate 1:** dry-run 0 field tak disengaja; 0 teks hilang; test/regresi lulus.

### Fase 2 — Apply ke master + JSONL
- [x] 2.1 Backup master JSON/JSONL + snapshot.
- [x] 2.2 `--apply` hanya untuk pasangan yang disetujui (pilot G).
- [x] 2.3 Rekonsiliasi: total record tetap 787; record aktif 784; 3 record `DIGABUNG`.
- [x] 2.4 Verifikasi teks verbatim, ID unik, dan 0 perubahan field terlindungi.
- **Gate 2:** 787/787 akuntabel; 3 `pokok_masalah` terisi; 0 teks hilang; backup tersedia.

### Fase 3 — Regenerasi & publikasi
- [x] 3.1 Regenerasi Markdown dari master.
- [x] 3.2 Pastikan generator/renderer tidak menampilkan record `DIGABUNG` sebagai baris usulan.
- [x] 3.3 Regenerasi HTML, publikasi, arsip, dan update manifest.
- [x] 3.4 Verifikasi G **21 baris/9 warning** (3 catatan `DIGABUNG` tidak dirender); baris matriks G memuat `pokok_masalah`; 0 PII.
- **Gate 3:** publik = arsip; manifest cocok; G 21/9 sesuai keputusan owner (menggantikan gate 24/9 yang tidak konsisten dengan D2).

### Fase 4 — Laporan, dokumentasi, papan task
- [x] 4.1 Tulis laporan audit + merge manifest + diff.
- [x] 4.2 Rekonsiliasi angka turunan (README/INDEX/manifest/laporan) yang masih menyebut 825/839/787.
- [x] 4.3 Perbarui status task dan papan task.
- [x] 4.4 Jalankan `make tasks-check`, `make lint`, dan linter skema.
- **Gate 4:** gate repo hijau; laporan tersedia; tidak ada angka turunan yang kontradiktif.

---

## 5. Acceptance Criteria

- [x] 787/787 record memiliki disposisi tertutup; 0 `AMBIGUOUS` tanpa catatan owner.
- [x] Katalog pasangan memuat bukti kutipan + baris/halaman untuk setiap kandidat.
- [x] Pilot G: `pokok_masalah` `08-067/068/069` terisi teks catatan; `08-160/161/162` berstatus `DIGABUNG` dengan `digabung_ke`.
- [x] Tidak ada teks yang hilang: seluruh teks catatan verbatim tersimpan di `pokok_masalah` dan/atau merge manifest.
- [x] `pokok_masalah` tidak lagi identik dengan `usulan_norma_baru` untuk record yang di-merge.
- [x] Total record tetap 787; record aktif 784; ID unik tetap 787.
- [x] Skema + linter mengenali field provenance/status baru; linter skema 787 **LOLOS**; entity guard penuh memiliki 1 temuan pre-existing ANRI yang **diparkir** ke task terpisah (keputusan owner).
- [x] Atomizer tidak lagi membuat record catatan dengan triple duplication untuk pasangan matriks–catatan.
- [x] Markdown/HTML/publikasi/arsip/manifest diregenerasi; `public/assets` = arsip.
- [x] G: **21 baris/9 warning** (3 catatan `DIGABUNG` tidak dirender); baris matriks G benar; 0 PII.
- [x] `make tasks-check` dan `make lint` hijau.
- [x] Tidak ada perubahan pada teks norma/rekomendasi selain pemindahan catatan.

## 6. Subtasks

- [x] TASK-226-A: Audit pairing 787 record + katalog keputusan.
- [x] TASK-226-B: Skema/linter + merge script + perbaikan atomizer.
- [x] TASK-226-C: Apply pilot G ke master/JSONL + rekonsiliasi.
- [x] TASK-226-D: Regenerasi Markdown/HTML/publikasi/arsip/manifest.
- [x] TASK-226-E: Laporan, dokumentasi, papan task, gate repo.

## 7. Dependensi

- Depends on: TASK-225 (selesai — HTML/publish baseline) dan TASK-224 (selesai — master 787).
- Preseden: TASK-212 (dedup record ganda) dan TASK-215 (field/enum baru + guard lint).
- Blocks: keputusan re-baseline metrik evaluasi yang menghitung record sebagai usulan.

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Menghapus record secara diam-diam | Jangan hapus; tandai `DIGABUNG` + `digabung_ke`; total tetap 787 |
| Teks catatan hilang/terpotong | Simpan verbatim di `pokok_masalah` + merge manifest; verifikasi hash teks |
| Salah pasangan matriks–catatan | Wajib bukti kutipan + baris/halaman; yang ambigu → `AMBIGUOUS`/parkir |
| Record ganda muncul lagi setelah compile | Perbaiki atomizer + merge deterministik idempoten + regression test |
| Angka turunan (787/784) kontradiktif | Rekonsiliasi README/INDEX/manifest/laporan di Fase 4 |
| Snapshot beku stale | Putuskan refresh `inputs/master` lewat `stage_inputs.py` setelah apply |
| Double counting pada metrik | Pisahkan `total`, `aktif`, dan `DIGABUNG`; metrik usulan hanya menghitung `AKTIF` |
| Renderer tetap menampilkan record `DIGABUNG` | Filter status di generator + uji HTML G 21 baris |
| Regenerasi batch lama menggeser ID | Jangan jalankan ulang atomizer untuk batch lama; merge deterministik pada master/JSONL yang ada |

## 9. Catatan

- `workspace/` dan `storage/` di-ignore git; hasil render tidak diklaim sebagai commit.
- Tanpa `sudo`; Python lewat `/home/aseps/MCP/.venv/bin/python`.
- Mutasi master wajib backup + dry-run default + `--apply` + token owner.
- **Jangan regenerasi batch lama untuk pilot.** `seq` atomizer bersifat sekuensial; menambah/mengurangi
  record dapat menggeser ID record berikutnya. Perbaiki atomizer untuk pemakaian ke depan, lalu
  terapkan merge deterministik pada master/JSONL yang sudah ada. Merge stage harus idempoten agar
  `compile_master_dataset.py --apply` tidak menghapus hasil merge.
- Token: `SETUJU TASK-226 <token>`; jika belum ada token, **berhenti setelah Fase 0**.
- Brief sesi: `workspace/evaluasi-uu23-2014/docs/prompt-sesi-226-rekonsiliasi-matriks-catatan.md`.
- Preaudit: `storage/reports/task-226_preaudit_pairs.json`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-19 | COMPLETED | Command Code Agent | **Fase 0–4 selesai (token `SETUJU TASK-226 <token>`).** Audit 787/787: 694 KEEP_MATRIX, 85 KEEP_NOTE, 3 MERGE, 5 FIX, 0 AMBIGUOUS; 3 pasangan G. Skema/linter + merge idempoten + atomizer fix + merge stage compiler + filter generator. Apply pilot G: 6 record/18 field; master 787 total / **784 aktif / 3 DIGABUNG**; 0 teks hilang; hash terlindungi tetap. Markdown/HTML/publikasi/arsip/manifest diregenerasi: G **21/9** (keputusan owner), publik = arsip `d3cf8706…`, PII 0. Snapshot disegarkan; INDEX/manifest/README angka 787/784/3. Test 8 passed; `tasks-check` + `lint` hijau. Temuan ANRI & kandidat duplikat diparkir. |
