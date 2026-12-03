---
name: wa-gateway-operations
description: Operasional gateway WhatsApp Baileys (port 3001) di workspace ini — diagnosis "gateway hidup tapi tuli", penautan ulang QR setelah logout/unlink, membedakan perangkat tertaut "(Ubuntu)" milik gateway vs "(Linux)" milik browser verifier, arsip auth_info, verifikasi wa_guard, dan batas pengiriman. Pakai saat pengguna bertanya "cek status WhatsApp/gateway", "perangkat tertaut", "re-link/penautan ulang WhatsApp", "gateway tidak merespons", atau setelah blokir/unlink akun.
argument-hint: "[status|relink|verifier|unit]"
---

# Operasional Gateway WhatsApp (Baileys)

Playbook untuk menjaga kanal WhatsApp tetap sehat dan **tidak salah memutus perangkat**.
Bukti insiden 3 Desember 2026: [`references/insiden-20261203.md`](references/insiden-20261203.md).

## 1. Kapan dipakai

- Pengguna bertanya status gateway/WhatsApp, atau gateway tidak merespons.
- Ada perangkat tertaut yang mencurigakan dan perlu diidentifikasi.
- Sesi perlu ditautkan ulang setelah logout/unlink/blokir.
- Perlu bukti visual/daftar perangkat (audit) tanpa mengganggu kanal kirim.

**Bukan** untuk: menyusun laporan rapat (pakai `laporan-rapat-harness`), atau mengirim
pesan massal ke warga (pakai alur kampanye + runbook T0–T3).

## 2. Peta komponen (hafalkan)

| Komponen | Nilai |
|---|---|
| Gateway | `services/whatsapp-bot-ai` (Node + Baileys), unit `whatsapp-bot-ai.service` (`User=aseps`) |
| Port | **3001** (`WEBHOOK_PORT`), bind `127.0.0.1` (default aman) |
| Health | `curl -s http://127.0.0.1:3001/health` |
| Identitas perangkat | `Browsers.ubuntu('Chrome')` → tampil **“Google Chrome (Ubuntu)”** |
| Kredensial sesi | `services/whatsapp-bot-ai/auth_info/creds.json` (+ `device-list-*.json`) |
| Env efektif | `config/env/.env.core` → `.env.ai` → `.env.messaging` → `-.env.*` → **`.env.whatsapp-bot` (menimpa)** |
| Guard | `logs/wa_guard.log` (cron 5 menit) |
| Verifier | `scripts/ops/wa_web_verifier.py` (read-only) |

## 3. Invarian (jangan dilanggar)

1. Jangan pernah `sudo`. Pemasangan unit dilakukan **pemilik**; agent hanya menyiapkan
   berkas dan perintahnya.
2. Jangan `kill -9` port **8001** (itu `mcp-unified-gateway`) atau port **3005**
   (kini `korespondensi-frontend`).
3. Jangan memakai `scripts/start-whatsapp-bot.sh` — sudah dinonaktifkan (exit 1).
4. Jangan memakai `pair_code.js`/`web_qr_server.js` untuk penautan: nama perangkat jadi
   “Desktop (macOS)” dan `web_qr_server` bentrok di port 3005.
5. Jangan menganggap `:3001` tidak listen sebagai “server mati” tanpa memeriksa unit:
   kegagalan `app.listen` dulu menyisakan proses “hidup tapi tuli”.
6. Jangan menyentuh `auth_info` tanpa arsip + manifest (pindah, bukan hapus).
7. Jangan mengirim pesan atas inisiatif sendiri; pengiriman butuh persetujuan eksplisit.

## 4. Diagnosis cepat

```bash
systemctl is-active whatsapp-bot-ai; systemctl is-enabled whatsapp-bot-ai
systemctl show -p MainPID --value whatsapp-bot-ai
ss -ltnp | grep ':3001'                    # pemilik port harus = MainPID
curl -s http://127.0.0.1:3001/health | python3 -m json.tool
tail -3 logs/wa_guard.log
```

| Gejala | Sebab lazim | Tindakan |
|---|---|---|
| `active` tapi `/health` kosong & port tanpa pemilik | `EADDRINUSE` saat start (dua instance) | kirim `SIGTERM` ke MainPID → `Restart=always` menyalakan ulang; pastikan hanya satu proses |
| `connectionState: QR_READY` | sesi belum tertaut | lihat §5 |
| `CONNECTED` tapi `ready:false` | inisialisasi | tunggu 10–30 dtk, cek ulang |
| `wa_guard` `level=critical` | gateway mati / health mati | nyalakan unit, tunggu tick berikutnya |
| `403` bertambah | indikasi pembatasan WhatsApp | pasang HOLD, jangan spam (runbook §7) |
| Perangkat “(Linux)” muncul | sesi verifier Chromium | logout entri itu, bukan gateway |

## 5. Penautan ulang (aman & dapat diaudit)

```bash
cd /home/aseps/MCP

# 1) Arsipkan sesi lama (pindah, manifest + checksum) — pakai pola di references/
#    Tujuan: storage/archive/wa_auth/unlinked-<stamp>/auth_info
# 2) Pastikan hanya satu gateway berjalan
sudo systemctl restart whatsapp-bot-ai     # dilakukan pemilik
# atau, tanpa sudo: kill -TERM <MainPID>  (Restart=always menyalakan ulang)

# 3) Tunggu QR_READY
curl -s http://127.0.0.1:3001/health | python3 -m json.tool | grep connectionState

# 4) Ambil QR sebagai PNG (secret dibaca dari env, JANGAN dicetak)
.venv/bin/python - <<'PY'
import base64, json, os, time, urllib.request
from pathlib import Path
sec = next((l.split('=', 1)[1].strip() for l in Path('config/env/.env.core').read_text().splitlines()
            if l.startswith('WEBHOOK_SECRET=')), '')
req = urllib.request.Request('http://127.0.0.1:3001/api/qr-raw',
                             headers={'X-Webhook-Secret': sec} if sec else {})
url = json.loads(urllib.request.urlopen(req, timeout=10).read()).get('qrDataUrl', '')
out = Path('storage/reports/wa-qr') / f"qr-{time.strftime('%Y%m%d-%H%M%S')}.png"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_bytes(base64.b64decode(url.split(',', 1)[1])); os.chmod(out, 0o600)
print(out)
PY
```

Pemilik memindai dari ponsel **nomor bot** (bukan nomor admin): WhatsApp → Perangkat
tertaut → Tautkan perangkat. QR berotasi ±20 detik; buat ulang bila kedaluwarsa.

Verifikasi setelah pindai:

```bash
curl -s http://127.0.0.1:3001/health | python3 -m json.tool | grep -E 'connectionState|ready'
ls -l --time-style=+%H:%M:%S services/whatsapp-bot-ai/auth_info/creds.json
tail -3 logs/wa_guard.log        # tunggu tick ≤5 menit → level=ok
```

## 6. Verifier read-only (audit tanpa mengganggu kanal)

```bash
.venv/bin/python scripts/ops/wa_web_verifier.py --devices        # WSLg, tangkap panel
.venv/bin/python scripts/ops/wa_web_verifier.py --headless --json
.venv/bin/python scripts/ops/wa_web_verifier.py --logout-self --confirm   # bersihkan sesi verifier
```

- Status: `BUTUH_PINDAI` / `TERTAUT` / `BROWSER_TIDAK_DIDUKUNG` / `TIDAK_DIKENALI`.
- Artefak: `storage/reports/wa-verifier/<stamp>-<browser>/`.
- Sesi verifier adalah **perangkat tertaut tersendiri** dan berlabel “(Linux)”
  (browser asli WSL) — beda dari gateway “(Ubuntu)”.
- Panel “Perangkat tertaut” tidak terekspos di DOM varian UI ini; daftar otoritatif
  dibaca dari ponsel.
- `--headless` memakai UA Chrome karena WhatsApp menolak `HeadlessChrome`.

## 7. Bukti selesai (wajib dilaporkan)

- [ ] `systemctl is-active` = `active`, `is-enabled` = `enabled`, MainPID = pemilik `:3001`.
- [ ] `/health` → `CONNECTED`, `ready:true`.
- [ ] `creds.json` baru + `me.id` device baru; sesi lama terarsip dengan manifest.
- [ ] `wa_guard` `level=ok`, `403/15menit=0` pada tick terakhir.
- [ ] Uji kirim T0 hanya bila disetujui: 1 pesan ke nomor sendiri, `successCount` +1,
      `errorCount` 0.
- [ ] Transparan bila ada langkah yang tidak diverifikasi (mis. kirim nyata belum diuji).

## 8. Rujukan

- Runbook aktivasi & stop condition: `docs/04-operations/11-aktivasi-gateway-whatsapp-post-blokir.md`
- Keputusan risiko: `storage/reports/KEPUTUSAN-BAILEYS-K1-K7-20261201.md`
- Audit perangkat tertaut: `storage/reports/audit-perangkat-tertaut-wa-20261203.md`
- Unit: `infrastructure/systemd/whatsapp-bot-ai.service`
- Port: `config/port-registry.json`
