# TASK-315: Bersihkan Broken Symlink `infrastructure/systemd/*` dan Klaim Task Stale

**Dibuat:** 2026-11-25  
**Status:** COMPLETED  
**Priority:** MEDIUM  
**Assignee:** Cline

---

## Deskripsi

`python3 scripts/workspace_hygiene_audit.py` gagal dengan 8 isu sehingga `mcp_health_check.sh` menandai `❌ Workspace Hygiene - FAILED`. Isu tersebut bukan cacat Fase 3 dan tidak terkait perubahan observabilitas.

Bukti aktual (25 Nov 2026):

- 7 broken symlink di `infrastructure/systemd/` yang menunjuk ke `../deployments/systemd/*` (target tidak ada):
  `sync_antigravity_to_db.service`, `sync_antigravity_to_db.timer`, `mcp-supervisor.service`, `mcp-supervisor.timer`, `mcp-docs-agent.service`, `mcp-docs-agent.timer`, `wsl-health-monitor.service`.
- `CLAIMED_BY_AGENT.md` stale (> 3 hari; terakhir 11 Nov 2026 08:24).
- Root workspace: `✅ Clean`; sinkronisasi service: `✅ Synced`.

## Acceptance Criteria

- [x] Setiap symlink diklasifikasikan: 7 berkas adalah **broken link** ke `deployments/systemd/*` yang tidak pernah ada di submodule (riwayat `git -C deployments log -- systemd` kosong) → dihapus, bukan dipulihkan.
- [x] Tidak ada unit aktif bergantung pada symlink repo: `/etc/systemd/system/{mcp-supervisor,mcp-docs-agent}.{service,timer}` adalah **berkas nyata**, bukan symlink ke repo (`readlink -f` = dirinya sendiri).
- [x] `python3 scripts/workspace_hygiene_audit.py` keluar `0` (`✅ WORKSPACE HYGIENE: OK`).
- [x] `CLAIMED_BY_AGENT.md` diubah ke `✅ RELEASED (ditutup)` dengan timestamp 2026-11-25 23:20 dan rujukan ke TASK-315.
- [x] `bash scripts/ops/mcp_health_check.sh` tidak lagi menampilkan `Workspace Hygiene - FAILED` (hasil akhir `✅ SEMUA CHECK LULUS`).
- [x] Tidak ada `sudo` dan tidak ada perubahan layanan berjalan.
- [x] `infrastructure/systemd/README.md` dibuat: menjelaskan aturan unit sumber, larangan symlink ke `deployments/`, dan daftar unit yang dikelola langsung di systemd.

## Subtasks

- [x] 315-A: Telusuri asal symlink (`git -C deployments`, riwayat `systemd/` kosong; target tidak pernah ada).
- [x] 315-B: Hapus 7 symlink rusak (`git rm`) + catat alasan di `infrastructure/systemd/README.md`.
- [x] 315-C: `CLAIMED_BY_AGENT.md` diubah ke `RELEASED` (bukan dihapus, agar jejak klaim tetap ada).
- [x] 315-D: Audit hygiene dan health check dijalankan sebagai bukti penutupan (`exit 0`).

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
| 2026-11-25 | COMPLETED | Cline | 7 symlink rusak dihapus, README infrastruktur dibuat, klaim di-RELEASE; `workspace_hygiene_audit.py` exit 0; health check `✅ SEMUA CHECK LULUS` |
| 2026-12-08 | TINDAK LANJUT (P2) | Cline | **Kambuh**: 3 hari setelah RELEASE, audit menandai `CLAIMED_BY_AGENT.md` **stale** lagi karena `audit_task_claim()` hanya memeriksa mtime — status `RELEASED` diabaikan. Akar masalah diperbaiki di kode, bukan dengan `touch` (yang akan memalsukan klaim aktif): audit kini mengenali penanda `RELEASED`/`DITUTUP` (`claim_is_released()`), dengan 5 tes regresi di `tests/test_workspace_audits.py`. Sekaligus dua false positive lain di health check ditutup: port sesi editor (`vscode-server`, ephemeral) diabaikan di `port_registry_audit.py`, dan `command` dua entri `config/cron-registry.json` diselaraskan dengan baris crontab nyata (`cd … && python scripts/ops/…`). Bukti: `workspace_hygiene_audit`/`port_registry_audit`/`cron_registry_audit` **exit 0**, `mcp_health_check.sh` → `✅ SEMUA CHECK LULUS` |
