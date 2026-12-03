# 11 — Aktivasi Gateway WhatsApp Pasca-Blokir (T0–T3)

> **Status:** prosedur operasional wajib. Disusun 1 Desember 2026 pasca-insiden blokir
> 30 November 2026. Menutup butir **#11** dan menjadi prasyarat butir **#12** pada
> Gerbang Go/No-Go di `storage/reports/REKOMENDASI-IMPROVE-BAILEYS-20261201.md`.
>
> **Aturan mutlak:** dokumen ini **tidak boleh** dijalankan dengan `sudo`, tidak boleh
> melepas HOLD tanpa persetujuan pemilik, dan tidak boleh melompati tahap.

---

## 1. Tujuan

Memberi satu jalur aktivasi yang dapat diikuti orang lain — bukan hanya penulisnya —
untuk menyalakan kembali gateway WhatsApp (`whatsapp-bot-ai`) setelah diblokir,
dengan risiko yang terukur dan dapat dihentikan kapan saja.

## 2. Kewenangan (K-6)

| Peran | Boleh melakukan |
|---|---|
| **Pemilik risiko & akun** (Asep Safrudin) | Melepas HOLD, menyalakan gateway, menyetujui pembukaan `WA_BROADCAST_MODE` |
| **Operator harian** (pengurus yang ditunjuk) | **Memasang** HOLD, membekukan gateway, menghentikan tahap |
| **Penerima alarm** (pemilik + operator) | Menerima notifikasi gangguan |

**Prinsip: rem tangan boleh ditarik siapa saja; hanya pemilik yang boleh melepas.**

## 3. Prasyarat — jangan mulai bila ada yang ❌

| # | Syarat | Cara memeriksa |
|---|---|---|
| P1 | Keputusan tertulis K-1…K-7 ada & ditandatangani | `ls storage/reports/KEPUTUSAN-BAILEYS-K1-K7-20261201.md` |
| P2 | Tabel opt-out ada | `sqlite3 storage/ghs_keuangan.db "SELECT COUNT(*) FROM wa_optout"` (via python, lihat §4) |
| P3 | Choke point gateway aktif | `grep -c outbound_policy services/whatsapp-bot-ai/send_queue.js` |
| P4 | Tidak ada penanda blokir tersisa | `ls storage/state/wa_gateway_blocked.json` → **tidak ada** |
| P5 | Backup DB GHS terbaru ada | `ls -la workspace/ghs-keuangan/storage/*.bak_*` |
| P6 | Pemilik sudah memverifikasi akun sehat di HP | kirim 1 pesan manual dari HP |

## 4. Pre-flight (wajib, catat hasilnya)

```bash
cd /home/aseps/MCP

# a) Status HOLD & proses gateway
cat storage/state/wa_gateway_hold.json
systemctl is-active whatsapp-bot-ai
systemctl is-enabled whatsapp-bot-ai
PID=$(systemctl show -p MainPID --value whatsapp-bot-ai); echo "PID=$PID"
ps -o pid,stat,etime,cmd -p "$PID"          # 'T' = dibekukan (SIGSTOP)

# b) Penanda blokir (harus KOSONG)
ls -l storage/state/wa_gateway_blocked.json 2>/dev/null || echo "OK: tidak ada penanda"

# c) Antrean kuota gateway (ledger)
ls -l storage/state/wa_send_ledger.json 2>/dev/null || echo "OK: ledger kosong"

# d) Schema opt-out siap
.venv/bin/python - <<'PY'
import sqlite3
c = sqlite3.connect('file:workspace/ghs-keuangan/storage/ghs_keuangan.db?mode=ro', uri=True)
print('wa_optout:', c.execute("SELECT COUNT(*) FROM wa_optout").fetchone()[0], 'baris')
print('integrity :', c.execute('PRAGMA integrity_check').fetchone()[0])
PY

# e) Env efektif gateway yang relevan (nilai rahasia tidak dicetak)
PID=$(systemctl show -p MainPID --value whatsapp-bot-ai)
tr '\0' '\n' < /proc/$PID/environ | cut -d= -f1 | grep -E '^(WA_|RECONNECT_|WEBHOOK_|GHS_GROUP_JID)' | sort
```

**Berhenti** bila: `systemctl is-active` bukan `active`, ada penanda blokir, atau
`integrity_check` bukan `ok`.

## 5. Variabel lingkungan yang harus benar (K-2/K-3/K-5/K-4)

| Variabel | Nilai | Akibat bila salah |
|---|---|---|
| `WA_OUTBOUND_ENABLED` | `1` saat aktivasi (`0` saat HOLD) | `0` → semua kirim ditolak `OUTBOUND_SUPPRESSED` |
| `WA_SEND_MIN_INTERVAL_MS` | `12000` | Terlalu kecil → burst |
| `WA_SEND_WINDOW` | `07:00-21:00` | Salah format → jendela **nonaktif** (gagal-terbuka) |
| `WA_DAILY_CAP` | `10` | Kuota non-OTP per 24 jam |
| `WA_PER_RECIPIENT_DAILY_CAP` | `2` | Kuota per penerima |
| `WA_OTP_DAILY_CAP` | `5` | Kuota OTP |
| `RECONNECT_MAX_ATTEMPTS` | `5` | Batas percobaan saat 403/405/429 |
| `WA_BROADCAST_MODE` | `group` | `personal` = siaran per orang (risiko) |
| `GHS_GROUP_JID` | JID grup resmi | Salah → rekap tidak sampai |

Cek nilai efektif tanpa mencetak rahasia:

```bash
PID=$(systemctl show -p MainPID --value whatsapp-bot-ai)
tr '\0' '\n' < /proc/$PID/environ | grep -E '^(WA_SEND_MIN_INTERVAL_MS|WA_SEND_WINDOW|WA_DAILY_CAP|WA_PER_RECIPIENT_DAILY_CAP|WA_OTP_DAILY_CAP|RECONNECT_MAX_ATTEMPTS|WA_BROADCAST_MODE|WA_OUTBOUND_ENABLED)='
```

### 5.1 Di mana nilai itu tinggal

Unit `whatsapp-bot-ai` memuat beberapa `EnvironmentFile`, dan **berkas terakhir menimpa
yang sebelumnya**:

```
config/env/.env.core → .env.ai → .env.messaging → ... → .env.whatsapp-bot  ← MENIMPA
```

Sejak **1 Des 2026** nilai anti-blokir dipatok di **`config/env/.env.whatsapp-bot`**
(mode `600`, sengaja **tidak** dilacak git karena `.gitignore` baris `.env.*`):

```ini
WA_OUTBOUND_ENABLED=0        # ← UBAH KE 1 HANYA SAAT AKTIVASI (langkah T0)
WA_SEND_MIN_INTERVAL_MS=12000
WA_SEND_JITTER_MS=3000
WA_SEND_WINDOW=07:00-21:00
WA_SEND_TIMEZONE=Asia/Jakarta
WA_DAILY_CAP=10
WA_PER_RECIPIENT_DAILY_CAP=2
WA_OTP_DAILY_CAP=5
RECONNECT_MAX_ATTEMPTS=5
```

**Konsekuensi penting:** selama `WA_OUTBOUND_ENABLED=0`, gateway yang dinyalakan akan
menolak **semua** pengiriman (`OUTBOUND_SUPPRESSED`) — termasuk bila dinyalakan tanpa
sengaja. Ini disengaja (*fail-closed*): HOLD tetap berlaku meski unit dinyalakan.

> ⚠️ Khusus GHS (`:8088`): backend ini **belum** berjalan di bawah systemd dan tidak
> membaca `config/env/`. Nilainya diberikan saat proses dijalankan. Bila GHS di-restart,
> **verifikasi ulang** `WA_OUTBOUND_ENABLED` pada prosesnya sebelum melanjutkan T3.

---

## 6. Tahapan aktivasi

### T0 — Satu pesan ke nomor sendiri (15 menit)

1. Pemilik melepas HOLD (lihat §9) dan memastikan `WA_OUTBOUND_ENABLED=1`.
2. Kirim **satu** pesan ke nomor sendiri.
3. Amati hasil.

| Kriteria LULUS | Cara cek |
|---|---|
| Terkirim & diterima di HP | manual |
| `queue.successCount` bertambah 1 | `curl -s localhost:3001/health \| python3 -m json.tool` |
| `successCount=0`/`errorCount>0` tidak terjadi | idem |
| Tidak ada `403` di journal | `journalctl -u whatsapp-bot-ai --since "-15 min" \| grep -c "Connection Failure"` → `0` |

**Gagal satu kriteria → kembali ke HOLD.** Jangan "coba sekali lagi".

### T1 — Satu pesan ke grup internal (1 jam)

Kirim rekap uji ke **grup internal** (bukan grup warga). Gunakan jalur resmi:

```bash
WEBHOOK_SECRET=$(grep -h '^MCP_WEBHOOK_SECRET=' config/env/* 2>/dev/null | head -1 | cut -d= -f2-)
curl -s -X POST localhost:3001/webhook/whatsapp \
  -H "X-Webhook-Secret: $WEBHOOK_SECRET" -H 'Content-Type: application/json' \
  -d '{"user_id":"<JID_GRUP_INTERNAL>","response":"Uji T1 aktivasi gateway","message_type":"notification"}'
```
> Catatan: jangan mencetak `$WEBHOOK_SECRET` ke layar/log.

Kriteria LULUS: sama seperti T0, **plus** status di `whatsapp_logs` jujur
(`QUEUED`/`SENT`, bukan klaim terkirim tanpa bukti).

### T2 — Observasi pasif 24 jam (tanpa kirim)

| Kriteria LULUS | Cara cek |
|---|---|
| `wa_guard` level `ok` tiap 5 menit | `tail -50 logs/wa_guard.log` |
| Tidak ada `403` selama 24 jam | `journalctl -u whatsapp-bot-ai --since "-24 hours" \| grep -c "Connection Failure"` → `0` |
| Tidak muncul `BLOCKED_SUSPECTED` | `curl -s localhost:3001/health \| grep -o '"connectionState":"[A-Z_]*"'` |
| Tidak ada penanda blokir | `ls storage/state/wa_gateway_blocked.json` → tidak ada |

### T3 — Notifikasi warga bertahap (3 hari)

| Batas | Nilai |
|---|---|
| Pesan per hari | ≤ **5** |
| Pesan per penerima | ≤ **1** |
| Jalur | rekap grup (bukan per orang) |

Kriteria LULUS: 0× `403`, tidak ada keluhan/blokir dari penerima, dan
`queue.suppressedCount` tidak bertambah karena `DAILY_CAP` yang tidak wajar.

Setelah T3 lulus → kanal boleh dianggap beroperasi normal, dengan seluruh kontrol
tetap aktif.

---

## 7. Stop condition (hentikan & kembali ke HOLD)

| Pemicu | Tindakan |
|---|---|
| 1× `403 Connection Failure` | Catat, alarm, tahan tahap |
| 5× `403`/`405`/`429` | Sistem otomatis `BLOCKED_SUSPECTED`; **jangan** hapus penanda |
| `successCount=0` > 10 menit saat antrean > 0 | Pasang HOLD |
| Ditemukan kiriman ke nomor opt-out | Pasang HOLD + investigasi `audit_logs` |
| Penerima melaporkan/memblokir nomor bot | Pasang HOLD |

---

## 8. Rollback

```bash
# 1) Bekukan gateway (menghentikan reconnect & kirim)
PID=$(systemctl show -p MainPID --value whatsapp-bot-ai)
kill -STOP "$PID"

# 2) Tulis HOLD marker
cat > storage/state/wa_gateway_hold.json <<'JSON'
{"hold": true, "sejak": "<ISO-8601>", "alasan": "<alasan>", "dibuat_oleh": "<nama>"}
JSON

# 3) Matikan kill switch sisi GHS
#    (edit config/env sesuai kebijakan §2 security-hardening, lalu restart GHS)
#    WA_OUTBOUND_ENABLED=0
```

`wa_guard.py` (cron 5 menit) akan menjaga gateway tetap beku. **Jangan** melawannya.

Rollback data (bila perlu): `cp workspace/ghs-keuangan/storage/ghs_keuangan.db.bak_pre_migrasi023_20261201_125742 workspace/ghs-keuangan/storage/ghs_keuangan.db`

---

## 9. Melepas HOLD (hanya pemilik)

1. Pastikan akun WhatsApp bisa dipakai manual di HP (kirim 1 pesan).
2. Hapus `storage/state/wa_gateway_blocked.json` bila ada, dan pastikan
   `storage/state/wa_gateway_hold.json` diisi `{"hold": false}` atau dihapus.
3. Lanjutkan gateway: `kill -CONT <PID>` (bila hanya dibekukan) **atau**
   `kill -TERM <PID>` (systemd menyalakan ulang karena `Restart=always`).
4. Set `WA_OUTBOUND_ENABLED=1`, `daemon-reload` bila unit berubah, restart GHS.
5. Mulai dari **T0**.

---

## 10. Bukti serah terima (isi saat pelaksanaan)

| Tahap | Tanggal/jam | Pelaksana | Hasil | Bukti (tempel keluaran) |
|---|---|---|---|---|
| Pre-flight | | | | |
| T0 | | | | |
| T1 | | | | |
| T2 | | | | |
| T3 | | | | |

---

## 11. Verifikasi visual read-only (WhatsApp Web)

Alat: `scripts/ops/wa_web_verifier.py` (diuji lewat `make wa-web-check`). Alat ini
**tidak mengirim pesan** dan tidak mengubah pengaturan. Ia membuka `web.whatsapp.com`
dengan profil persisten di `storage/browser_profiles/wa-web/<browser>/`, menangkap layar,
dan — bila diminta — membuka panel Perangkat Tertaut.

```bash
# Berjendela (WSLg) + tangkapan panel perangkat tertaut
.venv/bin/python scripts/ops/wa_web_verifier.py --devices

# Tanpa jendela, cocok untuk bukti otomatis
.venv/bin/python scripts/ops/wa_web_verifier.py --headless --require-login --json

# Label perangkat berbeda dari gateway (Chrome/Ubuntu): pakai Firefox
.venv/bin/python scripts/ops/wa_web_verifier.py --browser firefox --devices
```

Keluaran: `storage/reports/wa-verifier/<stamp>-<browser>/` berisi `whatsapp-web.png`,
`perangkat-tertaut.png` (bila `--devices`), dan `verifikasi.json`.

> **Peringatan:** sesi verifier adalah **perangkat tertaut tersendiri**. Dengan Chromium,
> labelnya dapat sama dengan gateway (“Google Chrome (Ubuntu)”) sehingga sulit dibedakan
> di daftar perangkat — gunakan `--browser firefox` bila ingin label terpisah. Jangan
> memakai verifier untuk pengiriman; kanal kirim tetap gateway (`:3001`).

> **Batasan terukur (3 Des 2026):** pada varian UI WhatsApp Web yang aktif, entri
> “Perangkat tertaut” **tidak terekspos di DOM** (pencarian teks `tertaut`/`setelan`
> menghasilkan 0 kandidat, termasuk setelah panel “Anda” dibuka dan di-scroll). Karena itu
> `--devices` menyimpan tangkapan layar panel yang berhasil dibuka dan **mencatat
> `langkah_panel`** di `verifikasi.json`; daftar perangkat yang otoritatif tetap dibaca
> dari ponsel (WhatsApp → Perangkat tertaut). Verifier tetap berguna untuk: mendeteksi
> status sesi (`BUTUH_PINDAI`/`TERTAUT`/`BROWSER_TIDAK_DIDUKUNG`), memegang sesi audit
> persisten, dan menyimpan tangkapan layar bukti.
>
> **Catatan headless:** mode `--headless` mengirim User-Agent Chrome biasa karena WhatsApp
> menolak UA `HeadlessChrome`. Bila tetap ditolak, jalankan tanpa `--headless` (WSLg) atau
> `--browser firefox`.
>
> **Pembersihan sesi:** `--logout-self --confirm` me-logout sesi verifier ini saja.
> Aksi ini sengaja di luar daftar read-only dan hanya berjalan dengan `--confirm`.
> Hasilnya diverifikasi lewat status `BUTUH_PINDAI` (halaman QR kembali).

## 12. Unit systemd (pemulihan 3 Des 2026)

`whatsapp-bot-ai.service` **tidak terpasang** di `/etc/systemd/system` saat audit
3 Desember 2026, padahal §4 dan §9 mengandalkannya. Akibatnya gateway mati sejak
2 Des 16:55 tanpa auto-restart. Berkas kanoniknya **sudah ada di repo** sejak commit
`1457f98` (`infrastructure/systemd/whatsapp-bot-ai.service`, `User=aseps`,
`Restart=always`, `EnvironmentFile` berakhir di `.env.whatsapp-bot`); yang hilang hanya
salinan terpasangnya di sistem.

Pemasangan hanya oleh pemilik karena memerlukan `sudo` (agent dilarang):

```bash
sudo cp /home/aseps/MCP/infrastructure/systemd/whatsapp-bot-ai.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now whatsapp-bot-ai
systemctl is-active whatsapp-bot-ai && journalctl -u whatsapp-bot-ai -n 20 --no-pager
```

Setelah unit aktif, `wa_guard.py` dan `mcp_self_heal.py` (keduanya memakai `systemctl`
lingkup sistem) kembali dapat menemukan `MainPID` untuk membekukan atau menyalakan ulang.

## 13. Rujukan

- Keputusan & pernyataan risiko: `storage/reports/KEPUTUSAN-BAILEYS-K1-K7-20261201.md`
- Rekomendasi & gerbang: `storage/reports/REKOMENDASI-IMPROVE-BAILEYS-20261201.md`
- Kronologi insiden: `storage/reports/INSIDEN-wa-terblokir-20261130.md`
- Alat: `workspace/ghs-keuangan/scripts/ops/wa_guard.py`, `wa_recover.py`, `wa_daily_digest.py`
- Pengamanan secret: [`02-security-hardening.md`](./02-security-hardening.md)
- Layanan persisten: [`05-persistent-service.md`](./05-persistent-service.md)
- Playbook agen (lintas-agen): skill [`wa-gateway-operations`](../../.agents/skills/wa-gateway-operations/SKILL.md)

