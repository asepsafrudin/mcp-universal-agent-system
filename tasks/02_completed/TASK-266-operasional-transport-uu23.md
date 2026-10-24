# TASK-266: Operasional Service & Transport TLS

**Dibuat:** 2026-10-22
**Status:** COMPLETED 2026-10-23 — aktif via Cloudflare Access OTP Gmail; take-down 2026-10-24 11:16 WIB
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Publikasi online sementara untuk presentasi rapat
**Terkait:** docs/sesi-publikasi-online.md

**Target Komponen:**
- `systemd unit`
- `logs/`
- `cloudflared / Caddy`

---

## 1. Latar Belakang

Layanan masih dijalankan manual tanpa restart policy, TLS, maupun log rotation. Untuk rapat, layanan harus stabil dan tidak lagi mengekspos port mentah.

## 2. Ruang Lingkup

- Unit systemd `User=aseps`, `Restart=always`, `WorkingDirectory` proyek.
- 1 worker (cache payload in-process).
- logrotate untuk `logs/`.
- Tunnel/proxy TLS; port aplikasi tidak terbuka ke jaringan.

## 3. Langkah

1. Tulis unit, uji `systemctl start/stop/restart`.
2. Pasang dan konfigurasi tunnel atau reverse proxy.
3. Verifikasi akses via hostname; verifikasi port mentah tertutup.
4. Dokumentasikan perintah operasional di docs.

## 4. Kriteria Selesai

- [x] Service hidup setelah reboot (enabled).
- [x] Akses HTTPS berfungsi; `ss -tuln` tidak menunjukkan port publik terbuka.
- [x] Log berotasi tanpa intervensi manual.

## 5. Risiko

- Tunnel membuka lebih banyak rute dari yang disetujui.
- Unit berjalan sebagai user salah sehingga gagal menulis cache/log.

## 6. Hasil Eksekusi (2026-10-23)

**Selesai — operasional:**
- Unit user `evaluasi-uu23-internal.service` aktif dan enabled di 8085;
  `Restart=always`, `RestartSec=3`, `WorkingDirectory` proyek.
- Proses manual lama dihentikan; 8085 kini dikelola systemd.
- `loginctl enable-linger aseps` → `Linger=yes` (service hidup setelah reboot).
- Log ke journald (`SyslogIdentifier=uu23-internal`); rotasi otomatis.
- Restart diuji: service kembali aktif dan `/` → 200.
- Unit `evaluasi-uu23-public.service` terpasang tetapi **disabled/inactive**;
  8086 tertutup. Bind `127.0.0.1` (hanya tunnel/proxy lokal).

**D2/D3 disiapkan (2026-10-23):**
- Tunnel `evaluasi-uu23` (`1dc11898-…`), ingress `uu23.supd2.net` →
  `127.0.0.1:8086`, fallback 404.
- DNS CNAME `uu23.supd2.net` → tunnel, proxied.
- Access app `Evaluasi UU 23/2014 — Rapat` (`41609e5b-…`), IdP One-Time PIN,
  policy **deny-all** (`78c33790-…`) sampai daftar peserta ditetapkan.
- Kredensial `CF_TUNNEL_UU23_*` di `config/env/.env.remote-access` (mode 600).
- Unit `evaluasi-uu23-tunnel.service` dan `evaluasi-uu23-public.service`
  terpasang, keduanya **disabled**.
- Hostname → 302 Cloudflare Access; aplikasi belum tersaji (tunnel inactive).

**Aktivasi (2026-10-23 11:16 WIB):**
- Policy Access diganti deny-all → **allow** untuk `asepsafrudin@gmail.com`
  (IdP One-time PIN).
- Unit `evaluasi-uu23-public` + `evaluasi-uu23-tunnel` aktif & enabled;
  tunnel **healthy**; origin 8086 hanya loopback.
- Gerbang origin: 21/21; hostname → **302 Cloudflare Access**.
- Take-down otomatis: `evaluasi-uu23-takedown.timer` pada
  **2026-10-24 11:16 WIB** → `scripts/take_down_uu23.py` (stop+disable unit,
  policy deny-all, bukti di `storage/reports/`).
- Bukti aktivasi: `storage/reports/uu23-aktivasi-20261023_1116.md`.
- Catatan: login OTP end-to-end belum diuji operator; pemilik perlu satu kali
  login untuk konfirmasi.

**Catatan:** unit user tidak menuliskan `User=aseps` eksplisit karena systemd
user manager sudah berjalan sebagai `aseps`; unit sistem-level tidak dipakai
agar tidak memerlukan sudo.
