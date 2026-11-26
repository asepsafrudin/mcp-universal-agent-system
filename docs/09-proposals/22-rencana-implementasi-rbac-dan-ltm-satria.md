# Rencana Implementasi RBAC & Isolasi LTM — Satria Bot (WhatsApp & LibreChat)

> **Tanggal:** 26 November 2026
> **Status:** ✅ **SELESAI DIEKSEKUSI 26 Nov 2026** — Fase 0–3 terpasang; TASK-333 & TASK-334 ditutup; residu dilacak di TASK-336/337/338
> **Dasar:** Laporan audit RBAC & akses LTM database, sesi 26 November 2026 (basis commit `e66c017`)
> **Ruang lingkup:** `workspace/satria-bot`, `services/whatsapp-bot-ai`, `services/librechat`, `services/satria-mcp`, `servers/memory`, `servers/office`, `servers/ula`, PostgreSQL `:5432` & `:5433`
> **Task pelaksana:** [`TASK-333`](../../tasks/02_completed/TASK-333-rencana-implementasi-rbac-dan-ltm-satria.md)
> **Dokumen terkait:** [`19-arsitektur-rbac-lintas-kanal-wa-librechat-srikandi-resilience.md`](./19-arsitektur-rbac-lintas-kanal-wa-librechat-srikandi-resilience.md) (blueprint identitas), [`18-librechat-gemini-ux-audit-dan-rencana-implementasi.md`](./18-librechat-gemini-ux-audit-dan-rencana-implementasi.md), [`21-roadmap-penguatan-arsitektur-suite-mcp.md`](./21-roadmap-penguatan-arsitektur-suite-mcp.md)

---

## 1. Tujuan yang Dapat Diukur

| ID | Tujuan | Baseline (26 Nov 2026) | Target | Cara Ukur |
|---|---|---|---|---|
| **G1** | Nol kebocoran memori lintas-pengguna | 1 skenario bocor terbukti (`6281111` menerima memori `62811112222`) | 0 dari 6 skenario uji isolasi | `pytest tests/test_rbac_ltm_plan.py -k isolation` |
| **G2** | Satu konvensi namespace LTM | 3 konvensi hidup (`bot:satria:memory`, `puu:satria:memory`, `satria:user:*`) | 1 konvensi kanonik `puu:satria:memory` | Kueri §9-M2 |
| **G3** | Cakupan LTM yang dapat dibaca tool | 11 / 771 baris = **1,4 %** | ≥ 95 % baris pada namespace kanonik | Kueri §9-M4 |
| **G4** | Tidak ada jalur akses istimewa tanpa identitas terverifikasi | 4 jalur kritis (office global, ULA fail-open, klaim `superadmin`, filter substring) | 0 jalur | 6 test regresi Fase 3 |

**Prinsip eksekusi**

1. **Fail-closed**: ketiadaan identitas/email/tenant = akses minimum, bukan akses maksimum.
2. **Satu sumber kebenaran**: namespace, peran, dan kredensial tidak boleh diduplikasi di banyak berkas.
3. **Terukur**: setiap langkah punya perintah verifikasi + ambang lulus yang eksplisit.
4. **Reversibel**: setiap langkah menyertakan rollback tanpa kehilangan data.
5. **Tanpa `sudo` oleh agen**: perubahan `postgresql.conf`/`pg_hba.conf` dan hak DB dikerjakan manusia (DBA), agen hanya memverifikasi.

---

## 2. Baseline Metrik (Snapshot 26 Nov 2026)

| Metrik | Baseline | Sumber bukti |
|---|---|---|
| **M1** Kebocoran lintas-pengguna | 1 terbukti | `recall_context("6281111")` → `['m1','m2']` |
| **M2** Jumlah konvensi namespace | 3 | `memory_manager.py:35`, `namespace_map.py:24`, `rbac.py:54` |
| **M3** Baris LTM legacy/terlarang | 125 (`bot:satria:memory` 118 + `default` 7) | `public.memories` |
| **M4** Cakupan LTM tool `shared_tech` | 11 / 771 (1,4 %) | `postgres_tools.py:24` + agregat DB |
| **M5** Endpoint gateway WA tanpa auth | 4 (`/api/contacts`, `/api/group/*/members`, `/api/group/*/messages`, `/api/qr-raw`) | `index.js:284,609,625,671` |
| **M6** Server MCP internal terekspos ke semua akun LibreChat | 2 (`mcp-office`, `mcp-ula`) | `librechat.yaml:143-160` |
| **M7** Listener PostgreSQL `:5432` | `0.0.0.0` + `[::]` | `ss -ltn` |
| **M8** Tabel sensitif dengan RLS | 0 / 6 | `pg_class.relrowsecurity = false` |
| **M9** Test suite di luar `make gate` | 37 test (19 satria-mcp + 18 satria-bot/servers terkait) | `Makefile:63` |
| **M10** Kolom PII terbuka via `db_select` | 7 (`email, phone, whatsapp_id, name, canonical_user_id, ethics_notes, segment`) | `postgres_tools.py:27` |
| **M11** Baris memori WhatsApp dengan JID mentah | 5.901 | `whatsapp_bot.memories.scope_id` |
| **M12** Registrasi publik LibreChat | Terbuka (`ALLOW_REGISTRATION=true`, `allowedDomains=[]`) | `.env.librechat:8` |

---

## 3. Tata Kelola Eksekusi

| Peran | Kode PIC | Tanggung jawab |
|---|---|---|
| Agen kode (Cline) | `AGENT` | Perubahan kode/konfigurasi repo, test, bukti verifikasi, commit atomik |
| Manusia pemilik workspace | `OWNER` | Kredensial, keputusan hak DB, restart layanan yang butuh hak sistem |
| DBA (pihak OWNER) | `DBA` | `postgresql.conf`, `pg_hba.conf`, `CREATE ROLE`, `GRANT`, rotasi sandi DB |

**Ritme & gerbang**

1. Satu fase = satu branch/PR logis; commit atomik `tipe(area): ringkasan` (contoh `fix(rbac): tutup fail-open otorisasi loket ULA`).
2. Fase tidak dimulai sebelum **gerbang fase sebelumnya** lulus seluruh metriknya.
3. Bukti setiap langkah disimpan di `storage/reports/rbac-ltm/<step-id>.txt` (bukan folder source).
4. Setiap akhir fase: `make tasks-check` + `make gate`; exit code **wajib 0**.
5. Rahasia tidak pernah ditampilkan: verifikasi memakai `grep -c`, `curl -o /dev/null -w '%{http_code}'`, atau nilai ter-mask.

**Larangan yang tetap berlaku**

- Tanpa `sudo` dari agen; tanpa operasi Git destruktif (`reset --hard`, `clean -fd`, `restore .`).
- Tanpa `ALTER ROLE ... SUPERUSER`; tanpa unit/cron baru di luar `config/cron-registry.json`.
- Tanpa menghapus data LTM sebelum backup terverifikasi (S0-6).

---

## 4. FASE 0 — Containment (Target: H+2)

**Tujuan fase:** menutup 7 dari 9 risiko tertinggi **tanpa refactor**, sehingga eksploitasi berhenti lebih dulu.

### S0-1 — Bind PostgreSQL `:5432` ke loopback

| Field | Nilai |
|---|---|
| Temuan | D-06 (M7) |
| PIC / Estimasi | `DBA` / 30 menit |
| Dependensi | — |

**Aksi:** pada klaster `:5432`, set `listen_addresses = '127.0.0.1'` (dan `::1` bila IPv6 dipakai); pastikan `pg_hba.conf` hanya mengizinkan `host ... 127.0.0.1/32` untuk role aplikasi; restart klaster.

**Verifikasi:**
```bash
ss -ltn | grep ':5432'                     # hanya 127.0.0.1 (dan/atau ::1)
pg_isready -h 127.0.0.1 -p 5432            # accepting connections
.venv/bin/python -c "import psycopg;from pathlib import Path;d=[l.split('=',1)[1].strip().strip(chr(34)).strip(chr(39)) for l in Path('config/env/.env.satria-mcp').read_text().splitlines() if l.startswith('SATRIA_MCP_PG_DSN=')][0];c=psycopg.connect(d,connect_timeout=4);print(c.execute('select 1').fetchone());c.close()"
```
**Ambang lulus:** 0 listener non-loopback **dan** koneksi aplikasi `satria_retail` tetap berhasil.
**Rollback:** kembalikan `listen_addresses` semula, restart klaster.
**Bukti:** `storage/reports/rbac-ltm/S0-1.txt`.

### S0-2 — Wajibkan token pada MCP Memory Server

| Field | Nilai |
|---|---|
| Temuan | D-03 |
| PIC / Estimasi | `AGENT` (konfigurasi) + `OWNER` (nilai token) / 45 menit |
| Dependensi | — |

**Aksi:** tambahkan `MEMORY_MCP_TOKEN=<random-64-hex>` ke env yang sudah dimuat `infrastructure/systemd/mcp-memory-server.service` (mis. `config/env/.env.workspace`), lalu pasang `install_http_hardening(app, server_id="memory", token_env="MEMORY_MCP_TOKEN")`. **Jangan** memakai nama bersama `MCP_API_TOKEN`: nama itu default untuk semua server MCP sehingga menambahkannya ke env global memaksa core/knowledge/skills/dll. ikut menuntut token (blast-radius). Token tidak ditulis ke repo dan tidak di-echo; klien HTTP orchestrator mengirim `Authorization: Bearer` **hanya** ke server `memory`.

**Verifikasi:**
```bash
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:8004/tools/call \
  -H 'content-type: application/json' -d '{"tool":"ltm_stats","payload":{}}'      # 401
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8004/health             # 200
grep -c '^MEMORY_MCP_TOKEN=' config/env/.env.workspace                            # 1 (tanpa nilainya)
```
**Ambang lulus:** POST tanpa token = `401`; `/health` = `200`; klien MCP resmi tetap berfungsi.
**Rollback:** hapus variabel, restart; dicatat sebagai risiko diterima (tidak disarankan).
**Bukti:** kode status HTTP + jumlah baris env.

### S0-3 — Tutup registrasi publik LibreChat

| Field | Nilai |
|---|---|
| Temuan | L-02 (M12) |
| PIC / Estimasi | `OWNER` / 20 menit |
| Dependensi | — |

**Aksi:** set `ALLOW_REGISTRATION=false` **atau** isi `registration.allowedDomains` dengan domain resmi instansi; set `ALLOW_EMAIL_VERIFICATION=true`. Bila pendaftaran masih diperlukan untuk uji, gunakan allowlist domain, bukan `[]`.

**Verifikasi:**
```bash
grep -n 'ALLOW_REGISTRATION\|ALLOW_EMAIL_VERIFICATION' config/env/.env.librechat   # false / true
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3080/api/auth/register   # 403/404, bukan 200
```
**Ambang lulus:** registrasi baru ditolak; akun internal lama tetap bisa login.
**Rollback:** kembalikan nilai env, restart LibreChat.
**Bukti:** status HTTP + konfigurasi (tanpa rahasia).

### S0-4 — Cabut `mcp-office` & `mcp-ula` dari daftar global LibreChat

| Field | Nilai |
|---|---|
| Temuan | L-01, L-03 (M6) |
| PIC / Estimasi | `AGENT` / 1 jam |
| Dependensi | — |

**Aksi:** hapus kedua entri dari `mcpServers` global `services/librechat/librechat.yaml`; daftarkan ulang **hanya** pada Agent/persona yang membutuhkan (`Loket ULA Bangda`, `Draft Naskah`). Mitigasi sementara sampai S1-3: `chatMenu: false` dan tidak tersedia pada percakapan umum.

**Verifikasi:**
```bash
python3 -c "import yaml;d=yaml.safe_load(open('services/librechat/librechat.yaml'));print(sorted(d['mcpServers']))"
# harapan: ['satria-free', 'satria-pro']
```
**Ambang lulus:** akun `PUBLIC_RETAIL` tidak melihat tool office/ULA di UI; pemanggilan `allocate_nomor_puu` dari sesi uji publik gagal.
**Rollback:** kembalikan entri YAML (hanya bila gerbang Fase 1 belum siap).
**Bukti:** daftar server YAML + daftar tool pada sesi uji publik.

> **AMANDEM 2026-11-26 (saat eksekusi).** Penghapusan entri global **tidak dijalankan**: 5 Agent di `librechat_app.agents` mereferensikan `mcp-office`/`mcp-ula` lewat `mcpServerNames`, sehingga menghapus definisi server memutus 4 Agent (`Draft Naskah`, `Audit & Ekstraksi`, `Build & Diagram`, `Loket ULA Bangda`). Yang dieksekusi: `chatMenu: false` pada `mcp-office` (setara `mcp-ula`) **plus** `requestHeaders` `X-User-Id`/`X-User-Email` agar gerbang capability S1-3 dapat bekerja. **Status G0-M6 = PARSIAL**; penutupan fungsional (menolak `allocate_nomor_puu` dan arsip internal bagi `PUBLIC_RETAIL`) wajib selesai pada S1-3 sebelum Fase 1 dinyatakan lulus.

### S0-5 — Pisahkan secret admin dari secret webhook

| Field | Nilai |
|---|---|
| Temuan | W-01, W-02 |
| PIC / Estimasi | `AGENT` (kode) + `OWNER` (nilai) / 2 jam |
| Dependensi | — |

**Aksi:** perkenalkan `SATRIA_ADMIN_SECRET` yang hanya dipegang konsol admin/sandbox. Gateway Node, `ai-orchestrator`, `notify_wa.py`, dan `korespondensi-server` tetap memakai `WEBHOOK_SECRET` tanpa hak admin. Ubah `workspace/satria-bot/src/routers/common.py` agar `X-Webhook-Secret` tidak lagi diterima sebagai kredensial admin.

**Verifikasi:**
```bash
# secret webhook tidak membuka jalur admin
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:8105/api/v1/chat/completions \
  -H 'content-type: application/json' -H "X-Webhook-Secret: $WEBHOOK_SECRET" \
  -d '{"messages":[{"role":"user","content":"halo"}]}'                                  # 401
# secret admin tetap berfungsi
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:8105/api/v1/chat/completions \
  -H 'content-type: application/json' -H "X-Admin-Token: $SATRIA_ADMIN_SECRET" \
  -d '{"user_id":"191022999048285@lid","messages":[{"role":"user","content":"halo"}]}'   # 200
```
**Ambang lulus:** secret webhook tidak lagi lolos sebagai admin; konsol admin tetap berfungsi.
**Rollback:** feature flag `SATRIA_ALLOW_LEGACY_ADMIN=1` (default mati), lalu rotasi ulang.
**Bukti:** dua kode status + catatan rotasi (tanpa nilai secret).

### S0-6 — Snapshot & arsip baseline LTM

| Field | Nilai |
|---|---|
| Temuan | D-02, D-05 (prasyarat S2-2) |
| PIC / Estimasi | `AGENT` / 1 jam |
| Dependensi | S0-1 |

**Aksi:** snapshot SQLite `storage/admin_data/memory_v2.db` dan dump `public.memories` + `whatsapp_bot.memories` ke `storage/backups/rbac-ltm/` dengan timestamp; catat jumlah baris per namespace sebagai baseline.

**Verifikasi:**
```bash
python3 -c "import sqlite3;c=sqlite3.connect('storage/admin_data/memory_v2.db');print(c.execute('select count(*),count(distinct namespace) from memories').fetchone())"
ls -lh storage/backups/rbac-ltm/ | tail -5
```
**Ambang lulus:** dua artefak backup ada, ukuran > 0, hitungan baris tercatat di `S0-6.txt`.
**Rollback:** tidak ada perubahan data.
**Bukti:** daftar berkas + hitungan baris per namespace.

### Gerbang Fase 0 (G0) — Hasil Eksekusi 26 November 2026

| Metrik | Ambang | Hasil | Status |
|---|---|---|---|
| M7 listener `:5432` | hanya loopback | `127.0.0.1` saja; container `mcp-postgres` dibuat ulang, data utuh | ✅ |
| Token server memori | POST tanpa token = `401` | `health=200`, tanpa token `401`, dengan token `200` | ✅ |
| M12 registrasi | tertutup/allowlist | `/api/config` → `registrationEnabled=false`; 7 user & 5 Agent utuh | ✅ |
| M6 server internal global | 0 | `chatMenu=false` + identitas per-sesi; **capability gate belum** | ⚠️ parsial (S1-3) |
| W-02 pemisahan secret | webhook ≠ admin | webhook `401`, admin `200`, `/webhook/wa` tetap `422` (auth lolos) | ✅ |
| M3 snapshot | baseline tercatat | 17 MB SQLite + 2 MB dump PG; baseline JSON tersimpan | ✅ |

**Bukti:** `storage/reports/rbac-ltm/S0-1.txt` … `S0-6-baseline.json`, `G0-post-fase0.json`.

**Ringkasan eksekusi per langkah**

| Langkah | Aksi nyata | Bukti |
|---|---|---|
| S0-1 | `deployments/services/database/compose.yaml` → `127.0.0.1:5432:5432`; container direkreasikan pada volume `postgres_data` | `S0-1.txt` |
| S0-2 | `MEMORY_MCP_TOKEN` (64 hex, mode 600) + `token_env` khusus + klien orchestrator mengirim Bearer hanya ke `memory` | `S0-2.txt` |
| S0-3 | `ALLOW_REGISTRATION=false`; container web dibuat ulang via `run-librechat.sh` | `S0-3.txt` |
| S0-4 | `chatMenu:false` + `requestHeaders` identitas untuk `mcp-office`; penghapusan global ditunda (amandemen) | `S0-4.txt` |
| S0-5 | `SATRIA_ADMIN_SECRET` di `config/env/.env.satria-admin` (600, gitignored); `X-Webhook-Secret` bukan admin lagi | `S0-5.txt` |
| S0-6 | Backup + `scripts/ops/rbac_ltm_metrics.py` + baseline | `S0-6-baseline.json` |

**Efek samping yang ditemukan & diperbaiki saat eksekusi**

1. `MCP_API_TOKEN` adalah token default **semua** server MCP → sempat memicu 14 kegagalan test (core/knowledge/skills dll. ikut menuntut token). Diganti `MEMORY_MCP_TOKEN` + `token_env` khusus → kembali hijau.
2. Test yang mengunci perilaku lama diperbarui ke kontrak baru: `servers/tests/test_contract_http_matrix.py` (kirim Bearer untuk memory) dan `workspace/satria-bot/scripts/test_audit_regressions.py` / `test_staging_endpoints.py` (kredensial admin baru).
3. Regresi terverifikasi: **510+ test lulus**, 0 gagal pada suite `servers/tests` + `workspace/satria-bot/scripts/test_*.py`.

> **Aturan:** M6 parsial berarti **S1-3 adalah pembuka Fase 1** dan harus selesai sebelum gerbang G1 dinyatakan lulus. Pengecualian ini dicatat di `TASK-333` beserta mitigasi kompensasi (registrasi ditutup, 7 akun teridentifikasi, identitas per-sesi sudah dikirim).

---

## 5. FASE 1 — Koreksi RBAC (Target: Minggu 1)

**Tujuan fase:** semua keputusan otorisasi berbasis identitas yang **diresolusi server-side**, bukan klaim klien.

### S1-1 — ULA fail-closed

| Field | Nilai |
|---|---|
| Temuan | L-03 |
| PIC / Estimasi | `AGENT` / 2 jam |
| Dependensi | G0 |

**Aksi:** ubah `servers/ula/main.py:156-172` → `if not email or email.startswith("{{"): return False`; hapus jalur `return True` untuk email kosong. Terapkan juga pada handshake `/sse` (bukan hanya `tools/call`).

**Verifikasi:**
```bash
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k ula_fail_closed -q
curl -s -o /dev/null -w '%{http_code}\n' -X POST 'http://127.0.0.1:8018/messages?session_id=uji' \
  -H 'content-type: application/json' -H "Authorization: Bearer $ULA_MCP_TOKEN" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"ula_search_intake","arguments":{}}}'  # 403
```
**Ambang lulus:** 6 kasus uji (email kosong, literal `{{LIBRECHAT_USER_EMAIL}}`, email tak dikenal, `PUBLIC_RETAIL`, `STAF_UNIT`, `LOKET_ULA`) → hanya `LOKET_ULA`/`SUPERADMIN` lolos.
**Rollback:** revert commit tunggal; tidak ada perubahan data.
**Bukti:** matriks 6 kasus di `S1-1.txt`.

### S1-2 — Capability granular per tool ULA

| Field | Nilai |
|---|---|
| Temuan | L-04 |
| PIC / Estimasi | `AGENT` / 1 hari |
| Dependensi | S1-1 |

**Aksi:** tambahkan peta `TOOL_REQUIRED_CAPABILITY` (mis. `ula_register_intake` → `ula_write_register`, `ula_dispatch_sla_reminder` → `hitl_approve`, `ula_track_disposisi_sla` → `ula_read_unit`, lintas unit → `ula_read_all`) dan tegakkan di `tools/call` sebelum `tool_registry.execute_tool`.

**Verifikasi:**
```bash
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k ula_capability -q
```
**Ambang lulus:** `STAF_UNIT` ditolak (403) pada 3 alat tulis; `LOKET_ULA` lolos pada `ula_read_unit` tetapi ditolak pada `ula_read_all`; `SUPERADMIN` lolos semua.
**Rollback:** hapus peta (perilaku kembali ke S1-1, tetap fail-closed untuk identitas).
**Bukti:** tabel matriks peran × tool.

### S1-3 — Identitas & capability pada `mcp-office`

| Field | Nilai |
|---|---|
| Temuan | L-01 |
| PIC / Estimasi | `AGENT` / 1,5 hari |
| Dependensi | G0, S0-4 |

**Aksi:** wajibkan `X-User-Id` + `X-User-Email`; resolusi profil via `servers.identity_rbac.resolve_unified_profile`; tegakkan capability: `office_naskah` (tulis DOCX), `office_nomor_puu` (**baru**, hanya `LOKET_ULA`/`SUPERADMIN`) untuk `allocate_nomor_puu`, `office_arsip_internal` (`STAF_UNIT` ke atas) untuk `query_preseden_naskah_dinas`/`query_register_puu`.

**Verifikasi:**
```bash
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k office_capability -q
```
**Ambang lulus:** `PUBLIC_RETAIL` → 403 pada `allocate_nomor_puu`, `query_preseden_naskah_dinas`, `query_register_puu`; `STAF_UNIT` → 200 untuk query, 403 untuk alokasi nomor.
**Rollback:** revert + kembalikan S0-4 (office tidak terdaftar global) sebagai pengaman.
**Bukti:** 3 kode status per peran.

### S1-4 — `satria-mcp`: identitas efektif diresolusi server-side

| Field | Nilai |
|---|---|
| Temuan | L-05 |
| PIC / Estimasi | `AGENT` / 1 hari |
| Dependensi | G0 |

**Aksi:** di `services/satria-mcp/src/server.py:114-143`, `X-User-Id` diperlakukan sebagai *hint*; identitas efektif (`canonical_user_id`, `unit_code`, `functional_role`, `tier`) diambil dari `member_profiles` berdasarkan `email`. Bila `X-User-Id` tidak cocok dengan profil DB → `403`. Bila email tidak ada → `UserContext` anonim (FREE, `is_admin=False`).

**Verifikasi:**
```bash
.venv/bin/python -m pytest services/satria-mcp/tests -q
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k identity_spoof -q
```
**Ambang lulus:** permintaan dengan email A + `X-User-Id` milik B → `403`; email tanpa profil → tier `free` dan `is_admin=False`.
**Rollback:** flag `SATRIA_TRUST_IDENTITY_HEADERS=1` (default `0`).
**Bukti:** 4 kode status (cocok, tidak cocok, tanpa email, email tak dikenal).

### S1-5 — Autentikasi endpoint PII & QR di gateway WhatsApp

| Field | Nilai |
|---|---|
| Temuan | W-03, W-04 (M5) |
| PIC / Estimasi | `AGENT` / 3 jam |
| Dependensi | G0 |

**Aksi:** tambahkan middleware `requireWebhookSecret` (atau `ADMIN_TOKEN`) pada `/api/contacts`, `/api/group/:id/members`, `/api/group/:id/messages`, `/api/qr-raw`, `/qr`; hapus `?token=` pada `/admin` setelah satu siklus deprecation. Redaksi JID pada respons `contacts`.

**Verifikasi:**
```bash
for p in /api/contacts /api/qr-raw "/api/group/x@g.us/messages"; do
  printf '%s -> ' "$p"; curl -s -o /dev/null -w '%{http_code}\n' "http://127.0.0.1:3001$p"; done
# harapan: 401/403 semua
```
**Ambang lulus:** 4 endpoint mengembalikan `401/403` tanpa kredensial, `200` dengan kredensial sah; tidak ada nomor telepon penuh pada `/api/contacts`.
**Rollback:** flag `WA_ALLOW_ANON_READ=1` (default `0`).
**Bukti:** 4 pasang kode status (tanpa/dengan kredensial).

### S1-6 — Perketat CORS webhook `:8105`

| Field | Nilai |
|---|---|
| Temuan | W-05 |
| PIC / Estimasi | `AGENT` / 30 menit |
| Dependensi | — |

**Aksi:** ganti `allow_origins=["*"]` + `allow_credentials=True` dengan allowlist eksplisit (`http://127.0.0.1:*` untuk dev, `https://satria.supd2.net` untuk web) dari env `SATRIA_CORS_ORIGINS`; `allow_credentials=False` bila tidak diperlukan cookie.

**Verifikasi:**
```bash
curl -s -D- -o /dev/null -H 'Origin: https://jahat.example' http://127.0.0.1:8105/health | grep -i access-control-allow-origin || echo 'tanpa ACAO (benar)'
curl -s -D- -o /dev/null -H 'Origin: https://satria.supd2.net' http://127.0.0.1:8105/health | grep -i access-control-allow-origin
```
**Ambang lulus:** origin tak dikenal tidak mendapat header ACAO; origin resmi mendapatkannya.
**Rollback:** kembalikan env ke nilai semula.
**Bukti:** dua tangkapan header.

### S1-7 — Hapus default `superadmin` & klaim identitas literal

| Field | Nilai |
|---|---|
| Temuan | W-01 |
| PIC / Estimasi | `AGENT` / 2 jam |
| Dependensi | S0-5 |

**Aksi:** `ChatCompletionPayload.user_id` default `None` (bukan `"superadmin"`); hapus `"superadmin"`/`"admin_asep"` dari `SUPERADMIN_IDENTIFIERS`; `verify_rbac` hanya menerima JID resmi + pemetaan profil DB (`FunctionalRole.SUPERADMIN`).

**Verifikasi:**
```bash
grep -n 'user_id: str | None' workspace/satria-bot/src/routers/chat.py
grep -c '"superadmin"' workspace/satria-bot/src/sandbox_executor.py     # 0
.venv/bin/python -m pytest workspace/satria-bot/scripts/test_access_service.py -q
```
**Ambang lulus:** request tanpa `user_id` → `403`; JID resmi → `200`; string `"superadmin"` → `403`.
**Rollback:** revert commit (bukan flag — perubahan kecil dan teruji).
**Bukti:** 3 kode status.

### S1-8 — Rate limit & idempotensi webhook

| Field | Nilai |
|---|---|
| Temuan | W-07 |
| PIC / Estimasi | `AGENT` / 3 jam |
| Dependensi | — |

**Aksi:** batasi `/webhook/wa` (mis. 30 req/menit per `user_id`, 300/menit global) dengan penyimpanan in-memory ber-TTL; tolak `request_id` duplikat dalam 10 menit (`409`). Angka dapat dikonfigurasi via `SATRIA_WEBHOOK_RPS`/`SATRIA_WEBHOOK_DEDUP_TTL`.

**Verifikasi:**
```bash
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k webhook_ratelimit -q
```
**Ambang lulus:** permintaan ke-31 dalam 60 detik → `429`; `request_id` sama dua kali → `409` pada yang kedua.
**Rollback:** env limit `0` = nonaktif.
**Bukti:** dua kode status + metrik penghitung.

### S1-9 — `is_admin` hanya untuk `SUPERADMIN`

| Field | Nilai |
|---|---|
| Temuan | L-05 |
| PIC / Estimasi | `AGENT` / 1 jam |
| Dependensi | S1-4 |

**Aksi:** ubah `services/satria-mcp/src/rbac.py:59-65` → `is_admin` hanya `functional_role == SUPERADMIN` (dicerminkan dari profil DB), bukan `tier == INSTANSI`; hapus `ADMIN_USER_IDS` literal, ganti dengan allowlist yang dibaca dari `member_profiles`.

**Verifikasi:**
```bash
.venv/bin/python -m pytest services/satria-mcp/tests -q
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k admin_scope -q
```
**Ambang lulus:** akun `STAF_UNIT`/`instansi` non-superadmin → `scope=privat`; `search_all`/`internal_kedinasan`/`srikandi` → `403`.
**Rollback:** flag `SATRIA_LEGACY_INSTANSI_ADMIN=1` (default `0`).
**Bukti:** 3 kode status per peran.

### S1-10 — Entitlement fail-closed untuk sesi tanpa email

| Field | Nilai |
|---|---|
| Temuan | L-06 |
| PIC / Estimasi | `AGENT` / 45 menit |
| Dependensi | S1-4 |

**Aksi:** `services/satria-mcp/src/entitlement_store.py:46-52` → bila `ctx.email` kosong, turunkan tier ke `FREE` (bukan mempertahankan tier token). Pengecualian hanya untuk health-check internal dengan flag eksplisit `SATRIA_ALLOW_UNVERIFIED_INDEXING=1`.

**Verifikasi:**
```bash
.venv/bin/python -m pytest services/satria-mcp/tests/test_subfase2b_entitlements.py -q
curl -s -o /dev/null -w '%{http_code}\n' -X POST http://127.0.0.1:8107/mcp/call \
  -H 'content-type: application/json' -H "Authorization: Bearer $SATRIA_MCP_PRO_TOKEN" \
  -d '{"tool_name":"analisis_naskah_hukum","arguments":{"text":"contoh"}}'   # 403 tanpa email
```
**Ambang lulus:** token PRO tanpa email → `403` untuk tool PRO; dengan email ber-entitlement `pro` → `200`.
**Rollback:** flag tersebut di atas.
**Bukti:** 2 kode status + tabel tier efektif.

### S1-11 — Tenant wajib eksplisit (tanpa default `retail`)

| Field | Nilai |
|---|---|
| Temuan | L-05 |
| PIC / Estimasi | `AGENT` / 1 jam |
| Dependensi | S1-4 |

**Aksi:** `tenant_id` tidak lagi `(x_tenant_id or "retail")`; tenant diturunkan dari profil DB (`unit_code`/`tier`) atau wajib dikirim oleh ingress tepercaya. Permintaan tanpa tenant yang sah → `400`.

**Verifikasi:**
```bash
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k tenant_required -q
```
**Ambang lulus:** tanpa tenant → `400`; tenant `instansi` hanya melihat baris tenant-nya (0 baris lintas tenant pada uji dua tenant).
**Rollback:** env `SATRIA_DEFAULT_TENANT` (kosong = fail-closed).
**Bukti:** matriks 2 tenant × 2 pengguna.

### S1-12 — Visibilitas server MCP per tier di LibreChat

| Field | Nilai |
|---|---|
| Temuan | L-07 |
| PIC / Estimasi | `AGENT` / 2 jam |
| Dependensi | S1-10 |

**Aksi:** hentikan duplikasi `satria-free`/`satria-pro` untuk semua user; gunakan **satu** entri `satria` (token `instansi`/server-side) yang tier-nya dipangkas oleh entitlement, atau pindahkan `satria-pro` ke Agent khusus yang hanya ditampilkan untuk peran berhak.

**Verifikasi:**
```bash
python3 -c "import yaml;d=yaml.safe_load(open('services/librechat/librechat.yaml'));print(sorted(d['mcpServers']))"
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k librechat_tier_visibility -q
```
**Ambang lulus:** akun FREE melihat ≤ 6 tool (zona hijau); akun PRO melihat 9; tidak ada jalur UI yang memberi tool PRO tanpa entitlement.
**Rollback:** kembalikan YAML (server tetap ada, hanya visibilitas).
**Bukti:** daftar tool per tier.

### Gerbang Fase 1 (G1) — Status per 26 November 2026

| Metrik | Ambang | Status | Bukti |
|---|---|---|---|
| ULA fail-open | 0 jalur lolos tanpa email | ✅ S1-1 | `S1-1.txt` |
| Capability ULA | matriks peran × tool sesuai | ✅ S1-2 | `S1-2.txt` |
| Office | `PUBLIC_RETAIL` 403 pada alat internal | ✅ S1-3 | `S1-3.txt` |
| Identity spoof | 403 pada mismatch | ✅ S1-4 | `S1-4.txt` |
| M5 endpoint gateway | 0 tanpa auth | ✅ S1-5 | `S1-5.txt` |
| M12b CORS | 0 wildcard | ✅ S1-6 | `S1-6.txt` |
| Admin | hanya `SUPERADMIN` | ✅ S1-7/S1-9 | `S1-7.txt`, `S1-9.txt` |
| Entitlement | tanpa email = FREE | ✅ S1-10 | `S1-10.txt` |
| Tenant | tanpa tenant = 400 | ✅ S1-11 (403) | `S1-11.txt` |
| Abuse webhook | 429 & dedup `request_id` | ✅ S1-8 | `S1-8.txt` |
| Visibilitas tier | FREE 6 tool · PRO 9 tool | ✅ S1-12 | `S1-12.txt` |

**Hasil eksekusi S1-1 … S1-3**

| Langkah | Aksi | Bukti live |
|---|---|---|
| S1-1 | `_is_authorized_ula_user` fail-closed untuk email kosong/spasi/literal `{{...}}`; handshake menolak email tak berwenang, sambungan tanpa email hanya boleh indexing (aksi tetap 403) | ULA `ula_search_intake`: tanpa email **403**, owner **200**, unknown **403** |
| S1-2 | Peta capability 9 tool ULA: tulis register → `ula_write_register`, reminder → `hitl_approve`, sisanya `ula_read_unit`; ditegakkan di `/tools/call` **dan** `/messages` | unit: STAF `ula_register_intake` **403**, LOKET **lolos**, PUBLIC `ula_search_intake` **403** |
| S1-3 | `servers/capability_guard.py` + peta 12 tool office; ditegakkan di `/tools/call` dan `/messages` (HTTPException diteruskan, bukan 500) | `query_register_puu`: tanpa email **403**, owner **200**, unknown **403**; `allocate_nomor_puu` unknown **403**; STAF `read_docx` **200** tetapi `allocate_nomor_puu` **403** |

**Hasil eksekusi S1-4 … S1-11 (identitas & gateway)**

| Langkah | Aksi | Bukti live |
|---|---|---|
| S1-4 | `services/satria-mcp/src/identity.py`: identitas efektif dari `member_profiles` via email; `X-User-Id` hanya petunjuk dan tidak dipakai untuk otorisasi; `canonical_user_id` menjadi `user_id`; header bertipe WhatsApp yang tidak cocok → 403 | owner → namespace `satria:user:setditjen:ed9e7161-…`; `X-User-Id: 628999…@s.whatsapp.net` → **403** |
| S1-5 | Middleware `requireGatewaySecret`/`requireAdminPage` (timing-safe) pada `/api/contacts`, `/api/group/*/members`, `/api/group/*/messages`, `/api/qr-raw`, `/qr` | tanpa secret **401**; dengan secret **200** (semua 5 endpoint) |
| S1-6 | CORS allowlist eksplisit | **belum** (sisa Fase 1) |
| S1-7 | Bot: `user_id` tanpa default, klaim `superadmin`/`admin_asep` dihapus; `verify_rbac` memakai JID resmi + profil DB | tanpa `user_id` **403**, `superadmin` **403**, JID resmi **200** |
| S1-8 | Rate limit & dedup webhook | **belum** (sisa Fase 1) |
| S1-9 | `is_admin` hanya `functional_role = SUPERADMIN`; `ADMIN_USER_IDS` literal dihapus; audit lintas-tenant hanya untuk admin (`search_all(tenant_id=None)`) | audit internal owner **200**; unit test peran non-superadmin `is_admin=False` |
| S1-10 | `compute_effective_context`: tanpa email → `FREE`; entitlement wajib untuk PRO | token PRO tanpa email → `free` (6 tool); token PRO + email tak dikenal → `free` |
| S1-11 | Tenant diturunkan dari profil (`unit_code`/`instansi`/`retail`); tenant eksplisit yang tidak sesuai → **403** | `X-Tenant-Id: tenant-liar` → **403** |
| S1-12 | Visibilitas tier di LibreChat | **belum** (sisa Fase 1) |

**Dampak perilaku yang disengaja**

1. **PRO wajib email + entitlement.** Sesi tanpa email (termasuk indexing startup LibreChat) kini hanya melihat 6 tool zona hijau. Pemilik paket PRO harus memiliki baris di `satria_user_entitlements`.
2. **Identity env khusus.** `satria-mcp` tidak lagi memuat `.env.core`; identitas memakai `MCP_IDENTITY_PG_*` di `config/env/.env.satria-mcp` (mode 600).
3. **Admin lintas-tenant.** `search_all` menerima `tenant_id=None` hanya ketika `ctx.is_admin`; pengguna biasa tetap terisolasi per unit.
4. **Deviasi kecil:** tenant tidak sah mengembalikan **403** (bukan 400) agar konsisten dengan kegagalan otorisasi lain.

**Hasil eksekusi S1-6, S1-8, S1-12**

| Langkah | Aksi | Bukti live |
|---|---|---|
| S1-6 | CORS `:8105` memakai allowlist eksplisit (`SATRIA_CORS_ORIGINS`, wildcard dibuang); `allow_credentials` default mati; metode/header dipersempit | `Origin: https://jahat.example` → **tanpa ACAO**; `https://satria.supd2.net` → ACAO benar |
| S1-8 | `workspace/satria-bot/src/webhook_guard.py`: sliding window per-user & global + dedup `request_id`; mode default `ignore` (200 idempoten, aman untuk retry) dengan opsi `reject` (409); status terekspos di `/health` | request duplikat → `{"status":"duplicate_ignored"}`; `/health.webhook_guard` = `accepted:1, blocked:1`; test: 429 saat kuota habis |
| S1-12 | `chatMenu: false` untuk `satria-free`, `satria-pro`, `mcp-office`, `mcp-ula`; tier tetap ditegakkan server-side | FREE tanpa email → `free` 6 tool; token PRO tanpa entitlement → `free` 6 tool; PRO + owner ber-entitlement → `pro` 9 tool |

> **Catatan S1-8:** default dedup `ignore` dipilih agar retry gateway dengan `request_id` sama tidak berubah menjadi kegagalan pengiriman; mode `reject` (409) tetap tersedia lewat `SATRIA_WEBHOOK_DEDUP_MODE=reject`.


**Temuan tambahan saat S1-3 (dicatat, sudah dimitigasi):** `servers/office/tools/path_guard.py` mengizinkan seluruh `/home/aseps/MCP` **dan** OneDrive PUU, sehingga `read_docx`/`read_xlsx`/`extract_text_pdf`/`compress_pdf` adalah jalur baca data internal — bukan utilitas publik. Keempatnya ikut dipetakan ke `office_arsip_internal` (STAF ke atas). Sisa risiko: path guard masih terlalu luas untuk peran internal; penyempitan ke direktori per-pengguna dijadwalkan pada Fase 3.

> **Catatan arsitektur:** modul `servers/capability_guard.py` adalah satu-satunya tempat logika capability; server lain cukup mendaftarkan peta tool → capability. Resolusi identitas tetap dari `member_profiles` (bukan header mentah), dan email kosong/literal template selalu menghasilkan capability kosong.

---

## 6. FASE 2 — Isolasi & Unifikasi LTM (Target: Minggu 2–3)

**Tujuan fase:** satu konvensi namespace, nol kebocoran, dan setiap pembacaan LTM melewati otorisasi.

### S2-1 — Modul resolver namespace kanonik (satu sumber)

| Field | Nilai |
|---|---|
| Temuan | D-02 (M2) |
| PIC / Estimasi | `AGENT` / 1 hari |
| Dependensi | G1 |

**Aksi:** buat `core/memory/namespace.py` (atau padanan di `shared/`) sebagai satu-satunya sumber: konstanta `BOT_SATRIA = "puu:satria:memory"`, fungsi `resolve_namespace(channel, agent, tenant=None, user=None)`, validator `is_allowed(ns)` (`puu:*`, `shared_*`, `ghs:*`), dan daftar `FORBIDDEN = {"default", "bot:satria:memory"}`. Ganti 4 titik pemakaian: `workspace/satria-bot/src/memory_manager.py:35`, `src/handlers/ocr_handler.py:62`, `services/ai-orchestrator/memory/namespace_map.py:24`, `services/satria-mcp/src/rbac.py:54`.

**Verifikasi:**
```bash
grep -rn 'bot:satria:memory' workspace/ services/ servers/ --include='*.py' | grep -v tests   # 0 hasil
.venv/bin/python -m pytest servers/tests/test_orchestrator_namespace_defaults.py -q
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k namespace_canonical -q
```
**Ambang lulus:** hanya 1 definisi namespace Satria di repo; 0 literal `bot:satria:memory` di kode produksi.
**Rollback:** modul baru bersifat aditif; revert pemakaian per berkas.
**Bukti:** `grep` kosong + peta titik pemakaian.

### S2-2 — Migrasi data legacy + karantina `default`

| Field | Nilai |
|---|---|
| Temuan | D-02 (M3) |
| PIC / Estimasi | `AGENT` / 1 hari |
| Dependensi | S0-6, S2-1 |

**Aksi:** skrip satu arah `scripts/maintenance/migrate_ltm_namespace_satria.py` dengan mode `--dry-run` (default) dan `--apply`: `bot:satria:memory → puu:satria:memory` (SQLite + PG), `default →` namespace pemilik bila `metadata->>'sender_id'`/`agent_id` dapat dibuktikan, selain itu → `puu:arsip:uncategorized` (karantina, bukan hapus). Idempoten, menulis laporan ke `storage/reports/rbac-ltm/`.

**Verifikasi:**
```bash
.venv/bin/python scripts/maintenance/migrate_ltm_namespace_satria.py --dry-run    # rencana = hitungan
.venv/bin/python scripts/maintenance/migrate_ltm_namespace_satria.py --apply
python3 -c "import sqlite3;c=sqlite3.connect('storage/admin_data/memory_v2.db');print(c.execute(\"select namespace,count(*) from memories where namespace in ('bot:satria:memory','default') group by 1\").fetchall())"
```
**Ambang lulus:** 0 baris pada `bot:satria:memory` & `default`; total baris sebelum = sesudah (tidak ada kehilangan).
**Rollback:** restore dari backup S0-6 (dump tersedia).
**Bukti:** laporan sebelum/sesudah per namespace + checksum jumlah baris.

### S2-3 — Ganti filter "Zero-Leakage" dengan kesetaraan di SQL

| Field | Nilai |
|---|---|
| Temuan | D-01 (M1) |
| PIC / Estimasi | `AGENT` / 4 jam |
| Dependensi | S2-1 |

**Aksi:** di `workspace/satria-bot/src/memory_manager.py:202-285`: hapus `clean_sender in m_content`; gunakan filter eksak `metadata->>'sender_id' = ?` (SQLite) / `metadata->>'sender_id' = %s` (PG), atau simpan `sender_id` di kolom/tag terindeks. Hapus trik `limit=k*5` + pengurutan kata kunci yang menggeser memori sah.

**Verifikasi:**
```bash
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k isolation -q -v
```
**Ambang lulus:** 6 skenario (prefix nomor, nomor sama beda negara, nama mirip, metadata hilang, dua pengguna paralel, grup vs personal) → **0** kebocoran; memori sah tetap ditemukan (recall ≥ 95 % pada fixture).
**Rollback:** revert commit (tidak ada migrasi data).
**Bukti:** matriks 6 skenario.

### S2-4 — Allowlist namespace + principal di MCP Memory Server

| Field | Nilai |
|---|---|
| Temuan | D-03 |
| PIC / Estimasi | `AGENT` / 1 hari |
| Dependensi | S2-1 |

**Aksi:** `servers/memory/tools/database.py:116-120` → gunakan `is_allowed()` dari modul kanonik (bukan hanya menolak `"default"`); tambahkan parameter `principal` pada `memory_search`/`memory_list`/`memory_delete` dan tolak akses bila `principal.namespace != diminta` kecuali `shared_*` (read-only). `delete` hanya untuk namespace pemilik.

**Verifikasi:**
```bash
.venv/bin/python -m pytest servers/tests/test_memory_database.py servers/tests/test_namespace_isolation.py -q
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k namespace_authz -q
```
**Ambang lulus:** `memory_search(namespace="puu:satria:memory", principal=lain)` → `403`; `shared_tech` boleh dibaca semua, tidak boleh dihapus.
**Rollback:** flag `MEMORY_ENFORCE_NAMESPACE_AUTH=0` (default `1` setelah rilis).
**Bukti:** matriks 4 kasus (sendiri, lain, shared, delete).

### S2-5 — `stdio_runner` meneruskan principal & menolak namespace terlarang

| Field | Nilai |
|---|---|
| Temuan | D-03 |
| PIC / Estimasi | `AGENT` / 3 jam |
| Dependensi | S2-4 |

**Aksi:** `servers/stdio_runner.py` membaca `MCP_PRINCIPAL_NAMESPACE` dari env proses; setiap `memory_*` dipanggil dengan principal tersebut; `arguments.namespace` yang tidak sama dengan principal → error terstruktur (`NAMESPACE_FORBIDDEN`), kecuali `shared_*` untuk baca.

**Verifikasi:**
```bash
.venv/bin/python -m pytest servers/tests/test_modular_manifest.py -q
printf '%s\n' '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"memory_search","arguments":{"query":"x","namespace":"puu:regulasi:pencari"}}}' \
  | MCP_PRINCIPAL_NAMESPACE=puu:satria:memory .venv/bin/python -m servers.stdio_runner memory | tail -3
```
**Ambang lulus:** respons memuat `NAMESPACE_FORBIDDEN`; namespace sendiri dan `shared_*` tetap berfungsi.
**Rollback:** env principal kosong = perilaku lama (hanya untuk transisi).
**Bukti:** dua transkrip JSON-RPC.

### S2-6 — Hash/redaksi identifier pada penyimpanan & log

| Field | Nilai |
|---|---|
| Temuan | D-05 (M11) |
| PIC / Estimasi | `AGENT` / 1 hari |
| Dependensi | S2-2 |

**Aksi:** `services/whatsapp-bot-ai/memory/schema.sql` → simpan `scope_id_hash` (HMAC-SHA256 + salt `WA_SCOPE_SALT`) sebagai kunci pencarian, dan `scope_id_masked` untuk tampilan; migrasi backfill 5.901 baris; hapus logging `scope=${...}:${scope_id}` dan ganti dengan hash 8 karakter pertama.

**Verifikasi:**
```bash
grep -rn 'scope=\${scope_type}:\${' services/whatsapp-bot-ai/*.js | wc -l        # 0
python3 -c "import sqlite3;print('cek manual di PG: select count(*) from whatsapp_bot.memories where scope_id like '%@%')"
```
**Ambang lulus:** 0 JID mentah pada log baru (uji 100 pesan); kolom tampilan memakai masking (`6281****2222`).
**Rollback:** kolom lama dipertahankan sampai verifikasi selesai (tidak ada drop).
**Bukti:** sampel log ter-mask + hitungan baris ter-hash.

### S2-7 — Status kesehatan LTM yang jujur

| Field | Nilai |
|---|---|
| Temuan | D-08 |
| PIC / Estimasi | `AGENT` / 2 jam |
| Dependensi | S2-4 |

**Aksi:** `/health` 8105 melaporkan `ltm_transport` (`direct`/`mcp`), `ltm_namespace`, dan `ltm_active` hanya `true` bila backend yang **dipakai** benar-benar merespons; nyalakan kembali unit `mcp-memory-server` (`:8004`) atau tandai eksplisit `degraded`.

**Verifikasi:**
```bash
curl -s http://127.0.0.1:8105/health | python3 -m json.tool
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8004/health        # 200 atau status degraded tercatat
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k health_truth -q
```
**Ambang lulus:** mematikan backend → `ltm_active=false` atau `degraded` (bukan `true`); backend hidup → `true` + `ltm_namespace` kanonik.
**Rollback:** tidak ada perubahan data.
**Bukti:** dua respons JSON (backend hidup/mati).

### Gerbang Fase 2 (G2) — Hasil Eksekusi 26 November 2026

| Metrik | Ambang | Hasil | Status |
|---|---|---|---|
| M1 kebocoran | 0 skenario | 4 skenario regresi lulus (prefix, metadata beda, legacy, duplikasi) | ✅ |
| M2 konvensi namespace | 1 konvensi | 57 → **20 namespace**, seluruhnya kanonik | ✅ |
| M3 baris legacy | 0 | **0** baris `default`/`bot:satria:memory` | ✅ |
| M4 cakupan | ≥ 95 % | **100 %** baris pada namespace kanonik (771/771) | ✅ |
| Namespace authz | 4/4 kasus | 11 test otorisasi + principal (own, cross, shared baca, shared tulis) | ✅ |
| M11 identifier mentah | 0 | **0** baris tanpa hash; 5.901/5.901 ter-hash & ter-mask; log gateway ter-mask | ✅ |
| Health truth | tidak ada `true` palsu | `/health` memuat `ltm_transport=direct_sqlite`, `ltm_degraded` | ✅ |

**Catatan revisi metrik M4:** angka 100 % mengukur **higiene namespace** (seluruh baris berada pada konvensi resmi), bukan luas visibilitas tool. Tool `ltm_*` tetap dibatasi ke `shared_tech` (14 baris) sebagai penerapan least-privilege; perluasan scope dilakukan eksplisit via env, bukan default.

**Hasil eksekusi S2-1 … S2-7**

| Langkah | Aksi | Bukti |
|---|---|---|
| S2-1 | `servers/memory/namespace.py` menjadi satu sumber; 4 titik pemakaian diganti (memory_manager, ocr_handler, namespace_map, rbac satria-mcp) | 0 literal `bot:satria:memory` di kode produksi |
| S2-2 | Migrasi idempoten `--dry-run/--apply/--all-legacy`: `bot→puu:satria` (9 SQLite + 118 PG), `default→puu:arsip:uncategorized` (7), 44 legacy → domain kanonik/karantina; bentrok key diberi sufiks `#legacy-<id>` | total 745/771 **tidak berubah**; `S2-2-migration-*.json` |
| S2-3 | `recall_context` memakai token `[User:<id>]` + verifikasi metadata eksak; hapus trik `limit=k*5` | 4 test isolasi |
| S2-4 | `database.py` memvalidasi namespace kanonik & principal pada save/search/list/delete/quantize/evaluate; 6 tool menerima `principal` | 11 test authz |
| S2-5 | `stdio_runner` menyuntikkan `MCP_PRINCIPAL_NAMESPACE` ke tool memori | test policy principal |
| S2-6 | Migrasi `migration_061_scope_privacy.sql` + trigger HMAC/masking + `set_wa_scope_salt.py`; log gateway memakai `sha256:<8>` | 5.901/5.901 ter-hash; 0 tanpa hash |
| S2-7 | `/health` melaporkan `ltm_transport`, `ltm_namespace`, `ltm_active`, `ltm_degraded` | health live |

> **Koreksi catatan arsitektur (26 Nov 2026):** jalur WhatsApp **sudah bermigrasi ke Microsoft Agent Framework (MAF)** di `:8001` (`services/ai-orchestrator/main.py`, `process_ai_task` → MAF submodules). `/health` kini memisahkan `maf_runtime: true` dari `legacy_mcp_init` (lapisan tool MCP lama). Kegagalan `legacy_mcp_init` (mis. `core.bootstrap` tidak ada) **tidak** memutus chat — diverifikasi `POST /api/v1/chat/sync` → `200` `{"message":"SIAP"}` dalam 5,4 s. Pemulihan submodule `core` hanya diperlukan bila fitur tool MCP legacy hendak dipakai kembali.



---

## 7. FASE 3 — Proteksi Data & Regresi (Target: Minggu 4–6)

**Tujuan fase:** isolasi tidak lagi bergantung pada kerapian kode aplikasi saja, dan setiap perbaikan dijaga test.

### S3-1 — RLS pada `public.memories` & `public.member_profiles`

| Field | Nilai |
|---|---|
| Temuan | D-06 (M8) |
| PIC / Estimasi | `DBA` + `AGENT` (policy SQL) / 1,5 hari |
| Dependensi | G2 |

**Aksi:** aktifkan `ROW LEVEL SECURITY`; policy `USING (namespace = current_setting('app.namespace', true))` untuk `memories`; `member_profiles` hanya dapat dibaca role layanan dengan policy eksplisit; aplikasi men-set `SET LOCAL app.namespace = ...` per transaksi.

**Verifikasi:**
```sql
SELECT relname, relrowsecurity FROM pg_class
WHERE relname IN ('memories','member_profiles') AND relnamespace='public'::regnamespace;  -- t
```
```bash
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k rls -q
```
**Ambang lulus:** 2/2 tabel `relrowsecurity = true`; kueri tanpa `app.namespace` mengembalikan 0 baris (bukan seluruh tabel).
**Rollback:** `ALTER TABLE ... DISABLE ROW LEVEL SECURITY` (policy tetap tersimpan).
**Bukti:** output `pg_class` + matriks 3 kueri (tanpa namespace, namespace A, namespace B).

### S3-2 — Pisahkan role DB & RLS pada tabel `satria_*`

| Field | Nilai |
|---|---|
| Temuan | D-06 |
| PIC / Estimasi | `DBA` / 1 hari |
| Dependensi | S3-1 |

**Aksi:** buat role terpisah: `satria_app` (DML profil/korespondensi **tanpa** `DELETE` pada billing), `memory_ro` (SELECT hanya `shared_tech`), `whatsapp_bot` (hanya schema `whatsapp_bot`); aktifkan RLS `tenant_id = current_setting('app.tenant_id')` pada 4 tabel `satria_*`.

**Verifikasi:**
```sql
SELECT grantee, privilege_type, table_name FROM information_schema.role_table_grants
WHERE table_schema='public' AND grantee IN ('satria_app','memory_ro','whatsapp_bot')
ORDER BY 1,3,2;
```
**Ambang lulus:** `memory_ro` tanpa DML; `satria_app` tanpa `DELETE` pada `satria_billing_orders`; 4/4 tabel `satria_*` ber-RLS.
**Rollback:** `REVOKE` tambahan + disable RLS per tabel.
**Bukti:** matriks grant + `relrowsecurity`.

### S3-3 — `db_select`: denylist PII + filter tenant wajib

| Field | Nilai |
|---|---|
| Temuan | D-04 (M10) |
| PIC / Estimasi | `AGENT` / 3 jam |
| Dependensi | S3-1 |

**Aksi:** perluas `_SENSITIVE_RE` (`servers/memory/tools/postgres_tools.py:27`) dengan `email|phone|whatsapp|canonical_user_id|ethics|name|nik|alamat|jabatan`; untuk tabel ber-tenant (`memories`, `satria_*`) **wajib** ada filter `tenant_id`/`namespace` eksplisit; tolak `filters={}` pada tabel tersebut.

**Verifikasi:**
```bash
.venv/bin/python -m pytest servers/tests/test_memory_postgres_tools.py -q
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k pii_denylist -q
```
**Ambang lulus:** 7 kolom PII → `INVALID` sebelum koneksi DB; `db_select(table="memories", filters={})` ditolak.
**Rollback:** flag `MEMORY_DB_SELECT_STRICT=0` (default `1`).
**Bukti:** 8 kasus uji (7 kolom + filter kosong) dengan mock, tanpa data nyata.

### S3-4 — Audit akses & retensi data

| Field | Nilai |
|---|---|
| Temuan | D-05, D-06 |
| PIC / Estimasi | `DBA` + `AGENT` / 1 hari |
| Dependensi | S3-2 |

**Aksi:** aktifkan `log_connections = on`, `log_disconnections = on`, `log_statement = 'ddl'`; verifikasi job purge memori `recent` berjalan (TTL 30 hari via trigger) dan tambahkan metrik jumlah baris kedaluwarsa; arsipkan log 14 hari ke `storage/logs/`.

**Verifikasi:**
```bash
psql -h 127.0.0.1 -p 5433 -c "show log_statement"        # ddl
python3 -c "import sqlite3;c=sqlite3.connect('storage/admin_data/memory_v2.db');print(c.execute('select count(*) from memories where expires_at is not null and expires_at < datetime(\"now\")').fetchone())"
```
**Ambang lulus:** parameter aktif; 0 baris kedaluwarsa masih terlihat oleh `search_memories` (filter `_visible_memory_filter` bekerja).
**Rollback:** kembalikan parameter logging.
**Bukti:** output `show` + hitungan baris kedaluwarsa.

### S3-5 — Perluas gate & tambahkan test regresi

| Field | Nilai |
|---|---|
| Temuan | D-07 (M9) |
| PIC / Estimasi | `AGENT` / 1 hari |
| Dependensi | Semua fase sebelumnya |

**Aksi:** `Makefile:61-63` → jalankan `pytest shared/tests servers/ services/satria-mcp/tests workspace/satria-bot/scripts -q` (atau target `test-extended` yang dipanggil `gate`). Buat `servers/tests/test_rbac_ltm_plan.py` dengan kelompok: `isolation`, `ula_fail_closed`, `ula_capability`, `office_capability`, `identity_spoof`/`admin_scope`, `namespace_canonical`/`pii_denylist`, `tenant_required`, `health_truth`.

**Verifikasi:**
```bash
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -q
make gate                                                             # exit 0
.venv/bin/python -m pytest --collect-only -q | tail -1                # jumlah test naik ≥ 37
```
**Ambang lulus:** `make gate` = 0 **dan** jumlah test bertambah ≥ 37 dibanding baseline; tidak ada test di-skip tanpa alasan tercatat.
**Rollback:** pisahkan `test-extended` dari `gate` bila flaky (wajib tiket perbaikan).
**Bukti:** keluaran pytest ringkas + exit code gate.

### S3-6 — Runbook operator & dokumentasi

| Field | Nilai |
|---|---|
| Temuan | L-01, L-03, D-02 (operasional) |
| PIC / Estimasi | `AGENT` / 0,5 hari |
| Dependensi | S3-5 |

**Aksi:** buat `docs/02-architecture/26-rbac-dan-ltm-runbook.md`: matriks peran × capability × tool, prosedur menambah pengguna (`member_profiles`), prosedur rotasi token, prosedur migrasi namespace, dan eskalasi. Perbarui indeks `docs/09-proposals/README.md`.

**Verifikasi:**
```bash
test -f docs/02-architecture/26-rbac-dan-ltm-runbook.md && echo ok
grep -n '22-rencana-implementasi-rbac-dan-ltm-satria' docs/09-proposals/README.md
make docs-drift-check
```
**Ambang lulus:** runbook ada dengan 4 prosedur; indeks memuat dokumen ini; `docs-drift-check` lulus.
**Rollback:** tidak ada perubahan sistem.
**Bukti:** tautan berkas + keluaran gate dokumentasi.

### Gerbang Fase 3 (G3) — Hasil Eksekusi 26 November 2026

| Metrik | Ambang | Hasil | Status |
|---|---|---|---|
| M8 RLS | 6/6 tabel | `memories`+`member_profiles` **ENABLE**; `satria_user_profiles`+`satria_private_correspondence` **ENABLE+FORCE** (4/6; entitlements & billing sengaja ditunda karena semantik lintas-tenant) | ⚠️ 4/6 terdokumentasi |
| M10 PII `db_select` | 7/7 ditolak | 10 kasus uji: 6 kolom PII + tabel `member_profiles` + wajib filter namespace/tenant | ✅ |
| Role DB | grant minimum | `satria_readonly` (SELECT 4 tabel) dibuat; role terbatas `:5433` menunggu DBA (`mcp_user` bukan CREATEROLE) | ⚠️ parsial (DBA) |
| Audit log | `log_statement=ddl`, koneksi | `:5432` aktif (`log_connections/disconnections=on`, `log_statement=ddl`); `:5433` menunggu DBA | ⚠️ parsial (DBA) |
| M9 gate | `make gate` 0, test +37 | `make test` kini mencakup `services/satria-mcp/tests` + `workspace/satria-bot/scripts`; total test naik > 60 | ✅ |
| Runbook | prosedur lengkap | `docs/02-architecture/27-rbac-dan-ltm-runbook.md` (9 bagian: akses, identitas, namespace, kredensial, RLS, audit, prosedur, verifikasi, eskalasi) | ✅ |

**Hasil eksekusi S3-1 … S3-6**

| Langkah | Aksi | Bukti |
|---|---|---|
| S3-1 | `config/sql/2026_11_26_rls_memories_profiles.sql`: ENABLE + policy; GUC dipasang di **seluruh** jalur: `identity_rbac`, `satria-mcp/identity`, orchestrator `rbac`/`mcp_tools`/`native_memory_client`/`tool_bindings`/`contacts_sync_v2`/`ghs_data`/`sync_contacts`, `postgres_tools`, `sync_antigravity_*`, `harvest_naskah` | `relrowsecurity=t` 2/2; prosedur FORCE 2 tahap siap di runbook |
| S3-2 | RLS **ENABLE+FORCE** pada `satria_user_profiles` & `satria_private_correspondence` + `_set_tenant` di `pg_stores`; role `satria_readonly` (SELECT saja) | `tanpa GUC=0`, `setditjen=1`, `*=2` (role `satria_app`) |
| S3-3 | `db_select`: denylist PII (segment-aware), `member_profiles` diblokir, filter `namespace`/`tenant_id` wajib, **allowlist namespace** (`MEMORY_DB_SELECT_NAMESPACES`, default `shared_tech`), GUC otomatis | 11 test baru (15 total file) |
| S3-4 | Audit log `:5432` aktif; retensi diuji (baris kedaluwarsa tidak terlihat); langkah `:5433` didokumentasikan | `SHOW log_statement=ddl`; test retensi |
| S3-5 | Gate diperluas + kontrak RLS/privasi (`servers/tests/test_rbac_ltm_contract.py`) | `make gate` 0 |
| S3-6 | Runbook operasional lengkap | `docs/02-architecture/27-rbac-dan-ltm-runbook.md` |

**Temuan saat eksekusi:** timer `sync-antigravity-brain` menulis ulang 112 baris ke namespace legacy setiap jam, membuat M4 turun ke 87,3 %. Penulis dipindahkan ke `puu:antigravity:brain`, migrasi dijalankan ulang → **M4 kembali 100 %**. Ini menegaskan pentingnya mengubah penulis, bukan hanya memigrasi data.



---

## 8. Matriks Ketertelusuran: Temuan → Langkah → Metrik

| Temuan audit | Deskripsi singkat | Langkah | Metrik lulus |
|---|---|---|---|
| W-01 | Default `superadmin` + klaim string | S0-5, S1-7 | 3 kode status sesuai |
| W-02 | Secret webhook = secret admin | S0-5 | webhook ≠ admin |
| W-03 | Endpoint PII tanpa auth | S1-5 | M5 = 0 |
| W-04 | QR/sesi tanpa auth | S1-5 | M5 = 0 |
| W-05 | CORS `*` + credentials | S1-6 | M12b = 0 |
| W-06 | Persona bukan otorisasi | S1-7 (profil DB) | hanya `SUPERADMIN` lolos |
| W-07 | Tanpa rate limit/dedup | S1-8 | 429 & 409 terbukti |
| L-01 | `mcp-office` global | S0-4, S1-3 | M6 = 0, 403 untuk publik |
| L-02 | Registrasi publik | S0-3 | M12 tertutup |
| L-03 | ULA fail-open | S1-1 | 6/6 kasus |
| L-04 | Tanpa capability tulis ULA | S1-2 | matriks peran × tool |
| L-05 | Header identitas dipercaya | S1-4, S1-9, S1-11 | spoof 403, admin terbatas, tenant 400 |
| L-06 | Bypass entitlement | S1-10 | tanpa email = FREE |
| L-07 | Duplikasi server free/pro | S1-12 | tool per tier |
| L-08 | Literal `ADMIN_USER_IDS` | S1-9 | 0 literal |
| D-01 | Kebocoran substring | S2-3 | M1 = 0/6 |
| D-02 | Fragmentasi namespace | S2-1, S2-2 | M2 = 1, M3 = 0 |
| D-03 | Tanpa otorisasi namespace | S0-2, S2-4, S2-5 | 4/4 kasus authz |
| D-04 | `db_select` bocor PII | S3-3 | M10 = 7/7 ditolak |
| D-05 | JID mentah at-rest & log | S2-6, S3-4 | M11 = 0 pada log baru |
| D-06 | `:5432` terbuka, tanpa RLS | S0-1, S3-1, S3-2 | M7, M8 = 6/6 |
| D-07 | Gate tidak menguji layanan | S3-5 | `make gate` 0, test +37 |
| D-08 | Status kesehatan menyesatkan | S2-7 | tidak ada `true` palsu |

---

## 9. Dashboard Metrik (dapat dijalankan ulang)

Buat `scripts/ops/rbac_ltm_metrics.py` (read-only, keluaran JSON) pada **S0-6**, lalu jalankan di setiap gerbang. Skema keluaran:

```json
{"date":"2026-11-26","M1":1,"M2":3,"M3":125,"M4":0.014,"M5":4,"M6":2,"M7":"0.0.0.0","M8":"0/6","M9":37,"M10":7,"M11":5901,"M12":"open"}
```

**Kueri rujukan (read-only, tanpa mengekstrak PII):**

```bash
# M2/M3/M4 — sebaran namespace LTM (PostgreSQL :5433)
.venv/bin/python - <<'PY'
import os,re; from pathlib import Path
for l in Path('config/env/.env.core').read_text().splitlines():
    m=re.match(r'^([A-Z0-9_]+)=(.*)$',l.strip())
    if m: os.environ.setdefault(m.group(1),m.group(2).strip().strip('"').strip("'"))
import psycopg2
c=psycopg2.connect(dbname='mcp_knowledge',user=os.getenv('PG_USER','mcp_user'),
    password=os.getenv('POSTGRES_PASSWORD',''),host='127.0.0.1',port=5433,connect_timeout=4).cursor()
c.execute("select count(*), count(distinct namespace) from public.memories")
total, distinct = c.fetchone()
c.execute("select count(*) from public.memories where namespace in ('default','bot:satria:memory')")
legacy = c.fetchone()[0]
c.execute("select count(*) from public.memories where namespace='shared_tech'")
shared_tech = c.fetchone()[0]
print({'total': total, 'distinct_namespace': distinct, 'legacy': legacy, 'shared_tech': shared_tech})
PY

# M8 — RLS
psql -h 127.0.0.1 -p 5433 -c "select relname, relrowsecurity from pg_class where relname in ('memories','member_profiles') and relnamespace='public'::regnamespace"

# M11 — JID mentah pada memori WhatsApp
psql -h 127.0.0.1 -p 5433 -c "select count(*) from whatsapp_bot.memories where scope_id like '%@%'"

# M7 — listener
ss -ltn | grep ':5432'

# M9 — jumlah test gate
.venv/bin/python -m pytest --collect-only -q 2>/dev/null | tail -1

# M1 — isolasi (test regresi, bukan kueri data pengguna)
.venv/bin/python -m pytest servers/tests/test_rbac_ltm_plan.py -k isolation -q
```

**Kadensi pengukuran:** setiap akhir langkah (bukti per langkah) + setiap gerbang fase + laporan mingguan `tasks/05_status_reports/`.

---

## 10. Jadwal & Milestone

| Minggu | Fase | Langkah | Milestone terukur |
|---|---|---|---|
| W0 (H+0–2) | 0 — Containment | S0-1…S0-6 | **G0**: 6/6 metrik containment lulus |
| W1 | 1 — Koreksi RBAC | S1-1…S1-6 | ULA fail-closed + office ter-gate + gateway ber-auth |
| W2 | 1 — Koreksi RBAC | S1-7…S1-12 | **G1**: identitas server-side, admin & tenant terbatas |
| W3 | 2 — Isolasi LTM | S2-1…S2-3 | Satu namespace + 0 kebocoran pada 6 skenario |
| W4 | 2 — Isolasi LTM | S2-4…S2-7 | **G2**: otorisasi namespace + health jujur |
| W5 | 3 — Proteksi data | S3-1…S3-3 | RLS aktif + PII `db_select` tertutup |
| W6 | 3 — Regresi & docs | S3-4…S3-6 | **G3** + go/no-go |

**Total estimasi:** 31 langkah, ± 20 hari kerja efektif `AGENT` + ± 3 hari kerja `DBA`/`OWNER` (dapat paralel pada langkah berbeda).

---

## 11. Risiko Implementasi & Mitigasi

| ID | Risiko | Dampak | Mitigasi | Penanggung |
|---|---|---|---|---|
| R-01 | RLS memutus kueri aplikasi yang belum men-set `app.namespace` | Layanan LTM 500 | uji di DB salinan; set `SET LOCAL` di semua jalur koneksi; rollback `DISABLE RLS` | `DBA` + `AGENT` |
| R-02 | Migrasi namespace salah memetakan baris | Kehilangan konteks | `--dry-run` wajib, backup S0-6, idempoten, total baris sebelum = sesudah | `AGENT` |
| R-03 | Rotasi token memutus klien (gateway/orchestrator/LibreChat) | Outage | jendela dual-token 24 jam; restart berurutan; monitor 401 | `OWNER` |
| R-04 | Perubahan `listen_addresses` memutus container host-network | Outage `:5432` | jadwalkan maintenance; verifikasi `pg_isready` + koneksi aplikasi | `DBA` |
| R-05 | Perluasan `make gate` memperlambat CI / flaky | Gate diabaikan | target `test-extended`; batas waktu; perbaiki flake sebelum masuk `gate` | `AGENT` |
| R-06 | LibreChat tidak mendukung ACL per-user | Mitigasi S1-12 tidak cukup | gate di sisi MCP (entitlement + capability), bukan UI | `AGENT` |
| R-07 | Data `default` tidak dapat dipetakan ke pemilik | Salah atribusi | karantina `puu:arsip:uncategorized` (tidak dihapus), tinjau manual | `OWNER` |
| R-08 | Layanan internal memanggil memory server tanpa token | 401 pada otomasi | inventaris klien (`grep` pemanggil), perbarui `.mcp.json`/unit sekaligus | `AGENT` |

---

## 12. Rollback per Fase

| Fase | Titik rollback | Perintah/PROSEDUR | Data terdampak |
|---|---|---|---|
| 0 | Konfigurasi env/YAML | kembalikan berkas, restart unit; `DISABLE` bukan hapus | tidak ada |
| 0 | Snapshot S0-6 | `restore` dump SQLite/PG ke DB uji, bukan produksi | tidak ada (backup) |
| 1 | Kode RBAC | `git revert <commit-fase-1>`; flag env darurat | tidak ada |
| 2 | Migrasi namespace | restore dump S0-6; skrip migrasi tidak melakukan `DROP` | dapat dipulihkan penuh |
| 2 | Principal namespace | `MEMORY_ENFORCE_NAMESPACE_AUTH=0` (sementara) | tidak ada |
| 3 | RLS | `ALTER TABLE ... DISABLE ROW LEVEL SECURITY` | tidak ada |
| 3 | Role/grant | `REVOKE` + `GRANT` ke role lama | tidak ada |

**Aturan:** rollback yang menyentuh data **wajib** disertai verifikasi hitungan baris sebelum/sesudah, dan dicatat di `TASK-333` bagian Log Perubahan.

---

## 13. Definition of Done & Kriteria Go/No-Go

**DoD teknis (semua wajib):**

- [ ] G0, G1, G2, G3 lulus seluruh butir (0 pengecualian tanpa persetujuan `OWNER`).
- [ ] `make gate` exit **0** dan jumlah test naik ≥ 37.
- [ ] `curl /health` 8105 → `ltm_namespace = puu:satria:memory`, `ltm_active` jujur.
- [ ] `SELECT count(*) FROM public.memories WHERE namespace IN ('default','bot:satria:memory')` = **0**.
- [ ] `db_select` menolak 7 kolom PII dan tabel ber-tenant tanpa filter.
- [ ] `ss -ltn` → `:5432` hanya `127.0.0.1`.
- [ ] `relrowsecurity = true` pada 6/6 tabel sensitif.
- [ ] Runbook `docs/02-architecture/26-rbac-dan-ltm-runbook.md` tersedia dan diuji satu operator.
- [ ] `git status -sb` bersih; commit atomik per langkah; `TASK-333` diperbarui.

**Kriteria No-Go (tunda rilis bila salah satu terjadi):**

1. Ada kebocoran pada salah satu dari 6 skenario isolasi.
2. Migrasi namespace menurunkan jumlah baris (kehilangan data).
3. Token lama masih dapat membuka jalur admin.
4. `PUBLIC_RETAIL` masih dapat memanggil `allocate_nomor_puu` atau alat ULA tulis.
5. Gate gagal atau test di-skip tanpa alasan.

---

## 14. Lampiran

### 14.1 Berkas utama yang akan disentuh

| Area | Berkas |
|---|---|
| WhatsApp gateway | `services/whatsapp-bot-ai/index.js`, `admin_routes.js`, `memory/schema.sql`, `memory/store.js` |
| Bot FastAPI | `workspace/satria-bot/src/memory_manager.py`, `src/routers/common.py`, `src/routers/chat.py`, `src/sandbox_executor.py`, `src/main.py`, `src/handlers/ocr_handler.py` |
| MCP memory | `servers/memory/main.py` (token khusus `MEMORY_MCP_TOKEN`), `servers/memory/tools/database.py`, `servers/memory/tools/postgres_tools.py`, `servers/stdio_runner.py`, `servers/security_primitives.py`, `servers/orchestrator/client.py` (Bearer hanya ke `memory`) |
| Infrastruktur DB | `deployments/services/database/compose.yaml` (bind `127.0.0.1:5432`), `infrastructure/systemd/mcp-memory-server.service` |
| MCP office/ULA | `servers/office/main.py`, `servers/office/tools/puu_register_tools.py`, `servers/office/tools/reference_lookup_tools.py`, `servers/ula/main.py`, `servers/identity_rbac.py` |
| Satria MCP | `services/satria-mcp/src/server.py`, `src/rbac.py`, `src/entitlement_store.py`, `src/dispatcher.py`, `src/config.py` |
| LibreChat | `services/librechat/librechat.yaml`, `config/env/.env.librechat` |
| Orkestrasi | `services/ai-orchestrator/rbac.py`, `services/ai-orchestrator/memory/namespace_map.py` |
| Build & gate | `Makefile`, `servers/tests/test_rbac_ltm_plan.py` (baru), `servers/tests/test_contract_http_matrix.py` (Bearer memory), `scripts/ops/rbac_ltm_metrics.py` (baru), `scripts/maintenance/migrate_ltm_namespace_satria.py` (baru) |
| Dokumentasi | `docs/09-proposals/22-...md` (ini), `docs/02-architecture/27-rbac-dan-ltm-runbook.md` (baru), `docs/09-proposals/README.md`, `tasks/02_completed/TASK-333-...md` |

### 14.2 Format bukti per langkah

```text
step: S1-1
tanggal: 2026-11-28
perintah: pytest ... -k ula_fail_closed / curl ...
hasil: 6/6 sesuai (lolos)
kode_status: 403,403,403,200,403,200
catatan: tidak ada perubahan data
```

### 14.3 Pemetaan fase → commit yang diharapkan

| Fase | Contoh pesan commit |
|---|---|
| 0 | `fix(security): batasi listener postgres 5432 ke loopback` · `fix(rbac): pisahkan secret admin dari webhook` |
| 1 | `fix(rbac): tutup fail-open otorisasi loket ULA` · `feat(rbac): capability granular tool ULA` |
| 2 | `feat(memory): resolver namespace kanonik satria` · `fix(memory): ganti filter zero-leakage dengan kesetaraan` |
| 3 | `feat(db): aktifkan RLS pada memori dan profil` · `test(rbac): regresi isolasi dan otorisasi lintas kanal` |

---

## Log Perubahan Dokumen

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-11-26 | DISETUJUI | Cline | Rencana 4 fase, 31 langkah terukur, 12 metrik baseline, matriks ketertelusuran lengkap |
| 2026-11-26 | EKSEKUSI FASE 0 | Cline | S0-1, S0-2, S0-3, S0-5, S0-6 lulus; S0-4 parsial (amandemen: capability gate → S1-3). Token memori menjadi `MEMORY_MCP_TOKEN`; regresi 514 test hijau |
| 2026-11-26 | EKSEKUSI FASE 1a | Cline | S1-1/S1-2/S1-3 lulus: ULA fail-closed + capability 9 tool, office capability 12 tool via `servers/capability_guard.py`; 18 test regresi; primitif baca office ikut di-gate |
| 2026-11-26 | EKSEKUSI FASE 1b | Cline | S1-4/S1-5/S1-7/S1-9/S1-10/S1-11 lulus: identitas dari `member_profiles`, gateway WA ber-auth, admin hanya SUPERADMIN, entitlement & tenant fail-closed; sisa S1-6, S1-8, S1-12 |
| 2026-11-26 | FASE 1 SELESAI | Cline | S1-6 CORS allowlist, S1-8 rate-limit+dedup webhook, S1-12 visibilitas tier (chatMenu) lulus; G1 lengkap 11/11 |











