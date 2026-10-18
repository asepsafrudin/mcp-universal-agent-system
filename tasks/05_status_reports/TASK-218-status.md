# TASK-218 Status

**Task:** [TASK-218: Analisis & Pemetaan Residu Bagian III Matriks Redline UU 23/2014](../02_completed/TASK-218-analisis-pemetaan-residu-bagian-iii.md)  
**Last Updated:** 2026-10-18  
**Updated By:** agent

---

## Current Status: SELESAI (Gate 4 + koreksi audit) — matriks terbit 2026-10-18

## Progress Checklist
- [x] Fase 0 — Inventaris read-only + klasifikasi awal
- [x] Fase 1 — Triase P1 (pasal eksplisit) & P2 (BAB saja)
- [x] Fase 2 — Keputusan aturan + triase P3/P4 (242/242)
- [x] Fase 3 — Patch 112 record + regenerasi + lint/diff
- [x] Fase 4 — Verifikasi + publikasi bergerbang

## Hasil Fase 0 — Inventaris

| Klasifikasi awal | Jumlah |
| :--- | ---: |
| `EXPLICIT_PASAL` (P1) | **13** |
| `BAB_ONLY` (P2) | **77** |
| `NO_LOCUS` (P3) | **103** |
| `NO_OP` (P4) | **49** |
| **Total** | **242** |

| Item | Nilai |
| :--- | ---: |
| Target | seluruhnya `BATANG_TUBUH` |
| Tanpa `rujukan_pasal` | **29** |
| Dokumen terbesar | Kalbar 37 · Gunungkidul 32 · Tapanuli Tengah 28 · Jatim 23 · Sulsel 20 |

Sebaran tipe: MODIFIKASI 160 · TETAP_DIPERTAHANKAN 49 · HARMONISASI_REGULASI 11 ·
RESTRUKTURISASI_SUBBIDANG 9 · RELOKASI 5 · PENGHAPUSAN 3 · lain-lain 5.

## Hasil Fase 1–3 — Disposisi & Regenerasi

| Disposisi | Jumlah |
| :--- | ---: |
| `MAPPED_PASAL` | **114** |
| `MAPPED_BAB` | **24** |
| `OUT_OF_SCOPE` | **53** |
| `NO_OP` | **51** |
| `AMBIGUOUS` | **0** |
| **Total** | **242** |

| Metrik | Sebelum | Sesudah |
| :--- | ---: | ---: |
| Bagian I (Batang Tubuh) | 203 | **317** |
| Bagian III (Residu) | **242** | **128** |
| Total zero-entity-loss | 802 | **802** |

- Patch `rujukan_pasal`: **115** record (114 pasal + 1 BAB); `target_uu23` tidak berubah.
- Koreksi audit: **13** record (12 Natuna + `KL-13-005`), **53** field.
- Backup: `task-218-20261018_102843` (patch awal) · `task-218-audit-20261018_111832` (koreksi)
  · `task-218-audit-regen-20261018_111935` (regenerasi) · `task-218-gate4-20261018_105155` (publikasi awal).
- 99/99 Jatim · 147 kemunculan terjaga · PII 0 · lint master + batch hijau.
- Laporan: `task-218-laporan-fase3.md` · audit: `task-218-audit-fragmen-ocr.md`.

## Artefak

- Inventaris CSV: `workspace/evaluasi-uu23-2014/storage/reports/task-218-inventaris-residu.csv`
- Ringkasan JSON: `workspace/evaluasi-uu23-2014/storage/reports/task-218-inventaris-residu.json`
- Triage: `workspace/evaluasi-uu23-2014/storage/reports/task-218-triage.csv`
- Mapping: `workspace/evaluasi-uu23-2014/storage/reports/task-218-mapping.json`
- Diff: `workspace/evaluasi-uu23-2014/storage/reports/task-218-diff.json`
- Diff koreksi audit: `workspace/evaluasi-uu23-2014/storage/reports/task-218-diff-audit.json`
- Laporan audit: `workspace/evaluasi-uu23-2014/storage/reports/task-218-audit-fragmen-ocr.md`
- Checklist Jatim baru: `workspace/evaluasi-uu23-2014/storage/reports/task-218-verifikasi-jatim-refresh.{csv,json}`
- Builder: `workspace/evaluasi-uu23-2014/scripts/{triage_residu_bagian_iii,apply_residu_mapping,apply_audit_corrections,refresh_checklist_jatim}.py`
- Dokumen sesi: `workspace/evaluasi-uu23-2014/docs/sesi-analisis-residu-bagian-iii.md`
- Sumber residu: `storage/reports/matriks_komparasi_residu_v4.json`
- Matriks internal baru: `storage/reports/matriks-komparasi-perubahan-uu23-redline.html`
- Matriks terbit: `storage/reports/arsip_html_publik/matriks-komparasi-perubahan-uu23-redline.html`
  (anchor `#bagian-iii-apendiks-residu-usulan-terkait-bab-belum-terpetakan-ke-pasal`)

## Verification

| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | Tanpa `sudo`; backup sebelum patch |
| Schema master | ✅ | 802/802 lolos |
| Schema batch | ✅ | 9/9 batch lolos |
| Rekonsiliasi | ✅ | 802 = 802 |
| Diff | ✅ | 115 `rujukan_pasal` + 13 record koreksi audit |
| Penempatan pasal | ✅ | 115/115 di bucket benar; 0 tersisa di residu |
| Jatim | ✅ | 99/99 · 147 kemunculan · `html_line` mismatch 0 |
| PII | ✅ | 0 email · 0 telepon · 0 NIK (publik + arsip) |
| Zero-loss HTML | ✅ | 317 + 274 + 83 + 128 = 802 unik |
| Publikasi | ✅ | Gate 4: public/assets + arsip; HTTP 200; arsip `<main>` = publik |
| Backup | ✅ | Patch, koreksi audit, regenerasi, dan publikasi tersimpan |

## Blockers

Tidak ada.

## Next Steps

Tidak ada. Seluruh `AMBIGUOUS` sudah diselesaikan melalui audit fragmen:
`08-066` → `NO_OP`; `19-001` → `Pasal 13A`; `19-009` → `BAB XVIA`; `19-010` → `Pasal 361`.
Laporan audit: `task-218-audit-fragmen-ocr.md`.
