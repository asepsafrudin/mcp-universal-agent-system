# TASK-048: Deploy Async Supervisor Agent untuk Task Management

**Dibuat:** 2026-07-03  
**Status:** BACKLOG  
**Priority:** HIGH  
**Assignee:** (Pending API Key)

---

## Deskripsi

Mendeploy satu AI Agent khusus yang bekerja secara asinkron di latar belakang (background) untuk bertindak sebagai **Supervisor Agent (Task Orchestrator)**. Agen ini akan bertanggung jawab memastikan tidak ada pelanggaran struktur, mengaudit inkonsistensi, dan menghasilkan laporan status manajemen tugas secara berkala.

## Panduan (Persona)
Agen harus merujuk ke dokumen persona yang telah disiapkan:
[`docs/00-meta/04-supervisor-agent-persona.md`](../../docs/00-meta/04-supervisor-agent-persona.md)

## Acceptance Criteria

- [ ] API Key (OpenAI / Anthropic / Gemini) untuk agen khusus telah disediakan oleh pengguna.
- [ ] *Runner* asinkron (misalnya cron job dengan CLI MCP / OpenHands / script daemon khusus) berhasil disetup untuk memanggil agen ini secara berkala.
- [ ] Supervisor Agent terbukti mampu menjalankan `python3 scripts/task-manager.py audit` dan menangkap *output*-nya secara mandiri.
- [ ] Supervisor Agent terbukti mampu melakukan resolusi (misal: memindahkan tugas *nyasar* dari `01_active/` ke `02_completed/`) tanpa intervensi manusia.
- [ ] Laporan harian eksekutif (Daily Executive Summary) dari `05_status_reports/` sukses dihasilkan secara otomatis.

## Next Steps
- Menunggu pengguna menyuplai kredensial API Key yang baru.
- Menentukan engine *runner* yang tepat (apakah *cron script* yang memanggil API, atau instance OpenHands / Cline yang *headless*).
