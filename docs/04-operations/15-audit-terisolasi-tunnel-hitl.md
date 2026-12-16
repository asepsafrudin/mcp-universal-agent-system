# SOP Audit Terisolasi: Penonaktifan Tunnel Sementara & Akun Uji RBAC (Wajib HITL)

> **Status:** Prosedur Operasional Standar | **Area:** `services/librechat`, `services/satria-mcp`, `apps/satria-bot`

## 1. Tujuan & Prinsip Keamanan

Prosedur ini mengatur cara mengisolasi layanan Satria AI dari akses publik (`https://satria.supd2.net`) saat audit atau verifikasi UI/fitur berlangsung, **tanpa mematikan RBAC maupun autentikasi**.

- **Tunnel boleh dimatikan sementara (dengan HITL):** menghentikan `satria-tunnel.service` memutus akses publik dan membatasi seluruh trafik ke antarmuka loopback (`127.0.0.1`).
- **RBAC DILARANG dinonaktifkan:** mematikan RBAC di `satria-mcp` (`:8107`) atau `apps/satria-bot` (`:8105`) membuka risiko akses data sensitif (`v_surat_masuk_puu`, `srikandi_korespondensi.db`) dan mutasi tanpa otorisasi peran. Audit wajib memakai **akun/token uji terisolasi** agar perilaku RBAC tetap terverifikasi secara nyata.
- **Kepatuhan `AGENTS.md`:** dilarang menjalankan `sudo` oleh agent, dilarang menyimpan/mencetak kredensial di log, dan dilarang menulis artefak audit ke luar `storage/`.

---

## 2. Gerbang Persetujuan HITL (Wajib Sebelum Eksekusi)

Operator/agent **wajib** mendapatkan konfirmasi eksplisit manusia sebelum menghentikan tunnel, dengan mencatat:

- [ ] **Alasan & cakupan audit** (mis. verifikasi tool `baca_halaman_web` di `/workspace/marketplace`).
- [ ] **Estimasi jendela waktu** (waktu mulai & batas maksimal selesai).
- [ ] **Penanggung jawab** (operator manusia yang menyetujui pemutusan akses publik sementara).
- [ ] **Akun uji terisolasi** yang dipakai (mis. akun/email uji non-produksi dengan peran terdefinisi: `free`, `pro`, atau `audit-readonly`).

---

## 3. Prosedur Pelaksanaan (4 Fase)

### Fase 1 — Snapshot Status Awal
Catat status seluruh layanan sebelum perubahan dilakukan:

```bash
systemctl --user is-active satria-mcp.service
curl -sS http://127.0.0.1:8107/health
docker ps --format 'table {{.Names}}\t{{.Status}}' --filter name=satria-librechat
```

### Fase 2 — Isolasi Jaringan (Nonaktifkan Tunnel Sementara)
Setelah persetujuan HITL diberikan, hentikan service Cloudflare Tunnel (oleh operator di terminal berwenang bila memakai unit sistem):

```bash
# Jalankan setelah konfirmasi HITL eksplisit:
# sudo systemctl stop satria-tunnel.service
# systemctl is-active satria-tunnel.service   # pastikan: inactive
```

Verifikasi layanan lokal tetap hanya mengikat `127.0.0.1` (`:3080` dan `:8107`) dan tidak terekspos ke jaringan eksternal.

### Fase 3 — Eksekusi Audit dengan Akun Uji Terisolasi (RBAC Aktif)
1. **Verifikasi API/MCP (`satria-mcp :8107`):**
   - Uji endpoint `/mcp/tools` dan `/mcp/call` memakai token & header akun uji (`X-User-Id`, `X-User-Email`) sesuai tier yang diaudit.
   - Pastikan tool Zona Merah tetap ditolak dan isolasi antar-pengguna berjalan normal.
2. **Verifikasi UI LibreChat (`http://127.0.0.1:3080/workspace/marketplace`):**
   - Login menggunakan akun uji di UI lokal (atau gunakan sesi uji yang sah), lalu jalankan inspeksi UI:
     ```bash
     PATH="$HOME/.cargo/bin:$PATH" cargo run -p ui-verifier -- \
       --url http://127.0.0.1:3080/workspace/marketplace \
       --allow-local \
       --expect "baca_halaman_web" \
       --chrome-path /home/aseps/.cache/ms-playwright/chromium-1208/chrome-linux64/chrome \
       --screenshot storage/reports/ui-verifier/audit-marketplace.png
     ```
   - Atau gunakan server MCP `browser-rs` (`--headless`) untuk mengecek elemen interaktif & hasil tangkapan layar.

### Fase 4 — Pemulihan (Rollback Wajib) & Penutupan
Setelah audit selesai dan dikonfirmasi operator:

1. **Cabut/nonaktifkan** token atau sesi akun uji sementara bila hanya dibuat untuk audit ini.
2. **Aktifkan kembali tunnel** dan pastikan layanan kembali melayani publik:
   ```bash
   # sudo systemctl start satria-tunnel.service
   # systemctl is-active satria-tunnel.service   # pastikan: active
   curl -sS http://127.0.0.1:8107/health
   ```
3. Simpan laporan/screenshot hasil audit hanya di `storage/reports/ui-verifier/` dan pastikan `git status` bersih dari perubahan konfigurasi sementara.

---

## 4. Larangan Keras
- **Dilarang** menonaktifkan `rbac.py`, `entitlement_store.py`, atau bypass autentikasi `/login` LibreChat.
- **Dilarang** memakai akun/data produksi pengguna lain untuk pengujian audit.
- **Dilarang** membiarkan `satria-tunnel.service` dalam keadaan mati setelah jendela audit berakhir tanpa catatan insiden/pemeliharaan.
