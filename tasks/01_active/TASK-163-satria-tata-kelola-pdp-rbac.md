# TASK-163: Tata Kelola & Kepatuhan PDP — Audit Trail, RBAC, dan Batas Kewenangan Bot

**Dibuat:** 2026-10-05  
**Status:** WAITING_VERIFICATION 2026-11-26 — status lama menyatakan ✅ namun checklist 0/13 dicentang; perlu bukti/verifikasi pemilik sebelum ditutup
**Priority:** MEDIUM (P2 — Laporan SATRIA `a4e06315-798b-49`, Area 6)  
**Assignee:** TBD  
**Sumber Insight:** `storage/reports/wa_reports/Laporan_SATRIA_1790860711224_a4e06315-798b-49.html` — Area 6 (Tata Kelola & Keamanan)

---

## Deskripsi

Laporan menuntut: (a) *audit trail* setiap interaksi (siapa, kapan, apa), (b) kepatuhan UU 27/2022 PDP — *zero local storage* untuk data pribadi, enkripsi, kontrol akses berbasis peran, (c) batas kewenangan: **bot tidak boleh memberi keputusan final yang mengikat**. Fondasi sudah ada: `interaction_logger.py`, `pii_sanitizer.py`, `whitelist_guard.py` — perlu ditingkatkan menjadi kebijakan yang utuh dan dapat diaudit.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` / `symbol_search` sebelum membaca atau memodifikasi file >100 baris.
- [ ] (Wajib) Menggunakan `MAFCodeAgent` / runner (Microsoft Agent Framework) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [ ] Audit trail terstruktur (siapa/kapan/apa/intent/tool dipanggil/outcome) tersimpan minimal 90 hari dan tidak dapat diedit (append-only JSONL/TB).
- [ ] PII redaction aktif di seluruh jalur log (nomor WA, nama, NIP) memakai `pii_sanitizer.py` sebelum tulis log.
- [ ] RBAC berjenjang terdefinisi: `admin` (full), `pejabat` (eksekusi fitur), `staf` (baca), `public` (terbatas) — konsisten dengan `whitelist_guard.py`, mapping role → tool allowlist.
- [ ] Guardrail "no final decision": prompt + validator memblokir jawaban bersifat keputusan mengikat (kata kunci "disetujui/ditolak resmi") → diarahkan ke pejabat berwenang.
- [ ] Kebijakan retensi & penghapusan data (right to erasure) terdokumentasi di `docs/` + ada skrip eksekusi penghapusan per nomor.
- [ ] Environment/credential tidak bocor ke log atau output tool (sesuai aturan `.env` TASK-154).

## Subtasks

- [ ] 163-A: Inventory data pribadi yang tersimpan saat ini (DB sesi, JSONL, feedback, RAG) + matriks retensi.
- [ ] 163-B: Standardisasi audit trail terpusat (schema + writer tunggal).
- [ ] 163-C: RBAC: mapping role → allowlist tool, integrasi `whitelist_guard.py`.
- [ ] 163-D: Guardrail batas kewenangan bot (prompt + validator pasca-generasi).
- [ ] 163-E: Kebijakan PDP di `docs/` + skrip penghapusan data pribadi + uji erasure.

## Dependensi

- Depends on: None
- Blocks: TASK-157 (kebijakan retensi & akses tool log), TASK-162 (akses dashboard), TASK-161 (guardrail pengiriman draft)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Over-redaksi merusak kegunaan log analitik | Redaksi hanya untuk PII; metadata (intent, waktu, durasi) tetap utuh |
| Guardrail menghalangi jawaban informatif yang sah | Bedakan "menyebut dasar hukum" vs "memutuskan" — kalimat keputusan dialihkan, bukan ditolak semua |

## Catatan

Bagian dari Area 6 laporan; kerjakan paralel dengan P1 karena menjadi dasar kepatuhan TASK-157 & TASK-162.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-05 | BACKLOG | cline-agent | Task dibuat dari analisis laporan SATRIA a4e06315-798b-49 |
