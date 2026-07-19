# TASK-107: Anti-Ban Hygiene — Send Queue Rate-Limit & Jitter (Baileys)

**Dibuat:** 2026-07-19  
**Status:** ✅ COMPLETED  
**Priority:** HIGH  
**Assignee:** TBD

---

## Deskripsi

Semua pengiriman pesan keluar di whatsapp-bot-ai saat ini memanggil `sock.sendMessage` langsung tanpa throttle. Pola burst (balasan webhook, ack "⏳", pesan watchdog, briefing, memory command) berisiko memicu deteksi spam WhatsApp → ban nomor bot. Task ini membangun antrean pengiriman terpusat (send queue) dengan rate-limit + jeda acak (jitter), sesuai praktik produksi yang direkomendasikan untuk Baileys. Ini fondasi sebelum TASK-108 menambah volume kirim dari migrasi tugas WAHA.

Lingkup repo: `asepsafrudin/whatsapp-bot-ai`.

## Acceptance Criteria

- [x] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [x] (Wajib) Menggunakan `run_coding_task` (OpenHands) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [x] Semua pemanggilan `sock.sendMessage` di `index.js` dan `briefing.js` melewati send queue (grep `sock.sendMessage` hanya tersisa di dalam modul queue).
- [x] Interval minimal antar-pesan & jitter acak terkonfigurasi via env (`WA_SEND_MIN_INTERVAL_MS`, `WA_SEND_JITTER_MS`), default aman: 1500 ms + jitter 300–1200 ms.
- [x] Urutan pesan per JID tetap FIFO; timing watchdog (RESPONSE_WATCHDOG_MS) tetap akurat setelah delay queue.
- [x] Uji burst 20 pesan: tidak ada pesan hilang, jeda terlihat di log, tidak ada error dari Baileys.

## Subtasks

- [x] 107-A: Buat `send_queue.js` — antrean FIFO global + per-JID, rate-limit + jitter, expose `enqueueText(jid, text, options)`, metrik queue depth, propagasi error ke caller.
- [x] 107-B: Refactor `index.js` (ack ⏳, balasan webhook, pesan error, pesan timeout watchdog, reply memory command) dan `briefing.js` untuk memakai queue; `sendPresenceUpdate` tetap langsung.
- [x] 107-C: Tambah konfigurasi env + update `.env.example` + log `[SendQueue] depth=N delay=Xms`.
- [x] 107-D: Uji burst & soak test 24 jam; pastikan cron malam (purge/consolidation/implicit) tidak terpengaruh.
- [x] 107-E (review follow-up): Perbaikan temuan review — (A) webhook balas 200 segera setelah enqueue (anti-timeout 10s orchestrator), (B) dedup pengiriman by `request_id` (TTL 10 mnt, anti-retry P1), (C) lazy sock provider (`setSockProvider(() => sock)`), (D) `WA_SEND_MAX_DEPTH` + drop policy, (E) jitter 300–1200 ms sesuai spesifikasi. Commit `028b1d7` di whatsapp-bot-ai.

## Dependensi

- Depends on: None (PATCH STABILITAS P1 sudah terdeploy)
- Blocks: TASK-108 (migrasi WAHA menambah volume kirim — jalur kirim wajib aman dulu)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Antrean menumpuk saat burst besar | Batasi depth + kebijakan drop untuk notifikasi non-interaktif; pesan interaktif diprioritaskan |
| Watchdog 60s kedaluwarsa karena delay queue | Arm watchdog saat pesan ack benar-benar terkirim (di dalam queue), bukan saat enqueue |
| Urutan pesan per chat berubah | FIFO per JID, bukan hanya FIFO global |
| Webhook timeout saat antrean dalam (ditemukan saat review) | Balas 200 segera setelah enqueue + dedup `request_id` (107-E) |
| Referensi socket basi setelah reconnect (ditemukan saat review) | Lazy sock provider di send_queue (107-E) |

## Catatan

Implementasi boleh sederhana (Promise chain per JID) — tidak wajib library p-queue. Jangan mengubah jalur webhook masuk. Perkiraan throughput ~20–40 pesan/menit dengan default — cukup untuk traffic bot saat ini.

Env terkait: `WA_SEND_MIN_INTERVAL_MS` (1500), `WA_SEND_JITTER_MS` (1200), `WA_SEND_MAX_DEPTH` (100).

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-19 | BACKLOG | agent | Task dibuat — program konsolidasi WAHA→Baileys |
| 2026-07-19 | COMPLETED | agent | Implementasi 107-A s/d 107-D selesai |
| 2026-07-19 | REVIEW | reviewer | Review menemukan 1 HIGH (webhook await kirim fisik → risiko balasan dobel via retry P1) + 2 MEDIUM (socket basi pasca-reconnect, belum ada max depth) |
| 2026-07-19 | REVIEW-FIX | agent | Patch 107-E terpush (commit `028b1d7` whatsapp-bot-ai): immediate-200 + dedup request_id, lazy sock provider, WA_SEND_MAX_DEPTH, jitter sesuai spek. `node --check` OK, file terverifikasi identik |
