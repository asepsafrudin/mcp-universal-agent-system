# TASK-273: Akses Web Berbasis Nomor HP + OTP Satria (Registrasi NIP/Nama)

**Dibuat:** 2026-10-23
**Status:** COMPLETED 2026-10-23 — uji nyata owner berhasil; gerbang Satria aktif
**Priority:** HIGH
**Assignee:** TBD
**Inisiatif:** Publikasi online sementara + fondasi identitas Satria
**Terkait:** TASK-265, TASK-266, TASK-267, TASK-270, `docs/sesi-publikasi-online.md`

**Target Komponen:**
- `core/mcp-unified/integrations/whatsapp/whitelist_guard.py`
- `core/mcp-unified/integrations/whatsapp/onboarding_manager.py`
- `services/ai-orchestrator/main.py`
- `workspace/satria-bot/src/routers/access.py` (baru)
- `workspace/satria-bot/src/access/` (baru)
- `workspace/evaluasi-uu23-2014/serve/serve_reports.py`
- `workspace/evaluasi-uu23-2014/design/akses.html` (baru)
- `storage/admin_data/satria_access.db` (baru)

---

## 1. Latar Belakang

Cloudflare Access saat ini memakai IdP `cloudflare` (IAM) dan membatasi ke anggota
akun Cloudflare; login Google/Gmail owner gagal bila bukan member. Satria sudah
memiliki **whitelist** (`config/legal_bot_whitelist.json`) dan **onboarding NIP**
(`onboarding_manager`) yang terhubung ke `public.staff_details`.

Kita akan memindahkan gerbang akses web ke Satria:
- kunjungan pertama: nomor HP → Satria membimbing registrasi via WhatsApp
  (NIP + nama) → handoff → sesi web;
- kunjungan berikutnya: nomor HP → OTP WhatsApp → sesi;
- data login menjadi basis layanan Satria berikutnya.

## 2. Keputusan yang Sudah Disepakati

1. Login memakai **nomor HP**, bukan NIP.
2. Registrasi pertama dipandu **Satria via WhatsApp**: NIP + nama (diketik).
3. Unit kerja/tim **tidak** dijadikan faktor autentikasi (sering mutasi).
4. Registrasi selesai harus menghasilkan **handoff ke WhatsApp** (magic link atau
   kode) sebelum sesi web dibuka — mencegah session hijack.
5. Role hasil registrasi web dibatasi **`WEB_VIEWER`**.
6. Cloudflare Access untuk `uu23.supd2.net` akan di-bypass/dilepas; Cloudflare
   Tunnel tetap dipakai untuk TLS.
7. Tidak ada perubahan dataset UU 23.
8. Handoff registrasi memakai **magic link** (utama), dengan **kode 6 digit**
   sebagai fallback untuk desktop yang tidak membuka link di browser yang sama.

## 3. Non-Tujuan

- Tidak membuat Cloudflare Access OIDC IdP.
- Tidak mengubah master `sarmak_master_atomik` atau `strict-presentasi`.
- Tidak membuka akses publik tanpa persetujuan D4/D5.
- Tidak memakai unit/tim sebagai syarat verifikasi.

## 4. Alur

### 4.1 Kunjungan pertama (registrasi)

```
web /akses → masukkan nomor HP
  → POST /api/access/start
  → Satria: nomor belum terdaftar → registration_flow (PENDING)
  → Satria kirim WhatsApp: "Balas NIP#NAMA LENGKAP"
  → web: "Cek WhatsApp Anda" + polling status
  → user balas NIP#NAMA
  → Satria verifikasi NIP (staff_details) + nama (ketat)
  → save_whitelist_user(role=WEB_VIEWER)
  → flow = REGISTERED
  → Satria kirim magic link (utama) ke WhatsApp:
     https://uu23.supd2.net/akses?handoff=<token>
  → user klik link → web menukar token sekali pakai → sesi
  → fallback desktop: kode 6 digit dimasukkan di halaman yang sama
  → sesi web dibuat → / terbuka
```

Catatan UX: magic link membuat sesi di **perangkat yang membuka link**. Jika user
memasukkan nomor di desktop tetapi membuka WhatsApp di ponsel, sesi terbentuk di
ponsel. Untuk desktop, gunakan kode 6 digit (fallback) atau login ulang dengan
nomor + OTP setelah whitelist aktif.

### 4.2 Kunjungan berikutnya (login)

```
web /akses → masukkan nomor HP
  → POST /api/access/otp/request
  → Satria cek whitelist → kirim OTP WhatsApp
  → user masukkan OTP
  → POST /api/access/otp/verify
  → sesi web dibuat → / terbuka
```

## 5. Skema Data (SQLite `storage/admin_data/satria_access.db`)

```sql
registration_flows(
  flow_id TEXT PRIMARY KEY,
  phone TEXT NOT NULL,
  status TEXT NOT NULL,          -- PENDING|REGISTERED|COMPLETED|EXPIRED|LOCKED
  handoff_hash TEXT,
  handoff_expires_at TEXT,
  attempts INTEGER DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
)

access_sessions(
  session_id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL,
  phone TEXT NOT NULL,
  role TEXT NOT NULL,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  revoked_at TEXT,
  last_seen TEXT
)

otp_codes(
  phone TEXT PRIMARY KEY,
  code_hash TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  attempts INTEGER DEFAULT 0,
  used_at TEXT,
  created_at TEXT NOT NULL
)
```

Audit: `storage/admin_data/satria_access/audit.jsonl` — nomor ter-mask, NIP
ter-mask, aksi, hasil, waktu. Jangan mencatat OTP mentah.

## 6. Endpoint Satria (`satria-bot/src/routers/access.py`)

- `POST /api/v1/access/start` `{phone}` → `{flow_id, mode}` (`register|login`);
  respons generik, rate-limited.
- `GET  /api/v1/access/flow/{flow_id}` → status (`PENDING|REGISTERED|...`).
- `POST /api/v1/access/flow/{flow_id}/complete` `{code}` → set sesi.
- `POST /api/v1/access/otp/request` `{phone}` → kirim OTP.
- `POST /api/v1/access/otp/verify` `{phone, code}` → set sesi.
- `GET  /api/v1/access/session` → profil minimal.
- `POST /api/v1/access/logout` → cabut sesi.

Semua endpoint memakai header shared secret (`X-Access-Secret`) dari app; Satria
tetap bind `127.0.0.1`.

## 7. Aturan Keamanan

| Aturan | Nilai |
|---|---|
| Anti-enumerasi | Respons selalu generik; tidak mengungkap nomor/NIP terdaftar |
| OTP | 6 digit, 5 menit, maks 5 percobaan, one-time, disimpan sebagai hash |
| Rate limit OTP | 3 permintaan/15 menit per nomor; 10/jam per IP |
| Rate limit registrasi | 3 percobaan NIP + 5 percobaan nama per nomor/24 jam |
| Lockout | 24 jam setelah batas terlampaui |
| Nama | Wajib diketik; minimal 2 token cocok (≥3 huruf) atau rasio ≥0,8; gelar dibuang |
| NIP | 18 digit, dicocokkan ke `staff_details` |
| Handoff | **Magic link** one-time, 10 menit, terikat `flow_id` + nomor; kode 6 digit fallback. Token ditukar ke sesi lalu URL dibersihkan (redirect ke `/`, tanpa referrer) |
| Sesi | HMAC-signed cookie, `HttpOnly`, `Secure`, `SameSite=Lax`, 8 jam, dapat dicabut |
| Role | Hanya `WEB_VIEWER`; role tinggi butuh approval admin |
| PII | Masking di log; retensi terbatas; notis privasi di `/akses` |
| Fallback | Bila Baileys/WA mati: token darurat owner atau Cloudflare service token |

## 8. Fase Implementasi

### Fase 0 — Desain & skema (SELESAI 2026-10-23)
- [x] Skema SQLite, kontrak endpoint, feature flag `SATRIA_ACCESS_V2=1`.
- [x] Notis privasi, retensi, aturan approval admin.
- Dokumen: `workspace/satria-bot/docs/08-desain-akses-web-otp.md`.
- Gate: desain disetujui; belum ada perubahan produksi.

### Fase 1 — Satria access API (SELESAI 2026-10-23)
- [x] `src/access/{config,security,store,whitelist,notifier,service}.py`.
- [x] `src/routers/access.py` + shared-secret `X-Access-Secret`.
- [x] Helper `get_whitelist_user_by_nip()` + role `WEB_VIEWER` di
  `whitelist_guard.py`.
- [x] Feature flag `SATRIA_ACCESS_V2` (default 0; 0 route vs 7 route).
- [x] 12 unit/HTTP test: registrasi, handoff, OTP, replay, rate limit, expiry,
  sesi, logout, lockout.
- Gate: `pytest scripts/test_access_service.py` → 12 passed; `ruff` bersih.

### Fase 2 — Onboarding WhatsApp terpandu (SELESAI 2026-10-23)
- [x] State machine `AWAIT_NIP → AWAIT_NAME → LOCKED` di `onboarding_manager.py`
  (`AWAIT_CODE` tidak dipakai; kode handoff dimasukkan di web).
- [x] `check_name_similarity_strict()`: minimal 2 token atau rasio ≥0,8.
- [x] Hook di `services/ai-orchestrator/main.py` (flag `SATRIA_ACCESS_V2`).
- [x] Endpoint internal Satria `POST /api/v1/access/register/complete`.
- [x] `save_whitelist_user(..., role="WEB_VIEWER")` + fallback bila Satria down.
- [x] Audit JSONL, rate limit NIP 3 / nama 5, lockout 24 jam.
- Gate: 6 test onboarding + 14 test Satria; ruff bersih; flag off tidak
  mengubah produksi.

### Fase 3 — Integrasi web (SELESAI 2026-10-23)
- [x] `design/akses.html` + route `/akses`.
- [x] Middleware `_akses_gate` (public mode): `/`, `/peta`, `/dokumen/`, `/arsip/`,
  `/api/usulan*` wajib sesi; `/internal` & `/review/` tetap 404.
- [x] Proxy `/api/akses/*` ke Satria + cookie `uu23_access` (HttpOnly, 8 jam).
- [x] Handoff magic link (`?flow=...&handoff=...`) + kode 6 digit.
- [x] `verify_public_routes.py --cookie`.
- Gate: 21/21 rute dengan cookie; UI login OTP, magic link, dan kode registrasi
  lolos di Chromium; 0 console error.

### Fase 4 — Cloudflare (SELESAI 2026-10-23)
- [x] Access policy `uu23.supd2.net` → **bypass** (tunnel tetap).
- [x] Service akses terpisah `evaluasi-uu23-access` di 8106 (user unit).
- [x] Unit publik restart dengan kode Fase 3 + `UU23_ACCESS_URL=8106`.
- [x] Hostname: `/` 303 `/akses`, `/akses` 200, `/internal` & `/review/` 404,
  `/api/usulan` 401, `/health` 200.
- [x] Nomor owner dikenali `mode=login`.
- Catatan: login OTP end-to-end menunggu konfirmasi owner; hook onboarding Fase 2
  baru aktif setelah `mcp-ai-orchestrator` (system-level) di-restart.

### Fase 5 — Rollout & dokumentasi (SELESAI 2026-10-23)
- [x] CLI admin `scripts/satria_access_admin.py`
  (status/sessions/revoke/unlock/add-user/purge).
- [x] Timer retensi harian `evaluasi-uu23-access-maintenance.timer` (03:30).
- [x] Take-down mencabut sesi + menghapus OTP + service akses.
- [x] Dokumentasi admin `docs/admin-akses-satria.md`.
- [x] Rollback drill: flag `UU23_ACCESS_ENABLED=0` → `/` 200 tanpa cookie;
  Access allow → 302, bypass → 303.
- [x] Monitor: journalctl unit, `/health` 8086/8106, admin status.

## 9. Kriteria Selesai

- [x] Registrasi pertama: nomor → WhatsApp → NIP+nama → whitelist `WEB_VIEWER`
      → handoff → sesi → `/` terbuka.
- [x] Login berikutnya: nomor → OTP → sesi.
- [x] Nomor/NIP/nama salah → pesan generik, rate-limited, tercatat.
- [x] Handoff one-time/kedaluwarsa; sesi 8 jam; logout mencabut sesi.
- [x] Tidak ada perubahan dataset; `strict-presentasi` dan dashboard tetap.
- [x] Rute internal (`/internal`, `/review/`) tetap 404 dari publik.
- [x] Audit log + notis privasi tersedia.
- [x] Feature flag dan rollback diuji.

## 10. Risiko

| Risiko | Mitigasi |
|---|---|
| Session hijack saat registrasi | Handoff ke WhatsApp; jangan auto-login dari nomor |
| NIP+nama lemah | Nama ketat, rate limit, lockout; opsi kode undangan/approval admin |
| WhatsApp/Baileys mati | Fallback token darurat / service token |
| Enumerasi nomor | Respons generik + rate limit |
| PII/PDP | Notis privasi, retensi, masking, consent |
| Mutasi pegawai | Unit/tim tidak dipakai untuk autentikasi |
| Rollback | Feature flag + Access app dikembalikan |

## 11. Keputusan (2026-10-23)

1. Handoff: **magic link** utama; kode 6 digit fallback untuk desktop.
2. Registrasi baru: **NIP + nama saja** (tanpa kode undangan). Nama wajib
   diketik, similarity ketat, rate limit + lockout.
3. Sumber nomor: **input user di `/akses`** untuk registrasi web; **CSV owner**
   untuk undangan proaktif; `member_profiles` sebagai fallback/enrichment.
   Master kepegawaian hanya memvalidasi NIP + nama, bukan nomor.
4. Retensi: OTP **5 menit**; handoff **10 menit**; flow **24 jam**; sesi
   **8 jam** (idle 2 jam); audit **90 hari**; record sesi/flow dihapus 30/7 hari
   setelah kedaluwarsa. Log memakai masking; OTP tidak pernah disimpan mentah.
5. Approval: **admin**. Registrasi `WEB_VIEWER` normal self-service; role lebih
   tinggi dan pengecualian (nama mirip rendah, nomor ganda, percobaan berulang)
   wajib approval admin. Flag `ACCESS_REQUIRE_ADMIN_APPROVAL=1` dapat mewajibkan
   approval untuk semua registrasi.

## 12. Referensi

- `config/legal_bot_whitelist.json` — 19 user, 17 NIP, 19 nomor.
- `public.staff_details` — 280 NIP; **tanpa kolom HP**.
- `public.member_profiles` — 146 baris, 145 phone, 4 dengan NIP.
- `core/mcp-unified/integrations/whatsapp/whitelist_guard.py`
- `core/mcp-unified/integrations/whatsapp/onboarding_manager.py`
- `services/ai-orchestrator/main.py` (blok onboarding)
- `workspace/satria-bot/src/main.py`, `src/whatsapp_client.py`
- `workspace/evaluasi-uu23-2014/serve/serve_reports.py`
- `docs/sesi-publikasi-online.md`, `docs/runbook-take-down.md`
- `workspace/satria-bot/docs/08-desain-akses-web-otp.md` — desain Fase 0

## 13. Hasil Fase 1 (2026-10-23)

**Berkas baru:**
- `src/access/{__init__,config,security,store,whitelist,notifier,service}.py`
- `src/routers/access.py`
- `scripts/test_access_service.py`

**Perubahan:**
- `whitelist_guard.py`: role `WEB_VIEWER` + `get_whitelist_user_by_nip()`.
- `src/main.py`: router hanya di-include bila `SATRIA_ACCESS_V2=1`.

**Bukti:**
- `ruff` bersih; `pytest scripts/test_access_service.py` → **12 passed**.
- OpenAPI: flag `0` → 0 route akses; flag `1` → 7 route akses.
- Tidak ada perubahan Cloudflare/Access, app evaluasi, atau dataset.

## 14. Hasil Fase 2 (2026-10-23)

**Berkas berubah:**
- `core/mcp-unified/integrations/whatsapp/onboarding_manager.py`
  — state machine, strict name, rate limit/lockout, audit, pemanggilan Satria,
  fallback whitelist.
- `core/mcp-unified/integrations/whatsapp/whitelist_guard.py`
  — `WEB_VIEWER`, `get_whitelist_user_by_nip()`.
- `services/ai-orchestrator/main.py` — hook onboarding di balik flag.
- `workspace/satria-bot/src/access/service.py` + `routers/access.py`
  — `register/complete`.
- `core/mcp-unified/tests/test_onboarding_access.py`
- `workspace/satria-bot/scripts/test_access_service.py`

**Bukti:**
- Onboarding: **6 passed**; Satria access: **14 passed**.
- Ruff bersih pada modul Satria; `py_compile` seluruh berkas berubah OK.
- OpenAPI: flag `0` → 0 route; flag `1` → **8 route** akses.
- Flag `SATRIA_ACCESS_V2=0` (default) → perilaku produksi lama tidak berubah.

**Catatan:** shared secret memakai `ACCESS_SHARED_SECRET` khusus (lihat §21;
fallback ke `MCP_WEBHOOK_SECRET`/`WEBHOOK_SECRET` sudah dihapus). State onboarding di
`storage/admin_data/satria_onboarding/state.db`; audit di
`storage/admin_data/satria_onboarding/audit.jsonl`.

## 15. Hasil Fase 3 (2026-10-23)

**Berkas:**
- `design/akses.html` — halaman akses self-contained.
- `serve/serve_reports.py` — `_akses_gate`, `/akses`, `/api/akses/*`.
- `scripts/verify_public_routes.py` — arg `--cookie`.
- `deploy/systemd/evaluasi-uu23-public.service` — env akses + `.env.core`.

**Bukti:**
- HTTP: `/` tanpa cookie → 303 `/akses?next=/`; login OTP → cookie → `/` 200;
  `/api/usulan` 200; `/internal` & `/review/` 404; logout → 303.
- UI Chromium: login OTP, magic link, kode registrasi → redirect `/`;
  0 console error.
- Route gate dengan cookie: **21/21**.
- Produksi belum di-restart; Fase 4 akan bypass Cloudflare Access, aktifkan
  `SATRIA_ACCESS_V2=1`, restart unit publik, dan uji HTTPS.

## 16. Hasil Fase 4 (2026-10-23)

**Produksi aktif:**
- Cloudflare Access policy `uu23.supd2.net` → **bypass** (tunnel healthy).
- `evaluasi-uu23-access.service` di 8106 (aktif/enabled; loopback).
- `evaluasi-uu23-public.service` di 8086 (aktif/enabled; loopback).
- `evaluasi-uu23-tunnel.service` healthy.
- Hostname: `/` → 303 `/akses?next=/`; `/akses` 200; `/internal` & `/review/` 404;
  `/api/usulan` 401; `/health` 200.
- `POST /api/akses/start` nomor owner → `mode=login`.
- UI `/akses` di hostname: 200, langkah nomor tampil, **0 console error**
  (CSP mengizinkan beacon Cloudflare).
- Secret akses dibuat di `config/env/.env.core` (mode 600, nilai tidak dicatat).

**Backup rollback:**
`storage/backups/task-273-fase4-20261023_135400/` — termasuk
`cloudflare-access-policy-before.json`, unit publik lama, dan berkas app.

**Rollback cepat:**
1. Kembalikan policy Access ke **allow** `asepsafrudin@gmail.com` (lihat backup).
2. Set `UU23_ACCESS_ENABLED=0` di unit publik, `daemon-reload`, restart.
3. `systemctl --user disable --now evaluasi-uu23-access.service`.

**Sisa:**
- Konfirmasi login OTP owner.
- Hook onboarding Fase 2 sudah aktif di `mcp-ai-orchestrator`
  (`SATRIA_ACCESS_V2=1`, `SATRIA_ACCESS_URL=8106`) dan diuji dengan nomor uji.
- Fase 5 selesai (lihat §17).

## 17. Hasil Fase 5 (2026-10-23)

**Admin & operasional:**
- CLI `scripts/satria_access_admin.py`: status, sessions, revoke, revoke-all,
  unlock, add-user, purge.
- Timer retensi `evaluasi-uu23-access-maintenance.timer` aktif (03:30 WIB);
  uji purge berjalan (0 data kedaluwarsa).
- Take-down mencabut sesi + menghapus OTP + menghentikan service akses.
- Dokumen: `docs/admin-akses-satria.md`; `deploy/README.md` §6.

**Rollback drill:**
- `UU23_ACCESS_ENABLED=0` (port sementara): `/` **200** tanpa cookie,
  `/internal` **404**.
- Access policy **allow** owner → hostname **302** Cloudflare Access.
- Access policy **bypass** → hostname **303** `/akses`.
- Policy akhir: **bypass**.

**Monitor:**
- Unit access/public/tunnel aktif; health 8106/8086; `/api/usulan` **401**
  tanpa sesi; `/akses` **200**; 0 console error.
- Timer: maintenance 2026-10-24 03:30; take-down 2026-10-24 11:16.

**Sisa operasional:** rotasi secret akses khusus sebelum jangka panjang.

## 18. Verifikasi Nyata (2026-10-23)

Uji nyata oleh owner di `https://uu23.supd2.net/akses` **berhasil**.

Status akhir:
- Gerbang Satria aktif; Cloudflare Access `uu23.supd2.net` = **bypass**.
- Hook onboarding `mcp-ai-orchestrator` aktif (`SATRIA_ACCESS_V2=1`).
- Sesi/OTP/handoff berjalan; audit tersedia.
- Take-down otomatis **2026-10-24 11:16 WIB**.
- Maintenance retensi harian **03:30 WIB**.

## 19. Aktivasi Hook Orchestrator (2026-10-23)

- Drop-in `/etc/systemd/system/mcp-ai-orchestrator.service.d/10-satria-access.conf`:
  `SATRIA_ACCESS_V2=1`, `SATRIA_ACCESS_URL=http://127.0.0.1:8106`.
- Restart `mcp-ai-orchestrator`; health 8001 **200**; startup complete.
- Uji hook tanpa WhatsApp: `POST /api/v1/chat` dari nomor uji dengan
  `webhook_url` ke penampung lokal → balasan
  **“Nomor Anda belum terdaftar. Kirim NIP 18 digit…”** — hook live.
- State uji dibersihkan via `satria_access_admin.py unlock`.
- Script manual: `deploy/restart-orchestrator-access.sh` (timeout 90 detik;
  `--rollback`).

## 20. Hotfix Pasca-Uji (2026-10-23)

**Laporan:** user terdaftar, login OTP di laptop berhasil, tetapi di HP
`/akses?next=/` terus menunggu registrasi.

**Akar masalah:** flow `Ajy-…` berisi nomor `8157***868` — nomor yang sama tanpa
awalan `0`. `normalize_phone_number()` belum menangani bentuk `8…`, sehingga
nomor dianggap user baru; prompt onboarding dikirim ke JID yang salah dan
halaman terus polling flow PENDING.

**Perbaikan:**
- `whitelist_guard.normalize_phone_number()` kini menerima `8…` (9–13 digit)
  → `+62…`; bentuk `08…`, `62…`, `+62…` tetap didukung.
- CLI admin mendapat `delete-flow <flow_id>`.
- Flow salah `Ajy-7jTHizq8w17zHr86-tuG` dihapus.
- Test: **17 passed** (termasuk variasi normalisasi); ruff bersih.
- Verifikasi: `start` dengan `81574191868` → **mode=login** (Romi Nugraha).

**Tindakan user:** reload `/akses` atau klik “Sudah registrasi? Coba masuk”;
nomor tanpa awalan `0` kini dikenali. Sesi tetap per perangkat, jadi HP perlu
OTP sendiri.

**Konfirmasi pasca-fix (2026-10-23 15:20 WIB):** login dari HP **berhasil**.
Bukti log `evaluasi-uu23-access.service` (setelah restart 15:12:39):

```
15:20:30 POST /api/v1/access/start       200
15:20:31 POST /api/v1/access/otp/request 200
15:20:56 POST /api/v1/access/otp/verify  200
15:20:57 GET  /api/v1/access/session     200
```

`satria_access_admin.py status`: `sessions_active` 4 → 5, `flows: {}`,
`audit_rows` 24 → 27. Hotfix normalisasi nomor dinyatakan tervalidasi end-to-end
(laptop + HP).

## 21. Rotasi ACCESS_SHARED_SECRET (2026-10-23 15:26 WIB)

**Tujuan:** secret khusus akses, tanpa fallback ke secret webhook lain.

**Perubahan:**
- `config/env/.env.core` — `ACCESS_SHARED_SECRET` dirotasi (43 char, mode 600);
  backup: `config/env/.backup-20261023_152608-env.core`.
- `workspace/satria-bot/src/routers/access.py` — hanya menerima
  `ACCESS_SHARED_SECRET`, gagal-tertutup bila kosong.
- `workspace/evaluasi-uu23-2014/serve/serve_reports.py` — `_access_secret()`
  hanya membaca `ACCESS_SHARED_SECRET`.
- `core/mcp-unified/integrations/whatsapp/onboarding_manager.py` —
  `_call_satria_register()` hanya memakai `ACCESS_SHARED_SECRET`.

**Verifikasi:**
- `pytest scripts/test_access_service.py` → **17 passed**; ruff bersih.
- Probe `GET /api/v1/access/flow/<acak>`: secret baru → **404**, secret lama →
  **401**.
- Proksi publik `GET /api/akses/flow/<acak>` → **404** (auth lolos).
- `https://uu23.supd2.net/akses` → **200**, `/` → **303**, `/internal` → **404**.
- `evaluasi-uu23-access` dan `evaluasi-uu23-public` di-restart (15:26) dan aktif.

**Restart unit sistem (15:32 WIB, oleh operator):** selesai.
`mcp-ai-orchestrator.service` dan `mcp-unified.service` restart pukul 15:32:10.

- `MainPID` orchestrator **4139214**, unified **4139216**;
  `ACCESS_SHARED_SECRET` di `/proc/<pid>/environ` **cocok** dengan `.env.core`
  (43 char) pada keduanya.
- Probe `POST /api/v1/access/register/complete` memakai secret dari environ
  proses: orchestrator → **400 invalid_phone**, unified → **400** (auth lolos,
  validasi menolak, tanpa state tertulis); tanpa secret → **401**.
- Health: orchestrator `8001` **200**, access `8106` **200**, SSE `8000` **200**,
  `https://uu23.supd2.net/akses` **200**.
- Error startup (`SQLiteGraphStore`, `servers.bridge.openhands_server`) muncul
  dengan jumlah sama seperti boot 13–14 Okt → noise lama, bukan regresi.

Rotasi selesai penuh; tidak ada lagi jalur fallback secret.

<!-- prune-backup-note-20261126 -->
> **Catatan pemangkasan (26 Nov 2026):** sebagian rujukan `storage/backups/...` pada
> dokumen ini sudah dipangkas saat pembersihan backup. Jejak lengkap (nama, ukuran,
> umur) ada di `storage/reports/prune-backups-20261126.txt`; kronologi dan alasannya di
> `storage/reports/INSIDEN-prune-backup-20261126.md`.
