# Prompt Sesi TASK-226 — Rekonsiliasi Matriks–Catatan (Pokok Masalah)

**Dibuat:** 2026-10-19  
**Status:** SELESAI — hasil aktual di [`sesi-226-hasil.md`](sesi-226-hasil.md)  
**Task:** `tasks/02_completed/TASK-226-rekonsiliasi-matriks-catatan-pokok-masalah-uu23.md`  
**Status report:** `tasks/05_status_reports/TASK-226-status.md`  
**Preaudit:** `storage/reports/task-226_preaudit_pairs.json`

> **Catatan pasca-eksekusi (2026-10-19):** Brief ini adalah instruksi awal. Owner kemudian
> menyetujui **G 21 baris/9 warning** (3 catatan `DIGABUNG` tidak dirender), menggantikan angka
> 24/9 pada Gate 3. Hasil aktual ada di [`sesi-226-hasil.md`](sesi-226-hasil.md).

---

## 1. Ringkasan

Sesi ini menyelesaikan **double counting matriks–catatan**. Atomizer membuat record baru untuk
setiap butir “Catatan Permasalahan & Kajian Sektoral”, lalu mengisi
`pokok_masalah = bunyi_rekomendasi_saran = usulan_norma_baru` sekaligus. Ketika catatan itu
adalah pasangan naratif dari baris matriks, satu usulan menjadi dua record.

Target pilot: trio Huruf G dokumen 08 Sulawesi Selatan. Target yang lebih luas: katalog disposisi
untuk seluruh 787 record, dengan apply bertahap dan gerbang owner.

---

## 2. Kondisi awal terverifikasi

| Artefak | Nilai |
| :--- | :--- |
| Master kanonik `storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json` | 787 record; `9dcf195cec1927c2f9e301672d52363476d739942e05406461c1437f3b66e1f8` |
| JSONL kanonik `…/sarmak_master_atomik.jsonl` | 787 baris; `15615a6a6c8d51d1d1f224cd97e33db6ba9902aca58103a1ad5b0c3806bb49bf` |
| Markdown matriks | `feaddcae116729bcd8ac5bc4f2c524e914515c7d9a1e5d7cac11a65d2aadddd4` |
| HTML arsip pasca-TASK-225 | `43544cef5941f6196c6c0dc2ad830dd89a3097bb5bdb8b2292b4f050d4bfae02` (1.411.103 B) |
| Huruf G | 24 baris / 9 warning; baris 4–6 sudah benar |
| ID unik | 787 di master, JSONL, Markdown, dan HTML |

Baseline metrik master:

- Distribusi target: **444** `BATANG_TUBUH`, **274** `LAMPIRAN_URUSAN`, **69** `KAJIAN_NARATIF`.
- **285** record punya minimal satu `kewenangan_*`.
- **91** record `pokok_masalah == usulan_norma_baru`; **98** record `pokok_masalah == bunyi_rekomendasi_saran`.
- **188** record `LAMPIRAN_URUSAN` punya `kewenangan_*` tetapi `pokok_masalah` kosong.
- **37** record `LAMPIRAN_URUSAN` tanpa `kewenangan_*`.
- Pasangan ketat (dokumen + sub-urusan sama, satu matriks satu naratif): **3**, yaitu trio G.

Snapshot beku `workspace/evaluasi-uu23-2014/inputs/master/` **stale**:

- `sarmak_master_atomik.json`: `c814ecd03706ae66280a13de2a4a93968155c05085b0a5fd55c90c3844bbd5f5`
- `sarmak_master_atomik.jsonl`: `94c9893a5727337ccd26712d575fc398aa2406cf08198f733bee26cf3eb1007f`
- 787 ID sama, tetapi **35 record** berbeda pada `bidang_urusan`/`sub_bidang_urusan`/`sub_urusan_multi`.
- **Jangan memakai snapshot sebagai sumber kebenaran.** Gunakan master `storage/processed/…`.

---

## 3. Temuan kunci

### 3.1 Akar masalah

`scripts/atomize_saran_daerah_squad1.py:526–560`:

```python
"substansi_sumber": nit["title"],
"pokok_masalah": nbody,
"bunyi_rekomendasi_saran": nbody,
"usulan_norma_baru": nbody,
```

Generator Markdown `workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py:525–542`
memprioritaskan `usulan_norma_baru`, lalu `bunyi_rekomendasi_saran`, dan baru `kewenangan_*`.
Karena itu catatan tampil di kolom **Rumusan Usulan Perubahan**.

### 3.2 Trio G

| Matriks | Record matriks | Catatan | Record catatan |
| :--- | :--- | :--- | :--- |
| Pelatihan Kerja | `SARM-DAERAH-08-067` | butir 4) | `SARM-DAERAH-08-160` |
| Penempatan Tenaga Kerja | `SARM-DAERAH-08-068` | butir 5) | `SARM-DAERAH-08-161` |
| Pengawasan Ketenagakerjaan | `SARM-DAERAH-08-069` | butir 6) | `SARM-DAERAH-08-162` |

Baris “Hubungan Industrial / Tidak Ada” tidak menghasilkan record. Record matriks punya
`pokok_masalah = None` dan `kewenangan_provinsi` terisi; record catatan punya triple duplication
dan `kewenangan_* = None`.

### 3.3 Struktur sumber 08 Sulawesi Selatan

Dari 32 seksi A–FF: **8** matriks+catatan (G, M, P, W, Y, AA, BB, EE), **4** matriks saja
(K, R, CC, DD), **8** catatan saja (A, B, C, D, E, F, H, L), **10** menyatakan catatan di bawah
tetapi bloknya hilang/tergabung (N, O, Q, S, T, U, V, X, Z, FF), dan **2** tanpa usulan (I, J).
Catatan bernomor tingkat dokumen (F: 1–3, G: 4–6), bukan per seksi.

### 3.4 Jebakan

- **Jangan regenerasi batch lama.** `seq` atomizer sekuensial; menghapus record catatan dapat
  menggeser ID record berikutnya. Perbaiki atomizer untuk ke depan, lalu merge deterministik
  pada master/JSONL yang ada.
- **Merge harus idempoten** agar `compile_master_dataset.py --apply` tidak menghapus hasil merge.
- **Jangan menimpa teks norma.** Hanya pindahkan teks catatan ke `pokok_masalah`.

---

## 4. Gate 0 — keputusan owner (D1–D6)

| Kode | Pertanyaan | Rekomendasi |
| :--- | :--- | :--- |
| D1 | Cakupan apply | Audit 787/787; **apply pilot G 3 pasang dulu**; kandidat lain diparkir |
| D2 | Semantik merge | Catatan → `pokok_masalah` matriks; record catatan tetap ada dengan `status_record=DIGABUNG` + `digabung_ke`; total 787, aktif 784 |
| D3 | Field provenance | `status_record`, `digabung_ke`, `pokok_masalah_sumber`, `catatan_butir` |
| D4 | Akar masalah | Perbaiki atomizer **dan** tambahkan merge stage deterministik di compiler |
| D5 | Re-baseline | Regenerasi Markdown/HTML/publikasi/arsip/manifest + refresh snapshot + rekonsiliasi angka turunan |
| D6 | Token | `SETUJU TASK-226 <token>`; berhenti setelah Fase 0 tanpa token |

Jika token belum diberikan: **berhenti setelah Fase 0**, jangan menulis ke master/batch/skema/HTML.

---

## 5. Fase & gate

- **Fase 0 — Audit pairing (read-only).** Verifikasi hash; klasifikasi 787/787; katalog pasangan;
  manifest keputusan per record; petakan drift snapshot. **Gate 0:** D1–D6 + token; 0 record tanpa disposisi.
- **Fase 1 — Skema + merge script + atomizer (dry-run).** Perbarui skema/linter; buat
  `scripts/merge_matriks_catatan.py`; perbaiki atomizer; integrasikan merge stage idempoten.
  **Gate 1:** dry-run 0 field tak disengaja; 0 teks hilang; test lulus.
- **Fase 2 — Apply pilot G.** Backup master JSON/JSONL/snapshot; `--apply`; rekonsiliasi
  787 total / 784 aktif / 3 `DIGABUNG`. **Gate 2:** 787/787 akuntabel; 3 `pokok_masalah` terisi;
  0 teks hilang.
- **Fase 3 — Regenerasi & publikasi.** Markdown → HTML → publish → arsip → manifest; filter
  `DIGABUNG` di generator. **Gate 3:** G tetap 24 baris/9 warning; publik = arsip; 0 PII.
- **Fase 4 — Laporan & papan task.** Laporan audit + merge manifest + diff; rekonsiliasi angka
  turunan; status task; `make tasks-check`, `make lint`, linter skema. **Gate 4:** semua hijau.

---

## 6. Batasan keras

- Jangan mengubah teks norma/rekomendasi di luar pemindahan catatan ke `pokok_masalah`.
- Jangan menghapus record; gunakan `DIGABUNG` + `digabung_ke` (kecuali D2 memutuskan lain).
- Jangan menerapkan pasangan di luar G tanpa keputusan owner.
- Jangan memakai snapshot `inputs/master` sebagai sumber kebenaran (stale 35 record).
- Jangan regenerasi batch lama pada pilot ini.
- Backup master JSON/JSONL/snapshot sebelum menulis.
- Tanpa `sudo`; Python lewat `/home/aseps/MCP/.venv/bin/python`.
- `workspace/` dan `storage/` di-ignore git; jangan mengklaim commit untuk hasil render.
- Jangan membuka kembali TASK-221/222/223/224/225.
- Token owner wajib sebelum apply/publikasi.

---

## 7. Perintah tersedia

```bash
cd /home/aseps/MCP

# Audit read-only
.venv/bin/python scripts/lint_sarmak_atomik.py
.venv/bin/python scripts/compile_master_dataset.py            # index-only, non-mutasi

# Setelah Fase 1 (script baru)
.venv/bin/python scripts/merge_matriks_catatan.py --dry-run
.venv/bin/python scripts/merge_matriks_catatan.py --apply    # hanya setelah token

# Setelah Fase 2
.venv/bin/python scripts/compile_master_dataset.py            # verifikasi index-only
.venv/bin/python scripts/render_matriks_html.py
.venv/bin/python scripts/publish_public.py
cp public/assets/matriks-komparasi-perubahan-uu23-redline.html \
   storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html

# Gate
make tasks-check && make lint
```

Catatan: `compile_master_dataset.py --apply` adalah jalur mutasi penuh. Jangan jalankan tanpa
backup dan tanpa memastikan merge stage idempoten sudah terpasang.

---

## 8. Artefak yang harus dihasilkan

- `storage/reports/task-226_preaudit_pairs.json` (sudah ada, read-only)
- `storage/reports/task-226_pair_inventory.json`
- `storage/reports/task-226_pair_inventory.md`
- `storage/reports/task-226_merge_manifest.json`
- `storage/reports/task-226_merge_dryrun.json`
- `storage/reports/task-226_audit_report.md`
- `storage/backups/task-226-master-<timestamp>/`
- `workspace/evaluasi-uu23-2014/docs/sesi-226-hasil.md`

---

## 9. Definisi selesai

- 787/787 record berdisposisi; 0 `AMBIGUOUS` tanpa catatan owner.
- Pilot G: `pokok_masalah` `08-067/068/069` terisi; `08-160/161/162` `DIGABUNG` + `digabung_ke`.
- Total record 787; aktif 784; ID unik 787; 0 teks hilang.
- Skema/linter mengenali field status/provenance; linter `--strict` lulus.
- Atomizer tidak lagi membuat triple duplication untuk pasangan matriks–catatan.
- Markdown/HTML/publikasi/arsip/manifest diregenerasi; publik = arsip; G 24 baris/9 warning; 0 PII.
- `make tasks-check` dan `make lint` hijau.
- Angka turunan (README/INDEX/manifest/laporan) tidak kontradiktif.

---

## 10. Prompt siap paste

```text
Lanjutkan proyek Evaluasi UU 23/2014 — sesi baru: TASK-226 (Rekonsiliasi Matriks–Catatan Permasalahan / Anti-Double-Counting).

## BACA DULU (urutan wajib, jangan mulai sebelum selesai)
1. workspace/evaluasi-uu23-2014/docs/prompt-sesi-226-rekonsiliasi-matriks-catatan.md
2. tasks/04_backlog/TASK-226-rekonsiliasi-matriks-catatan-pokok-masalah-uu23.md
3. tasks/05_status_reports/TASK-226-status.md
4. storage/reports/task-226_preaudit_pairs.json
5. storage/reports/task-225_audit_report.md
6. storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json (READ-ONLY di Fase 0)
7. storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl (READ-ONLY di Fase 0)
8. workspace/evaluasi-uu23-2014/inputs/schema/sarmak_atomik.schema.json
9. scripts/atomize_saran_daerah_squad1.py (baris 324–360 dan 526–560)
10. scripts/compile_master_dataset.py
11. scripts/lint_sarmak_atomik.py
12. workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py (baris 525–542)
13. storage/reports/saran_masukan_daerah_extracted/08_Prov_Sulawesi_Selatan_Surat_Penyampaian_Usulan_UU_Pemda.md
14. tasks/02_completed/TASK-212-investigasi-record-ganda-dataset-atomik.md
15. tasks/02_completed/TASK-215-arah-pindah-enum-relokasi.md

## KONDISI AWAL TERVERIFIKASI
- Master kanonik: 787 record; SHA256 9dcf195cec1927c2f9e301672d52363476d739942e05406461c1437f3b66e1f8.
- JSONL kanonik: 787 baris; SHA256 15615a6a6c8d51d1d1f224cd97e33db6ba9902aca58103a1ad5b0c3806bb49bf.
- Markdown: feaddcae116729bcd8ac5bc4f2c524e914515c7d9a1e5d7cac11a65d2aadddd4.
- HTML arsip pasca-TASK-225: 43544cef5941f6196c6c0dc2ad830dd89a3097bb5bdb8b2292b4f050d4bfae02.
- Huruf G: 24 baris/9 warning; baris 4-6 benar; 787 ID unik.
- Target: 444 batang tubuh, 274 lampiran urusan, 69 kajian naratif.
- 285 punya kewenangan_*; 91 pokok_masalah == usulan_norma_baru; 98 pokok_masalah == bunyi_rekomendasi_saran.
- 188 LAMPIRAN_URUSAN punya kewenangan_* tanpa pokok_masalah; 37 LAMPIRAN_URUSAN tanpa kewenangan_*.
- Pasangan ketat: 3, yaitu trio G.
- Snapshot inputs/master STALE: 35 record berbeda (bidang/sub/sub_multi). Jangan dipakai sebagai sumber kebenaran.

## TEMUAN WAJIB DITANGANI
- Akar masalah: scripts/atomize_saran_daerah_squad1.py:526-560 mengisi pokok_masalah = bunyi_rekomendasi_saran = usulan_norma_baru = nbody untuk setiap catatan.
- Generator memprioritaskan usulan_norma_baru (generate_matriks_komparasi_redline_v4.py:525-542), sehingga catatan tampil di kolom Rumusan Usulan.
- Trio G: 08-160 -> 08-067 (Pelatihan), 08-161 -> 08-068 (Penempatan), 08-162 -> 08-069 (Pengawasan).
- Struktur sumber: 8 matriks+catatan, 4 matriks saja, 8 catatan saja, 10 menyatakan catatan tetapi bloknya hilang/tergabung, 2 tanpa usulan. Catatan bernomor tingkat dokumen (F 1-3, G 4-6).
- Jangan regenerasi batch lama: seq atomizer sekuensial, ID bisa bergeser.

## GATE 0 — minta keputusan owner (jangan menebak)
D1. Cakupan apply: audit 787/787 + apply pilot G dulu; kandidat lain diparkir. (Rekomendasi: ya)
D2. Semantik merge: catatan -> pokok_masalah matriks; record catatan tetap ada dengan status_record=DIGABUNG + digabung_ke; total 787, aktif 784. (Rekomendasi: ya)
D3. Field provenance: status_record, digabung_ke, pokok_masalah_sumber, catatan_butir. (Rekomendasi: ya)
D4. Akar masalah: perbaiki atomizer DAN merge stage deterministik di compiler. (Rekomendasi: ya)
D5. Re-baseline: regenerasi Markdown/HTML/publikasi/arsip/manifest + refresh snapshot + rekonsiliasi angka turunan. (Rekomendasi: ya)
D6. Token: SETUJU TASK-226 <token>; catat token + sha256.
Jika token belum ada: BERHENTI setelah Fase 0. Jangan menulis ke master/batch/skema/HTML/manifest.

## FASE & GATE
- Fase 0: audit pairing read-only 787/787; katalog + manifest keputusan; petakan drift snapshot. Gate: D1-D6 + token.
- Fase 1: skema/linter + scripts/merge_matriks_catatan.py (dry-run default) + perbaikan atomizer + merge stage idempoten. Gate: 0 field tak disengaja; 0 teks hilang; test lulus.
- Fase 2: backup; --apply pilot G; rekonsiliasi 787 total / 784 aktif / 3 DIGABUNG. Gate: 787/787 akuntabel; 3 pokok_masalah terisi.
- Fase 3: regenerasi Markdown -> HTML -> publish -> arsip -> manifest; filter DIGABUNG di generator. Gate: G 24/9; publik = arsip; 0 PII.
- Fase 4: laporan + merge manifest + diff; rekonsiliasi angka turunan; status task; make tasks-check && make lint + linter skema. Gate: semua hijau.

## BATASAN KERAS
- Jangan mengubah teks norma/rekomendasi selain memindahkan catatan ke pokok_masalah.
- Jangan menghapus record; gunakan DIGABUNG + digabung_ke (kecuali D2 memutuskan lain).
- Jangan menerapkan pasangan di luar G tanpa keputusan owner.
- Jangan memakai snapshot inputs/master sebagai sumber kebenaran.
- Jangan regenerasi batch lama pada pilot ini.
- Backup master JSON/JSONL/snapshot sebelum menulis.
- Tanpa sudo; Python lewat /home/aseps/MCP/.venv/bin/python.
- workspace/ dan storage/ di-ignore git; jangan mengklaim commit untuk hasil render.
- Jangan membuka kembali TASK-221/222/223/224/225.
- Token owner wajib sebelum apply/publikasi.

## PERINTAH TERSEDIA
cd /home/aseps/MCP
.venv/bin/python scripts/lint_sarmak_atomik.py
.venv/bin/python scripts/compile_master_dataset.py            # index-only, non-mutasi
.venv/bin/python scripts/merge_matriks_catatan.py --dry-run   # setelah Fase 1
.venv/bin/python scripts/merge_matriks_catatan.py --apply     # hanya setelah token
.venv/bin/python scripts/render_matriks_html.py
.venv/bin/python scripts/publish_public.py
cp public/assets/matriks-komparasi-perubahan-uu23-redline.html storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html
make tasks-check && make lint

## ARTEFAK
- storage/reports/task-226_preaudit_pairs.json (read-only)
- storage/reports/task-226_pair_inventory.json
- storage/reports/task-226_pair_inventory.md
- storage/reports/task-226_merge_manifest.json
- storage/reports/task-226_merge_dryrun.json
- storage/reports/task-226_audit_report.md
- storage/backups/task-226-master-<timestamp>/
- workspace/evaluasi-uu23-2014/docs/sesi-226-hasil.md

## DEFINISI SELESAI
- 787/787 record berdisposisi; 0 AMBIGUOUS tanpa catatan owner.
- Pilot G: pokok_masalah 08-067/068/069 terisi; 08-160/161/162 DIGABUNG + digabung_ke.
- Total record 787; aktif 784; ID unik 787; 0 teks hilang.
- Skema/linter mengenali status/provenance; linter --strict lulus.
- Atomizer tidak lagi membuat triple duplication.
- Markdown/HTML/publikasi/arsip/manifest diregenerasi; publik = arsip; G 24/9; 0 PII.
- make tasks-check dan make lint hijau; angka turunan tidak kontradiktif.

## MULAI DENGAN
Fase 0 read-only: verifikasi hash, klasifikasi 787/787 record, dan tulis
storage/reports/task-226_pair_inventory.json + .md. Setelah itu berhenti di Gate 0
dan ajukan D1-D6 beserta token.
```

---

## 11. Catatan penggunaan

- Paste satu prompt di atas ke sesi baru; jangan mencampur dengan TASK-221/222/223/224/225.
- Jika hanya ingin Fase 0, tambahkan “berhenti setelah Fase 0” (sudah menjadi aturan default).
- Token dan sha256 dicatat di merge manifest, status report, dan laporan akhir.
- Preaudit `task-226_preaudit_pairs.json` boleh dibaca ulang, tetapi angka final harus
  direkonsiliasi dari master saat sesi berjalan.
