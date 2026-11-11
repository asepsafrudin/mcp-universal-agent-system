# Admin Akses Web Satria — Evaluasi UU 23/2014

**Status:** aktif & terverifikasi (uji nyata owner 2026-10-23)
**Terkait:** TASK-273, `docs/runbook-take-down.md`, `deploy/README.md`

---

## 1. Arsitektur

```
https://uu23.supd2.net/
  → Cloudflare Tunnel
  → evaluasi-uu23-public  (127.0.0.1:8086, mode public)
  → evaluasi-uu23-access  (127.0.0.1:8106, OTP/handoff/sesi)
  → config/legal_bot_whitelist.json + PostgreSQL member_profiles
```

- Cloudflare Access untuk `uu23.supd2.net` = **bypass**; gerbang ada di Satria.
- Port 8086 dan 8106 hanya loopback; tunnel yang mengekspos.
- Data akses: `storage/admin_data/satria_access.db`.
- State onboarding: `storage/admin_data/satria_onboarding/state.db`.
- Audit onboarding: `storage/admin_data/satria_onboarding/audit.jsonl`.

## 2. Alur pengguna

- **Pertama kali:** masukkan nomor WhatsApp → Satria membimbing
  `NIP#NAMA` via WhatsApp → handoff magic link/kode → sesi.
- **Berikutnya:** nomor WhatsApp → OTP → sesi.
- Nomor tanpa awalan `0` (mis. `8157…`) dinormalisasi ke `+628…`; bentuk
  `08…`, `62…`, dan `+62…` juga didukung.
- Sesi bersifat per perangkat/browser; laptop dan HP perlu OTP masing-masing.
- Pendaftar baru yang belum memakai halaman web tetap bisa diarahkan lewat
  tombol “Sudah registrasi? Coba masuk” setelah whitelist terisi.

## 3. Perintah admin

```bash
cd /home/aseps/MCP/workspace/satria-bot
PY=/home/aseps/MCP/.venv/bin/python

$PY scripts/satria_access_admin.py status
$PY scripts/satria_access_admin.py sessions --limit 50
$PY scripts/satria_access_admin.py revoke <session_id>
$PY scripts/satria_access_admin.py revoke-all
$PY scripts/satria_access_admin.py unlock <nomor>
$PY scripts/satria_access_admin.py delete-flow <flow_id>
$PY scripts/satria_access_admin.py add-user <nomor> <nip>
$PY scripts/satria_access_admin.py purge            # dry-run
$PY scripts/satria_access_admin.py purge --apply    # hapus kedaluwarsa
```

- `add-user` memverifikasi NIP ke `staff_details` dan memakai nama resmi;
  role yang diberikan `WEB_VIEWER`.
- `unlock` menghapus state onboarding yang terkunci dan flow LOCKED/EXPIRED.
- `revoke`/`revoke-all` mencabut sesi (cookie lama langsung ditolak).
- `purge` menghapus flow >7 hari, sesi >30 hari, OTP kedaluwarsa, audit >90 hari,
  dan state onboarding kedaluwarsa.

## 4. Monitoring

```bash
systemctl --user status evaluasi-uu23-access.service
systemctl --user status evaluasi-uu23-public.service
systemctl --user status evaluasi-uu23-tunnel.service
journalctl --user -u evaluasi-uu23-access.service -f
journalctl --user -u evaluasi-uu23-public.service -f
curl -s http://127.0.0.1:8106/health
curl -s http://127.0.0.1:8086/health
$PY scripts/satria_access_admin.py status
```

Batch harian: `evaluasi-uu23-access-maintenance.timer` (03:30 WIB) menjalankan
`purge --apply`.

## 5. Retensi

| Data | Retensi |
|---|---|
| OTP | 5 menit |
| Handoff | 10 menit |
| Registration flow | 24 jam; record 7 hari |
| Sesi | 8 jam; record 30 hari |
| Audit akses | 90 hari (masked) |
| State onboarding | 30 menit; lockout 24 jam |

## 6. Rollback

Backup: `storage/backups/task-273-fase4-20261023_135400/`
(termasuk policy Access sebelum bypass).

1. Kembalikan policy Cloudflare Access ke **allow** `asepsafrudin@gmail.com`.
2. Set `UU23_ACCESS_ENABLED=0` di unit publik; `daemon-reload`; restart publik.
3. `systemctl --user disable --now evaluasi-uu23-access.service`.

Drill 2026-10-23: allow → hostname **302** ke Cloudflare Access; bypass →
**303** ke `/akses`; flag `UU23_ACCESS_ENABLED=0` → `/` **200** tanpa cookie.

## 7. Catatan keamanan

- Secret akses ada di `config/env/.env.core` (mode 600); jangan dicetak ke log.
- `X-Access-Secret` menerima `ACCESS_SHARED_SECRET` atau
  `MCP_WEBHOOK_SECRET`/`WEBHOOK_SECRET`; rotasi ke secret khusus sebelum produksi
  jangka panjang.
- OTP dikirim via gateway WhatsApp 3001; jika gateway mati, login OTP gagal.
  Pantau `curl http://127.0.0.1:3001/health`.
- Jangan membuka 8086/8106 ke jaringan; hanya tunnel yang mengekspos hostname.
