---
namespace: DASHTU-SUPD-II
date: "2026-07-02"
type: experience
---

# LTM: Cloudflare Tunnel & Vite Dev Server Port Collision Resolution

## Context
Aplikasi React (Vite) untuk project `DASHTU-SUPD-II` dilaporkan tidak dapat diakses melalui domain publik dan meminta kredensial Basic Auth ketika diakses via localhost port `3000` dan Cloudflare Tunnel.

## Root Cause Analysis
1. **Port Collision:** Port `3000` di mesin host tidak digunakan oleh Vite, melainkan sudah dipakai oleh proses Node.js lain (`node dist/main` dengan PID 1806) yang memiliki sistem Basic Auth.
2. **Vite Fallback:** Karena port 3000 penuh, `npm run dev` untuk Vite secara otomatis bergeser dan berjalan di port `3002`.
3. **Cloudflare Tunnel Routing:** Cloudflare Tunnel pada awalnya diarahkan ke `http://localhost:3000`, sehingga secara keliru mengekspos aplikasi lain yang tidak relevan (yang meminta password).
4. **Vite Host Restriction:** Vite versi terbaru memblokir *request* dari host yang tidak dikenal (misalnya `.trycloudflare.com`) demi mencegah *DNS Rebinding attack*, menghasilkan *error* "Blocked request".
5. **Backend Inactive:** Server FastAPI (backend) belum berjalan di port `8001`, menyebabkan fungsionalitas login di frontend (Vite) gagal berkomunikasi dengan database.

## Resolution & Steps Taken
1. **Identifikasi Proses:** Menemukan bahwa Vite berjalan di `localhost:3002` setelah melihat log dari `npm run dev`.
2. **Setup Quick Tunnel:** Mematikan tunnel lama dan membuat Cloudflare Quick Tunnel baru (`cloudflared tunnel --url http://localhost:3002`) yang diarahkan dengan tepat ke frontend React.
3. **Vite Config Patch:** Mengubah `vite.config.ts` dengan menambahkan `allowedHosts: true` di bawah konfigurasi `server` untuk mengizinkan akses dari domain `*.trycloudflare.com`.
4. **Menyalakan Backend:** Menjalankan script `./start_api.sh` menggunakan `nohup` agar daemon FastAPI berjalan stabil di `localhost:8001`.
5. **Autentikasi Berhasil:** Setelah frontend dan backend terhubung via tunnel baru, login berhasil menggunakan akun seed (`admin@supd2.id` / `admin123`).

## Key Takeaway (Knowledge)
- Selalu periksa log inisialisasi Vite untuk memastikan di port berapa aplikasi benar-benar berjalan, karena Vite akan secara dinamis mencari port kosong jika port default-nya penuh.
- Ketika menggunakan proxy/tunnel eksternal seperti Cloudflare atau Ngrok, pastikan `allowedHosts` pada konfigurasi Vite (`vite.config.ts`) telah dikonfigurasi untuk menerima nama domain eksternal.
- Pastikan stack secara keseluruhan (Backend API) sudah aktif sebelum melakukan debugging kegagalan *login* pada sisi frontend.
