# Sesi Publikasi Online Sementara — Rencana & Serah Terima

**Status:** RENCANA — belum ada implementasi
**Tanggal disusun:** 2026-10-22
**Tim penyusun aplikasi:** Substansi Perundang-Undangan, Sekretariat Direktorat
Jenderal Bina Pembangunan Daerah, Kementerian Dalam Negeri
**Prompt asal:** [prompt-sesi-publikasi-online.md](prompt-sesi-publikasi-online.md)
**Task terkait:** TASK-264 … TASK-269

---

## 1. Konteks

Kanal baca Evaluasi UU 23/2014 saat ini hanya dapat diakses dari dalam mesin
(`localhost:8085`). Untuk kebutuhan **presentasi dalam rapat**, kanal perlu
dapat dibuka secara online untuk waktu terbatas, kemudian **diturunkan kembali**
demi keamanan.

Karena itu sifat pekerjaan ini adalah **eksposur sementara (time-boxed)**,
bukan peluncuran layanan permanen. Setiap keputusan teknis harus mendukung
dua hal sekaligus: cukup andal saat rapat, dan cukup mudah dimatikan bersih
setelahnya.

## 2. Kondisi awal (terverifikasi 2026-10-22)

| Aspek | Keadaan |
|---|---|
| Proses | `uvicorn serve.serve_reports:app` manual, bind `0.0.0.0:8085` |
| Manajemen | tanpa unit systemd, tanpa restart policy, tanpa logrotate |
| Transport | HTTP polos, tanpa TLS, tanpa auth |
| Rute | `/`, `/internal`, `/dokumen/`, `/arsip/`, `/review/`, `/review/riwayat/`, `/api/usulan`, `/api/usulan/{id}`, `/health` |
| Guard | di seksi hanya `.html`; `sumber/*.pdf` & `/openapi.json` → 404 |
| Data | 814 record · 769 aktif · Lampiran 322 · lint kanonik **LOLOS** · HITL 1/44 |
| Konten statis | 23 MB (dokumen 7,7 MB · review 12 MB · arsip 3,4 MB) |
| Kinerja | payload dihitung per request ±0,1 s, cache berbasis mtime |
| Tunnel | `cloudflared` **belum terpasang**, tanpa konfigurasi |
| Tooling tersedia | `scripts/redact_html_dir.py`, `scripts/publish_public.py` |
| Versioning | `workspace/` dan `storage/` di-ignore `.gitignore` (keputusan pemilik) |

## 3. Keputusan yang menunggu (memblokir F1)

| # | Keputusan | Rekomendasi |
|---|---|---|
| D1 | Rute yang tayang | **Publik:** `/`, `/peta`, `/api/usulan*`, `/dokumen/`, `/arsip/`, `/health` minimal. **Internal:** `/internal`, `/review/`, `/review/riwayat/`. `/api/usulan*` wajib publik karena dipakai `/` untuk drill-down. |
| D2 | Kendali akses | **Cloudflare Access** di `uu23.supd2.net`; IdP One-time PIN; **allow `asepsafrudin@gmail.com`** (aktif) |
| D3 | Host/domain rapat | **Cloudflare Tunnel** `evaluasi-uu23` → `127.0.0.1:8086`; DNS `uu23.supd2.net` (CNAME proxied); aktif |
| D4 | Persetujuan eksposur | pejabat yang berwenang menyetujui tampilnya data saran/masukan |
| D5 | Batas waktu | **2026-10-29 11:16 WIB** (Kamis; diperpanjang 2026-10-23 dari 2026-10-24 demi uji multi-pengguna); take-down otomatis via `evaluasi-uu23-takedown.timer` |

> **Keputusan teknis 2026-10-23 (TASK-265):** opsi **A — dua proses, satu kode**.
> Internal `8085` (`UU23_SERVE_MODE=internal`), publik `8086`
> (`UU23_SERVE_MODE=public`). Port terdaftar di `config/port-registry.json` (v1.3).
> Gerbang rute: `scripts/verify_public_routes.py`.

> **Status 2026-10-23 (D2/D3):** **AKTIF 11:16 WIB**. Tunnel `evaluasi-uu23`
> (`1dc11898-…`) healthy; unit `evaluasi-uu23-public` + `-tunnel` aktif & enabled;
> policy Access **allow** `asepsafrudin@gmail.com` (OTP). Hostname → 302 Access;
> origin 8086 hanya loopback. Take-down otomatis **2026-10-29 11:16 WIB**.
> Kredensial di `config/env/.env.remote-access` (`CF_TUNNEL_UU23_*`, mode 600).

> **Status 2026-10-23 14:09 (Fase 4 TASK-273):** gerbang akses **aktif**.
> Cloudflare Access `uu23.supd2.net` = **bypass**; app publik 8086 +
> service akses Satria 8106 + tunnel **healthy**. Hostname `/` → 303 `/akses`;
> `/akses` 200; `/internal` & `/review/` 404; `/api/usulan` 401;
> take-down **2026-10-29 11:16 WIB**.

> **Verifikasi 2026-10-23:** uji nyata owner di `/akses` **berhasil**.
> Gerbang Satria + OTP WhatsApp aktif; Access bypass; hook onboarding
> orchestrator aktif.

## 4. Fase kerja

### F0 — Keputusan & izin (memblokir)
Jawab D1–D5. Tanpa ini, fase teknis tidak dimulai.

### F1 — Audit kesiapan publik
1. **Pindai PII** seluruh HTML yang akan tayang (bukan hanya PDF):
   NIP 18 digit, nomor telepon, email, nama penandatangan, alamat.
   Gunakan `scripts/redact_html_dir.py` + skrip pindai terpisah.
2. **Inventaris rute**: pastikan hanya rute D1 yang dapat diakses dari luar.
3. **Verifikasi guard**: `sumber/*.pdf`, `/openapi.json`, berkas non-HTML → 404.
4. **Periksa `/health`**: saat ini membocorkan path absolut; sembunyikan bila
   ikut diekspos.
5. **Cek tautan keluar**: pastikan tidak ada tautan ke berkas non-publik.

Keluaran: `storage/reports/audit-pra-publikasi.md` + daftar temuan berstatus.

### F2 — Pemisahan publik vs internal
Pilihan (pilih satu, catat alasannya):
- **A. Dua proses** — 8085 internal (tidak diekspos), port baru untuk publik.
  Lebih mudah diaudit dan dimatikan terpisah. *Direkomendasikan.*
- **B. Satu proses + allowlist rute** — lebih sederhana, tetapi satu konfigurasi
  menentukan batas keamanan publik/internal.

Daftarkan port baru di `config/port-registry.json` sebelum dipakai.

### F3 — Operasional
- Unit systemd `User=aseps`, `Restart=always`, `WorkingDirectory` proyek.
- 1 worker (cache payload bersifat in-process; multi-worker melipatgandakan
  biaya hitung).
- `logrotate` untuk `logs/`.

> **Status 2026-10-23 (TASK-266):** unit user `evaluasi-uu23-internal` aktif dan
> enabled di 8085, `Linger=yes`, log via journald (rotasi otomatis). Unit
> `evaluasi-uu23-public` terpasang tetapi disabled/inactive.

### F4 — Transport
- Cloudflare Tunnel (pasang `cloudflared`) atau reverse proxy Caddy + TLS.
- Port aplikasi **tidak** lagi terbuka ke jaringan setelah tunnel aktif.

> **Status 2026-10-23:** **AKTIF** — `https://uu23.supd2.net/` via Cloudflare
> Tunnel + Access OTP Gmail; origin 8086 loopback; take-down 2026-10-29 11:16 WIB.

### F5 — Hardening minimum
- Header: `Content-Security-Policy`, `X-Content-Type-Options: nosniff`,
  `Referrer-Policy`, `X-Frame-Options`/`frame-ancestors`.
- Rate limit `/api/usulan` (mis. 30 req/menit/IP).
- `robots.txt` disallow seluruh situs (eksposur sementara, bukan untuk diindeks).
- Kompresi respons; cache-control untuk HTML statis.

> **Status 2026-10-23 (TASK-267):** CSP/nosniff/Referrer-Policy/frame-ancestors,
> rate limit 30/60 detik pada `/api/usulan`, `robots.txt` disallow, dan `/health`
> tanpa path absolut. Diuji di Chromium tanpa error CSP.

### F6 — Observabilitas
- Uptime check `/health` berkala.
- Alert ke WhatsApp (gateway proyek sudah tersedia) bila layanan mati.
- Pantau memori proses: payload ±10 MB JSON per rebuild.

> **Status 2026-10-23 (TASK-267):** `scripts/uptime_check_uu23.py` dan timer user
> terpasang tetapi **disabled**; alert WhatsApp menunggu penerima D4/D5.

### F7 — Uji pra-rilis
- Smoke test seluruh rute yang disetujui + rute yang harus 404.
- Uji traversal (`..`, `%2e%2e`) dan akses langsung `sumber/`.
- Pindai PII ulang setelah konfigurasi final.
- Uji beban ringan (beberapa klien bersamaan).
- **Drill take-down** minimal sekali.

### F8 — Rilis & pengawasan
- Aktifkan hostname staging berakses terbatas → berikan ke audiens rapat.
- Sertakan catatan kecil di halaman: data sementara, sumber, dan kontak.
- Pantau log selama sesi rapat.

## 5. Runbook take-down (wajib)

Dijalankan segera setelah rapat, dalam urutan:

1. Hentikan tunnel/proxy publik (cabut hostname).
2. Hentikan service publik: `systemctl stop <unit-publik>`.
3. Pastikan port publik tidak lagi mendengarkan: `ss -tuln | grep <port>`.
4. Hapus/rotasi kredensial akses (token/basic auth) bila dipakai.
5. Arsipkan log sesi publik ke `storage/reports/`.
6. Catat waktu take-down + bukti (keluaran `ss`, status unit) di
   `storage/reports/` sebagai bukti pelaksanaan.
7. Verifikasi dari luar: hostname harus gagal resolve/koneksi.

Eksposur dianggap selesai hanya bila langkah 7 terbukti.

## 6. Dokumentasi resmi yang belum ada

Tiga dokumen ini belum disusun dan justru paling sering diminta saat audit
maupun pengajuan dukungan:

| Dokumen | Isi minimum |
|---|---|
| **Spesifikasi sistem** | tujuan, aktor, rute, model data, batasan, dependensi |
| **Alur kerja** | pipeline data (stage → manifest → dashboard → payload), peran manusia (HITL), gerbang mutu |
| **Kesiapan audit forensik** | lineage data, hash & manifest, jejak perubahan (skrip `apply_*` + backup), atestasi, prosedur rollback, log |

Bahan mentahnya sudah ada dan dapat didokumentasikan ulang:
`inputs/SOURCES.json` (sha256 per berkas), `manifests/dokumen_sumber.json`,
`storage/reports/dashboard_status.json` (master_sha256), atestasi HITL,
serta 7 skrip `scripts/apply_*.py` yang masing-masing menyimpan backup.

## 7. Bahan pendanaan — catatan sikap

Usulan pemilik proyek untuk menyisipkan promosi model agentik perlu
dipertimbangkan hati-hati. Pendapat teknis saya:

- **Yang kuat untuk diajukan** bukan merek modelnya, melainkan **pola kerjanya**:
  pipeline yang reproducible, gerbang mutu berlapis, verifikasi manusia (HITL),
  jejak perubahan yang dapat ditelusuri, dan aplikasi baca yang dibangun di atas
  data yang sudah dibersihkan. Ini terbukti secara angka dan dapat diaudit.
- **Yang perlu dihindari**: menjadikan produk Kemendagri sebagai kanal promosi
  alat/merek tertentu. Untuk dokumen pemerintah, atribusi merek memunculkan
  pertanyaan pengadaan dan netralitas, dan menggeser cerita dari nilai publik
  ke perkakas.
- **Rekomendasi**: sebut metodenya secara vendor-neutral —
  *"pengembangan berbantuan agen dengan verifikasi manusia"* — dan letakkan
  rincian perkakas di lampiran teknis. Kekuatan proposal ada pada luaran,
  keberlanjutan, dan tata kelola, bukan pada nama model.

Draf narasi pendanaan disiapkan terpisah di TASK-269, tidak di dalam produk.

## 8. Risiko

| Risiko | Dampak | Mitigasi |
|---|---|---|
| PII lolos di HTML | tinggi | F1 wajib; eksposur dibatasi ke `/`, `/dokumen/`, `/arsip/` |
| Rute internal ikut terbuka | tinggi | F2 dua proses; uji 404 eksplisit |
| Lupa take-down | tinggi | Runbook + bukti langkah 7 + pengingat waktu |
| Payload rebuild per request | sedang | 1 worker; cache mtime sudah ada |
| 23 MB statis via tunnel | sedang | uji latensi; batasi audiens |
| Kode tak terversikan git | sedang | andalkan `storage/backups/`; catat hash rilis |
| Perubahan data tak sengaja | tinggi | larangan mengubah dataset selama sesi publikasi |

## 9. Verifikasi yang harus ada di laporan akhir

```
curl -sI https://<host>/ | head            # header keamanan
curl -s -o /dev/null -w '%{http_code}\n' https://<host>/internal   # harus 404/403
curl -s -o /dev/null -w '%{http_code}\n' https://<host>/review/    # harus 404/403
curl -s -o /dev/null -w '%{http_code}\n' https://<host>/review/sumber/x.pdf  # 404
ss -tuln | grep <port-publik>              # setelah take-down: kosong
```
