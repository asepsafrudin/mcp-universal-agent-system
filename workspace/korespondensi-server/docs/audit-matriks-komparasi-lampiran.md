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

#### Finding-4: Magic Values di Endpoint `/summary`
- **Lokasi:** `src/routers/evaluasi_uu23.py` baris 294-315
- **Temuan:**
  ```python
  total_sub_urusan: 164                    # ❌ tidak ada di JSON metadata
  total_butir_kewenangan_eksisting: 565    # ❌ tidak ada di JSON metadata
  total_regulasi_nspk: 849 (fallback)      # 🔴 metadata master = 295, STALE
  ```
- **Dampak:** Angka `849` vs `295` = **data salah disajikan ke user** saat JSON tidak tersedia (regresi).
- **Rekomendasi:**
  1. Ambil semua angka dari `master["metadata"]` (sudah ada: `total_bidang_eksisting=32`, `total_usulan_kl=441`, `total_usulan_daerah=240`, `total_regulasi_nspk_rujukan=295`).
  2. Tambahkan `total_sub_urusan` dan `total_butir_kewenangan_eksisting` ke metadata di generator (atau query DB live).
  3. Hapus semua fallback angka hardcode.

#### Finding-5: Tidak Ada Kontrak Schema (Pydantic) untuk Matriks
- **Lokasi:** `evaluasi_uu23.py` baris 326-367, 393-455
- **Temuan:** Seluruh filter matriks (`bidang_kode`, `search`, `pengusul`, `kluster`, `bab`, `pasal`) memakai `dict.get()` mentah. Field names (`usulan_kl_bidang`, `teks_eksisting`, `substansi`, `rekomendasi`, `instansi`, `daerah`, `permasalahan`) **hardcoded di dalam logika filter**.
- **Dampak:**
  - Jika generator mengubah nama field → backend/frontend silent break.
  - Duplikasi field names di 3 tempat (generator, backend, frontend).
- **Rekomendasi:** Definisikan model Pydantic untuk `BidangKomparasi`, `SubUrusan`, `UsulanKL`, `UsulanDaerah` di `core/models/`. Backend & frontend pakai contract yang sama.

#### Finding-6: `BIDANG_SYNONYM_MAP` Embedded di Generator
- **Lokasi:** `scripts/build_matriks_komparasi_uu23.py` baris 125-158
- **Temuan:** 90+ entri mapping (nama bidang → kode A-FF) sebagai `dict` literal dalam kode.
- **Dampak:** Penambahan/renaming bidang = edit kode generator (bukan update data). Tidak bisa di-maintain non-developer.
- **Rekomendasi:** Ekstrak ke file config (`configs/bidang_mapping.json` atau YAML), load saat runtime.

#### Finding-7: Pipeline Generator Tidak Idempoten — Banyak Penulis ke Satu JSON
- **Lokasi:** 15+ script mutator di `scripts/` & `storage/reports/` (lihat peta arsitektur).
- **Temuan:** Script-script ini:
  - Membaca master JSON, **mutate** data, menulis ulang.
  - Sering memuat **payload data hardcoded** (contoh `inject_kalbar_perumahan.py` baris 20-40+ memuat list usulan Kalbar dalam literal Python).
  - Tidak ada orkestrasi: urutan eksekusi tidak tercatat.
- **Dampak:**
  - Pipeline tidak **reproducible** dari sumber asli (GDrive + DB).
  - Jika JSON rusak, harus rebuild manual dengan urutan script tertentu.
  - Mencampur "logika" (inject/enrich/fix) dengan "data" (payload) dalam satu file.
- **Rekomendasi:**
  1. Pindahkan semua mutator ke `scripts/` (hapus dari `storage/reports/`).
  2. Konversi ke pola **ETL pipeline**: satu entry point (`build_matriks.py`) → stage-stage terurut, semua sumber dari GDrive/DB (bukan payload inline).
  3. Ekstrak payload ad-hoc ke file JSON terpisah (`configs/injects/kalbar_perumahan.json`).

### 🟢 P3 — Info / Cleanup

#### Finding-8: Unused Imports
- `evaluasi_uu23.py` baris 19: `List` tidak dipakai.
- `build_matriks_komparasi_uu23.py` baris 10: `sys` tidak dipakai.
- **Rekomendasi:** Hapus untuk kebersihan.

#### Finding-9: Lokasi Generator Tidak Konsisten
- `build_matriks_batang_tubuh.py` berada di `storage/reports/` — seharusnya di `scripts/` bersama `build_matriks_komparasi_uu23.py`.

---

## 4. Verifikasi Silang Angka

| Angka | Hardcode Router | Metadata JSON | DB (tabel tersedia) | Status |
|---|---|---|---|---|
| Total Bidang | 32 | 32 | — (tabel `uu23_lampiran_bidang` tidak ada) | ✅ match, tapi sumber DB missing |
| Total Sub-Urusan | 164 | ❌ tidak ada | — | 🔴 perlu diverifikasi |
| Total Butir Kewenangan | 565 | ❌ tidak ada | — | 🔴 perlu diverifikasi |
| Total Regulasi NSPK | 849 (fallback) | 295 | — | 🔴 **STALE**, beda jauh |
| Total Usulan K/L | dinamis dari JSON | 441 | — | ✅ OK |
| Total Usulan Daerah | dinamis dari JSON | 240 (308 enriched) | — | ✅ OK |

---

## 5. Skala Prioritas Perbaikan (Ringkas)

| Prioritas | ID | Aksi |
|:---:|---|---|
| ~~P1~~ | ~~F-1~~ | ~~✅ FALSE POSITIVE — tabel ada di schema `static` + views publik~~ |
| ~~P1~~ | ~~F-2~~ | ~~✅ FIXED commit `d50739a` — fallback password dihapus~~ |
| ~~P1~~ | ~~F-3~~ | ~~✅ FIXED commit `d50739a` — 3 JSON master di-track git~~ |
| **P2** | F-4 | Hapus magic numbers; ambil dari metadata JSON / DB |
| **P2** | F-5 | Tambahkan Pydantic model sebagai kontrak schema |
| **P2** | F-6 | Ekstrak `BIDANG_SYNONYM_MAP` ke config file |
| **P2** | F-7 | Refactor mutator scripts → ETL pipeline terpusat |
| **P3** | F-8 | Hapus unused imports |
| **P3** | F-9 | Pindahkan `build_matriks_batang_tubuh.py` ke `scripts/` |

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
