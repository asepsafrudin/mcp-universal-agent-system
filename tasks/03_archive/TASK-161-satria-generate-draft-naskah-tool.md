# TASK-161: Ekspansi Perkakas MCP — `generate_draft_naskah` & Hardening `search_web_realtime`

**Dibuat:** 2026-10-05  
**Status:** BACKLOG  
**Priority:** LOW (P3 — Roadmap Laporan SATRIA `a4e06315-798b-49`)  
**Assignee:** TBD  
**Sumber Insight:** `storage/reports/wa_reports/Laporan_SATRIA_1790860711224_a4e06315-798b-49.html` — Area 3 (Ekspansi Perkakas MCP)

---

## Deskripsi

Laporan meminta tiga tool: `read_activity_log` (→ TASK-157), `search_web_realtime`, dan `generate_draft_naskah`. Temuan audit: `search_web_realtime` **sudah dikenal** handler (`legal_madya_handler.py` baris ~1316, ~1810, dipaksa via `tool_choice`), sedangkan auto-drafting **sudah ada** berupa `naskah_dinas_generator.py` + alur DOCX di handler (baris ~973) tetapi **belum diekspos** sebagai tool MCP yang dapat dipanggil model secara umum. Task ini menuntaskan ekspansi perkakas.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` / `symbol_search` sebelum membaca atau memodifikasi file >100 baris.
- [ ] (Wajib) Menggunakan `MAFCodeAgent` / runner (Microsoft Agent Framework) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [ ] Tool `generate_draft_naskah(jenis, perihal, pihak_pihak, butir_butir, tone)` terdaftar di MCP Hub, membungkus `satria_naskah_generator` / `naskah_dinas_generator.py` (ND, nota dinas, surat) dan mengembalikan path DOCX + ringkasan teks.
- [ ] `search_web_realtime` dibatasi ke portal tepercaya (JDIH/BPK/ peraturan.go.id) untuk konteks regulasi; URL wajib berasal dari output tool (sesuai instruksi prompt baris ~109) — tidak boleh dikarang model.
- [ ] Guardrail: draft naskah **tidak pernah dikirim otomatis** ke pihak luar — hanya preview ke user untuk review/disposisi (batas kewenangan bot, lihat TASK-163).
- [ ] Output DOCX mengikuti template resmi yang ada; hasil tersimpan di storage terisolasi (`storage/` sesuai konvensi isolasi data).
- [ ] Tests: schema tool, pembuatan DOCX sukses, sandbox gagal saat input tidak valid, web-search citation.

## Subtasks

- [ ] 161-A: Audit `naskah_dinas_generator.py` + alur DOCX handler yang sudah ada (jangan duplikasi).
- [ ] 161-B: Bungkus sebagai MCP tool `generate_draft_naskah` + registrasi Hub.
- [ ] 161-C: Hardening `search_web_realtime` (allowlist domain + citation-only).
- [ ] 161-D: Guardrail non-otomatisasi pengiriman + UX preview-disposisi.
- [ ] 161-E: Tests + uji end-to-end membuat 1 ND & 1 surat via WhatsApp.

## Dependensi

- Depends on: TASK-158 (sumber regulasi untuk isi draft)
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Duplikasi logika drafting yang sudah ada di handler | Refactor ekstraksi fungsi bersama, bukan menulis generator baru |
| Draft berisi data salah (hallucinated nomor surat) | Validasi field wajib + nomor surat diisi sistem, bukan model |

## Catatan

Prioritas P3 sesuai roadmap laporan; kerjakan setelah P1 (TASK-156, TASK-157) selesai.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-05 | BACKLOG | cline-agent | Task dibuat dari analisis laporan SATRIA a4e06315-798b-49 |
