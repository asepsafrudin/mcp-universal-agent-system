# TASK-109: Deaktivasi WAHA + Monitoring isLatest Baileys

**Dibuat:** 2026-07-19  
**Status:** BACKLOG  
**Priority:** MEDIUM  
**Assignee:** TBD

---

## Deskripsi

Penutup program konsolidasi: matikan penggunaan WAHA (container/service), bersihkan referensi aktif, dan pasang monitoring dini `isLatest: false` dari log Baileys — indikator paling awal pergeseran protokol WhatsApp (sinyal bahwa pin Baileys mulai tertinggal). WAHA diarsipkan sebagai fallback terdokumentasi, **bukan dihapus**.

## Acceptance Criteria

- [x] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [x] (Wajib) Menggunakan `run_coding_task` (OpenHands) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [x] Container/service WAHA berhenti dan tidak auto-start; port 3000 bebas (`ss -tlnp | grep 3000` kosong).
- [x] `WAHA_URL` / `WAHA_API_KEY` dinonaktifkan (dikomentari) di env aktif; README & docs menyebut WAHA sebagai "arsip/fallback".
- [x] Job monitoring harian memeriksa `isLatest: false` di journal whatsapp-bot-ai dan mengirim alert ke admin bila terdeteksi.
- [x] Runbook re-aktivasi darurat WAHA tersedia di `docs/04-ops/`.

## Subtasks

- [x] 109-A: `docker stop waha` + cegah auto-start (`docker update --restart=no waha` atau komentar service di compose mcp-service-connectors); snapshot konfigurasi WAHA → `docs/03-archive/waha-snapshot.md`.
- [x] 109-B: Bersihkan referensi aktif: `.env.messaging` (komentari WAHA_*), README hub (diagram & struktur), `scripts/start-whatsapp-bot.sh` bila menyebut WAHA.
- [x] 109-C: Buat `scripts/check_baileys_islatest.sh` + cron harian: grep `isLatest: false` dari journal 24 jam terakhir → alert ke superadmin (via send queue bot; fallback Telegram/email). Bonus: alert bila reconnect > N kali/jam (indikasi loop 440/515).
- [x] 109-D: Tulis runbook darurat di `docs/04-ops/`: langkah re-aktivasi WAHA (docker start, restore env) bila Baileys kena ban atau protokol putus.

## Dependensi

- Depends on: TASK-108 (tidak ada lagi job yang memakai WAHA)
- Blocks: None (TASK-110 disarankan setelah ini, tapi tidak diblokir)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| WAHA dibutuhkan lagi mendadak | Runbook 109-D + image tetap tersimpan di host |
| Alert isLatest tidak sampai karena bot sedang down | Channel fallback kedua (Telegram/email) di script 109-C |
| Referensi WAHA tersembunyi terlewat | Verifikasi grep ulang setelah cleanup sebagai bagian dari 109-B |

## Catatan

Monitoring `isLatest: false` adalah trigger objektif untuk menaikkan prioritas TASK-110 (upgrade Baileys 7.x). Jangan menonaktifkan WAHA sebelum 108-E hijau 3 hari.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-19 | BACKLOG | agent | Task dibuat — program konsolidasi WAHA→Baileys |
