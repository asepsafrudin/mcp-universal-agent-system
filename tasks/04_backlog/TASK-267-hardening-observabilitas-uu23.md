# TASK-267: Hardening Header, Rate Limit & Observabilitas

**Dibuat:** 2026-10-22
**Status:** BACKLOG — header/rate/robots/uptime-check selesai; alert menunggu D4/D5 (diparkir 2026-12-21)
**Priority:** MEDIUM
**Assignee:** TBD
**Inisiatif:** Publikasi online sementara untuk presentasi rapat
**Terkait:** docs/sesi-publikasi-online.md

**Target Komponen:**
- `serve/serve_reports.py`
- `robots.txt`

---

## 1. Latar Belakang

Eksposur publik sementara tetap perlu pagar dasar: header keamanan, pembatasan laju API, dan pemantauan agar kegagalan saat rapat cepat diketahui.

## 2. Ruang Lingkup

- Header CSP, nosniff, Referrer-Policy, frame-ancestors.
- Rate limit `/api/usulan` (mis. 30 req/menit/IP).
- `robots.txt` disallow seluruh situs.
- Uptime check `/health` + alert WhatsApp.

## 3. Langkah

1. Tambahkan middleware header; uji dengan `curl -sI`.
2. Tambahkan pembatas laju sederhana (in-memory cukup untuk 1 worker).
3. Pasang pemeriksaan uptime dan kanal alert.
4. Catat nilai ambang dan penerima alert.

## 4. Kriteria Selesai

- [x] Header muncul di semua respons publik.
- [x] Permintaan berlebih mendapat 429.
- [ ] Notifikasi terkirim saat layanan dihentikan uji.

## 5. Risiko

- CSP terlalu ketat mematikan skrip halaman (JS inline).
- Rate limit mengganggu pemakaian normal saat presentasi.

## 6. Hasil Eksekusi (2026-10-23)

**Selesai:**
- Header pada semua respons: CSP, `X-Content-Type-Options: nosniff`,
  `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY` + `frame-ancestors`,
  `Permissions-Policy`, `X-Robots-Tag`. Header `server: uvicorn` dihapus
  (`--no-server-header`).
- `robots.txt` → `User-agent: * / Disallow: /`.
- Rate limit `/api/usulan`: **30 req / 60 detik / IP**, in-memory (1 worker);
  `Retry-After` disertakan pada 429. Di belakang tunnel set
  `UU23_TRUST_PROXY=1` agar memakai `CF-Connecting-IP`/`X-Forwarded-For`.
- `/health` tidak lagi memuat path absolut (publik: `{"status":"ok"}`;
  internal: seksi tanpa `path`).
- Uptime: `scripts/uptime_check_uu23.py`; unit+timer user terpasang
  (`evaluasi-uu23-uptime.timer`, **disabled**).

**Bukti uji:**
- Gerbang rute: **21 lolos, 0 gagal**.
- Rate limit: 35 permintaan → 29×200 + 6×429; 429 punya `Retry-After` dan
  header keamanan; halaman statis tetap 200.
- CSP di Chromium: landing 814 record, `fetch /api/usulan` 200, 135 baris;
  halaman statis 44 tautan sidebar; **0 console error**.
- Uptime: UP → exit 0; DOWN → exit 1 + hook alert terpicu (`echo` uji);
  `--dry-run` mencetak pesan alert.

**Belum:** pengiriman WhatsApp nyata menunggu penerima D4/D5. `mcp_alert.py`
tidak dijalankan karena `MCP_ALERT_PHONE` belum ditetapkan; timer sengaja
disabled sampai itu diputuskan.
