# `infrastructure/systemd/` — unit sumber (repo)

Direktori ini menyimpan **berkas unit sumber** untuk layanan proyek. Unit yang
sudah terpasang berada di `/etc/systemd/system/` atau
`~/.config/systemd/user/` dan **tidak** ditautkan (symlink) ke direktori ini.

## Aturan

1. Berkas di sini adalah sumber yang dapat di-review; penerapan ke systemd
   dilakukan manusia dengan `sudo` (agen tidak menjalankan `sudo`).
2. **Jangan** membuat symlink dari sini ke `deployments/` — submodule
   `deployments` tidak memiliki direktori `systemd/`. Symlink seperti itu
   pernah ada dan menjadi *broken link* (dibersihkan pada TASK-315,
   25 November 2026).
3. Unit berikut dikelola langsung di systemd, bukan dari repo ini:
   `mcp-docs-agent.service/.timer`, `mcp-supervisor.service/.timer`,
   `sync_antigravity_to_db.service/.timer`, `wsl-health-monitor.service`.
   Statusnya diperiksa dengan `systemctl list-unit-files | grep <unit>`.
4. Unit MCP modular (`mcp-core-server`, `mcp-memory-server`, dst.)
   di-generate dari `config/modular-servers.json` melalui
   `python3 scripts/ops/generate_systemd_units.py`; jangan mengedit salinannya
   secara manual tanpa memperbarui manifest.

## Verifikasi

```bash
find infrastructure/systemd -maxdepth 1 -type l ! -exec test -e {} \; -print   # harus kosong
python3 scripts/workspace_hygiene_audit.py                                      # exit 0
```
