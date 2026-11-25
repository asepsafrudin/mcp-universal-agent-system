# TASK-315: Bersihkan Broken Symlink `infrastructure/systemd/*` dan Klaim Task Stale

**Dibuat:** 2026-11-25  
**Status:** BACKLOG  
**Priority:** MEDIUM  
**Assignee:** TBD

---

## Deskripsi

`python3 scripts/workspace_hygiene_audit.py` gagal dengan 8 isu sehingga `mcp_health_check.sh` menandai `❌ Workspace Hygiene - FAILED`. Isu tersebut bukan cacat Fase 3 dan tidak terkait perubahan observabilitas.

Bukti aktual (25 Nov 2026):

- 7 broken symlink di `infrastructure/systemd/` yang menunjuk ke `../deployments/systemd/*` (target tidak ada):
  `sync_antigravity_to_db.service`, `sync_antigravity_to_db.timer`, `mcp-supervisor.service`, `mcp-supervisor.timer`, `mcp-docs-agent.service`, `mcp-docs-agent.timer`, `wsl-health-monitor.service`.
- `CLAIMED_BY_AGENT.md` stale (> 3 hari; terakhir 11 Nov 2026 08:24).
- Root workspace: `✅ Clean`; sinkronisasi service: `✅ Synced`.

## Acceptance Criteria

- [ ] Setiap symlink diklasifikasikan: **perbaiki target** (unit ada di lokasi lain) atau **hapus** (unit sudah dipensiunkan), dengan alasan tertulis per item.
- [ ] Tidak ada unit systemd aktif yang bergantung pada symlink yang dihapus (`systemctl list-unit-files | grep <unit>` diperiksa).
- [ ] `python3 scripts/workspace_hygiene_audit.py` keluar dengan kode `0`.
- [ ] `CLAIMED_BY_AGENT.md` diperbarui ke kondisi nyata atau diarsipkan sesuai prosedur tugas.
- [ ] `bash scripts/ops/mcp_health_check.sh` tidak lagi menampilkan `Workspace Hygiene - FAILED`.
- [ ] Tidak ada `sudo`, tidak ada perubahan layanan berjalan.

## Subtasks

- [ ] 315-A: Telusuri asal symlink (`git log -p infrastructure/systemd`, `deployments/` submodule).
- [ ] 315-B: Pulihkan target atau hapus symlink per item + catat alasan.
- [ ] 315-C: Perbarui/arsipkan `CLAIMED_BY_AGENT.md`.
- [ ] 315-D: Jalankan audit dan health check sebagai bukti penutupan.

## Dependensi

- Depends on: None.
- Blocks: kebersihan `make gate` bila audit hygiene dijadikan bagian gate.

## Risiko & Mitigasi

| Risiko | Mitigasi |
|--------|----------|
| Menghapus symlink yang ternyata dipakai unit aktif | Verifikasi `systemctl list-unit-files` dan `systemctl cat` sebelum menghapus |
| Target unit berada di submodule `deployments/` yang belum di-sync | Cek `git submodule status`; pulihkan submodule, jangan menyalin manual |

## Catatan

`deployments/` adalah submodule pada commit tertentu; jangan mengubah isinya tanpa memperbarui pointer submodule secara eksplisit.

---

## Log Perubahan

| Tanggal | Status | Oleh | Catatan |
|---------|--------|------|---------|
| 2026-11-25 | BACKLOG | Cline | Task dibuat dari audit hygiene |
