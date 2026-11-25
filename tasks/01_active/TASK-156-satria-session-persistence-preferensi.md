# TASK-156: Aktivasi & Hardening Session Persistence + Memori Preferensi Lintas Sesi SATRIA

**Dibuat:** 2026-10-05  
**Status:** WAITING_VERIFICATION 2026-11-26 — status lama menyatakan ✅ namun checklist 0/13 dicentang; perlu bukti/verifikasi pemilik sebelum ditutup
**Priority:** HIGH (P1 — Roadmap Laporan SATRIA `a4e06315-798b-49`)  
**Assignee:** TBD  
**Sumber Insight:** `storage/reports/wa_reports/Laporan_SATRIA_1790860711224_a4e06315-798b-49.html` — Area 1 (Manajemen Konteks & Memori)

---

## Deskripsi

`core/mcp-unified/integrations/whatsapp/session_manager.py` (`SatriaSessionManager`, SQLite WAL: tabel `sessions` + `conversation_turns`) sudah aktif dan dipanggil `legal_madya_handler.py`. Namun laporan mengidentifikasi dua gap: (a) konteks hilang saat sesi reset karena `cleanup_expired_sessions()` default **3600 detik**, dan (b) belum ada **memori preferensi lintas sesi** (mis. "Pak Asep selalu minta format tabel"). Task ini mengaktivasi & mengonfigurasi persistence yang sudah ada menjadi *multi-channel memory*.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` / `symbol_search` sebelum membaca atau memodifikasi file >100 baris (terutama `session_manager.py`, `legal_madya_handler.py`).
- [ ] (Wajib) Menggunakan `MAFCodeAgent` / runner (Microsoft Agent Framework) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [ ] TTL sesi & retensi turn dikonfigurasi via env (`SATRIA_SESSION_TTL_SECONDS`, default dinaikkan dari 3600 ke ≥ 7 hari) tanpa mengubah perilaku lama bila env tidak diset.
- [ ] Tabel `user_preferences` (phone_number, key, value, updated_at) tersedia dan dipakai untuk menyimpan preferensi format/gaya jawaban.
- [ ] Prompt handler menyuntikkan preferensi user yang relevan ke context window saat available.
- [ ] Perintah eksplisit user ("ingat saya suka format tabel") dipersist dan recall pada sesi berikutnya.
- [ ] `clear_session` / `reset` tetap menghapus turn history TETAPI mempertahankan preferensi (atau memberi opsi reset total).
- [ ] Unit test lulus: persist across restart, preference recall, TTL cleanup, reset semantics.

## Subtasks

- [ ] 156-A: Audit pemakaian `satria_session_manager` di `legal_madya_handler.py` (semantic analysis) + baseline test eksisting.
- [ ] 156-B: Skema & API `user_preferences` di `session_manager.py` (get/set/list/delete + TTL config via env).
- [ ] 156-C: Integrasi injeksi preferensi ke system prompt / context builder handler.
- [ ] 156-D: Instruksi prompt agar model mengenali perintah "ingat preferensi ..." dan memanggil persistensi preferensi.
- [ ] 156-E: Tests (`tests/test_satria_session_persistence.py`) + verifikasi end-to-end via WA test chat.

## Dependensi

- Depends on: None
- Blocks: TASK-159 (format adaptif memakai preferensi format), TASK-162 (metrik retensi sesi)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Context window membengkak karena history panjang | Batasi injeksi N turn terakhir + ringkasan preferensi saja |
| Data pribadi menumpuk (UU 27/2022 PDP) | Retensi turn tetap punya TTL; preferensi hanya non-sensitif; redaksi PII via `pii_sanitizer.py` |

## Catatan

Jangan menulis ulang `session_manager.py` — hanya ekstensi (skema & config). Skema DB pakai `CREATE TABLE IF NOT EXISTS` agar kompatibel data lama.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-10-05 | BACKLOG | cline-agent | Task dibuat dari analisis laporan SATRIA a4e06315-798b-49 |
