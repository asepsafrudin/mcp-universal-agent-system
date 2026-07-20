# TASK-109: Deaktivasi WAHA + Monitoring isLatest Baileys

**Dibuat:** 2026-07-19  
**Status:** ✅ COMPLETED  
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
- [x] Job monitoring harian memeriksa `isLatest: false` di journal whatsapp-bot-ai dan mengirim alert ke admin bila terdeteksi. *(terverifikasi owner 2026-07-20: entry cron `0 9 * * * /home/aseps/MCP/scripts/check_baileys_islatest.sh` aktif di crontab server)*
- [x] Runbook re-aktivasi darurat WAHA tersedia di `docs/04-ops/`.

## Subtasks

- [x] 109-A: `docker stop waha` + cegah auto-start (`docker update --restart=no waha` atau komentar service di compose mcp-service-connectors); snapshot konfigurasi WAHA → `docs/03-archive/waha-snapshot.md`.
- [x] 109-B: Bersihkan referensi aktif: `.env.messaging` (komentari WAHA_*), README hub (diagram & struktur), `scripts/start-whatsapp-bot.sh` bila menyebut WAHA. *(start-whatsapp-bot.sh terverifikasi tidak menyebut WAHA)*
- [x] 109-C: Buat `scripts/check_baileys_islatest.sh` + cron harian: grep `isLatest: false` dari journal 24 jam terakhir → alert ke superadmin (via Telegram langsung — lebih tahan terhadap kondisi bot down). Bonus: alert bila reconnect > 5 kali/jam (indikasi loop 440/515).
- [x] 109-D: Tulis runbook darurat di `docs/04-ops/`: langkah re-aktivasi WAHA (docker start, restore env) bila Baileys kena ban atau protokol putus.

## Catatan Review (2026-07-20)

Review atas commit `b2e212c`: implementasi disetujui dengan 2 perbaikan fungsional (terpush dalam commit review-fix):

1. **(MEDIUM — fixed) Pola grep reconnect salah sasaran.** `check_baileys_islatest.sh` mencari `connection closed|connecting to WA` — log internal Baileys yang tidak pernah muncul karena bot memakai `logger: P({ level: 'silent' })`. Diganti ke pola aktual pasca-P1: `Koneksi terputus.` (1 baris per close event).
2. **(MEDIUM — fixed) Runbook mematikan bot dengan `pkill`.** Bot berjalan di bawah systemd — pkill memicu restart otomatis dan konflik 440 dengan WAHA. Runbook kini memakai `systemctl stop whatsapp-bot-ai` + langkah verifikasi + prosedur kembali ke Baileys.
3. **(MINOR — fixed)** `curl` Telegram tanpa timeout → ditambah `--max-time 10`.
4. **(CATATAN proses — TERKLARIFIKASI 2026-07-20)** Catatan task menyebut "jangan nonaktifkan WAHA sebelum 108-E hijau 3 hari", namun container sudah distop sebelum 108-E tuntas. Dikonfirmasi owner bahwa ini **disengaja**: WAHA memang sudah tidak digunakan sejak lama dan status akunnya telah logout — tidak ada sesi aktif yang terputus.

## Dependensi

- Depends on: TASK-108 (tidak ada lagi job yang memakai WAHA)
- Blocks: None (TASK-110 disarankan setelah ini, tapi tidak diblokir)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| WAHA dibutuhkan lagi mendadak | Runbook 109-D + image tetap tersimpan di host |
| Alert isLatest tidak sampai karena bot sedang down | Alert via Telegram langsung (tidak lewat bot) |
| Referensi WAHA tersembunyi terlewat | Verifikasi grep ulang setelah cleanup sebagai bagian dari 109-B |

## Catatan

Monitoring `isLatest: false` adalah trigger objektif untuk menaikkan prioritas TASK-110 (upgrade Baileys 7.x). Monitoring ini kini juga mengawasi Baileys v7 pasca-upgrade (TASK-110) — termasuk deteksi reconnect berlebih selama masa soak.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-19 | BACKLOG | agent | Task dibuat — program konsolidasi WAHA→Baileys |
| 2026-07-20 | IN_PROGRESS | agent-ide | Implementasi 109-A..D (commit `b2e212c`): snapshot WAHA, runbook reaktivasi, script monitoring + alert Telegram, README "WAHA (arsip)" |
| 2026-07-20 | REVIEW | reviewer | Disetujui dgn perbaikan: pola grep reconnect disesuaikan log aktual pasca-P1; runbook pkill → systemctl stop; curl --max-time 10. Menunggu verifikasi cron harian aktif di server |
| 2026-07-20 | ✅ COMPLETED | owner | Verifikasi `crontab -l`: entry `0 9 * * * check_baileys_islatest.sh` aktif — monitoring harian 09:00 berjalan. Task ditutup |
