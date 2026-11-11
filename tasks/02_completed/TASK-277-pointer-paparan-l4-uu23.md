# TASK-277: L4 Pointer Paparan — Tautan Bukti Kartu L3 ke L0/L1 dan Rujukan Hukum

**Dibuat:** 2026-10-25
**Status:** COMPLETED — F0–F4 selesai 2026-10-25; residual B1 tetap terbuka sebagai pekerjaan terpisah
**Priority:** HIGH (deliverable L4; kredibilitas bukti paparan)
**Assignee:** TBD (sesi baru)
**Inisiatif:** Pipeline Paparan UU 23/2014 (L0–L4)
**Terkait:** TASK-274, TASK-275, TASK-276, `workspace/paparan-uu23-2026`
**Prompt sesi:** `workspace/paparan-uu23-2026/docs/prompt-sesi-2026-10-25-l4-pointer-paparan.md`
**Baseline angka:** 2026-10-25 (lihat `storage/reports/keputusan-angka-l3.md` §6)

---

## 1. Latar Belakang

Pipeline L0–L3 sudah tuntas sebagai pipeline: L0 **17/17 PASS**, `verify_output.py` lolos,
L3 **231 kartu** dengan **0 ERROR**, dan `pytest tests -q` **263 passed**. Status proyek
tercatat `SELESAI` untuk tujuan awal (uji maturitas engine + indeks/navigasi).

Namun L3 secara desain hanya **navigasi**, bukan bukti otoritatif. Kartu memuat `judul`,
`inti_pesan`, `poin`, `data`, `anomali`, `kutipan`, dan `confidence`, tanpa tautan eksplisit
ke lokasi bukti di L0/L1. L4 disebut di TASK-274/TASK-275 sebagai **“pointer paparan”** dan
sengaja ditunda sebagai task terpisah; belum ada spesifikasi operasional selain nama itu.

Dokumen sesi 2026-10-23 menyebut cakupan hukum yang kurang sebagai **satu-satunya penghalang**
menuju L4 yang kredibel. Karena itu L4 harus menggabungkan dua hal: pointer lokasi bukti
(halaman/region/kutipan L0) dan status rujukan hukum (registry + revocations).

## 2. Definisi Operasional yang Diusulkan (D1)

L4 = lapisan **pointer bukti** deterministik, bukan lapisan klaim baru:

```json
{
  "doc": "fgd-revisi-uu-23-2014-copy",
  "page": 19,
  "card_path": "data[2]",
  "teks": "Rp506.560,74",
  "status": "OK",
  "sumber": {
    "lapisan": "L0",
    "halaman": 19,
    "region_id": "r03",
    "bbox": [x0, y0, x1, y1],
    "kutipan_verbatim": "...",
    "sha256_halaman": "..."
  },
  "rujukan_hukum": [
    {"teks": "Pasal 18", "status": "DICABUT", "oleh": "UU-1-2022 Pasal 189 ayat (1)"}
  ]
}
```

Keluaran yang diusulkan:

- `storage/pointers/<slug>.jsonl` — satu baris per butir yang dapat ditautkan.
- `storage/pointers/schema.json` — JSON Schema + validator.
- `storage/reports/pointers.md` — cakupan per dokumen + tabel residual.
- `storage/reports/pointers.html` — opsional, review visual (statis, tanpa server baru).

Yang **bukan** L4: menulis ulang L0/L1/L2/L3, menambah klaim/angka baru, OCR/vision massal,
scraping hukum, atau mengubah verdict PASS/WARN.

## 3. Ruang Lingkup

**Dikerjakan:**

- Resolver deterministik `scripts/build_pointers.py` dengan mode `--only`, `--pages`,
  `--dry-run` (default), dan `--apply`.
- Skema pointer + validator; pemetaan kartu → halaman/region/kutipan L0 via
  `storage/geometry/` dan `storage/normalized/`.
- Penautan rujukan hukum via `legal_registry`/`validate_citations` (status pasal).
- Klasifikasi residual eksplisit (tidak ada butir hilang diam-diam).
- Laporan cakupan + review HTML opsional; tes unit dan gate proyek.

**Tidak dikerjakan:**

- Koreksi kartu L3, L0, atau engine ekstraksi.
- OCR/vision halaman bergambar (keputusan terpisah; lihat B1).
- Scraping massal atau impor hukum baru tanpa naskah resmi + sha256.
- Perubahan UI panel review yang sudah ada.

## 4. Prasyarat / Blocker

### B1 — Residual L3 yang memengaruhi cakupan pointer

- 8 kartu dengan angka yang hanya ada di citra/L0_GAP: `bahan-sekretaris` 6;
  `fgd` 10/11/16/19/20; `materi-fitra` 5/11.
- 1 `TURUNAN` (`fgd` 11 `1700`) dan 8 `TIDAK_LITERAL` (`pengantar` 5).
- 1 kartu `share-bappenas` 9: kartu menulis label sumbu `1,600,0`/`1,400,0` sedangkan
  halaman `1.600,0`/`1.400,0`.
- 3 WARNING `semantic_legal` yang tampak beda bentuk “Nomor” vs “No.” (kandidat FP).

**Keputusan yang diminta:** OCR/vision, allowlist `human_verified`, koreksi kartu, atau
klasifikasi residual. L4 **tidak boleh** mengarang pointer untuk nilai yang tidak ada di L0.

### B2 — Cakupan hukum (opsional, tidak memblokir F0–F2)

- 7 `HUKUM_TIDAK_TERDAFTAR` di `reference-validation.json`.
- Impor pasal-level UU 6/2023, UU 1/2026, UU 9/2015 masih tertunda.
- Tanpa impor, pointer hukum tetap dibuat dengan status `TIDAK_TERDAFTAR`.

### B3 — Keputusan owner D1–D5

Lihat §6. F0 hanya boleh menghasilkan bahan keputusan; implementasi menunggu jawaban.

## 5. Fase & Gate

| Fase | Isi | Gate terukur |
| :-- | :-- | :-- |
| **F0** | Inventaris read-only + kontrak skema + sampel 10 kartu + bahan keputusan D1–D5 | `storage/reports/l4-pointer-inventaris.md` + `storage/pointers/schema.json`; 0 mutasi L0–L3; `git status` bersih untuk `storage/{extracted,normalized,semantic}` |
| **F1** | Resolver `build_pointers.py` untuk 1 dokumen/10 halaman | 10/10 halaman diproses; setiap pointer resolve ke halaman + kutipan/region, atau residual berlabel; tes unit; 0 mutasi lapisan bawah |
| **F2** | Kebijakan residual & gap (B1) | Setiap butir berstatus `OK`/`NO_REGION`/`NO_QUOTE`/`L0_GAP`/`HUMAN_VERIFIED`/`TURUNAN`/`TIDAK_LITERAL`; 0 butir hilang diam-diam; jumlah residual = baseline |
| **F3** | Produksi penuh 231 kartu + laporan + HTML opsional | 231/231 kartu; dua kali jalan menghasilkan sha256 identik; `verify_output.py` lolos; `pytest` hijau; 0 mutasi L0–L3 |
| **F4** | Integrasi & penutupan | README/AGENTS diperbarui; `make tasks-check` hijau; laporan cakupan final + residual; task dipindah ke `02_completed` |

## 6. Keputusan Owner (D1–D5)

| Kode | Pertanyaan | Opsi | Rekomendasi |
| :-- | :-- | :-- | :-- |
| **D1** | Apa definisi L4? | A. Pointer bukti (halaman/region/kutipan + status hukum); B. Pointer hukum saja; C. Pointer halaman saja | **A** — menjawab “di mana buktinya?” dan “apa status hukumnya?” sekaligus |
| **D2** | Granularitas | A. Per butir (`data`, `kutipan`, `poin`); B. Per kartu | **A** untuk `data`/`kutipan`; `poin`/`inti_pesan` boleh per kartu |
| **D3** | Kebijakan residual | A. Klasifikasi eksplisit, tanpa pointer karangan; B. Buang butir yang tidak resolve | **A** — kejujuran cakupan lebih penting daripada angka 100% palsu |
| **D4** | Format keluaran | A. JSONL + Markdown + HTML opsional; B. JSON tunggal | **A** — JSONL ramah audit, Markdown ramah manusia |
| **D5** | Impor hukum tertunda | A. Tunda, tandai `TIDAK_TERDAFTAR`; B. Impor dulu sebelum F3 | **A** — tidak memblokir F0–F2; bisa dinaikkan sebelum F3 bila owner ingin cakupan penuh |

### 6.1 Keputusan owner (2026-10-25) — DISETUJUI

| Kode | Keputusan | Catatan pelaksanaan |
| :-- | :-- | :-- |
| D1 | **A** — pointer bukti (halaman/region/kutipan + status hukum) | `sumber.lapisan` selalu `L0`; `rujukan_hukum[]` diisi dari mesin registry |
| D2 | **A** — per butir `data`/`kutipan`; `poin`/`inti_pesan` per kartu | Target 994 pointer untuk F3 |
| D3 | **A** — klasifikasi residual eksplisit, tanpa pointer karangan | 10 status di `schema.json`; 0 butir hilang diam-diam |
| D4 | **A** — JSONL + Markdown + HTML opsional | HTML ditunda sampai F3 bila diperlukan |
| D5 | **A** — tunda impor hukum, tandai `TIDAK_TERDAFTAR` | 7 rujukan berstatus transparan |

**Tiga butir kontrak F0 dikonfirmasi owner (2026-10-25):**

1. Pemetaan status: `OK` = region/bbox tersedia; `NO_REGION` = hanya halaman.
2. Angka pendek (murni angka, <16 karakter) **tidak pernah** diberi bbox.
3. `catatan` **wajib** diisi bila teks cocok ke label sumbu/baris tabel, bukan nilai data.

## 7. Acceptance Criteria

- [x] (Wajib) F0 read-only: tidak ada perubahan pada `storage/extracted/`,
      `storage/normalized/`, `storage/semantic/`, atau kartu L3.
- [x] `storage/pointers/schema.json` ada dan divalidasi oleh tes.
- [x] `scripts/build_pointers.py` deterministik; `--dry-run` default, `--apply` eksplisit.
- [x] 231/231 kartu diproses; setiap butir `data`/`kutipan` punya pointer atau residual berlabel
      (994/994, 0 dilewati).
- [x] 100% pointer `OK` resolve ke halaman yang ada dan kutipan yang benar-benar substring L0
      (setelah normalisasi tipografi); 0 kutipan karangan (994 rekaman valid skema).
- [x] Residual dilaporkan per kategori dan per dokumen; totalnya cocok dengan baseline B1
      (23 residual, seluruhnya tercakup `baseline-b1.json`, 0 baru).
- [x] Dua kali jalan penuh menghasilkan sha256 identik (20 berkas).
- [x] `pytest tests -q` (proyek) hijau (285 passed); `python scripts/verify_output.py` lolos;
      `make -C /home/aseps/MCP tasks-check` hijau.
- [x] `storage/reports/pointers.md` memuat cakupan per dokumen + manifest sha256, dan
      `storage/reports/pointers-residual.md` memuat tabel residual + rekonsiliasi.
- [x] README/AGENTS memuat perintah kanonik dan batas L4.

## 8. Risiko & Mitigasi

| Risiko | Mitigasi |
| :-- | :-- |
| Halaman bergambar tidak punya teks L0 | Klasifikasi `L0_GAP`/`HUMAN_VERIFIED`; jangan mengarang kutipan; keputusan B1 |
| Pointer dianggap bukti otoritatif | Legenda status + tegaskan L3 draft; pointer menunjuk L0, bukan menggantikan L0 |
| Cakupan hukum belum lengkap | Status `TIDAK_TERDAFTAR` transparan; impor hukum sebagai pekerjaan terpisah |
| Skema menyimpang antar-dokumen | JSON Schema + validator + tes regresi |
| Mutasi diam-diam pada lapisan bawah | Mode read-only, backup, `git status`/sha256 proof |
| Output HTML membesar | JSONL sebagai sumber; HTML statis dengan `--reuse`/lazy |

## 9. Dependensi

- Depends on: TASK-274 (selesai), TASK-275 (selesai), TASK-276 (selesai), keputusan B1 + D1–D5.
- Blocks: None (belum ada task hilir yang menunggu L4).

## 10. Catatan Operasional

- Interpreter: `/home/aseps/MCP/.venv/bin/python`; dilarang `sudo`.
- Artefak hanya di `storage/`; jangan menulis ke `scripts/` atau `inputs/`.
- Baca `AGENTS.md` proyek + `storage/reports/keputusan-angka-l3.md` §6 sebelum mulai.
- Mulai dari F0 read-only; jangan mengimplementasikan F1 sebelum D1–D5 dijawab.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-25 | BACKLOG | Command Code (sesi persiapan) | Task + brief sesi dibuat dari kesimpulan L0–L3; belum ada mutasi data |
| 2026-10-25 | BACKLOG (F0 selesai) | Command Code (sesi F0 read-only) | `storage/pointers/schema.json` + `storage/reports/l4-pointer-inventaris.{md,json}`. 994 butir wajib pointer: 979 resolve (15 residual `data`: L0_GAP 11, PARAFRASE 3, TURUNAN 1); `kutipan` 382/382 resolve. Presisi: kutipan REGION 343 / PAGE 39; data REGION 77 / PAGE 520. 0 mutasi L0–L3 (sha256 agregat identik). Gate: pytest 263, verify_output lolos, tasks-check 3. F1 menunggu D1–D5 |
| 2026-10-25 | BACKLOG (F1 selesai) | Command Code (sesi F0–F1) | D1–D5 = **A**; 3 butir kontrak disetujui. `scripts/build_pointers.py` + `tests/test_build_pointers.py` (15 tes). Pilot `fgd` hlm 4,10,11,15,16,19,20,26,32,42: **48 pointer = 48 butir** (0 dilewati) — OK 16, NO_REGION 25, L0_GAP 6, TURUNAN 1. Deterministik (sha256 `359edccd…` dua kali). Gate: pytest **278**, verify_output lolos, tasks-check 3, 0 mutasi L0–L3 |
| 2026-10-25 | BACKLOG (F2 selesai) | Command Code (sesi F0–F2) | Mode `--all` + `--register`; `policy.json` 23 entri; `baseline-b1.json` (12 butir B1 + 15 residual F0). Register 17 dokumen: **994 pointer = 994 butir**, residual **23** (tercakup 23, baru 0); rekonsiliasi **COCOK 4 · BERBEDA 7 · DI_LUAR_CAKUPAN 1**; 266 catatan audit. Deterministik (md `64a7eac9…`, json `267a0f17…`). Gate: pytest **284**, verify_output lolos, 0 mutasi L0–L3 |
| 2026-10-25 | BACKLOG (F3 selesai) | Command Code (sesi F0–F3) | Produksi penuh `--all --apply`: 17 JSONL + 17 laporan + `storage/reports/pointers.md`. **231/231 kartu**, **994/994 pointer**, 0 dilewati, 994 rekaman valid skema (0 invalid). Dua kali produksi: **20 berkas identik**. Gate: pytest **285**, verify_output lolos, tasks-check 3, 0 mutasi L0–L3 (`263a4119…`). HTML opsional ditunda |
| 2026-10-25 | COMPLETED (F4 selesai) | Command Code (sesi F0–F4) | Integrasi: README §L4 + perintah kanonik, AGENTS.md perintah + Definisi selesai butir 21, semua AC §7 tercentang. Task dipindah ke `tasks/02_completed/` + manifest disinkronkan. Gate akhir: pytest **285**, verify_output lolos, tasks-check **3 passed**, 0 mutasi L0–L3. B1 tetap terbuka (7 butir BERBEDA) |
