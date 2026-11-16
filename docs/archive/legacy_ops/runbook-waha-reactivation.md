# Runbook Darurat: Re-aktivasi WAHA (WhatsApp API)

**Dokumen ini adalah prosedur darurat jika Baileys mengalami *ban* berulang, perubahan protokol WhatsApp besar (seperti `isLatest: false` parah), atau kerusakan sistem yang tidak dapat segera dipulihkan.**

WAHA dipertahankan sebagai *fallback* karena isolasi *browser-based* dan kestabilannya, meski memakan lebih banyak sumber daya.

## 1. Hentikan Layanan Baileys (WhatsApp Bot AI)
Sebelum mengaktifkan WAHA, pastikan Baileys dimatikan agar tidak terjadi konflik koneksi WhatsApp (Multi-Device conflict).

Bot berjalan di bawah **systemd** — JANGAN gunakan `pkill`/`kill` biasa: systemd akan
langsung membangkitkan prosesnya kembali dan bot ikut *reconnect* bersamaan dengan
WAHA (konflik 440). Gunakan:

```bash
sudo systemctl stop whatsapp-bot-ai
# Opsional, sampai masalah teratasi (mencegah start otomatis saat reboot):
# sudo systemctl disable whatsapp-bot-ai
```

Verifikasi proses benar-benar berhenti:
```bash
systemctl is-active whatsapp-bot-ai   # harus: inactive
```

## 2. Kembalikan Konfigurasi Environment (`.env.messaging`)
Buka file konfigurasi environment:
```bash
nano /home/aseps/MCP/config/env/.env.messaging
```
Cari bagian **WhatsApp Gateway (WAHA / Baileys)** dan hilangkan komentar (`#`) pada variabel WAHA berikut:
```env
WAHA_WEBHOOK_PORT=3001
WAHA_WEBHOOK_HOST=http://localhost:3001
WAHA_RECIPIENT=6287871393744
WAHA_BRIEFING_GROUP_JID=120363426109888899@g.us
WAHA_BRIEFING_CRON=0 8 * * 1-5
WAHA_USER_PHONE_NUMBER=625217973038
```

## 3. Jalankan Kembali Docker WAHA
Hidupkan kembali *container* WAHA yang sebelumnya dimatikan:
```bash
docker start waha
```
*(Opsional)* Jika ingin WAHA otomatis *start* saat sistem *reboot*:
```bash
docker update --restart=unless-stopped waha
```

## 4. Verifikasi Layanan WAHA
Pastikan WAHA berjalan normal dan Port 3000 sudah aktif.
```bash
docker ps | grep waha
ss -tlnp | grep 3000
```
Periksa log WAHA untuk memastikan tidak ada *error* saat inisialisasi:
```bash
docker logs -f waha
```

## 5. Hubungkan Ulang (Pairing) WAHA
Gunakan *script manager* WAHA untuk mengecek status dan melakukan *pairing* ulang (jika sesi sebelumnya kedaluwarsa):
```bash
# Cek status
python3 /home/aseps/MCP/scripts/waha_manager.py status

# Dapatkan QR Code (jika butuh login ulang)
python3 /home/aseps/MCP/scripts/waha_manager.py qr
```

Setelah berhasil terhubung dan memindai QR (atau *pairing code*), sistem *messaging* Anda akan kembali menggunakan WAHA.

## 6. Kembali ke Baileys (setelah masalah teratasi)
Saat Baileys sudah layak dipakai lagi, balikkan prosedur ini:
```bash
docker stop waha
docker update --restart=no waha
# Komentari kembali variabel WAHA_* di .env.messaging
sudo systemctl enable --now whatsapp-bot-ai
journalctl -u whatsapp-bot-ai -f   # pastikan "Bot terhubung ke WhatsApp!"
```
