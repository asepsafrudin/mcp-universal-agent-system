# Deploy — Evaluasi UU 23/2014

**Terkait:** TASK-265, TASK-266, TASK-267, TASK-270

## 1. Unit systemd (user)

Template ada di `deploy/systemd/`. Pasang ke unit user:

```bash
mkdir -p ~/.config/systemd/user
cp deploy/systemd/evaluasi-uu23-{internal,public}.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now evaluasi-uu23-internal.service
```

Unit publik **jangan** dijalankan sebelum D2–D5 dan tunnel siap:

```bash
# setelah host/kredensial tersedia
systemctl --user enable --now evaluasi-uu23-public.service
```

Agar service hidup setelah reboot, lingering harus aktif:

```bash
loginctl enable-linger aseps
loginctl show-user aseps | grep Linger
```

## 2. Pemeriksaan

```bash
systemctl --user status evaluasi-uu23-internal.service
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8085/internal   # 200
ss -tuln | grep -E ':(8085|8086)\b'
journalctl --user -u evaluasi-uu23-internal.service -f
```

Gerbang rute (publik + internal):

```bash
python3 scripts/verify_public_routes.py \
  --public http://127.0.0.1:8086 --internal http://127.0.0.1:8085
```

## 3. Transport TLS + gerbang akses (aktif 2026-10-23)

- Tunnel: `evaluasi-uu23` (`1dc11898-…`), ingress `uu23.supd2.net` →
  `http://127.0.0.1:8086`, fallback `http_status:404`.
- DNS: CNAME `uu23.supd2.net` → `<tunnel-id>.cfargotunnel.com`, proxied.
- Cloudflare Access: policy **bypass** untuk `uu23.supd2.net`; gerbang akses
  dipindahkan ke Satria.
- Gerbang akses: `evaluasi-uu23-access.service` di **127.0.0.1:8106** (user unit).
- App publik: `evaluasi-uu23-public.service` di **127.0.0.1:8086**; `/akses`
  menangani nomor HP, registrasi WhatsApp, OTP, dan handoff.
- Unit aktif & enabled: `evaluasi-uu23-access`, `evaluasi-uu23-public`,
  `evaluasi-uu23-tunnel`; tunnel **healthy**.
- Terverifikasi uji nyata owner 2026-10-23: login OTP di `/akses` berhasil.
- Take-down otomatis: `evaluasi-uu23-takedown.timer` pada **2026-10-24 11:16 WIB**
  → `scripts/take_down_uu23.py` (lihat `docs/runbook-take-down.md`).

Rollback cepat:

```bash
# 1) kembalikan policy Access ke allow asepsafrudin@gmail.com (lihat backup)
# 2) matikan gerbang Satria:
#    set Environment=UU23_ACCESS_ENABLED=0 di unit publik, lalu:
systemctl --user daemon-reload
systemctl --user restart evaluasi-uu23-public.service
systemctl --user disable --now evaluasi-uu23-access.service
```

`deploy/cloudflared/config.yml.example` disimpan sebagai alternatif bila kelak
memakai config lokal, bukan token/remote config.

## 4. Log

Unit menulis ke journald; rotasi otomatis. Tidak ada berkas log aplikasi yang
perlu di-logrotate. Bila kelak ada log berkas di `logs/`, tambahkan konfigurasi
logrotate terpisah dan pasang dengan kebijakan retensi.

## 5. Uptime & alert

```bash
python3 scripts/uptime_check_uu23.py
python3 scripts/uptime_check_uu23.py --url http://127.0.0.1:8086/health
```

Pasang timer (tetap **disabled** sampai penerima alert D4/D5 ditetapkan):

```bash
cp deploy/systemd/evaluasi-uu23-uptime.{service,timer} ~/.config/systemd/user/
systemctl --user daemon-reload
# setelah penerima siap:
systemctl --user enable --now evaluasi-uu23-uptime.timer
systemctl --user list-timers | grep uu23
```

Alert WhatsApp memakai `scripts/mcp_alert.py`; isi `MCP_ALERT_PHONE` dan
`UU23_ALERT_CMD` pada unit uptime. Tanpa keduanya, pemeriksaan hanya menulis ke
journal (log-only).

## 6. Admin akses & retensi

Dokumentasi lengkap: `docs/admin-akses-satria.md`.

```bash
cd /home/aseps/MCP/workspace/satria-bot
PY=/home/aseps/MCP/.venv/bin/python
$PY scripts/satria_access_admin.py status
$PY scripts/satria_access_admin.py sessions
$PY scripts/satria_access_admin.py revoke <session_id>
$PY scripts/satria_access_admin.py unlock <phone>
$PY scripts/satria_access_admin.py add-user <phone> <nip>
$PY scripts/satria_access_admin.py purge --apply
```

Timer retensi: `evaluasi-uu23-access-maintenance.timer` — setiap hari **03:30 WIB**,
menjalankan `purge --apply` (flow >7 hari, sesi >30 hari, audit >90 hari, OTP
kedaluwarsa, state onboarding kedaluwarsa).
