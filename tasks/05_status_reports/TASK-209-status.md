# TASK-209 Status

**Task:** [TASK-209: Server Statis Proyek Evaluasi UU 23 2014 (Kanal Baca Terpadu)](../04_backlog/TASK-209-server-statis-evaluasi-uu23.md)  
**Last Updated:** 2026-12-21
**Updated By:** agent

---

## Current Status: BACKLOG (diparkir 2026-12-21)

## Progress Checklist
- [x] Fase 2' — Server MVP + registrasi port 8085 + revert `/public`
- [ ] Fase 2'.5 — Konfirmasi pemilik (Windows)
- [x] Fase 3' — Cakupan penuh 43 dokumen + seksi review teredaksi

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ✅ | `serve/serve_reports.py`, `scripts/build_doc_html.py`, `scripts/redact_html_dir.py`; `ruff` bersih |
| Tests | ✅ | Verbatim internal **43/43 LULUS**; `/health` + rute utama **200** |
| PII | ✅ | Scan seksi publik & review = **0 temuan**; `REDAKSI.md` (42 penggantian / 17 dok) |
| Gate | ✅ | `make gate` **exit 0** (lint+tests+hooks+tasks+global-rules) |

## Bukti Fase 3'
- Seksi `/dokumen/` = **43 halaman + indeks** (teredaksi); `/arsip/` = 5; `/review/` = 1 + indeks (teredaksi).
- Rute 200: `/`, `/health`, `/dokumen/`, `/dokumen/index.html`, `/review/`, `/review/SARM_DAERAH_07_Kaltara.html`, `/arsip/…redline.html`.
- `/health`: dokumen 44 · arsip 5 · review 2.
- Port 8085 listen `0.0.0.0`.

## Blockers
None. Menunggu konfirmasi pemilik (2'.5) dari Windows.

## Sidebar menu (permintaan pemilik, 2026-10-17)
- Modul bersama `serve/sidebar.py`: menu seksi (Landing · Dokumen · Arsip · Review) + panel
  **Dokumen (43, pencarian)** · **Arsip (5)** · **Review (n)** + "Isi halaman ini" (TOC).
- Tampil di **semua halaman**: landing `/`, indeks `/dokumen/`, 43 halaman dokumen, `/arsip/`, `/review/`.
- Seksi arsip kini disajikan dari `storage/reports/arsip_html_publik/` (salinan + sidebar + redaksi),
  bukan langsung `public/assets/`.
- Bukti: 7 rute uji → HTTP 200, `id="sbnav"`=1 + 3 panel; scan PII (dokumen+arsip+review) = 0; `make gate` exit 0.

## Next Steps
1. Konfirmasi pemilik atas keterjangkauan dari Windows.
2. (Opsional) pemasangan unit systemd oleh pemilik.
