# Desain Akses Web — Nomor HP + OTP Satria (TASK-273, Fase 0)

**Status:** DESAIN + implementasi Fase 1–5 — aktif & terverifikasi login owner
**Tanggal:** 2026-10-23
**Terkait:** TASK-273, `docs/sesi-publikasi-online.md`, `docs/runbook-take-down.md`

---

## 1. Ringkasan

Gerbang akses `https://uu23.supd2.net/` dipindahkan dari Cloudflare Access ke
Satria:

- kunjungan pertama: nomor HP → Satria membimbing registrasi via WhatsApp
  (NIP + nama) → magic link/kode → sesi web;
- kunjungan berikutnya: nomor HP → OTP WhatsApp → sesi;
- Cloudflare Tunnel tetap untuk TLS; Access di-bypass pada Fase 4.

## 2. Keputusan

| # | Keputusan |
|---|---|
| 1 | Login memakai nomor HP; NIP hanya untuk registrasi awal |
| 2 | Registrasi: **NIP + nama** (nama wajib diketik), tanpa kode undangan |
| 3 | Handoff: **magic link** utama; kode 6 digit fallback |
| 4 | Role web: `WEB_VIEWER`; role lebih tinggi butuh approval admin |
| 5 | Nomor: input user di `/akses`; CSV owner untuk undangan proaktif; `member_profiles` fallback |
| 6 | Unit/tim **tidak** dipakai untuk autentikasi (mutasi) |
| 7 | Retensi: OTP 5 mnt; handoff 10 mnt; flow 24 jam; sesi 8 jam (idle 2 jam); audit 90 hari |

## 3. Alur

### 3.1 Registrasi (kunjungan pertama)

```
Browser                     Satria                      WhatsApp
  |  POST /access/start {phone} |                             |
  |--------------------------->| cek whitelist                |
  |                            | jika belum: flow PENDING     |
  |                            | kirim "Balas NIP#NAMA" ------>|
  |  {flow_id, mode=register}  |                             |
  |<---------------------------|                             |
  |  poll GET /flow/{id}       |                             |
  |--------------------------->|                             |
  |                            |<---- NIP#NAMA --------------|
  |                            | verifikasi staff_details     |
  |                            | simpan whitelist WEB_VIEWER |
  |                            | kirim magic link + kode ---->|
  |  status REGISTERED         |                             |
  |<---------------------------|                             |
  |  POST /flow/{id}/complete {code/handoff}                  |
  |--------------------------->| verifikasi token/kode       |
  |  Set-Cookie sesi           |                             |
  |<---------------------------|                             |
```

### 3.2 Login berikutnya

```
POST /access/otp/request {phone} → Satria kirim OTP WhatsApp
POST /access/otp/verify {phone, code} → Set-Cookie sesi
```

## 4. Skema SQLite (`storage/admin_data/satria_access.db`)

```sql
CREATE TABLE IF NOT EXISTS registration_flows (
  flow_id            TEXT PRIMARY KEY,
  phone              TEXT NOT NULL,
  status             TEXT NOT NULL
                     CHECK (status IN ('PENDING','REGISTERED','COMPLETED','EXPIRED','LOCKED')),
  handoff_hash       TEXT,
  code_hash          TEXT,
  handoff_expires_at TEXT,
  attempts           INTEGER NOT NULL DEFAULT 0,
  created_at         TEXT NOT NULL,
  updated_at         TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_flow_phone ON registration_flows(phone, status);

CREATE TABLE IF NOT EXISTS access_sessions (
  session_id  TEXT PRIMARY KEY,
  user_id     TEXT NOT NULL,
  phone       TEXT NOT NULL,
  role        TEXT NOT NULL,
  name        TEXT,
  created_at  TEXT NOT NULL,
  expires_at  TEXT NOT NULL,
  revoked_at  TEXT,
  last_seen   TEXT
);
CREATE INDEX IF NOT EXISTS idx_session_user ON access_sessions(user_id);

CREATE TABLE IF NOT EXISTS otp_codes (
  phone       TEXT PRIMARY KEY,
  code_hash   TEXT NOT NULL,
  expires_at  TEXT NOT NULL,
  attempts    INTEGER NOT NULL DEFAULT 0,
  used_at     TEXT,
  created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS access_audit (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  at          TEXT NOT NULL,
  action      TEXT NOT NULL,
  phone_mask  TEXT,
  nip_mask    TEXT,
  result      TEXT NOT NULL,
  detail      TEXT
);
```

## 5. Kontrak Endpoint

Semua endpoint memakai header `X-Access-Secret` (shared secret app ↔ Satria).
Satria bind `127.0.0.1`.

| Method | Path | Body | Respons |
|---|---|---|---|
| POST | `/api/v1/access/start` | `{phone}` | `{flow_id, mode}`; generik |
| GET | `/api/v1/access/flow/{flow_id}` | — | `{status}` |
| POST | `/api/v1/access/flow/{flow_id}/complete` | `{code}` | `{token, user}` |
| POST | `/api/v1/access/register/complete` | `{phone, nip, name}` | `{flow_id, status}` — internal, dipanggil hub |
| POST | `/api/v1/access/otp/request` | `{phone}` | `{status:"sent"}` generik |
| POST | `/api/v1/access/otp/verify` | `{phone, code}` | `{token, user}` |
| GET | `/api/v1/access/session` | — | `{user}` / 401 |
| POST | `/api/v1/access/logout` | — | 204 |

Kode error: `400` input tidak valid, `401` kode salah/kedaluwarsa, `429` rate
limit, `403` butuh approval admin.

## 6. Sesi

- Satria mengembalikan `{token, user}`; app publik menetapkan cookie
  `uu23_access` berisi token tersebut.
- Payload token: `session_id|user_id|phone|role|exp`.
- Ditandatangani HMAC-SHA256 dengan `ACCESS_SESSION_SECRET`.
- `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`.
- Absolute 8 jam; idle 2 jam; dapat dicabut (`revoked_at`).
- Logout menghapus cookie + menandai sesi revoked.

## 7. Retensi

| Data | Retensi |
|---|---|
| OTP | 5 menit; dihapus setelah dipakai |
| Handoff | 10 menit; one-time |
| Registration flow | 24 jam; record dihapus 7 hari setelah selesai/expired |
| Sesi | 8 jam; record dihapus 30 hari setelah expired/revoked |
| Audit | 90 hari, masking nomor/NIP |
| Rate-limit counter | 24 jam |

## 8. Notis Privasi (teks ringkas)

> Data nomor WhatsApp, NIP, nama, dan aktivitas login digunakan untuk
> autentikasi dan peningkatan layanan. Data disimpan terbatas sesuai kebijakan
> retensi; hubungi admin untuk akses, koreksi, atau penghapusan.

Tampilkan di `/akses` dan kirim versi singkat pada pesan onboarding WhatsApp.

## 9. Approval Admin

- `WEB_VIEWER` normal: self-service setelah NIP+nama+handoff.
- Wajib approval admin bila:
  - role lebih tinggi dari `WEB_VIEWER`;
  - skor kemiripan nama rendah;
  - nomor sudah terdaftar untuk NIP lain;
  - percobaan berulang/lockout;
  - `ACCESS_REQUIRE_ADMIN_APPROVAL=1`.
- Admin: `SUPER_ADMIN` atau daftar `ACCESS_ADMIN_USERS`.

## 10. Feature Flag

```
SATRIA_ACCESS_V2=1
ACCESS_REQUIRE_ADMIN_APPROVAL=0
ACCESS_OTP_TTL_SEC=300
ACCESS_HANDOFF_TTL_SEC=600
ACCESS_SESSION_HOURS=8
ACCESS_SESSION_IDLE_MIN=120
ACCESS_AUDIT_RETENTION_DAYS=90
```

Flag `SATRIA_ACCESS_V2=0` mengembalikan perilaku lama (Cloudflare Access).

## 11. Rencana Uji

1. Nomor belum terdaftar → flow PENDING → NIP+nama valid → magic link → sesi.
2. Nomor sudah terdaftar → OTP → sesi.
3. NIP salah / nama tidak cocok → pesan generik + rate limit.
4. Handoff dipakai dua kali → ditolak.
5. OTP kedaluwarsa / salah 5x → ditolak + lockout.
6. Sesi kedaluwarsa / logout → 401.
7. Role tinggi → butuh approval admin.
8. WhatsApp gateway mati → fallback token darurat.
9. Rollback flag → Cloudflare Access kembali.

## 12. Langkah Berikutnya

Fase 1 dan Fase 2 sudah diimplementasikan 2026-10-23:

- Fase 1: `src/access/` + `src/routers/access.py` + 14 test.
- Fase 2: state machine `onboarding_manager.py`, strict name, lockout, audit,
  hook `services/ai-orchestrator/main.py`, endpoint `register/complete` + 6 test.

Berikutnya Fase 3: halaman `/akses`, middleware cookie di app publik, dan
handoff magic link/kode.

## 13. Onboarding WhatsApp (Fase 2)

```
unregistered user
  → "kirim NIP 18 digit"
  → NIP → "kirim NAMA LENGKAP"
  → NAMA → verifikasi staff_details + strict similarity
      → POST Satria /api/v1/access/register/complete
          → save whitelist WEB_VIEWER
          → kirim magic link + kode ke WhatsApp
      → fallback: save_whitelist_user lokal bila Satria down
```

- State: `AWAIT_NIP → AWAIT_NAME → LOCKED` (AWAIT_CODE tidak dipakai; kode
  dimasukkan di web).
- Batas: NIP 3 percobaan, nama 5 percobaan, lockout 24 jam, state TTL 30 menit.
- Audit: `storage/admin_data/satria_onboarding/audit.jsonl` (masked).
- State DB: `storage/admin_data/satria_onboarding/state.db`.
- `X-Access-Secret` menerima `ACCESS_SHARED_SECRET` atau
  `MCP_WEBHOOK_SECRET`/`WEBHOOK_SECRET` (sementara; rotasi ke secret khusus
  sebelum produksi).

## 14. Integrasi App (Fase 3)

- `GET /akses` — halaman self-contained (nomor → registrasi/OTP → handoff).
- Middleware public mode:
  - wajib sesi: `/`, `/peta`, `/dokumen/`, `/arsip/`, `/api/usulan*`;
  - terbuka: `/akses`, `/api/akses/*`, `/health`, `/robots.txt`;
  - `/internal`, `/review/`, `/review/riwayat/` tetap **404**.
- Proxy app → Satria:
  `/api/akses/start|flow/{id}|complete|otp/request|otp/verify|session|logout`.
- Cookie `uu23_access`: HttpOnly, Secure (produksi), SameSite=Lax, 8 jam.
- Gerbang rute: `scripts/verify_public_routes.py --cookie "uu23_access=..."`.
- Diuji di port sementara: HTTP flow, login OTP, magic link, kode registrasi,
  0 console error; rute 21/21.
- Produksi **belum di-restart**; Fase 4 akan bypass Cloudflare Access,
  menyalakan `SATRIA_ACCESS_V2=1` di Satria, dan mengaktifkan unit publik.
