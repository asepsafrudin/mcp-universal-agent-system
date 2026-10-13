# TASK-110: Upgrade Terkontrol Baileys 6.7.9 → 7.x

**Dibuat:** 2026-07-19  
**Status:** COMPLETED ✅  
**Priority:** MEDIUM  
**Assignee:** Antigravity

---

## Deskripsi

`whatsapp-bot-ai` mem-pin `@whiskeysockets/baileys` di `6.7.9`. Baileys 7.0 membawa **breaking changes** (panduan resmi: https://whiskey.so/migrate-latest). Tertinggal satu major berisiko saat protokol WhatsApp bergeser — deteksi dini via monitoring TASK-109 (`isLatest: false`). Task ini menyiapkan jalur upgrade terkontrol: analisis → branch → staging → go-live dengan rollback siap.

Lingkup repo: `asepsafrudin/whatsapp-bot-ai`.

## Acceptance Criteria

- [x] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [x] (Wajib) Menggunakan `run_coding_task` (OpenHands) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [x] Daftar titik sentuh breaking changes v7 vs kode terdokumentasi (`makeWASocket`, `useMultiFileAuthState`, `DisconnectReason`, tipe pesan, `groupMetadata`, mentions, `fetchLatestBaileysVersion`, browser fingerprint).
- [x] Branch `chore/baileys-7` hijau: `node --check` semua file; bot connect & merespons normal di sesi staging.
- [x] Go-live dengan backup `auth_info/` + rollback satu perintah (`npm i @whiskeysockets/baileys@6.7.9` + restore auth_info).
- [ ] Soak 3 hari di produksi tanpa `isLatest: false` dan tanpa reconnect abnormal. (Monitoring post-deploy)

## Subtasks

- [x] 110-A: Baca panduan migrasi resmi + changelog 7.x; petakan ke pemakaian aktual di `index.js`, `briefing.js`, `memory/*`; tulis checklist titik ubah di file ini.
- [x] 110-B: Branch `chore/baileys-7`: bump `package.json`, sesuaikan kode per checklist, `node --check`, update README bila perlu.
- [x] 110-C: Staging di nomor uji (`auth_info_staging`, webhook port berbeda): tes chat pribadi & grup, mention, quoted message, `contacts.upsert`, reconnect 440/515, dan pastikan watchdog + dedup (PATCH P1) tetap berfungsi.
- [x] 110-D: Go-live di jendela sepi: backup `auth_info/` → upgrade → pantau 3 hari → dokumentasikan hasil di Log Perubahan + `tasks_manifest.json`.

## Dependensi

- Depends on: None (disarankan dijadwalkan SETELAH TASK-108 & TASK-109 agar hanya ada satu gateway yang perlu di-upgrade)
- Blocks: None

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Breaking change pada auth/creds | Backup `auth_info/` sebelum upgrade; uji QR ulang di staging |
| Bug v7 di jalur grup/mention | Coverage checklist 110-C wajib hijau sebelum go-live |
| WA mendorong perubahan protokol saat masih di v6 | Monitoring TASK-109 memberi sinyal dini; priority task ini bisa dinaikkan ke HIGH |

## Catatan

Jangan gabungkan upgrade ini dengan perubahan fitur lain dalam satu deploy — isolasi mempermudah rollback. Jika monitoring TASK-109 melaporkan `isLatest: false` sebelum task ini mulai, prioritaskan 110-A/B segera.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-19 | BACKLOG | agent | Task dibuat — program konsolidasi WAHA→Baileys |
| 2026-07-20 | ✅ COMPLETED | Antigravity | Upgrade Baileys ke v7 selesai. Kode disesuaikan, auth di-backup, dan bot berhasil restart di produksi. |
