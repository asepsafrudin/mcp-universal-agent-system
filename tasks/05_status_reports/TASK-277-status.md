# TASK-277 Status

**Task:** [TASK-277: L4 Pointer Paparan — Tautan Bukti Kartu L3 ke L0/L1 dan Rujukan Hukum](../02_completed/TASK-277-pointer-paparan-l4-uu23.md)
**Last Updated:** 2026-10-25 23:40
**Updated By:** Command Code (sesi F0–F4 2026-10-25)

---

## Current Status: COMPLETED — F0–F4 selesai; residual B1 terbuka sebagai pekerjaan terpisah

## Ringkasan

Sesi 2026-10-25 menjalankan F0–F4: inventaris read-only, resolver pointer, kebijakan residual,
produksi penuh 231 kartu, dan integrasi dokumentasi. L4 kini **selesai** sebagai lapisan pointer
bukti; L0–L3 tidak diubah. Residual B1 tetap terbuka dan menjadi pekerjaan terpisah.

Baseline 2026-10-25:

- L0 **17/17 PASS**; `verify_output.py` lolos.
- L3 **231/231 kartu**, **0 ERROR**, **151 temuan** (57 WARNING, 94 INFO);
  **164 terverifikasi / 67 draft** (52 draft hanya parafrase, 15 karena WARNING).
- `pytest tests -q` proyek **263 passed**.

## Progress Checklist

- [x] TASK-277 + rencana fase/gate/AC dibuat
- [x] Brief sesi `docs/prompt-sesi-2026-10-25-l4-pointer-paparan.md` dibuat
- [x] Tautan rencana ditambahkan ke `README.md` proyek
- [x] D1–D5 dijawab owner: **A** untuk kelimanya (2026-10-25)
- [ ] B1 residual L3 diputuskan (8 L0_GAP, 1 TURUNAN, 8 TIDAK_LITERAL, share-bappenas 9, 3 semantic_legal)
- [x] F0 inventaris read-only + skema pointer — `storage/reports/l4-pointer-inventaris.{md,json}`, `storage/pointers/schema.json`
- [x] Konfirmasi 3 butir kontrak hasil F0 (pemetaan `OK`/`NO_REGION`, larangan bbox angka pendek, kewajiban `catatan` label sumbu)
- [x] F1 resolver `scripts/build_pointers.py` — pilot `fgd` 10 halaman, 48/48 butir berlabel
- [x] F2 kebijakan residual & gap — `storage/pointers/{policy,baseline-b1}.json`, register 17 dokumen
- [x] F3 produksi penuh 231 kartu — 17 JSONL, laporan cakupan, determinisme 20 berkas
- [x] F4 integrasi & penutupan — README/AGENTS, AC tercentang, task dipindah ke `02_completed`

## Hasil F0 (2026-10-25, read-only)

- 17 dokumen · 231 kartu · butir wajib berpointer (`data`+`kutipan`) **994**.
- `kutipan` **382/382 resolve** (337 EXACT, 38 MARKDOWN, 7 TYPO), **0 residual**.
- `data` **597/612 resolve** (97,5%); residual **15**: `L0_GAP` 11, `PARAFRASE` 3, `TURUNAN` 1.
- Presisi lokasi: `kutipan` REGION 343 (89,8%) / PAGE 39; `data` REGION 77 (12,9%) / PAGE 520.
- 476 `data` berupa angka pendek (<16 karakter); 447 resolve tekstual, 0 diberi bbox.
- `poin` 1.025 resolve / 73 residual (parafrase; tidak memblokir menurut D2).
- Temuan kunci: **resolve ≠ benar** — `fgd` 10/19/20 dan `share-bappenas` 9 cocok ke label
  sumbu, sehingga L4 tidak boleh dipakai menutup B1.
- Skema `storage/pointers/schema.json` valid (JSON Schema 2020-12) + contoh rekaman OK/residual.
- 0 mutasi L0–L3: sha256 agregat 51 berkas `263a4119…f828c8` identik sebelum/sesudah F0.

## Hasil F1 (2026-10-25, pilot)

- Kode: `scripts/build_pointers.py` (dry-run default, `--apply` eksplisit), tes `tests/test_build_pointers.py` (15 tes).
- Kontrak diterapkan: `OK`=REGION, `NO_REGION`=PAGE, angka pendek tanpa bbox, `catatan` untuk
  label sumbu, bbox hanya untuk kecocokan kontigu (`EXACT`/`TYPO`/`MARKDOWN`).
- Pilot: `fgd-revisi-uu-23-2014-copy` halaman 4, 10, 11, 15, 16, 19, 20, 26, 32, 42.
- Hasil: **48 pointer untuk 48 butir** `data`+`kutipan` (0 dilewati); status
  `OK` 16 · `NO_REGION` 25 · `L0_GAP` 6 · `TURUNAN` 1.
- Kebijakan residual: `storage/pointers/policy.json` (7 entri terpakai pada pilot, berasal dari F0).
- Deterministik: dua kali `--apply` menghasilkan sha256 JSONL identik
  `359edccda8a2a2d745c7ed358500164bc4742880a3796b38259002936c6ec4f2`.
- Keluaran: `storage/pointers/fgd-revisi-uu-23-2014-copy.jsonl` +
  `storage/reports/pointers-fgd-revisi-uu-23-2014-copy.md`.
- 0 mutasi L0–L3 (sha256 agregat tetap `263a4119…f828c8`).
- Catatan: 8 pointer `NO_REGION` di halaman 10/11 membawa `catatan` label sumbu — pointer
  benar, interpretasi kartu tetap perlu dicek di B1.

## Hasil F2 (2026-10-25, kebijakan residual & rekonsiliasi)

- Mode baru: `--all` (17 dokumen) + `--register`/`--register-json`; `--pages` ditolak untuk `--all`.
- `storage/pointers/policy.json` 23 entri: 15 residual F0 + 8 `TIDAK_LITERAL` (`pengantar` 5).
- `storage/pointers/baseline-b1.json`: 12 butir B1 (8 `L0_GAP`, 1 `TURUNAN`, 8 `TIDAK_LITERAL`,
  2 `LABEL_SUMBU`, 1 `LEGAL_FP`) + `residual_f0` 15 butir.
- Register: **994 pointer untuk 994 butir**, **0 dilewati**; status `OK` 414 · `NO_REGION` 557 ·
  `L0_GAP` 11 · `PARAFRASE` 3 · `TIDAK_LITERAL` 8 · `TURUNAN` 1.
- Residual **23**, seluruhnya tercakup baseline (**23/23**), **0 baru**.
- Rekonsiliasi B1: **COCOK 4 · BERBEDA 7 · DI_LUAR_CAKUPAN 1**.
- Catatan audit 266: token angka berdiri sendiri 155 · nomor halaman/kaki 54 · kemunculan ganda 57.
- Deterministik: dua kali register menghasilkan sha256 `64a7eac9…` (md) dan `267a0f17…` (json).
- Temuan untuk B1: 7 dari 8 kartu `L0_GAP` **BERBEDA** — pointer menemukan teks untuk sebagian
  butir, sehingga label `L0_GAP` kartu perlu dipersempit ke butir yang benar-benar hanya di citra.
- Deteksi baru: nomor halaman (footer) dan label bertanda-baca berbeda (`1,600,0` vs `1.600,0`)
  kini dikenali tanpa policy manual.
- 0 mutasi L0–L3 (sha256 agregat `263a4119…f828c8`). Gate: `pytest` **284 passed**, verify_output lolos.

## Hasil F3 (2026-10-25, produksi penuh)

- `--all --apply` menghasilkan 17 berkas `storage/pointers/<slug>.jsonl` + 17 laporan per dokumen.
- Cakupan: **231/231 kartu**, **994/994 pointer**, **0 dilewati**; status `OK` 414 ·
  `NO_REGION` 557 · `L0_GAP` 11 · `PARAFRASE` 3 · `TIDAK_LITERAL` 8 · `TURUNAN` 1.
- Validasi skema terhadap seluruh 994 rekaman: **0 invalid**.
- Laporan cakupan kanonik: `storage/reports/pointers.md` (per dokumen + manifest sha256).
- Determinisme: dua kali produksi menghasilkan **20 berkas identik** (17 JSONL + `pointers.md`,
  `pointers-residual.md`, `pointers-residual.json`).
- Bandingkan dengan baseline F0: 994 butir, 15 residual `data` → sekarang 23 residual berlabel
  (15 F0 + 8 `TIDAK_LITERAL`), seluruhnya tercakup `baseline-b1.json`.
- HTML opsional (D4) belum dibuat; JSONL + Markdown dianggap cukup untuk audit.
- 0 mutasi L0–L3 (`263a4119…f828c8`). Gate: `pytest` **285 passed**, `verify_output` lolos,
  `make tasks-check` 3 passed.

## Hasil F4 (2026-10-25, integrasi & penutupan)

- `workspace/paparan-uu23-2026/README.md` §L4: status selesai, perintah kanonik, daftar keluaran,
  dan batas L4 (pointer bukan verdict; bbox hanya kecocokan kontigu).
- `workspace/paparan-uu23-2026/AGENTS.md`: perintah `build_pointers.py` (pilot + produksi) dan
  Definisi selesai butir 21.
- Semua Acceptance Criteria §7 rencana TASK-277 tercentang.
- Task dipindah ke `tasks/02_completed/TASK-277-pointer-paparan-l4-uu23.md`;
  `tasks/tasks_manifest.json` disinkronkan (`sync_tasks_manifest.py`): backlog 39→38,
  completed 143→144.
- Gate akhir: `pytest` **285 passed**, `verify_output.py` lolos, `make tasks-check` **3 passed**,
  sha256 L0–L3 tetap `263a4119…f828c8`.

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Docs | ✅ | Task (di `02_completed`), README §L4, AGENTS.md butir 21, brief sesi, laporan F0–F4 |
| Code | ✅ | `scripts/build_pointers.py` (dry-run default, `--apply`, `--all`, `--register`, `--coverage`) |
| Tests | ✅ | `pytest tests -q` **285 passed** (263 baseline + 22 pointer); `verify_output.py` lolos; `make tasks-check` 3 passed |
| Schema | ✅ | 994 rekaman produksi tervalidasi; 0 invalid |
| Data | ✅ | 0 mutasi L0–L3 (sha256 agregat `263a4119…f828c8` identik sebelum/sesudah F0–F4) |
| Determinisme | ✅ | 20 berkas keluaran identik antar-dua produksi penuh |

## Temuan Terbuka (tidak memblokir penutupan TASK-277)

1. **B1 — residual L3**: 8 kartu L0_GAP, 1 TURUNAN, 8 TIDAK_LITERAL, `share-bappenas` 9,
   dan 3 kandidat FP `semantic_legal`. F0/F1 menambah bukti bahwa sebagian nilai `L0_GAP`
   justru **resolve ke label sumbu** (`fgd` 10/19/20, `share-bappenas` 9), jadi B1 tidak
   boleh ditutup oleh pointer. Perlu keputusan OCR/vision, `human_verified`, koreksi kartu,
   atau klasifikasi residual.
2. **B2 (opsional)** — 7 `HUKUM_TIDAK_TERDAFTAR`; impor UU 6/2023, 1/2026, 9/2015 belum ada.

## Next Steps

1. B1 tetap terbuka: 7 butir B1 berstatus BERBEDA perlu dipersempit ke level butir;
   `L0_GAP`/`TURUNAN` menunggu keputusan OCR/vision/`human_verified`.
2. HTML opsional dapat dibuat belakangan bila review visual diperlukan.
3. B2 opsional: impor UU 6/2023, 1/2026, 9/2015 untuk menutup 7 `HUKUM_TIDAK_TERDAFTAR`.
