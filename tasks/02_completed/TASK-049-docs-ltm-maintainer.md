# TASK-049: Deploy Docs & LTM Maintainer Agent (Async/Weekly)

**Dibuat:** 2026-07-03  
**Status:** COMPLETED ✅  
**Priority:** HIGH  
**Assignee:** (Auto — OpenHands Headless / Local Fallback)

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
- [x] Systemd timer telah diinstal dan aktif di server (`mcp-docs-agent.timer` enabled, `active (waiting)`, trigger Sun 02:00).
- [x] Verifikasi: Agen berhasil menghasilkan laporan pertama di `storage/reports/DOCS_SYNC_REPORT.md` (1876 bytes, 2026-07-07 11:08).
- [x] Patch `scripts/run_docs_agent.py` agar punya **fallback mode** (lokal) — graceful ketika Docker registry / OpenHands tidak reachable.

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
| 2026-07-07 | DEPLOYED | Cline (IDE) | Unit files `.service` & `.timer` sudah ter-copy ke `/etc/systemd/system/` (install tanggal 2026-07-03 16:12 oleh instalasi sebelumnya). Timer **active (waiting)**, next trigger **Sun 2026-07-12 02:00 WIB**. |
| 2026-07-07 | VERIFIED | Cline (IDE) | Run manual pertama sukses (exit 0). Laporan `storage/reports/DOCS_SYNC_REPORT.md` ter-generate. |
| 2026-07-07 | PATCHED | Cline (IDE) | Tambah `_is_docker_image_reachable()` + `_run_local_fallback()` di `run_docs_agent.py` agar pipeline tidak gagal saat registry Docker diblokir (sandboxed env). Laporan terakhir menunjukkan mode `LOCAL_FALLBACK`. |
| 2026-07-07 | COMPLETED | Cline (IDE) | ✅ TASK-049 selesai. Note: Pipeline Docker mode tetap primary; fallback adalah safety net. Sinkronisasi mingguan berjalan otomatis setiap Minggu 02:00 WIB. |
