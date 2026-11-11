# TASK-282: Kontrak Identitas v2 (PageModel & Evaluasi Lintas Versi) dan Perbaikan Alat Ukur Fidelity

**Dibuat:** 2026-10-26  
**Status:** COMPLETED (sesi L9)  
**Priority:** HIGH (prasyarat wajib sebelum PageModel v2 dibangun; mencegah regresi alat ukur fidelity dan ambiguitas identitas)  
**Assignee:** Antigravity (Gemini IDE Agent, sesi L9)  
**Inisiatif:** Pipeline Paparan UU 23/2014 (L0–L9)  
**Terkait:** TASK-281 (triage R1–R4), TASK-280 (diff viewer), TASK-277 (L4 pointer), TASK-262 (gate Bagian I)  
**Target artefak:**
- `docs/spec-kontrak-identitas-v2.md` (spesifikasi mengikat identitas v2)
- `scripts/fidelity_checks.py` (perbaikan denominator cakupan + verdict WARN halaman kosong)
- `scripts/verify_output.py` (refaktor `run_checks`, gerbang penolakan FAIL tanpa waiver sah)
- `scripts/identity.py` (pustaka murni kontrak identitas `node_id` & `eval_item_key`)
- `scripts/build_identity_index.py` (CLI pembangun indeks identitas deterministik)
- `storage/pagemodel-v2/schema.json` (JSON Schema draft 2020-12 untuk PageModel v2)
- `storage/reports/p0-0-baseline.md` (laporan perbandingan baseline & hasil aktual fidelity)
- `storage/reports/fidelity-waivers.json` (template waiver resmi)
- `storage/reports/identity-v1.json` (indeks identitas v1 eval_item_key)
- `tests/test_fidelity_checks.py`, `tests/test_verify_output.py`, `tests/test_identity_contract.py`
**Basis path:** `scripts/`, `storage/`, `tests/`, `docs/`, `README.md` relatif ke `workspace/paparan-uu23-2026/`; `tasks/` relatif ke root repo.

---

## 1. Latar Belakang

Sebelum pembangunan representasi tata letak struktural baru (PageModel v2) dimulai pada fase P0.1, ditemukan dua celah metodologis pada alat ukur dan mekanisme resolusi identitas:
1. **Denominator Fidelity Bias:** Pada `scripts/fidelity_checks.py`, halaman tanpa token baseline (`common.tokens` membuang digit dan stopword) dilewati (`continue`) dari pembagi cakupan. Halaman yang tidak dapat diverifikasi seharusnya dihitung sebagai beban cakupan (masuk pembagi) dan menghasilkan peringatan audit (`WARN`), bukan diabaikan sehingga menghasilkan skor kelolosan 100% palsu.
2. **Gerbang `verify_output.py` Tidak Memblokir FAIL:** Verifikasi keluaran tidak secara eksplisit memvalidasi apakah ada dokumen berstatus `FAIL` di `fidelity.json`, dan belum memiliki mekanisme waiver formal berbasis masa berlaku (`expires_at`), kepemilikan (`owner`), dan alasan yang jelas (`reason`).
3. **Ketiadaan Kontrak Identitas Deterministik Lintas Versi:** Elemen tata letak v2 dan butir evaluasi v1 (pointer L4) memerlukan kontrak identitas yang stabil:
   - `node_id` struktural yang tidak terpengaruh pergeseran sub-piksel bounding box.
   - `eval_item_key` deterministik yang mampu melacak evolusi butir (misal promosi butir `NO_REGION` v1 menjadi ber-region pada v2 tanpa terpecah menjadi cacat palsu `NEW` + `MISSING`).

---

## 2. Tujuan

1. **P0.0a — Baseline Read-Only:** Dokumentasikan metrik proyeksi pembagi baru tanpa mutasi data kanonik.
2. **P0.0b — Perbaikan Alat Ukur:**
   - Perbaiki `page_coverage()` agar halaman tanpa token baseline dihitung dalam pembagi (`denominator = counted + len(empty_indices)`).
   - Perbarui `verdict_of()` agar dokumen dengan halaman kosong memicu `WARN` (bukan `FAIL`).
   - Refaktor `verify_output.py` menjadi fungsi `run_checks()` yang menolak verdict `FAIL` kecuali jika dilindungi waiver yang sah pada `storage/reports/fidelity-waivers.json`.
3. **P0.0c — Kontrak Identitas v2:**
   - Susun spesifikasi kanonik `docs/spec-kontrak-identitas-v2.md`.
   - Implementasikan pustaka murni deterministik `scripts/identity.py`.
   - Bangun CLI `scripts/build_identity_index.py` untuk menghasilkan `storage/reports/identity-v1.json`.
   - Rancang JSON Schema draft 2020-12 untuk PageModel v2 di `storage/pagemodel-v2/schema.json`.
4. **P0.0d — Dokumentasi & Penutupan:** Pastikan seluruh gate hijau, sinkronisasi manifest task, dan siapkan hand-off konkret untuk fase P0.1.

---

## 3. Non-Tujuan (Dilarang di Task Ini)

- **TIDAK** membangun PageModel v2 (ditunda ke P0.1).
- **TIDAK** mengubah resolver L3 atau memperbaiki teks kanonik L0–L3.
- **TIDAK** menulis ke direktori kanonik `storage/{extracted,normalized,pointers,geometry,layout,semantic,conv}`.
- **TIDAK** memodifikasi `scripts/build_pointers.py`, `scripts/run_semantic.py`, atau `scripts/build_diff_triage.py`.
- **TIDAK** menjalankan OCR/Vision/RunPod atau model LLM eksternal.

---

## 4. Baseline Terverifikasi (2026-10-26)

| Metrik | Nilai Baseline | Nilai Pasca-Perbaikan |
| :-- | --: | --: |
| Jumlah Dokumen | 17 | 17 |
| Distribusi Fidelity | 17 PASS / 0 WARN / 0 FAIL | 10 PASS / 7 WARN / 0 FAIL |
| Total Halaman Tanpa Token | – | 22 halaman (pada 7 dokumen) |
| Dokumen Berstatus FAIL Baru | – | 0 dokumen (tanpa waiver) |
| Pointer L4 | 994 (414 OK, 557 NO_REGION, 23 residual) | 994 (identik) |
| Triage Defect Item Unik | 1.062 item unik | 1.062 (identik) |
| Digest Kanonik 105 Berkas | `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c` | Identik (0 mutasi) |

---

## 5. Fase & Gate

| Fase | Uraian | Gate & Bukti |
| :-- | :-- | :-- |
| **P0.0a** | Baseline read-only & proyeksi denominator baru | Laporan `storage/reports/p0-0-baseline.md`; proyeksi 7 dokumen PASS $\rightarrow$ WARN; 0 mutasi kanonik |
| **P0.0b** | Perbaikan `fidelity_checks.py`, `verify_output.py`, dan tes unit | Regenerasi fidelity: 10 PASS / 7 WARN / 0 FAIL (identik 100% dengan proyeksi); 24 unit tests passed; `verify_output.py` exit code 0 |
| **P0.0c** | Spesifikasi identitas v2, library `identity.py`, CLI index, JSON Schema | 12 tests passed; 2x `--apply` menghasilkan SHA256 identik (`72799ce8...`); 0 duplikat key dari 994 butir |
| **P0.0d** | Dokumentasi README, manifest sync, dan hand-off P0.1 | `make tasks-check` lolos, digest kanonik `ba375de5...` terverifikasi |

---

## 6. Acceptance Criteria (Terukur)

- [x] **Alat Ukur Fidelity:** Halaman tanpa token baseline masuk pembagi; `empty_pages` dan `empty_page_indices` dilaporkan; memicu `WARN` tanpa memicu `FAIL`.
- [x] **Gerbang Verifikasi Output:** `verify_output.py` merefaktor `run_checks()` dan menolak verdict `FAIL` tanpa waiver sah; template `fidelity-waivers.json` tersedia.
- [x] **Unit Tests:** `test_fidelity_checks.py` (tes baru denominator), `test_verify_output.py` (5 skenario waiver), dan `test_identity_contract.py` (12 skenario kontrak identitas) 100% lulus.
- [x] **Spesifikasi Mengikat:** `docs/spec-kontrak-identitas-v2.md` mendefinisikan rumus `node_id`, `eval_item_key`, dan hierarki matcher 4-pass.
- [x] **Pustaka Identitas Murni:** `scripts/identity.py` tanpa efek samping I/O atau modul non-deterministik.
- [x] **Indeks Identitas v1:** `storage/reports/identity-v1.json` memuat 994 item unik tanpa tabrakan kunci (`duplicate_keys = 0`).
- [x] **PageModel Schema:** `storage/pagemodel-v2/schema.json` tervalidasi sebagai JSON Schema draft 2020-12 tanpa artefak data prematur.
- [x] **Determinisme:** Dua kali eksekusi berturut-turut menghasilkan bit-by-bit identik untuk seluruh berkas laporan.
- [x] **Zero Canon Mutation:** Digest SHA256 gabungan 105 berkas kanonik tetap `ba375de588609d20f758add3e3f7f68b2152b5d2c02aa2f25b525b5dbe5ac70c`.

---

## 7. Risiko & Mitigasi

| Risiko | Mitigasi |
| :-- | :-- |
| Penurunan skor fidelity memblokir rilis pipeline | Halaman tanpa token diklasifikasikan sebagai `WARN`, bukan `FAIL`. Dokumen tetap valid untuk tahap evaluasi berikutnya. |
| Koordinat floating-point memutus stabilitas `node_id` | Koordinat bounding box secara eksplisit dilarang masuk ke dalam hash `node_id`. Identitas berbasis hierarki struktural semurni-murninya. |
| Tabrakan kunci butir identik dalam satu halaman | Mekanisme eskalasi grid (4×4 $\rightarrow$ 6×6) dan penomoran ordinal deterministik `occurrence_in_grid`. |
| Mutasi tidak disengaja pada artefak kanonik | Penegakan aturan read-only melalui hash audit SHA256 sebelum dan sesudah setiap fase. |

---

## 8. Catatan Operasional

- Python runtime: `/home/aseps/MCP/.venv/bin/python`.
- Larangan keras `sudo` di seluruh ruang kerja `/home/aseps/MCP`.
- Skrip ad-hoc / scratch runner hanya diisolasi di direktori brain percakapan IDE.

---

## 9. Definition of Done

- [x] Seluruh Acceptance Criteria §6 terpenuhi dan teruji.
- [x] Semua berkas skrip, skema, spesifikasi, dan laporan tersimpan pada lokasinya.
- [x] Manifest task tersinkronisasi via `scripts/sync_tasks_manifest.py`.
- [x] Status report TASK-282 diterbitkan dengan ringkasan hand-off P0.1.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :-- | :-- | :-- | :-- |
| 2026-10-26 | BACKLOG | Antigravity | Inisialisasi spesifikasi rencana sesi L9 (TASK-282) |
| 2026-10-26 | COMPLETED | Antigravity | P0.0a–P0.0d tuntas: perbaikan fidelity, waiver gate, kontrak identitas v2, schema PageModel, gate penuh hijau |
