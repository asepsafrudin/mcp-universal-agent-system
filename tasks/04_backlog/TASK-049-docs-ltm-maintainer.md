# TASK-049: Deploy Docs & LTM Maintainer Agent (Async/Weekly)

**Dibuat:** 2026-07-03  
**Status:** BACKLOG  
**Priority:** HIGH  
**Assignee:** (Auto — OpenHands Headless)

---

## Deskripsi

Mendeploy satu AI Agent khusus yang bekerja secara asinkron **setiap Minggu dini hari** untuk memastikan dokumentasi arsitektur dan Long Term Memory (LTM/pgvector) selalu sinkron dengan kondisi *source code* terbaru.

## Panduan (Persona)
Agen harus merujuk ke dokumen persona yang telah disiapkan:
[`docs/00-meta/05-docs-maintainer-persona.md`](../../docs/00-meta/05-docs-maintainer-persona.md)

## Acceptance Criteria

- [x] Persona file `05-docs-maintainer-persona.md` telah dibuat di `docs/00-meta/`.
- [x] Runner script `scripts/run_docs_agent.py` telah dibuat dan executable.
- [x] Systemd service & timer telah dibuat (`mcp-docs-agent.service` & `mcp-docs-agent.timer`).
- [x] Installer script `scripts/install-docs-agent-service.sh` telah dibuat.
- [ ] Systemd timer telah diinstal dan aktif di server (menunggu eksekusi installer oleh pengguna).
- [ ] Verifikasi: Agen berhasil menghasilkan laporan pertama di `storage/reports/DOCS_SYNC_REPORT.md`.

## Instalasi
Jalankan perintah berikut di terminal:
```bash
chmod +x /home/aseps/MCP/scripts/install-docs-agent-service.sh
/home/aseps/MCP/scripts/install-docs-agent-service.sh
```

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-07-03 | CREATED | Antigravity | Semua komponen dibuat. Menunggu instalasi systemd. |
