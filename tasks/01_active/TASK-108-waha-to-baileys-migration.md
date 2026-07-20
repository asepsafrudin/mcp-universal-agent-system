# TASK-108: Migrasi Tugas Rutin WAHA → Baileys (Konsolidasi Gateway)

**Dibuat:** 2026-07-19  
**Status:** IN_PROGRESS  
**Priority:** HIGH  
**Assignee:** TBD

---

## Deskripsi

Keputusan arsitektur 2026-07-19: **Baileys = satu-satunya gateway WhatsApp aktif**; WAHA dinonaktifkan (TASK-109). Saat ini masih ada tugas rutin berjalan via WAHA — utama: `scripts/whatsapp_briefing.py` (briefing Gemini 08:30 via WAHA ke `WHATSAPP_BRIEFING_RECIPIENT`). Bot Baileys sudah memiliki mekanisme tugas rutin yang terbukti (node-cron: briefing, purge, consolidation, implicit aggregate), sehingga semua tugas rutin WAHA dipindahkan ke sana.

Catatan duplikasi penting: briefing Baileys (`briefing.js`, cron `0 8 * * 1-5` → `BRIEFING_GROUP_JID`, konten Groq/orchestrator) dan briefing WAHA (08:30 → grup Bagian PUU, konten Gemini) berjalan paralel ke **grup yang berbeda**. Migrasi harus menyatukan keduanya dalam SATU penjadwal multi-target — bukan sekadar memindahkan script.

## Acceptance Criteria

- [ ] (Wajib) Menjalankan `semantic_analyze_file` (Serena Tools) sebelum membaca atau memodifikasi file berukuran >100 baris.
- [ ] (Wajib) Menggunakan `run_coding_task` (OpenHands) jika modifikasi menyangkut arsitektur kompleks atau >2 file sekaligus.
- [ ] Tidak ada satu pun job terjadwal yang bergantung pada WAHA (grep `WAHA_URL`, `WAHA_API_KEY`, `get_whatsapp_client`, `whatsapp_briefing.py` bersih dari crontab & systemd timer).
- [ ] Briefing terkirim via Baileys ke SEMUA grup target (grup existing + grup Bagian PUU), masing-masing dengan konteks/karakteristiknya sendiri.
- [ ] Tidak ada briefing ganda/duplikat ke grup yang sama (verifikasi 3 hari berturut-turut).
- [ ] `scripts/whatsapp_briefing.py` diberi header DEPRECATED dan dihapus dari crontab.

## Subtasks

- [x] 108-A: Inventory pemakaian WAHA: grep `WAHA_URL|WAHA_API_KEY|get_whatsapp_client|waha` di semua repo (hub, core, connectors) + `crontab -l` + `systemctl list-timers` + `docker ps` di server. Tempel hasilnya di file ini.
  - **Hasil Inventory:**
    - `get_whatsapp_client` digunakan di berbagai core script, namun `whatsapp_briefing.py` adalah satu-satunya entri yang rutin berjalan mandiri.
    - `systemctl list-timers`: Tidak ada timer untuk waha/briefing.
    - `docker ps`: Container `waha` masih menyala (akan dimatikan di TASK-109).
- [x] 108-B: Refactor `briefing.js` → dukung multi-target via env `BRIEFING_TARGETS` (JSON: `[{"jid":"...","name":"...","context":"...","cron":"0 8 * * 1-5"}]`), backward-compatible dengan `BRIEFING_GROUP_JID` lama; `context` diteruskan ke `generate_briefing(context)` orchestrator (sudah didukung).
- [x] 108-C: Migrasi karakteristik konten Bagian PUU (prompt Gemini di `whatsapp_briefing.py`: jokes garing + fun tech thought) menjadi `context` untuk target grup tersebut. Default generator tetap orchestrator/Groq; provider Gemini opsional via env.
- [x] 108-D: Hapus entry crontab `whatsapp_briefing.py`; tandai script DEPRECATED di header; update README hub + `docs/04-ops/`.
- [ ] 108-E: Verifikasi 3 hari: briefing tiba di semua target via Baileys, tanpa duplikat, tanpa WAHA berjalan.

## Dependensi

- Depends on: TASK-107 (send queue aktif — volume kirim naik setelah migrasi)
- Blocks: TASK-109 (WAHA baru boleh dimatikan setelah tidak ada dependensi)

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Briefing ganda ke grup yang sama selama transisi | Matikan crontab WAHA dulu, BARU aktifkan target tambahan di Baileys; verifikasi 3 hari |
| Kualitas/gaya konten berubah (Gemini → Groq) | Port instruksi karakteristik ke `context`; A/B 2 hari dan minta feedback grup |
| Ada pemakai WAHA lain yang terlewat | Subtask 108-A wajib menyertakan bukti grep + crontab + docker |

## Catatan

`integrations/whatsapp/client.py` (wrapper WAHA di core) TIDAK dihapus di task ini — cukup tidak dipakai; pengarsipan di TASK-109. Env baru: `BRIEFING_TARGETS`.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-19 | BACKLOG | agent | Task dibuat — program konsolidasi WAHA→Baileys |
