# TASK-219 Status

**Task:** [TASK-219: Remediasi Fragmen Record Master SARM](../02_completed/TASK-219-remediasi-fragmen-record-master-sarm.md)
**Last Updated:** 2026-10-18
**Updated By:** agent

---

## Current Status: SELESAI (Fase 0–5) — baseline master 787 record

## Progress Checklist
- [x] Fase 0 — Audit lanjutan read-only 802 record
- [x] Fase 1 — Higiene kontaminasi tabel & PII
- [x] Fase 2 — Re-ekstraksi record hulu (Jatim/Kalbar/Sulsel + fragmen Kemendag)
- [x] Fase 3 — Patch record MASTER + merge record lanjutan + dedupe
- [x] Fase 4 — Regenerasi & verifikasi
- [x] Fase 5 — Re-segmentasi dokumen Kemendag (table-aware)

## Hasil Remediasi

| Item | Sebelum | Sesudah |
| :--- | ---: | ---: |
| Record master | 802 | **787** |
| Record Kemendag | 22 | **9** (9 baris logis) |
| P1 audit | 22 | **0** |
| P2 audit | 0 | **2** (terverifikasi terpecah, teks tidak hilang) |
| P3 audit | 37 | **37** |
| `PIPA_TABEL` | 3 record | **0** |
| NIP 18 digit di master | 4 | **0** |
| Matriks Bagian I / II / II-C / III | 317/274/83/128 | **316/274/69/128 = 787** |
| Jatim | 99/99 · 147 | **98/98 · 145** (02-027 dihapus) |
| PII publik | 0 | **0** |
| `--strict` | exit 1 | **exit 0** |

### Aksi per record

| Aksi | Record |
| :--- | :--- |
| Buang tabel + NIP | `KL-26-003` |
| Tabel → teks berlabel | `KL-30-005`, `KL-30-006` |
| Sambung dari PDF | `02-026` (+ekor Pasal 279), `08-095`, `08-118` |
| Buang fragmen yatim/duplikat | `02-017`, `KL-12-011` |
| Perbaiki tanda baca/kapital | `02-089`, `06-021`, `06-092`, `08-012`, `08-014` |
| Hapus duplikasi ekor | `02-031` (707→353 char) |
| Merge record lanjutan | `02-027`→`02-026` |
| Re-segmentasi dokumen | Kemendag 22→9 record (`001`…`022`) |

## Artefak

- Auditor: `workspace/evaluasi-uu23-2014/scripts/audit_fragmen_lanjutan.py`
- Remediasi: `.../remediate_fragmen_fase1.py`, `.../remediate_fragmen_fase23.py`,
  `.../resegment_kl12_kemendag.py`
- Peta re-segmentasi: `storage/reports/task-219-resegmentasi-kl12.json`
- Laporan audit: `storage/reports/audit-fragmen-lanjutan.md`
- Data audit: `storage/reports/audit_fragmen_lanjutan.{json,csv}`
- Checklist Jatim: `workspace/evaluasi-uu23-2014/storage/reports/task-219-verifikasi-jatim-refresh.{csv,json}`
- Matriks: `storage/reports/matriks-komparasi-perubahan-uu23-redline.html`
  → `public/assets/…` + `storage/reports/arsip_html_publik/…`

## Verification

| Aspek | Status | Detail |
| :--- | :--- | :--- |
| Lint master + batch | ✅ | master 787 LOLOS; seluruh batch LOLOS |
| Rekonsiliasi matriks | ✅ | 316+274+69+128 = 787 = jumlah record |
| Publik = arsip | ✅ | sha256 identik; `<main>` identik |
| Zero-loss HTML | ✅ | 787 ID unik; ID yang dihapus absen |
| PII | ✅ | 0 NIP/email/telepon di publik & arsip |
| Jatim | ✅ | 98/98 ID; 145 kemunculan |
| Gate repo | ✅ | `make lint`, `make tasks-check`, pytest hijau |
| Backup | ✅ | `task-219-fase1-20261018_155009` · `task-219-fase23-20261018_155654` ·
  `task-219-regen-20261018_155730` · `task-219-fase23-20261018_160044` ·
  `task-219-fase5-20261018_164014` |

## Catatan Fase 5

Ekstraksi `PyMuPDF find_tables` atas PDF Kemendag menghasilkan 9 baris logis
(dengan 14 baris lanjutan di-stitch). Record lama yang hanya berisi potongan,
`<span>`, atau kosong (`KL-12-020/021/022/023`) digantikan record utuh dari tabel —
konten kolom Pusat/Provinsi/Kabupaten-Kota yang sebelumnya hilang kini terpulihkan.

## Blockers

Tidak ada.

## Next Steps

Tidak ada. Baseline baru: **787 record** (316/274/69/128).
