# TASK-208 Status

**Task:** [TASK-208: Versi HTML per Dokumen Saran/Masukan (Read-Only + Indeks)](../04_backlog/TASK-208-html-per-dokumen-saran-masukan.md)  
**Last Updated:** 2026-12-21
**Updated By:** agent

---

## Current Status: BACKLOG (Fase 0 & 1 selesai; Fase 2 & 3 dialihkan ke TASK-209) (diparkir 2026-12-21)

## Progress Checklist
- [x] Fase 0 — Rekon read-only
- [x] Fase 1 — Generator + indeks keluarga `NARATIF_TANPA_MATRIKS`
- [~] Fase 2 — ~~Kanal `/public`~~ **dialihkan** ke TASK-209 (pilot `/public` direvert)
- [~] Fase 3 — Redaksi + publikasi keluarga lain **dialihkan** ke TASK-209

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `scripts/build_doc_html.py` (reuse `render_matriks_html.py`); `ruff` bersih |
| Tests | ✅ | Verbatim check internal **43/43 LULUS** (setelah seluruh keluarga digenerate) |
| Docs | ✅ | Log & catatan dialihkan ke TASK-209 / keputusan #22 |

## Bukti
- Generator: 43 halaman + indeks (internal tanpa redaksi; publik teredaksi).
- Pivot: kanal publikasi → server statis proyek (TASK-209, keputusan #22); pilot `/public` direvert (manifest kembali 7 artefak).

## Blockers
None.

## Next Steps
- Sisa pekerjaan publikasi & keterjangkauan ada di **TASK-209**.
