# TASK-214 Status

**Task:** [TASK-214: HTML Matriks — Render Tabel per-Dokumen (Read-Only; Contoh: Kulon Progo)](../04_backlog/TASK-214-html-matriks-render-tabel.md)  
**Last Updated:** 2026-10-17 15:31  
**Updated By:** agent

---

## Current Status: BACKLOG

Usul pemilik dicatat; siap dieksekusi pada sesi lanjutan (menunggu keputusan/prioritas).

## Progress Checklist
- [x] Persiapan: task `04_backlog/TASK-214-…` + status report
- [ ] Fase A — Recon dokumen matriks + periksa `build_doc_html.py` (read-only)
- [ ] Fase B — Implementasi render tabel + contoh Kulon Progo

## Konteks (kenapa)
Kanal HTML (TASK-208) baru mencakup **10 dokumen NARATIF**; dokumen bertipe **matriks** (mis. `SARM_DAERAH_16 Kulon Progo`) belum punya halaman, dan isinya di container tersaji sebagai **record** (bukan tabel). Usul: render **tabel** (dari tabel markdown **berkas sumber**, bukan dari record).

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ⏳ | Belum ada perubahan (`build_doc_html.py`) |
| Data | ✅ | Dataset tak disentuh (rencana read-only) |
| Docs | ✅ | Task + status tercatat |

## Blockers
None (menunggu prioritas sesi).

## Next Steps
1. Fase A: inventaris dokumen matriks + inspeksi `build_doc_html.py` (sumber & tata letak).
2. Fase B: render tabel read-only + contoh Kulon Progo; uji verbatim; sajikan via kanal baca (:8085).
