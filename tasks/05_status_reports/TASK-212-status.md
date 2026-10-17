# TASK-212 Status

**Task:** [TASK-212: Investigasi & Remediasi Record Ganda pada Dataset Atomik SARM (KL-17 & KL-26)](../04_backlog/TASK-212-investigasi-record-ganda-dataset-atomik.md)  
**Last Updated:** 2026-10-17 15:10  
**Updated By:** agent

---

## Current Status: BACKLOG

Temuan terverifikasi (14 record ganda); menunggu go-ahead pemilik untuk Fase A/B.

## Progress Checklist
- [x] Persiapan: task `04_backlog/TASK-212-…` + status report + bukti precompute
- [ ] Fase A — Investigasi akar record ganda (read-only; menunggu go-ahead)
- [ ] Fase B — Dedup deterministik + re-baseline + penyegaran turunan (menunggu go-ahead)

## Bukti precompute (read-only)
Scan duplikat penuh (semua field identik kecuali `id_usulan`) atas master **839** record → **14 grup duplikat = 14 record berlebih**:

| Dokumen | Record | Duplikat | Unik | Bukti |
| :--- | ---: | ---: | ---: | :--- |
| `SARM-KL-17` (Bappenas) | 22 | 11 | 11 | sumber `17_…` hanya **11** heading (`## 1.`…`## 11.`); `001`≡`012`, … `011`≡`022` |
| `SARM-KL-26` (Kemenekraf) | 6 | 3 | 3 | `001`≡`004`, `002`≡`005`, `003`≡`006` |

⇒ Master `839` mengandung **~14 record fantom** (efektif **~825 unik**).

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ⏳ | Belum ada perubahan kode (investigasi read-only) |
| Data | ⚠️ | Master 839 menginflasi +14; baseline yang benar ~825 (menunggu Fase B) |
| Docs | ✅ | Task + status + konteks multi-agen (Antigravity + Squad 1/2/3) tercatat |

## Blockers
Menunggu **go-ahead pemilik** untuk memulai Fase A (investigasi) — bukan blocker teknis.

## Next Steps
1. Fase A (read-only): telusuri atomizer + artefak batch Squad/Antigravity → tetapkan akar mekanisme; bandingkan KL-17/KL-26 (terduplikasi) vs KL-09/31/35 (tidak).
2. Fase B (setelah go-ahead): dedup deterministik idempoten + re-baseline `839→~825` + segarkan snapshot & kanal publik; lint hijau.
