# TASK-292 Status

**Task:** [Remediasi Data & Errata Kartu L3](../01_active/TASK-292-remediasi-data-errata-kartu-l3.md)  
**Last Updated:** 2026-10-27 13:59  
**Updated By:** agent

---

## Current Status: ACTIVE (errata aman selesai, 4 entri menunggu keputusan)

## Progress Checklist
- [x] 292-A Manifest deklaratif R1–R8 (termasuk R3b)
- [x] 292-B Runner idempoten + dry-run
- [ ] 292-C Terapkan R1–R6 (R2/R3/R3b/R6 selesai; R1/R5 ditunda; R4 tidak perlu)
- [ ] 292-D R7–R8 transkripsi (menunggu approval L0)
- [ ] 292-E Rebuild turunan (ditunda sampai R7/R8 diputuskan)
- [ ] 292-F Tandai `status_tindak_lanjut` di manual-visual-audit.json

## Verification
| Aspek | Status | Detail |
| :--- | :---: | :--- |
| Code | ✅ | `scripts/apply_audit_errata.py`, `tests/test_apply_audit_errata.py` |
| Errata | ✅ | R2/R3/R3b/R6 `applied`; laporan `storage/reports/errata-application.json` |
| Idempoten | ✅ | `--dry-run` 0 perubahan; apply ulang `already_applied` |
| Tests | ✅ | 414 passed, 1 warning |
| Gate | ✅ | `audit_regression.py check` exit 0 |
| Verifikasi silang | ✅ | `verify_output.py` lolos |

## Blockers
- R1: konflik pemetaan halaman 9/10/11 (butuh keputusan manusia).
- R5: artefak OCR di hulu.
- R7/R8: menyentuh L0 kanonik, butuh persetujuan eksplisit.

## Next Steps
Putuskan R1/R5/R7/R8, lalu jalankan 292-E/292-F dan lanjut F2 (TASK-293).
