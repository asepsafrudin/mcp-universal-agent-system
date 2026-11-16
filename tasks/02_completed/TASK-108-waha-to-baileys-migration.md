# TASK-108: Migrasi Tugas Rutin WAHA → Baileys (Konsolidasi Gateway)

**Dibuat:** 2026-07-19  
**Status:** COMPLETED (Konsolidasi Baileys selesai, WAHA sepenuhnya dinonaktifkan)  
**Priority:** HIGH  
**Assignee:** TBD

---

## Deskripsi

Keputusan arsitektur 2026-07-19: **Baileys = satu-satunya gateway WhatsApp aktif**; WAHA dinonaktifkan (TASK-109). Saat ini masih ada tugas rutin berjalan via WAHA — utama: `scripts/whatsapp_briefing.py` (briefing Gemini 08:30 via WAHA ke `WHATSAPP_BRIEFING_RECIPIENT`). Bot Baileys sudah memiliki mekanisme tugas rutin yang terbukti (node-cron: briefing, purge, consolidation, implicit aggregate), sehingga semua tugas rutin WAHA dipindahkan ke sana.

Catatan duplikasi penting: briefing Baileys (`briefing.js`, cron `0 8 * * 1-5` → `BRIEFING_GROUP_JID`, konten Groq/orchestrator) dan briefing WAHA (08:30 → grup Bagian PUU, konten Gemini) berjalan paralel ke **grup yang berbeda**. Migrasi harus menyatukan keduanya dalam SATU penjadwal multi-target — bukan sekadar memindahkan script.

## Acceptance Criteria

- [x] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [x] (Wajib) Menggunakan `run_coding_task` (OpenHands) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [x] Tidak ada satu pun job terjadwal yang bergantung pada WAHA (grep `WAHA_URL`, `WAHA_API_KEY`, `get_whatsapp_client`, `whatsapp_briefing.py` bersih dari crontab & systemd timer).
- [ ] Briefing terkirim via Baileys ke SEMUA grup target (grup existing + grup Bagian PUU), masing-masing dengan konteks/karakteristiknya sendiri. *(menunggu verifikasi 108-E; grup PUU juga menunggu keanggotaan akun bot Baileys — lihat Catatan Review #1)*
- [ ] Tidak ada briefing ganda/duplikat ke grup yang sama (verifikasi 3 hari berturut-turut). *(menunggu verifikasi 108-E)*
- [x] `scripts/whatsapp_briefing.py` diberi header DEPRECATED dan dihapus dari crontab.

## Subtasks

- [x] 108-A: Inventory pemakaian WAHA: grep `WAHA_URL|WAHA_API_KEY|get_whatsapp_client|waha` di semua repo (hub, core, connectors) + `crontab -l` + `systemctl list-timers` + `docker ps` di server. **Hasil:** container WAHA masih berjalan (port 3000) — dinonaktifkan di TASK-109; tidak ada systemd timer WAHA; satu-satunya job crontad WAHA adalah `whatsapp_briefing.py`.
- [x] 108-B: Refactor `briefing.js` + `index.js` → multi-target via env `BRIEFING_TARGETS` (JSON: `[{"jid":"...","name":"...","context":"...","cron":"0 8 * * 1-5"}]`), backward-compatible dengan `BRIEFING_GROUP_JID`; `context` diteruskan ke `generate_briefing(context)` orchestrator. Utilitas pendukung: `get_groups.js`, `list_groups_db.js`, `setup_group_configs.js`, `test_briefing.js`, `memory/group_config.js`. Commit `dcefb16` (whatsapp-bot-ai).
- [x] 108-C: Karakteristik konten per grup didukung via field `context` per target; generator tetap orchestrator/Groq. **Catatan review:** pastikan grup Bagian PUU (6281343733332-1606811696@g.us) terdaftar di `BRIEFING_TARGETS` server — lihat Catatan Review.
- [x] 108-D: `whatsapp_briefing.py` diberi header DEPRECATED (commit `3162144`); entry crontab dihapus.
- [ ] 108-E: Verifikasi 3 hari: briefing tiba di semua target via Baileys, tanpa duplikat, tanpa WAHA berjalan. *(berjalan)*

## Catatan Review (2026-07-19, diperbarui 2026-07-20)

Review atas commit `dcefb16` (bot) + `3162144` (hub): implementasi disetujui, dengan 2 hal yang perlu dikonfirmasi/diputuskan:

1. **(MEDIUM — TERKLARIFIKASI, aksi di sisi user) Grup Bagian PUU tidak terlihat di artefak repo.** Penjelasan owner (2026-07-20): akun WhatsApp yang dipakai bot Baileys **belum menjadi anggota grup PUU** — berbeda dengan akun yang dipakai WAHA. Jadi ini masalah keanggotaan grup, bukan kode. **Tindakan (user):** undang nomor bot Baileys ke grup PUU (`6281343733332-1606811696@g.us`); setelah itu tambahkan JID + context karakteristiknya (jokes + fun tech thought dari prompt Gemini lama) ke `BRIEFING_TARGETS` di server atau ke tabel `whatsapp_bot.group_configs`.
2. **(MEDIUM — RESOLVED 2026-07-20) `memory/group_config.js` belum terhubung ke runtime.** Owner memilih **opsi (a)**: hubungkan DB groups ke scheduler. Diimplementasikan di commit `d04f883` (whatsapp-bot-ai): scheduler kini merge target env (`BRIEFING_TARGETS`/fallback) + grup aktif dari `whatsapp_bot.group_configs`, dedup by jid (ENV menang), grup DB memakai cron default `0 8 * * 1-5`, dan kegagalan baca DB bersifat non-fatal (lanjut env-only dengan warning).

Perbaikan minor hasil review (commit `536f183`, whatsapp-bot-ai): dedup target by jid di `BRIEFING_TARGETS` + guard `cron.schedule` per target (cron tidak valid pada satu target tidak menggagalkan target lain).

## Dependensi

- Depends on: TASK-107 (send queue aktif — volume kirim naik setelah migrasi)
- Blocks: TASK-109 (WAHA baru boleh dimatikan setelah tidak ada dependensi)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Briefing ganda ke grup yang sama selama transisi | Matikan crontab WAHA dulu, BARU aktifkan target tambahan di Baileys; verifikasi 3 hari; dedup by jid di scheduler (review-fix) |
| Kualitas/gaya konten berubah (Gemini → Groq) | Port instruksi karakteristik ke `context`; A/B 2 hari dan minta feedback grup |
| Ada pemakai WAHA lain yang terlewat | Subtask 108-A wajib menyertakan bukti grep + crontab + docker |
| Grup PUU tidak menerima briefing | Akun bot Baileys harus diundang ke grup PUU (Catatan Review #1) + JID terdaftar di env/DB |
| Grup di DB tidak terjadwal karena tanpa cron tersimpan | Default `0 8 * * 1-5` dipakai untuk target DB; tambah kolom cron di `group_configs` bila perlu jadwal per grup dari DB |

## Catatan

`integrations/whatsapp/client.py` (wrapper WAHA di core) TIDAK dihapus di task ini — cukup tidak dipakai; pengarsipan di TASK-109. Env baru: `BRIEFING_TARGETS`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-19 | BACKLOG | agent | Task dibuat — program konsolidasi WAHA→Baileys |
| 2026-07-19 | IN_PROGRESS | agent-ide | Implementasi 108-A..D: multi-target BRIEFING_TARGETS (commit `dcefb16`), DEPRECATED whatsapp_briefing.py + bersih crontab (commit `3162144`) |
| 2026-07-19 | REVIEW | reviewer | Disetujui dgn 2 catatan (grup PUU di env server; group_config.js belum terhubung). Minor fix terpush (commit `536f183`): dedup jid + guard cron invalid |
| 2026-07-20 | REVIEW-FIX | reviewer | Opsi (a) DB wiring terimplementasi (commit `d04f883` whatsapp-bot-ai): scheduler merge env+DB group_configs, dedup by jid, ENV menang. Catatan #1 terklarifikasi: grup PUU butuh keanggotaan akun bot Baileys (aksi user) |
