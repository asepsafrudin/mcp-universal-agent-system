# Aturan & Panduan Operasional Migrasi — PRD v3.1 (`TASK-358`)

> Dokumen ini memuat prosedur ringkas pelaksanaan konsolidasi bertahap berdasarkan
> [`PRD v3.1 Konsolidasi Bertahap MCP Universal Agent System.md`](../09-proposals/PRD%20v3.1%20Konsolidasi%20Bertahap%20MCP%20Universal%20Agent%20System.md)
> dan task induk [`TASK-358`](../../tasks/01_active/TASK-358-konsolidasi-bertahap-mcp-universal-agent-system.md).
> Seluruh norma universal tetap mengacu pada [`.agents/AGENTS.md`](../../.agents/AGENTS.md) dan
> [`28-tata-kelola-perubahan-arsitektur-mcp.md`](../02-architecture/28-tata-kelola-perubahan-arsitektur-mcp.md) tanpa duplikasi aturan.

## 1. Disiplin Perubahan & Isolasi

1. **Satu perubahan logis / satu server per PR:** Setiap sub-fase dibatasi `<300` baris diff dan harus meninggalkan sistem dalam keadaan utuh yang dapat dihentikan kapan saja.
2. **Isolasi pengujian dengan `git worktree`:** `PYTHON` pada `Makefile` dan `venv_python` pada `config/modular-servers.json` mengikat `/home/aseps/MCP/.venv`. Gunakan worktree untuk pengujian kode; layanan runtime tetap berjalan dari pohon kerja utama dan `.venv` aktif tidak dipindah.
3. **Persetujuan manusia wajib sebelum eksekusi:**
   - Mengubah `.mcp.json` atau `config/modular-servers.json` (termasuk mengarsipkan/menggabungkan server).
   - Mengubah alokasi port di `config/port-registry.json` atau konfigurasi global agent (`config/global/*` via `sync_global_agent_config.py`).
   - Keputusan *Go/No-Go* hasil spike FastMCP (akhir Fase 2).
   - Pemindahan layanan Satria Bot ke `apps/` (Fase 4.3, hanya di jendela pemeliharaan).
   - Penghapusan permanen atau eksekusi temuan luar-scope pada [`FINDINGS.md`](./FINDINGS.md).

## 2. Urutan Gerbang Verifikasi (*Quality Gates*)

1. **Per sub-fase / per PR (cepat):**
   ```bash
   make migrate-gate
   ```
   Mencakup `lint`, `typecheck`, `contract-check` (termasuk paritas baseline JSON 11 server & *golden call* read-only), `test_modular_manifest.py`, `docs-drift-check`, `pii-check`, dan `hooks-check`.
2. **Sebelum merge / penutupan fase (penuh):**
   ```bash
   make gate
   bash scripts/ops/mcp_health_check.sh
   ```
3. **Backup & verifikasi restore `mcp_knowledge` (menggunakan role `mcp_backup` anti-RLS via loader resmi):**
   ```bash
   MCP_ENV_FILES=".env.core,.env.ai,.env.workspace,.env.integrations,.env.backup" \
     /home/aseps/MCP/.venv/bin/python scripts/maintenance/backup_mcp_knowledge.py --target knowledge --skip-upload --json
   /home/aseps/MCP/.venv/bin/python scripts/maintenance/verify_pg_restore.py --dump <path_dump.sql.gz> --json
   ```

## 3. Penyetaraan Pengaman Lintas-Agen

- **Command Code:** Dijaga secara otomatis oleh hook `.commandcode/settings.json` (`.commandcode/hooks/guard_shell.py`, `guard_write.py`, `secret_scan.py`, `no_ship_gate.py`). Perhatikan bahwa *plan mode* melewati hook eksekusi.
- **Antigravity / Cline / Cursor:** Hanya satu agen pelaksana migrasi yang boleh aktif pada satu waktu. Agen non-Command Code wajib menegakkan batas yang setara dengan `guard_shell.py`:
  - Menolak `sudo`, `git reset --hard`, `git push --force`, dan penghapusan rekursif pada path terproteksi (`.git`, `.venv`, `storage/admin_data/`, `ltm_snapshots/`) atau pemindahan ke `archive/` tanpa skrip berbasis manifest + *dry-run*.
  - Menjalankan `make hooks-check`, `make pii-check`, dan `make secret-scan` secara eksplisit sebelum menyatakan sub-fase selesai.

## 4. Indeks Dokumen Migrasi

- [`ROOT.md`](./ROOT.md) — Pemetaan struktur direktori root saat ini vs struktur target konsolidasi.
- [`DEPENDENCIES.md`](./DEPENDENCIES.md) — Inventaris dependensi impor, konsumen HTTP/SSE, dan batas kopling layanan.
- [`FINDINGS.md`](./FINDINGS.md) — Register temuan luar-scope dan keputusan arsitektur per fase (wajib dicatat `<24` jam, tanpa `Status: open` pada penutupan fase).
- [`materi-uji-fase3.md`](./materi-uji-fase3.md) — Checklist uji operasional 2 minggu dan panduan audit telemetri untuk Fase 3 (konsolidasi server).
