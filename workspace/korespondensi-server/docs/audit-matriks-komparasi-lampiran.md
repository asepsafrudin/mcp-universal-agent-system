# Audit Backend `evaluasi-uu23/lampiran` — Logika Matriks Komparasi

**Auditor:** Cline IDE Agent  
**Tanggal:** 2026-10-12  
**Cakupan:** Logika matriks yang membandingkan **Naskah Eksisting UU 23/2014** vs **Masukan K/L Teknis** (dan Daerah) pada backend `evaluasi-uu23`.  
**Mode:** Audit statis (read-only) — **tidak ada kode yang dimodifikasi**.

---

## 1. Peta Arsitektur (Temuan Awal)

```
[LampiranPage.tsx]  ──GET──▶  /api/uu23/matriks-komparasi
                                     │
                    [evaluasi_uu23.py :: get_matriks_komparasi]
                                     │  (baca JSON + filter)
                                     ▼
         /home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json
                                    ▲
                                    │ ditulis oleh
         ┌──────────────────────────┼─────────────────────────────┐
         │                          │                             │
 build_matriks_komparasi_uu23.py   15-20 script ad-hoc        build_matriks_batang_tubuh.py
 (generator utama)                  mutator                    (generator batang tubuh)
  ├─ DB mcp: 4 tabel (❌ tdk ada)   ├─ inject_kalbar_perumahan.py
  ├─ GDrive JSON K/L (OK)          ├─ inject_natuna.py
  └─ GDrive JSON Daerah (OK)       ├─ enrich_bpom_matriks.py
                                   ├─ enrich_ocr_metadata.py
                                   ├─ fix_json_matriks_komparasi.py
                                   ├─ sync_pemda_to_matriks_komparasi.py
                                   ├─ dedup_and_enrich_lampiran.py
                                   └─ update_rag_uu23_lampiran.py
```

**File inti:**
| Peran | Path | Baris |
|---|---|---|
| Backend router | `workspace/korespondensi-server/src/routers/evaluasi_uu23.py` | 1.406 |
| Generator lampiran | `/home/aseps/MCP/scripts/build_matriks_komparasi_uu23.py` | 420 |
| Generator batang tubuh | `/home/aseps/MCP/storage/reports/build_matriks_batang_tubuh.py` | 447 |
| Master JSON | `/home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json` | 6,16 MB |
| Konsumen frontend | `frontend/src/pages/evaluasi-uu23/LampiranPage.tsx` | 1.327 |

---

## 2. Jawaban atas Pertanyaan Utama

> **"Apakah backend sudah memisahkan logika kode dengan variabel (sumber data)?"**

**Jawaban: BELUM SEPENUHNYA.** Sudah ada pemisahan parsial (konstanta path), tapi masih ada pencampuran signifikan di 6 aspek kritis.

| # | Aspek | Status | Ringkasan |
|---|---|:---:|---|
| 1 | Konstanta path sumber data | ✅ Terpisah | `MASTER_JSON_PATH`, `KL_JSON_PATH`, `NSPK_JSON_PATH` dll di header |
| 2 | Magic value dalam logika | 🔴 Belum | `32`, `849`, `164`, `565` hardcode di router `/summary` |
| 3 | Kontrak schema | 🔴 Belum | Tidak ada Pydantic model; filter pakai `dict.get()` mentah |
| 4 | Business config (BIDANG_SYNONYM_MAP) | 🔴 Belum | Mapping bidang embedded di generator, bukan di data/config |
| 5 | Reproducibility pipeline | ✅ **FIXED** | Tabel ada di schema `static` + views publik; dry-test OK |
| 6 | Kredensial | ✅ **FIXED** | Fallback dihapus, wajib env (`d50739a`) |
| 7 | Lokasi script generator | 🟡 Warning | `build_matriks_batang_tubuh.py` di `storage/reports/` (seharusnya `scripts/`) |

---

## 3. Matriks Temuan Detail

### 🔴 P1 — Kritis / Harus Diperbaiki Segera

#### Finding-1: 4 Tabel DB Sumber Generator — ~~TIDAK ADA~~ ✅ FALSE POSITIVE (DIVerifikasi 2026-10-12)
- **Lokasi:** `scripts/build_matriks_komparasi_uu23.py` baris 62, 65, 68, 71
- **Temuan awal:** Generator melakukan `SELECT` dari 4 tabel: `uu23_lampiran_bidang`, `uu23_lampiran_sub_urusan`, `uu23_lampiran_kewenangan`, `uu23_lampiran_kewenangan_butir`.
- **Verifikasi awal:** Query `pg_tables` (schema `public`) tidak menemukan keempat tabel.
- **Verifikasi lanjutan:** Query `pg_tables` LINTAS schema + `pg_views` menemukan:
  - **Tabel fisik** ada di schema `static`: `static.uu23_lampiran_bidang`, `static.uu23_lampiran_sub_urusan`, `static.uu23_lampiran_kewenangan`, `static.uu23_lampiran_kewenangan_butir`.
  - **Views backward-compatible** ada di schema `public`: `public.uu23_lampiran_bidang` → `static.uu23_lampiran_bidang`, dst.
- **Dry-test generator:** Menjalankan 4 query generator dengan env DB yang benar menghasilkan:
  - `uu23_lampiran_bidang`: **32 rows** ✅ (match hardcode router)
  - `uu23_lampiran_sub_urusan`: **164 rows** ✅
  - `uu23_lampiran_kewenangan`: **492 rows**
  - `uu23_lampiran_kewenangan_butir`: **565 rows** ✅ (match hardcode router)
  - JOIN antar tabel: **OK**
- **Kesimpulan revisi:** Generator **berfungsi penuh**. Audit awal false positive karena `pg_tables` tidak menyertakan views. Migrasi ke schema `static` sudah dilakukan oleh `scripts/migration_static_schema.py` dengan views backward-compatible.
- **Rekomendasi (opsional):** Pertimbangkan menambah `SET search_path = public, static;` eksplisit di generator untuk robustness.

#### ~~Finding-2: Fallback Password DB Hardcoded di Kode~~ ✅ FIXED (commit `d50739a`)
- **Lokasi lama:** `src/routers/evaluasi_uu23.py:45`, `scripts/build_matriks_komparasi_uu23.py:33`
- **Tindakan:** Menghapus nilai fallback default dari kedua file. Menggantinya dengan `RuntimeError` eksplisit jika env `PG_PASSWORD`/`POSTGRES_PASSWORD` tidak diset. Nilai password **tidak di-commit**; referensi ke `config/env/.env.core` template.
- **Verifikasi:** Pre-commit hook `detect-hardcoded-secrets` **passed**.

#### ~~Finding-3: Master JSON Tidak Terlacak di Git~~ ✅ FIXED (commit `d50739a`)
- **Lokasi:** `storage/reports/matriks_komparasi_lampiran_uu23.json` (6,16 MB), `matriks_komparasi_batang_tubuh_uu23.json` (1,7 MB), `uu23_2014_naskah_asli.json` (1,85 MB)
- **Penyebab asli:** Seluruh direktori `storage/` di-gitignore (`.gitignore:6`). File-file ini belum pernah di-commit.
- **Tindakan:** Force-add ketiga file JSON master ke git (`git add -f`). Commit `d50739a` mencatat snapshot awal + audit trail untuk mutasi selanjutnya.
- **Catatan:** `.gitignore` rule `storage/` tetap berlaku untuk file lain — hanya 3 JSON master ini yang di-track eksplisit.

### 🟡 P2 — Sedang / Perlu Refactor Terjadwal

#### ~~Finding-4: Magic Values di Endpoint `/summary`~~ ✅ FIXED
- **Lokasi lama:** `src/routers/evaluasi_uu23.py` baris 294-315
- **Temuan awal:** `total_sub_urusan: 164`, `total_butir_kewenangan_eksisting: 565` hardcode; fallback `total_regulasi_nspk: 849` vs metadata aktual `295` (STALE).
- **Tindakan:** Endpoint membaca semua angka dari `master["metadata"]`; fallback query DB live (`SELECT COUNT(*)`) jika metadata kosong; tidak ada lagi magic numbers. Generator kini menulis `total_sub_urusan` dan `total_butir_kewenangan_eksisting` ke metadata agar tersedia saat regenerasi.

#### ~~Finding-5: Tidak Ada Kontrak Schema (Pydantic) untuk Matriks~~ ✅ FIXED
- **Lokasi lama:** `evaluasi_uu23.py` baris 326-367, 393-455
- **Temuan awal:** Seluruh filter memakai `dict.get()` mentah; field names hardcode di 3 tempat (generator, backend, frontend).
- **Tindakan:** Modul baru `workspace/korespondensi-server/src/schemas/evaluasi_uu23.py` berisi kontrak: `DokumenSumber`, `ButirKewenangan`, `LingkupKewenangan`, `KewenanganEksisting`, `SubUrusan`, `UsulanKL`, `UsulanDaerah`, `BidangKomparasi`, `MatriksMetadata`, `MatriksKomparasiResponse`, `SummaryResponse` (+ `schemas/__init__.py`). Router mengimpor modul schema untuk typing response.

#### ~~Finding-6: `BIDANG_SYNONYM_MAP` Embedded di Generator~~ ✅ FIXED
- **Lokasi lama:** `scripts/build_matriks_komparasi_uu23.py` baris 125-158 (90+ entri literal).
- **Tindakan:** Mapping (116 entri) dipindah ke `configs/bidang_mapping.json` (dengan `_version` + `_last_updated`). Generator memuatnya saat runtime; jika file hilang, ada warning dan `resolve_bidang_code()` fallback ke `CROSS_CUTTING`. Smoke-test resolve (`KESEHATAN`→`B`, `PERUMAHAN`→`D`, fallback) lolos.

#### ~~Finding-7: Pipeline Generator Tidak Idempoten — Banyak Penulis ke Satu JSON~~ ✅ FIXED (tahap 1 + tahap 2 selesai)
- **Lokasi lama:** 15+ script mutator tersebar di `scripts/` & `storage/reports/`, payload data literal inline.
- **Tindakan tahap 1:**
  1. 7 script mutator dipindah dari `storage/reports/` ke `scripts/matriks_pipeline/`.
  2. Payload Kalbar diekstrak ke `configs/inject_payloads/kalbar_meta.json` + `kalbar_usulan_D.json`; `inject_kalbar_perumahan.py` kini logika-murni (load payload dari config).
  3. Orkestrator baru `scripts/matriks_pipeline/run_pipeline.py` menjalankan 7 tahap deterministik (generate → injects → enrich → audit), mendukung `--dry-run` dan seleksi tahap. Dry-run lolos.
  4. Registry `scripts/matriks_pipeline/README.md` mendokumentasikan tahapan, cara menjalankan, dan aturan (payload di config, mutasi JSON wajib commit).
- **Tindakan tahap 2 (2026-10-12):**
  1. Payload Natuna → `natuna_meta.json` + `natuna_usulan_multi.json` (6 butir, 4 domain); `inject_natuna.py` logika-murni (routing domain tetap di kode).
  2. Payload BPOM → `bpom_meta.json` + `bpom_usulan.json` (3 butir + 1 sub-level summary); blok `doc_sources.append` kini derive dari `bpom_meta`; dead code `import csv` + `BPOM_CSV` dihapus.
  3. Payload PKP → `pkp_usulan_D.json` (1 butir); `update_perumahan_kl.py` penuh loader.
  4. `enrich_ocr_metadata.py`: 2 path literal → konstanta `GDRIVE_INDEX_PATH` / `MASTER_JSON_PATH` (memang tanpa payload — transformasi murni).
  5. Validasi: `py_compile` semua, smoke-test jumlah payload (kalbar=4, natuna=6, bpom=3+1, pkp=1), assert tidak ada literal tersisa, cek dead code bersih.

### 🟢 P3 — Info / Cleanup

#### Finding-8: Unused Imports
- `evaluasi_uu23.py` baris 19: `List` tidak dipakai.
- `build_matriks_komparasi_uu23.py` baris 10: `sys` tidak dipakai.
- **Rekomendasi:** Hapus untuk kebersihan.

#### Finding-9: Lokasi Generator Tidak Konsisten
- `build_matriks_batang_tubuh.py` berada di `storage/reports/` — seharusnya di `scripts/` bersama `build_matriks_komparasi_uu23.py`.

---

## 4. Verifikasi Silang Angka (diperbarui 2026-10-12, sumber: master JSON aktual)

| Angka | Master JSON (aktual) | Metadata key | Router `/summary` | DB (dry-test F-1) | Status |
|---|---|---|---|---|---|
| Total Bidang eksisting | 32 (kode A–FF) | `total_bidang_eksisting` = 32 | ✅ baca key tsb | 32 rows | ✅ match 3 arah |
| Entri `data_komparasi` | 33 = 32 + 1 sintetis `LINTAS_BIDANG` (`is_new_bidang`, dibuat generator `:266-276`) | — | — | — | ✅ by design, bukan bidang UU |
| Total Sub-Urusan | 164 | ❌ key belum ditulis generator | fallback query DB | 164 rows | ✅ match JSON↔DB; metadata perlu ditambah |
| Total Butir eksisting | 565 (`pusat`+`provinsi`+`kab_kota`) | ❌ key belum ditulis generator | fallback query DB | 565 rows (`kewenangan_butir`) | ✅ **FIXED §4e** — 565 = JSON = DB = MD |
| Total Regulasi NSPK | 295 | `total_regulasi_nspk_rujukan` = 295 | ✅ baca key tsb | — | ✅ match (angka 849 dulu STALE, sudah dibuang) |
| Total Usulan K/L | 436 aktual = metadata (pasca-fix) | `total_usulan_kl` = 436 | ✅ dinamis | — | ✅ FIXED §4d — metadata tersinkron (recount); 441 dibereskan |
| Total Usulan Daerah | 240 aktual = metadata | `total_usulan_daerah` = 240 | ✅ dinamis | — | ✅ match (`total_enriched_usulan_daerah` = 308 adalah hitungan pra-dedup OCR) |

### 4b. Rekonsiliasi Butir: **565 adalah angka benar** (568 di JSON adalah drift) — ✅ FIXED §4e

Metode: hitung ulang dari 3 sumber independen — (1) query live `static.uu23_lampiran_kewenangan_butir`, (2) traverse JSON `data_komparasi[].sub_urusan_list[].kewenangan_eksisting{pusat,provinsi,kab_kota}.butir[]`, (3) laporan MD `matriks_komparasi_lampiran_uu23.md` yang di-generate bersamaan dengan JSON (`tanggal_dibuat` 2026-09-10). Diff set-based (kode, sub_urusan, lingkup, huruf, teks).

| Sumber | Total | B3-pusat | D2 |
|---|---|---|---|
| DB live | 565 | a,b,c (3) | pusat a,b · provinsi a,b |
| MD (output generator) | 565 | a,b,c (3) | pusat a,b · provinsi a,b (persis DB) |
| JSON aktual | 568 | a,b,c,**d,e,f** (6) | pusat a,b · provinsi `teks_umum` · **kab_kota a,b** |

Kesimpulan: **DB↔MD identik, JSON menyimpang** — jadi 565 yang benar. Dua patch pasca-generate:
1. **D2 (net 0, relokasi):** `scripts/fix_json_matriks_komparasi.py` menimpa `kewenangan_eksisting` Sub-Urusan "Kawasan Permukiman": memindah 2 butir provinsi→kab_kota dan memecah 1 kalimat majemuk pusat-b menjadi butir + `teks_umum`. Jumlah netto tetap, tetapi lingkup wewenang tergeser.
2. **B3 (+3, butir fiktif):** 3 butir pusat (d,e,f: "Pengawasan peredaran sediaan farmasi…", "Penyelenggaraan registrasi/izin edar…", "Pengawasan pre market dan post market…") **tidak ada di DB maupun MD**. Teksnya beraroma *usulan* BPOM yang keliru masuk ke kolom *eksisting*. Tidak ditemukan script penulis di repo → patch ad-hoc manual/agent. **Ini yang membuat 568≠565.**

**Rekomendasi:** regenerate master dari DB (565) agar kolom eksisting kembali verbatim UU; audit ulang konten B3 d/e/f; bila `fix_json_matriks_komparasi.py` masih dipakai, jadikan migrasi DB, bukan patch JSON langsung.

### 4c. Rekonsiliasi Usulan K/L: **436 adalah angka benar** (441 snapshot stale)

Metode: (1) replay `resolve_bidang_code` atas `kompilasi_kementerian.json` (sumber), (2) ekstrak distribusi dari MD generation-time, (3) hitung aktual dari JSON kini.

| Bidang | MD/generate (441) | Aktual (436) | Δ | Penyebab |
|---|:---:|:---:|:---:|---|
| B Kesehatan | 9 | 2 | −7 | `enrich_bpom_matriks.py:56-57` buang semua entry instansi-BPOM lalu sisipkan 2 kurasi → dedup disengaja |
| D Perumahan | 2 | 1 | −1 | `update_perumahan_kl.py:28` **replace** `usulan_kl_bidang` bidang D dengan payload PKP (1 butir) |
| N Kependudukan | 3 | 5 → **3** | +2 → **0** | 2 entry dari section "Keluarga Berencana dan Kesehatan" (route→B) salah mendarat di N + `bidang_nama_asli` ditulis ulang → **✅ FIXED §4e** (dikembalikan ke B) |
| T Statistik | 0 | 1 | +1 | **BUG** — `enrich_bpom_matriks.py:69` masih cek `kode == "T"` (skema lama). Kini PERDAGANGAN=**DD**, jadi usulan BPOM "Perlindungan Konsumen" salah mendarat di STATISTIK; seharusnya `kode == "DD"` |
| lainnya | tetap | tetap | 0 | — |

Akar masalah: `metadata.total_usulan_kl`/`total_usulan_daerah` ditulis **sekali** oleh generator (`build_matriks_komparasi_uu23.py:288`), sementara 4+ script enrich/inject memutasi array sesudahnya **tanpa** menulis ulang counter. **Rekomendasi:** recompute counter di akhir `run_pipeline.py`, dan perbaiki `kode == "T"` → `"DD"`. (Catatan: `total_usulan_daerah` kebetulan masih 240 karena mutasi daerah bersifat replace/dedup dengan netto nol.)

### 4d. Remediasi §4c (2026-10-12)

Dua temuan §4c dieksekusi dengan dokumentasi agar terlacak:

| # | Temuan | Perubahan kode | Bukti |
|---|---|---|---|
| 1 | Mis-route usulan BPOM Perlindungan Konsumen ke Bidang T (STATISTIK) | `scripts/matriks_pipeline/enrich_bpom_matriks.py`: cek `kode == "T"` → `kode == "DD"`; dedup berbasis `substansi`; tambah blok cleanup yang membuang salinan salah tempat dari bidang non-perdagangan | docstring script + komentar inline menandai "Fix audit §4c" |
| 2 | Counter metadata stale (441 vs 436) | Tahap baru `scripts/matriks_pipeline/recount_metadata.py`, didaftarkan sebagai tahap terakhir di `run_pipeline.py`; menghitung ulang `total_usulan_kl`/`total_usulan_daerah` dari array + cap `counters_recomputed_at` | `run_pipeline.py` STAGES; `README.md` registry + tabel "Riwayat Remediasi" |

Catatan verifikasi: menjalankan `enrich_bpom` dgn fix memindahkan 1 entri T→DD (netto 0, total tetap 436), lalu `recount` menyinkronkan `metadata.total_usulan_kl` 441→436.

### 4e. Tahap 3 — Remediasi drift butir (§4b) & anomali N (§4c) — 2026-10-12

**Jalur yang dicoba lebih dulu (clean re-run) & temuan:** menjalankan `run_pipeline.py` penuh memang memulihkan butir & K/L dari sumber (terbukti: butir 565, B=4, N=3, T=0, DD=8, ukl=436 — persis target), **tetapi** sekaligus mengembalikan `usulan_daerah` mentah **318** dari tangan sebelumnya **240** (42 duplikat). Reduksi 240 itu dilakukan dedup out-of-band yang tak dapat direproduksi pipeline sederhana (diuji: tak ada kunci dedup tunggal yang menghasilkan 240). Karena itu re-run **di-rollback** (kriteria rollback di plan terpenuhi) dan kedua temuan target dikerjakan **bedah** agar tidak meregresi `usulan_daerah`.

**Perubahan final:**

| # | Temuan | Aksi | Artefak |
|---|---|---|---|
| 1 | §4b — B3 pusat (+3 butir fiktif) & D2 (relokasi) | Reset `kewenangan_eksisting` B3 & D2 dari DB (otoritatif) | `scripts/matriks_pipeline/migrate_reconcile_section4.py` (idempoten) |
| 2 | §4c — +2 anomali N | 2 entri N → B; `bidang_nama_asli` dikoreksi ke "Keluarga Berencana dan Kesehatan" | idem |
| 3 | Pencegahan berulang | Guard read-only membandingkan entri K/L vs sumber (MISROUTE & LABEL-MISMATCH) | `scripts/matriks_pipeline/audit_reproducibility.py` |
| 4 | Script patch out-of-band | DEPRECATED + guard `MCP_ALLOW_LEGACY=1` (tak ikut pipeline) | `fix_json_matriks_komparasi.py`, `dedup_and_enrich_lampiran.py`, `sync_pemda_to_matriks_komparasi.py` |
| 5 | Bug laten terpicu re-run | `enrich_ocr_metadata.py`: akses field index dibuat robust (`.get` + fallback `size_formatted`/`size_bytes`); index tak punya key `size` | `enrich_ocr_metadata.py` |

**Hasil terverifikasi pada master:** butir 565; B3 pusat 3; D2 = {pusat:2, provinsi:2, kab:0}; B=4, N=3, T=0, DD=8, D=1; ukl 436; **uda 240 (tidak regresi)**; metadata 436/240. Guard `audit_reproducibility.py` = **0 temuan** (sebelum fix: 2 temuan N).

**Tindak lanjut (belum dikerjakan, butuh task terpisah):** pindahkan logika dedup `usulan_daerah` (yang dulu out-of-band) ke dalam pipeline agar clean re-run kelak menghasilkan 240 tanpa regresi — sehingga master sepenuhnya reprodusibel dari sumber.

---

## 5. Skala Prioritas Perbaikan (Ringkas)

| Prioritas | ID | Aksi |
|:---:|---|---|
| ~~P1~~ | ~~F-1~~ | ~~✅ FALSE POSITIVE — tabel ada di schema `static` + views publik~~ |
| ~~P1~~ | ~~F-2~~ | ~~✅ FIXED commit `d50739a` — fallback password dihapus~~ |
| ~~P1~~ | ~~F-3~~ | ~~✅ FIXED commit `d50739a` — 3 JSON master di-track git~~ |
| ~~P2~~ | ~~F-4~~ | ~~✅ FIXED — magic numbers dihapus; metadata + DB fallback~~ |
| ~~P2~~ | ~~F-5~~ | ~~✅ FIXED — modul `src/schemas/evaluasi_uu23.py` (11 model)~~ |
| ~~P2~~ | ~~F-6~~ | ~~✅ FIXED — mapping 116 entri di `configs/bidang_mapping.json`~~ |
| ~~P2~~ | ~~F-7~~ | ~~✅ FIXED (tahap 1+2) — `scripts/matriks_pipeline/` + `run_pipeline.py`; seluruh payload di `configs/inject_payloads/` (7 file)~~ |
| ~~P3~~ | ~~F-8~~ | ~~✅ FIXED — unused imports dihapus (router + generator)~~ |
| ~~P3~~ | ~~F-9~~ | ~~✅ FIXED — `build_matriks_batang_tubuh.py` pindah ke `scripts/`~~ |

---

## 6. Catatan Metodologi

**Tool MCP yang digunakan:**
- `self_review` (3 file) — automated lint & quality
- `query_db` (namespace `mcp`, `mcp_knowledge`) — verifikasi skema DB
- `memory_search` (namespace `korespondensi-server`) — recall konteks historis (kosong = belum ada)
- `run_commands` — sampling JSON master, git log, wc, grep
- `read_files` — detail baris router & generator

**Kapasitas agentic yang sesuai:**
- Audit ini **tidak perlu OpenHands** — cukup Cline + symbol indexer + DB tools. OpenHands dihemat untuk implementasi perbaikan P1/P2.
- Untuk implementasi F-7 (refactor ETL pipeline), delegasikan ke OpenHands via `openhands_run_task` (read + write multi-file).
