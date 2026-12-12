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
   Generator **hanya** membuat unit untuk server dengan `ops_mode="unit"`.
   Sejak 1 Desember 2026 hanya `core` yang memakai kanal unit; modul lain
   memakai `runner` (non-sudo) dan berkas unitnya sudah dipangkas.
   Bersihkan sisa dengan
   `python3 scripts/ops/generate_systemd_units.py --prune`.

## Unit systemd user

[`ghs-keuangan-frontend.service`](./ghs-keuangan-frontend.service) adalah sumber
unit user untuk frontend GHS pada port `3008`. Unit memakai `default.target`
agar aktif pada startup manager user dan `Restart=always` untuk pemulihan proses.
Agent hanya memantau dan dapat me-restart unit yang sudah dipasang; agent tidak
memasang atau meng-enable unit.

Penerapan oleh pemilik akun:

```bash
mkdir -p ~/.config/systemd/user
cp /home/aseps/MCP/infrastructure/systemd/ghs-keuangan-frontend.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now ghs-keuangan-frontend.service
```

## Unit yang sudah dipensiunkan (jangan dipasang ulang)

Dicatat 25 November 2026 saat penutupan TASK-314. Kedua unit di bawah **tidak
memiliki kode target** lagi sehingga tidak boleh di-enable:

| Unit (di `/etc/systemd/system/`) | Alasan | Status terpasang |
|---|---|---|
| `mcp-telegram-bot.service` | `ExecStart`/`WorkingDirectory` menunjuk `core/mcp-unified/integrations/telegram/run.py` yang sudah dihapus. Fungsi Telegram kini tersedia sebagai tool `mcp-bridge-server` (`telegram_send_message`, `telegram_get_updates`, `telegram_get_me`). | inactive / disabled |
| `extractor-scheduler.service` | `ExecStart=/home/aseps/MCP/run_production_extraction.py` **tidak ada**, dan `PYTHONPATH=/home/aseps/MCP/mcp-unified/integrations/agentic_ai` juga tidak ada. Unit tidak pernah berjalan (`ExecMainStartTimestamp` kosong). | inactive / disabled |

Tindakan yang benar: hentikan (bila aktif), lalu **arsipkan** berkas unitnya
keluar dari `/etc/systemd/system` dan jalankan `systemctl daemon-reload`.
Jangan menghapus riwayat: simpan salinan di `storage/archive/systemd/`.

## Memasang ulang unit yang masih sah

`whatsapp-briefing.service` masih sah (skrip `scripts/whatsapp_briefing.py`
ada). Salinan di repo sudah bersih dari referensi monolit:

```bash
sudo cp /home/aseps/MCP/infrastructure/systemd/whatsapp-briefing.service /etc/systemd/system/
sudo systemctl daemon-reload
# opsional, aktifkan jadwal 08:00 Sen–Jum:
sudo systemctl enable --now whatsapp-briefing.timer
```

## Verifikasi

```bash
find infrastructure/systemd -maxdepth 1 -type l ! -exec test -e {} \; -print   # harus kosong
python3 scripts/workspace_hygiene_audit.py                                      # exit 0
# hanya direktif (bukan komentar) yang menunjuk unit legacy:
grep -rnE '^[[:space:]]*(Wants|After|Requires)=.*mcp-unified' /etc/systemd/system/*.service
```
