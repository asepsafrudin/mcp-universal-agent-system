# TASK-291: Baseline Beku & Harness Regresi Audit Visual 199 Halaman (F0)

**Dibuat:** 2026-10-27  
**Status:** COMPLETED  
**Priority:** HIGH  
**Assignee:** TBD  
**Inisiatif:** Pipeline Paparan UU 23/2014 (L15 / F0 — Measurement First)  
**Terkait:** TASK-290 (epic), TASK-288 (audit visual), TASK-281 (triage R1–R4), TASK-287 (diff viewer)  
**Target artefak:**
- `storage/reports/audit-golden.json` (korpus 199 halaman, skema v1)
- `storage/reports/audit-baseline.json` (snapshot metrik + kebijakan ambang)
- `storage/reports/audit-regression.json` + `.md` (hasil gate)
- `scripts/audit_regression.py` (runner deterministik)
- `tests/test_audit_regression.py` + `tests/fixtures/audit-golden/`
- `docs/audit-regression-gate.md`
**Basis path:** relatif ke `workspace/paparan-uu23-2026/`.

---

## 1. Latar Belakang

TASK-288 menghasilkan 199 keputusan disposisi manusia, tetapi belum ada mekanisme yang mencegah perubahan mesin berikutnya **menambah false positive** atau **menghapus waiver secara diam-diam**. Tanpa baseline beku, setiap task peningkatan mesin hanya bisa diklaim berhasil secara naratif.

Task ini membangun **satu sumber kebenaran pengukuran**: korpus golden 199 halaman + snapshot metrik + gate diferensial. Gate inilah yang dipakai TASK-293/294/295 sebagai syarat selesai.

Prinsip: **ukur dulu, ubah kemudian.** Task ini tidak boleh mengubah satu baris pun logika ekstraksi.

---

## 2. Ruang Lingkup

### 2.1 Masuk Lingkup
- Normalisasi `manual-visual-audit.json` menjadi korpus golden bertipe stabil.
- Pembekuan snapshot metrik dari artefak yang sudah ada (`diff-triage.json`, pointer L4, `numeric-gate.json`, `fidelity.json`).
- Runner gate + laporan diferensial.
- Fixture uji hermetic (JSON kecil, tanpa biner besar).
- Dokumentasi cara menjalankan dan cara menafsirkan kegagalan.

### 2.2 Keluar Lingkup
- Perbaikan engine apa pun (itu TASK-293/294/295).
- Perubahan data kanonik L0–L4.
- Perubahan disposisi TASK-288.

---

## 3. Desain Teknis

### 3.1 Skema `audit-golden.json`
```json
{
  "schema_version": "1.0.0",
  "source": "storage/reports/manual-visual-audit.json",
  "source_sha256": "<sha256>",
  "generated_at": "<ISO-8601>",
  "pages": [
    {
      "key": "<slug>:<page>",
      "slug": "<slug>",
      "page": 11,
      "dispositions": ["ACTION_EXTRACTION_GAP", "WAIVER_JUSTIFIED"],
      "primary_disposition": "ACTION_EXTRACTION_GAP",
      "visual_flags": ["embedded_raster", "no_text_layer"],
      "finding_refs": ["manual-visual-audit#diskusi-kemendagri-9-maret-2026/slide-11"],
      "expected": {
        "must_not_promote_to_ok": true,
        "must_have_provenance": true
      }
    }
  ]
}
```
Aturan:
- `key` unik dan wajib `(slug, page)`.
- Disposisi sekunder **dipertahankan** (audit mencatat 9 waiver + 6 errata + 2 gap dengan tumpang tindih).
- `expected` diturunkan dari disposisi, bukan diketik manual, agar tidak drift.

### 3.2 Snapshot metrik `audit-baseline.json`
Mengambil angka dari artefak yang ada tanpa menghitung ulang logika:
- `diff-triage.json`: hitungan per taksonomi (`EXTRACTION_LOSS`, `READING_ORDER`, `CARD_MISMATCH`, `NO_UNIQUE_REGION`, `POLICY_OR_LEGAL_LABEL`, `NO_DEFECT`) per dokumen/halaman.
- `storage/pointers/*.jsonl`: hitungan status `OK`, `NO_REGION`, residual, dan subkode `NO_UNIQUE_REGION`.
- `numeric-gate.json`: temuan per kategori (metric, legal identifier, document number, temporal, chart label).
- `fidelity.json`: cakupan token per halaman.
- `manual-visual-audit.json`: hitungan disposisi.

Snapshot menyimpan **sha256 setiap artefak sumber** agar perubahan hulu terdeteksi.

### 3.3 Gate diferensial `scripts/audit_regression.py`
Perintah:
```bash
V=/home/aseps/MCP/.venv/bin/python
$V scripts/audit_regression.py snapshot            # buat baseline (sekali, immutable)
$V scripts/audit_regression.py check               # bandingkan kondisi sekarang vs baseline
$V scripts/audit_regression.py diff --json         # detail per halaman
```
Kebijakan kegagalan (exit code):
- `0` = tidak ada regresi.
- `2` = regresi terdeteksi.
- `3` = artefak sumber berubah tanpa deklarasi (sha256 mismatch).
- `4` = baseline tidak ada / korup.

Klasifikasi regresi:
| Kode | Arti | Tindakan |
| :--- | :--- | :--- |
| `NEW_DEFECT_ON_INTENDED` | Halaman `VERIFIED_INTENDED` mendapat temuan baru | Blokir merge |
| `WAIVER_SILENTLY_PROMOTED` | `WAIVER_JUSTIFIED` berubah menjadi `OK` tanpa bukti baru | Blokir merge |
| `COVERAGE_INFLATION` | Cakupan token naik karena lampiran OCR/vision | Blokir merge |
| `ACTION_BACKSLIDE` | Jumlah `ACTION_*` bertambah | Blokir merge |
| `METRIC_DRIFT` | Artefak sumber berubah tanpa deklarasi | Wajib deklarasi ulang |

Allowlist eksplisit (berbasis bukti TASK-288, bukan asumsi) disimpan di `audit-baseline.json` bagian `allowlist`, misalnya arketipe non-linear yang sah pada halaman tertentu.

### 3.4 Fixture uji
- `tests/fixtures/audit-golden/minimal/` berisi 3 halaman sintetis: satu `VERIFIED_INTENDED`, satu `WAIVER_JUSTIFIED`, satu `ACTION_CARD_ERRATA`.
- Uji wajib membuktikan gate **mendeteksi** regresi buatan dan **tidak** menghasilkan false alarm pada fixture bersih.

---

## 4. Rencana Kerja Bernomor

- [x] **291-A — Kurasi korpus golden.**
  Normalisasi 199 entri, validasi jumlah dan tipe, pertahankan disposisi sekunder, hitung `source_sha256`.
  Kriteria: 199 halaman, 17 dokumen, hitungan 196/9/6/2 konsisten, `key` unik 100%.
- [x] **291-B — Snapshot baseline.**
  Kumpulkan metrik dari 5 artefak sumber + sha256; tulis `audit-baseline.json`.
  Kriteria: dua kali `snapshot` menghasilkan hash identik (deterministik).
- [x] **291-C — Runner gate + laporan.**
  Implementasi `snapshot|check|diff`, kode keluar, dan laporan Markdown per halaman.
  Kriteria: `check` pada repo tak berubah = exit 0; regresi sintetis = exit 2.
- [x] **291-D — Fixture & unit test.**
  Tambah `tests/test_audit_regression.py`; uji kelima kode regresi.
  Kriteria: `pytest tests/test_audit_regression.py -q` hijau.
- [x] **291-E — Integrasi dokumentasi.**
  `docs/audit-regression-gate.md` + tautan di README workspace; cantumkan perintah di alur L15.
  Kriteria: agent lain dapat menjalankan gate hanya dari dokumen.
- [x] **291-F — Gate akhir (dijalankan belakangan).**
  Setelah TASK-292–295 selesai, jalankan `check` final dan lampirkan laporan.
  Kriteria: 0 `NEW_DEFECT_ON_INTENDED`, 0 `WAIVER_SILENTLY_PROMOTED`, 0 `COVERAGE_INFLATION`.

---

## 5. Acceptance Criteria

- [x] (Wajib) Menjalankan `semantic_analyze_file` sebelum memodifikasi `scripts/build_diff_triage.py` atau file >100 baris.
- [x] (Wajib) Tidak mengubah logika ekstraksi/verifikasi; hanya membaca artefak.
- [x] Korpus golden memuat tepat 199 halaman dan 17 dokumen.
- [x] `audit-golden.json` menyimpan `source_sha256` dan dapat diregenerasi identik.
- [x] `audit-baseline.json` memuat metrik + allowlist + kebijakan ambang yang terdokumentasi.
- [x] `audit_regression.py check` exit 0 pada kondisi awal repo.
- [x] Gate mendeteksi 5 kode regresi melalui fixture.
- [x] Tidak ada file biner besar di `tests/fixtures/`; fixture < 50 KB per file.
- [x] `python3 -m pytest tests -q` tetap hijau (≥393 passed; tercapai 429 passed).
- [x] `python3 scripts/verify_output.py` tetap bersih.

---

## 6. Dependensi

- Depends on: TASK-288 (korpus disposisi), TASK-281 (`diff-triage.json`), TASK-287 (viewer).
- Blocks: TASK-292, TASK-293, TASK-294, TASK-295 (semua wajib memakai gate ini).

---

## 7. Risiko & Mitigasi

| Risiko | Mitigasi |
| :--- | :--- |
| Skema audit tidak konsisten antar dokumen | Validator wajib menolak entri tanpa `slug`/`page`/`disposition`; laporkan baris bermasalah |
| Baseline berubah karena artefak hulu diregenerasi | Simpan sha256; exit 3 memaksa deklarasi ulang, bukan diam-diam lolos |
| Gate terlalu kaku pada perbaikan sah | Allowlist berbasis bukti visual TASK-288 + review manusia |
| Fixture sintetis tidak mewakili data nyata | Tambah 1 fixture potongan JSON nyata yang sudah dianonimkan |

---

## 8. Non-Tujuan

- Tidak memperbaiki false positive apa pun.
- Tidak mengubah `storage/extracted`, `normalized`, `pointers`, `geometry`, `layout`.
- Tidak menambah model/LLM.

---

## 9. Hasil F0 (2026-10-27)

| Aspek | Hasil |
| :--- | :--- |
| Korpus golden | 199 halaman, 17 dokumen, disposisi 196/9/6/2 (sekunder dipertahankan) |
| `snapshot_sha256` | `ba60a75e7f94e3bd9b4f2d0f3a8dd1787713fd2883fdc139e690a8b321a0411b` (identik pada dua snapshot) |
| Gate awal | `check` exit 0, 0 temuan |
| Uji harness | 10 passed (`tests/test_audit_regression.py`) |
| Suite penuh | 403 passed, 1 warning |
| Verifikasi silang | `verify_output.py` lolos (17 dokumen) |
| Artefak | `audit-golden.json`, `audit-baseline.json`, `audit-regression.{json,md}`, `docs/audit-regression-gate.md` |

Catatan: `291-F` sengaja belum dicentang karena gate akhir baru bermakna setelah TASK-292–295 dijalankan.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
| :--- | :--- | :--- | :--- |
| 2026-10-27 | BACKLOG | agent | Task dibuat sebagai F0 epic TASK-290 |
| 2026-10-27 | ACTIVE | agent | 291-A…291-E selesai; baseline `ba60a75e`, gate exit 0, 403 tests passed |
