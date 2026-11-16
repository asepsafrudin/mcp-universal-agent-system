# TASK-262: Gate Validator Bagian I (Bertingkat: FAIL/WARN)

**Dibuat:** 2026-10-22
**Status:** SELESAI — fase 1–3 aktif; `make test-bagian-i` berjalan mode `strict`.
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Evaluasi UU 23/2014 — Penjagaan Kualitas Redline
**Terkait:** TASK-256 (pembersihan Bagian I), TASK-260 (klasifikator)

---

## 1. Ringkasan

Gate penjaga Bagian I agar teks non-normatif tidak kembali masuk. Dirancang **bertingkat**
karena klasifikator masih menandai sebagian draft sah sebagai `ambigu`; gate ketat tunggal
akan menghasilkan false positive.

| Tier | Aksi |
| :--- | :--- |
| **FAIL** | blokir (`exit 1`) |
| **WARN** | cetak untuk telaah (`exit 0` pada mode `warn`) |
| **PASS** | lolos |

Aturan lengkap, hasil pengukuran, dan rencana bertahap:
[`storage/reports/task-262-gate-validator-i-design.md`](../../storage/reports/task-262-gate-validator-i-design.md).

## 2. Keadaan terukur (86 baris Bagian I, 2026-10-22)

| Tier | Jumlah |
| :--- | ---: |
| PASS | 50 |
| WARN | 36 |
| FAIL | 0 |

Keputusan owner yang membentuk desain: `SARM-DAERAH-08-009` **dipertahankan** (memuat norma
+ narasi; `PENAMBAHAN_PASAL` benar) → frasa "disarankan" tidak boleh otomatis FAIL; menjadi
WARN `W6`.

## 3. Rencana

1. **Fase 1** — `scripts/validate_bagian_i.py` mode `warn` + baseline 36 WARN + `make test-bagian-i`.
2. **Fase 2** — telaah 36 WARN; putuskan I/K2/K4; baseline menurun.
3. **Fase 3** — aktifkan `strict` pada CI/gate.

## 4. Implementasi fase 1

| Komponen | Lokasi |
| :--- | :--- |
| Validator | `workspace/evaluasi-uu23-2014/scripts/validate_bagian_i.py` |
| Baseline allowlist | `storage/reports/bagian_i_gate_baseline.json` (36 WARN · 0 FAIL · sha256 master) |
| Target Makefile | `make test-bagian-i` (mode `warn`, ikut `make gate`) |
| Tes | `workspace/evaluasi-uu23-2014/tests/test_gate_bagian_i.py` (6 kasus) |

Catatan: desain menyebut `scripts/validate_bagian_i.py`; implementasi ditempatkan di
`workspace/evaluasi-uu23-2014/scripts/` agar satu paket dengan klasifikator dan tesnya.

Hasil: **PASS 50 · WARN 36 · FAIL 0**; `make test-bagian-i` → `GATE LULUS (mode warn)`;
`--mode strict` → exit 1 (sesuai rencana fase 3).

## 4.1 Fase 2 (2026-10-22)

Telaah 36 WARN: 12 sudah diputuskan owner sebelumnya, 24 ditelaah pada fase ini
(`storage/reports/task-262-fase2-review-warn.md`).

- **Pindah K2:** `08-028` (instruksi tanpa klausul), `13-001` dan `13-007` (narasi/analisis).
- **Tetap I:** 21 baris berisi kutipan pasal + norma.
- Baseline diperbarui: **WARN 36 → 33 · FAIL 0**; komposisi **I 83 · K2 196 · total 778**.

## 4.2 Fase 3 (2026-10-22)

`make test-bagian-i` kini berjalan **`--mode strict`** dengan semantik *regression gate*:

- **FAIL** → selalu gagal.
- **WARN di luar baseline** → gagal (regresi).
- **WARN di dalam baseline** → diterima sebagai pengecualian yang sudah ditelaah owner.

Alasan tidak memakai "strict = WARN apa pun gagal": 33 WARN tersisa sebagian besar adalah
kutipan pasal + norma yang sah. Prototipe pelonggaran aturan W3 (deteksi *clause shape*)
menghasilkan **23 baris berubah menjadi PASS**, termasuk narasi seperti *"Diatur dengan jelas
pembagian kewenangan…"* dan catatan regulasi — risiko false pass terlalu tinggi. Karena itu
aturan tidak dilonggarkan; strict dijadikan gate regresi berbasis baseline.

Hasil: `GATE LULUS (strict) — WARN diterima sesuai baseline: 33`; tes proyek **60 passed**.

## 5. Acceptance Criteria

- [x] Skrip validator + mode `warn`/`strict`.
- [x] Baseline allowlist dengan hash master.
- [x] `make test-bagian-i` terpasang (dan masuk `make gate`).
- [x] FAIL = 0 pada data aktif.
- [x] Fase 2: telaah 36 WARN → 3 pindah K2, 21 tetap I; baseline turun ke 33.
- [x] Fase 3: `make test-bagian-i` mode `strict` (FAIL + WARN baru memblokir).
- [ ] Opsional: perkecil baseline 33 lewat telaah lanjutan atau perbaikan heuristik yang aman.

## 6. Referensi

- Desain: `storage/reports/task-262-gate-validator-i-design.md`
- Klasifikator: `workspace/evaluasi-uu23-2014/scripts/clean_bagian_i.py`
- Peta strict: `workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl`
