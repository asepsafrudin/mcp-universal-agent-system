# TASK-282 Status

**Task:** [TASK-282: Kontrak Identitas v2 dan Perbaikan Alat Ukur](../02_completed/TASK-282-kontrak-identitas-v2-dan-alat-ukur.md)  
**Last Updated:** 2026-10-26  
**Updated By:** Antigravity (Gemini IDE Agent, sesi L9)  

---

## Current Status: COMPLETED — Kontrak Identitas v2 & Alat Ukur Fidelity Tuntas dan Terverifikasi Penuh

## Ringkasan Eksekutif

Sesi L9 (TASK-282 / P0.0) berhasil menuntaskan standardisasi kontrak identitas deterministik sebelum pembangunan PageModel v2 serta memperbaiki akurasi dua alat ukur utama dalam pipeline:
1. **Perbaikan Alat Ukur Fidelity:** Halaman tanpa token baseline kini resmi masuk ke dalam pembagi cakupan (`denominator = counted + len(empty_indices)`). Sebanyak 22 halaman tanpa token pada 7 dokumen yang sebelumnya lolos 100% semu kini terdeteksi secara transparan dan berstatus `WARN` (bukan `FAIL`). Total distribusi: **10 PASS / 7 WARN / 0 FAIL**.
2. **Penegakan Gerbang Output:** `scripts/verify_output.py` kini menolak dokumen berstatus `FAIL` kecuali memiliki waiver aktif di `storage/reports/fidelity-waivers.json`. Pada pengujian sesi ini, 0 dokumen berstatus FAIL sehingga 0 waiver diperlukan dan gate lolos dengan `exit=0`.
3. **Kontrak Identitas v2 Terkunci:**
   - Spesifikasi kanonik `docs/spec-kontrak-identitas-v2.md` mengunci formula `node_id` struktural (tanpa bbox) dan `eval_item_key` deterministik (dengan pembagian peran kasar, normalisasi NFKC, tokenisasi preserve-digit, dan eskalasi sel grid 4×4 $\rightarrow$ 6×6).
   - JSON Schema draft 2020-12 diterbitkan di `storage/pagemodel-v2/schema.json`.
   - Indeks identitas `storage/reports/identity-v1.json` memuat **994 item unik** (0 duplikat kunci) dan membuktikan determinisme byte-by-byte pada pengujian ganda.
4. **Integritas Kanonik:** Digest SHA256 gabungan 105 berkas kanonik L0–L4 tetap identik 100% (`ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c`), membuktikan **0 mutasi kanonik**.

---

## Verifikasi & Bukti Eksekusi

| Komponen | Status | Hasil & Bukti Nyata |
| :-- | :-- | :-- |
| **P0.0a Baseline** | ✅ | Laporan `storage/reports/p0-0-baseline.md`: proyeksi 7 dokumen PASS $\rightarrow$ WARN, 0 FAIL baru |
| **P0.0b Alat Ukur** | ✅ | `scripts/fidelity_checks.py`: 10 PASS, 7 WARN, 0 FAIL; cakupan terendah 0.727 |
| **P0.0b Gerbang Output** | ✅ | `scripts/verify_output.py`: `run_checks()` mengembalikan 0 masalah (`exit=0`) |
| **P0.0b Unit Tests** | ✅ | `test_fidelity_checks.py` & `test_verify_output.py`: 24 passed |
| **P0.0c Kontrak Identitas** | ✅ | `tests/test_identity_contract.py`: 12 passed (stabilitas hash, invarian urutan, eskalasi grid, lifecycle matcher) |
| **P0.0c Indeks Identitas** | ✅ | `scripts/build_identity_index.py`: 994 butir, 994 kunci unik, 0 duplikat. SHA256 `storage/reports/identity-v1.json` = `72799ce817725d49c5bece76b3eb6a8c93d454737a9cee432ce614c981c325c4` (dua kali `--apply` identik) |
| **P0.0c Schema PageModel** | ✅ | `storage/pagemodel-v2/schema.json` valid JSON Schema 2020-12 |
| **Data Kanonik** | ✅ | SHA256 105 berkas = `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c` (0 mutasi) |
| **Manifest Tasks** | ✅ | `make tasks-check` sinkron dan hijau |

---

## Tabel Delta Fidelity Aktual (P0.0b vs Baseline)

| Slug Dokumen | Rasio Lama | Rasio Baru | Verdict Lama | Verdict Baru | Keterangan Halaman Kosong |
| :-- | --: | --: | :-- | :-- | :-- |
| `0583-surat-ke-uke-i-lingkup-kemendagri-...` | 1.000 | 1.000 | PASS | **PASS** | 0 hlm kosong |
| `20260714sdp-iipg-sinkronisasi-...` | 1.000 | 1.000 | PASS | **PASS** | 0 hlm kosong |
| `bahan-dir-perencanaan-rakor-revisi-...` | 1.000 | 0.929 | PASS | **WARN** | 1 hlm (hlm 14) |
| `bahan-polkam-paparan-rakor-masukan-...` | 1.000 | 1.000 | PASS | **PASS** | 0 hlm kosong |
| `bahan-sekretaris-29-april-2026` | 1.000 | 1.000 | PASS | **PASS** | 0 hlm kosong |
| `diskusi-kemendagri-9-maret-2026` | 0.909 | 0.833 | PASS | **WARN** | 1 hlm (hlm 1) |
| `evaluasi-uu-23-tahun-2014` | 1.000 | 1.000 | PASS | **PASS** | 0 hlm kosong |
| `fgd-revisi-uu-23-2014-copy` | 0.940 | 0.922 | PASS | **WARN** | 1 hlm (hlm 43) |
| `materi-fitra-fgd-dagri-uu-23-...` | 1.000 | 1.000 | PASS | **PASS** | 0 hlm kosong |
| `menyoal-otonomindaerah-setelah-13-tahun-...` | 1.000 | 0.800 | PASS | **WARN** | 2 hlm (hlm 1, 10) |
| `paparan-rakor-uu-pemda-2026` | 1.000 | 1.000 | PASS | **PASS** | 0 hlm kosong |
| `pengantar-diskusi-uu-23` | 1.000 | 1.000 | PASS | **PASS** | 0 hlm kosong |
| `rekomendasi-penataan-desentralisasi-...` | 1.000 | 0.727 | PASS | **WARN** | 9 hlm (hlm 4, 12, 13, 18–21, 23, 25) |
| `revisi-peningkatan-kapasitas-pemda-...` | 1.000 | 0.870 | PASS | **WARN** | 6 hlm (hlm 1, 2, 17, 18, 35, 46) |
| `revisi-strategi-penguatan-urusan-...` | 1.000 | 0.882 | PASS | **WARN** | 2 hlm (hlm 1, 2) |
| `share-bahan-paparan-pkdtkd-rekomendasi-...` | 1.000 | 1.000 | PASS | **PASS** | 0 hlm kosong |
| `share-bappenas-paparan-rekomendasi-...` | 1.000 | 1.000 | PASS | **PASS** | 0 hlm kosong |

---

## Hand-off Konkret untuk Fase P0.1 (PageModel Shadow)

1. **Konsumsi Kontrak `node_id` Tanpa Bbox:** Saat membangun builder pohon PageModel v2 di `scripts/build_pagemodel_v2.py` (shadow mode), gunakan modul resmi `identity.node_id(source_fingerprint, page, node_type, struct_path)` dari `scripts/identity.py`. Jangan pernah memasukkan nilai floating point koordinat ke dalam string input hash `node_id`.
2. **Validasi Skema Output:** Setiap file JSON hasil generate di `storage/pagemodel-v2/<slug>.json` wajib lulus validasi JSON Schema `storage/pagemodel-v2/schema.json`.
3. **Pencocokan Lintas Versi via `match_items()`:** Jalankan perbandingan shadow terhadap 994 butir pada `storage/reports/identity-v1.json` menggunakan fungsi `identity.match_items()`. Target utama P0.1 adalah membuktikan bahwa butir `NO_REGION` v1 yang terpetakan ke node v2 diklasifikasikan sebagai status `PROMOTED` (bukan pasangan ganda `NEW` + `MISSING`).
4. **Isolasi Shadow Directory:** Seluruh artefak hasil build PageModel v2 harus disimpan dalam `storage/pagemodel-v2/` tanpa menimpa atau memodifikasi file kanonik pada `storage/geometry/`, `storage/layout/`, atau `storage/pointers/`.
