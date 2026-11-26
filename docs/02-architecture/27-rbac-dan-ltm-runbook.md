# Runbook RBAC & LTM — Satria (WhatsApp, LibreChat, MCP)

> **Tanggal:** 26 November 2026
> **Status:** Aktif — Fase 0–3 terpasang penuh per 26 Nov 2026 (RLS `FORCE` pada `public.*` dan `whatsapp_bot.memories`; `M8_whatsapp_bot_rls=on`)
> **Rujukan:** `docs/09-proposals/22-rencana-implementasi-rbac-dan-ltm-satria.md`, `docs/09-proposals/19-arsitektur-rbac-lintas-kanal-wa-librechat-srikandi-resilience.md`
> **Pemilik operasional:** OWNER (kredensial & keputusan) · DBA (hak/parameter PostgreSQL) · AGENT (kode & verifikasi)

---

## 1. Matriks akses ringkas

| Peran fungsional | Capability utama | Office | ULA | Tier satria-mcp |
|---|---|---|---|---|
| `PUBLIC_RETAIL` | `public_research` | ditolak (kecuali tool presentasi) | ditolak | `free` (6 tool) |
| `STAF_UNIT` | `office_naskah`, `office_arsip_internal`, `ula_read_unit` | baca arsip + tulis naskah | baca | sesuai entitlement |
| `LOKET_ULA` | + `office_nomor_puu`, `ula_write_register` | penomoran resmi | tulis register | sesuai entitlement |
| `PIMPINAN_UNIT` | + `ula_read_all`, `hitl_approve` | baca lintas unit | baca semua | sesuai entitlement |
| `SUPERADMIN` | + `admin_system` | semua | semua | maksimum |

Sumber kebenaran: `servers/identity_rbac.py` (`ROLE_CAPABILITIES`) dan `servers/capability_guard.py`.
Tier efektif = `min(tier token, entitlement aktif)`; **tanpa email → selalu `free`**.

### 1.1 Cakupan path per unit (TASK-336)

`servers/office/tools/path_guard.py` mendelegasikan keputusan ke
`servers/office/path_scope.py` dengan peta `config/office-path-scope.json`.

| Elemen | Perilaku |
|---|---|
| `always_denied` | `config/env`, `storage/backups`, `.git`, `/root`, `/etc` **selalu** 403; daftar minimum tidak dapat dilonggarkan berkas konfigurasi |
| `enforce=false` (status sekarang) | mode log-only: path di luar cakupan dicatat `office_path_scope_would_deny` (basename saja, tanpa PII) lalu tetap dilayani |
| `enforce=true` | path di luar cakupan peran/unit → `unsafe_path` / `PathScopeDenied` |
| Rollback | `OFFICE_PATH_SCOPE_ENFORCE=0` tanpa deploy kode |
| Fail-safe | `enforce=true` **diabaikan** + warning `office_path_scope_enforce_ignored` bila `units` masih kosong |
| Tanpa konteks | runner stdio tidak membawa email → perilaku legacy (batas luar tetap berlaku) |

Cakupan peran: `STAF_UNIT` = unit sendiri + `shared_prefixes`; `PIMPINAN_UNIT` dan
`LOKET_ULA` = seluruh unit + `shared_prefixes`; `SUPERADMIN` = semua prefix global
(kecuali `always_denied`). Identitas diresolusi dari `X-User-Email` pada jalur HTTP
`/tools/call` dan `/messages`; log hanya memuat hash pendek email, bukan alamatnya.

Status 26 Nov 2026: WP1 terpasang dengan `enforce: false`; `units` dan
`shared_prefixes` masih kosong dan menunggu keputusan OWNER untuk WP2.

---

## 2. Alur identitas

```
WhatsApp  → servers/identity_rbac.resolve_unified_profile(whatsapp_id)  ─┐
LibreChat → X-User-Email → services/satria-mcp/src/identity.py          ─┴→ public.member_profiles
```

Aturan yang tidak boleh dilanggar:

1. Identitas **selalu** diresolusi server-side; header `X-User-Id` bukan dasar otorisasi.
2. Header bertipe WhatsApp/LID yang tidak cocok dengan profil → **403**.
3. Email kosong atau literal `{{...}}` → anonim → tier `free`, `is_admin=false`.
4. `tenant_id` diturunkan dari profil; tenant eksplisit yang tidak sesuai → **403**.
5. `is_admin` hanya bila `functional_role = SUPERADMIN`.

---

## 3. Namespace LTM

Konvensi: `puu:{domain}:{agent}`, `ghs:{domain}:{agent}`, atau `shared_{scope}`.
Modul tunggal: `servers/memory/namespace.py` (`BOT_SATRIA = puu:satria:memory`, `QUARANTINE`).

| Aturan | Nilai |
|---|---|
| Namespace terlarang | `default`, `bot:satria:memory` (dialias), `antigravity` |
| Penulisan | wajib kanonik; legacy hanya bila `MEMORY_ALLOW_LEGACY_NAMESPACE=1` |
| Principal stdio | `MCP_PRINCIPAL_NAMESPACE` (disuntikkan `servers/stdio_runner.py`) |
| Mode ketat | `MEMORY_REQUIRE_PRINCIPAL=1` menolak semua tulis tanpa principal |
| Allowlist `db_select` | `MEMORY_DB_SELECT_NAMESPACES` (default `shared_tech`) |

**Migrasi/karantina**

```bash
# pratinjau
.venv/bin/python scripts/maintenance/migrate_ltm_namespace_satria.py --dry-run --all-legacy
# terapkan (butuh backup S0-6; gunakan --force hanya bila darurat)
.venv/bin/python scripts/maintenance/migrate_ltm_namespace_satria.py --apply --all-legacy
# verifikasi
.venv/bin/python scripts/ops/rbac_ltm_metrics.py   # M2/M3/M4
```

Rollback: pulihkan `storage/backups/rbac-ltm/memory_v2-*.db` dan `pg_ltm-*.dump` (S0-6).
Bentrok `(namespace,key)` diselesaikan dengan sufiks `#legacy-<id>`; laporan JSON mencatat pemetaan asal.

---

## 4. Kredensial & rotasi

| Variabel | Fungsi | Lokasi | Dampak rotasi |
|---|---|---|---|
| `WEBHOOK_SECRET` | gateway ↔ orchestrator/bot | `config/env/.env.core` | gateway & webhook harus sinkron |
| `SATRIA_ADMIN_SECRET` | konsol admin/sandbox | `config/env/.env.satria-admin` | klien admin harus diperbarui |
| `MEMORY_MCP_TOKEN` | HTTP MCP memory | `config/env/.env.workspace` | orchestrator (Bearer) & klien HTTP |
| `SATRIA_MCP_{FREE,PRO,INSTANSI}_TOKEN` | tier LibreChat | `config/env/.env.satria-mcp` | LibreChat header |
| `OFFICE_MCP_TOKEN`, `ULA_MCP_TOKEN` | server MCP internal | `config/env/.env.office` | LibreChat servers |
| `WA_SCOPE_SALT` | HMAC `scope_id` | `config/env/.env.messaging` | `--rotate` menghitung ulang hash |
| `WA_MEMORY_PG_DSN` | DSN role `satria_bot` untuk baca/tulis `whatsapp_bot.memories` (skrip ops & orchestrator) | `config/env/.env.memory-bot` (600) | restart konsumen; berkas ini **tidak boleh** memuat `DATABASE_URL` |
| `DATABASE_URL` bot | identitas DB bot WhatsApp | `config/env/.env.whatsapp-bot` (600, `EnvironmentFile` **terakhir** unit bot) | restart `whatsapp-bot-ai` |
| `MCP_IDENTITY_PG_*` | lookup `member_profiles` | `config/env/.env.satria-mcp` | restart satria-mcp |

Prosedur rotasi: (1) tambahkan nilai baru, (2) restart konsumen, (3) verifikasi 200/401, (4) hapus nilai lama.
Jangan pernah menulis nilai ke repo/log; semua berkas env mode `600` dan di-*ignore* Git.

---

## 5. RLS & database

| Klaster | Tabel | Status | Keterangan |
|---|---|---|---|
| `:5433` mcp_knowledge | `public.memories` | **ENABLE + FORCE** (26 Nov 2026 09:34) | tanpa GUC = 0 baris; 801 baris utuh; `app.namespace_all='on'` untuk audit |
| `:5433` | `public.member_profiles` | **ENABLE + FORCE** (26 Nov 2026 09:21) | lookup identitas men-set `app.identity_lookup` |
| `:5433` | `whatsapp_bot.memories` | **ENABLE + FORCE** (26 Nov 2026 13:23) | per-scope `app.wa_scope_hash` (HMAC `scope_id`); lintas-scope `app.identity_lookup='on'`; tanpa GUC = 0 baris **termasuk owner**; view `v_*` `security_invoker=true` |
| `:5432` satria_retail | `satria_user_profiles` | **ENABLE + FORCE** | policy `app.tenant_id` |
| `:5432` | `satria_private_correspondence` | **ENABLE + FORCE** | policy `app.tenant_id` |
| `:5432` | `satria_user_entitlements`, `satria_billing_orders` | **ENABLE + FORCE** (26 Nov 2026 12:20) | tanpa GUC = 0; `app.user_email` = 1; `app.identity_lookup='on'` = 4 |

**Penting — `:5432` adalah container Docker** (`mcp-postgres`), bukan klaster socket lokal.
Perintah yang benar: `docker exec -i mcp-postgres psql -U aseps -d satria_retail …`
(`sudo -u postgres psql -p 5432` akan gagal: socket tidak ada).

**Autentikasi `:5433` (diperketat 26 Nov 2026 — TASK-337).** Baris `local` memakai `peer`
(hanya OS user yang sama) dan host loopback (`127.0.0.1/32`, `::1/128`) memakai `scram-sha-256`.
Konsekuensi operasional:
- `sudo -u postgres psql -p 5433 …` **tetap** berjalan (jalur DBA, peer untuk OS user `postgres`).
- `psql -U <role>` lewat socket **tanpa** `sudo` ditolak → gunakan DSN dari `config/env/.env.*`.
- Password salah kini **ditolak**; jangan berasumsi password lama masih berlaku (dulu lolos karena `trust`).
- Sebelum mengubah `pg_hba` lagi, jalankan preflight:
  `python3 scripts/ops/check_pg_auth_readiness.py --strict` (memastikan semua DSN punya password).

GUC yang dipakai: `app.namespace` (memori), `app.namespace_all` (audit/migrasi), `app.identity_lookup`, `app.tenant_id` (`*` = admin), `app.wa_scope_hash` (isolasi per-scope bot WhatsApp).
Metrik & migrasi lintas-namespace **wajib** `set_config('app.namespace_all','on')`; tanpa itu hasilnya 0 dan menyesatkan.

**Prasyarat aplikasi (sudah dipasang 26 Nov 2026).** Semua jalur produksi men-set GUC:
`servers/identity_rbac.py`, `services/satria-mcp/src/identity.py`, `services/ai-orchestrator/{rbac,contacts_sync_v2,ghs_data,sync_contacts}.py`,
`servers/orchestrator/workflows/tool_bindings.py`, `services/ai-orchestrator/{mcp_tools,memory/native_memory_client}.py`,
`servers/memory/tools/postgres_tools.py`, `scripts/maintenance/sync_antigravity_*.py`, `scripts/harvest_naskah_dinas_memories.py`.

**Tahap 1a — `member_profiles` (paling aman, lakukan lebih dulu)**

```bash
cd /home/aseps/MCP
# 1) backup
set -a; . config/env/.env.core; set +a
PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -h 127.0.0.1 -p 5433 -U mcp_user -d mcp_knowledge \
  -t public.member_profiles -Fc -f "storage/backups/rbac-ltm/pre_force_profiles_$(date +%Y%m%dT%H%M%S).dump"

# 2) terapkan policy + FORCE (butuh superuser kluster sistem)
#    Catatan: SQL dialirkan lewat stdin karena /home/aseps bermode 750 —
#    user postgres tidak dapat membaca berkas langsung (psql -f => Permission denied).
sudo -u postgres psql -p 5433 -d mcp_knowledge -v ON_ERROR_STOP=1 \
  < /home/aseps/MCP/config/sql/2026_11_26_rls_memories_profiles.sql
sudo -u postgres psql -p 5433 -d mcp_knowledge \
  -c "ALTER TABLE public.member_profiles FORCE ROW LEVEL SECURITY;"

# 3) verifikasi flag
sudo -u postgres psql -p 5433 -d mcp_knowledge -c \
  "select relname, relrowsecurity, relforcerowsecurity from pg_class
   where relname='member_profiles';"

# 4) verifikasi fungsional (harus 200 + namespace benar)
curl -s -H "Authorization: Bearer $SATRIA_MCP_INSTANSI_TOKEN" \
  -H "X-User-Email: asepsafrudin@gmail.com" http://127.0.0.1:8107/mcp/tools | head -c 300
```

Rollback: `ALTER TABLE public.member_profiles NO FORCE ROW LEVEL SECURITY;`

**Tahap 1b — `memories` (setelah 1a stabil minimal 24 jam)**

```bash
# backup
PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -h 127.0.0.1 -p 5433 -U mcp_user -d mcp_knowledge \
  -t public.memories -Fc -f "storage/backups/rbac-ltm/pre_force_memories_$(date +%Y%m%dT%H%M%S).dump"
# FORCE
sudo -u postgres psql -p 5433 -d mcp_knowledge \
  -c "ALTER TABLE public.memories FORCE ROW LEVEL SECURITY;"
# verifikasi: ltm_search (MCP) harus tetap berfungsi; db_select hanya shared_tech
.venv/bin/python scripts/ops/rbac_ltm_metrics.py
```

**Pemeriksaan pasca-FORCE (wajib):**

```bash
# identitas & LTM
curl -s -o /dev/null -w '%{http_code}\n' -H "Authorization: Bearer $SATRIA_MCP_INSTANSI_TOKEN" \
  -H "X-User-Email: asepsafrudin@gmail.com" http://127.0.0.1:8107/mcp/tools     # 200
curl -s http://127.0.0.1:8105/health | python3 -c "import sys,json;d=json.load(sys.stdin);print(d['ltm_active'],d['ltm_namespace'])"
# job terjadwal (antigravity) sekali manual
.venv/bin/python scripts/maintenance/sync_antigravity_brain_to_db.py --dry-run
```

Jika ada jalur yang lupa men-set GUC, gejalanya **0 baris/insert ditolak**, bukan error koneksi.
Rollback cepat: `NO FORCE` (data tidak berubah).

**Tahap 2 — `whatsapp_bot.memories` (TASK-334, 26 Nov 2026)**

Prasyarat kode: `services/whatsapp-bot-ai/memory/db.js` (`runWithScope`; hash dihitung di SQL dengan
ekspresi identik trigger `migration_061`) dan `memory/store.js` (15 fungsi per-scope + 9 lintas-scope).
Prasyarat identitas: schema dimiliki `satria_bot`, `mcp_user` tanpa USAGE, kedua view `security_invoker=true`.

```bash
# 1) ENABLE + policy (owner masih bypass, belum mengubah perilaku)
set -a; . config/env/.env.whatsapp-bot; set +a
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 < config/sql/2026_11_26_rls_whatsapp_bot_memories.sql
# 2) uji 1 pesan WhatsApp
# 3) FORCE (owner pun tunduk pada policy)
psql "$DATABASE_URL" -c "ALTER TABLE whatsapp_bot.memories FORCE ROW LEVEL SECURITY;"
```

Verifikasi: tanpa GUC = 0 baris (**termasuk owner**); GUC scope A hanya baris A; bot tetap menulis;
`M8_whatsapp_bot_rls=on` dan `M8_outside_public[].force=true`.
Rollback: `ALTER TABLE whatsapp_bot.memories NO FORCE ROW LEVEL SECURITY;`


---

## 6. Audit logging & retensi

| Klaster | Status | Perintah verifikasi |
|---|---|---|
| `:5432` (container) | aktif: `log_connections=on`, `log_disconnections=on`, `log_statement=ddl` | `docker exec mcp-postgres psql -U aseps -d postgres -c "SHOW log_statement"` |
| `:5433` | **aktif**: `log_connections=on`, `log_disconnections=on`, `log_statement=ddl` (SIGHUP 26 Nov 2026 09:29) | `bash scripts/ops/enforce_rls_and_audit.sh --stage audit-verify` |

Retensi memori: `recent` 30 hari (trigger `expires_at`); baris kedaluwarsa tidak muncul pada `list/search`
(diuji `servers/tests/test_memory_database.py::test_memori_kedaluwarsa_tidak_terlihat`).
Arsipkan log ≥14 hari ke `storage/logs/`.

**Langkah Anda untuk audit log `:5433`** (butuh superuser kluster sistem):

```bash
# 1) aktifkan (berlaku untuk sesi baru)
sudo -u postgres psql -p 5433 -d postgres -v ON_ERROR_STOP=1 \
  -c "ALTER SYSTEM SET log_connections = 'on'" \
  -c "ALTER SYSTEM SET log_disconnections = 'on'" \
  -c "ALTER SYSTEM SET log_statement = 'ddl'" \
  -c "SELECT pg_reload_conf()"

# 2) verifikasi (koneksi baru)
sudo -u postgres psql -p 5433 -d postgres -c \
  "select name, setting from pg_settings
   where name in ('log_connections','log_disconnections','log_statement') order by 1"

# 3) cek ruang disk & rotasi
#    Catatan: logging_collector=off (stderr), tetapi paket Debian menangkapnya ke
#    /var/log/postgresql/postgresql-16-main.log; GUC log_directory/log_filename
#    tidak berlaku dan `pg_current_logfile()` butuh superuser.
df -h /var/log/postgresql
ls -lt /var/log/postgresql | head -3
cat /etc/logrotate.d/postgresql-common

# 3b) bukti isi log — TANPA sudo (user `aseps` ada di grup `adm`)
bash scripts/ops/enforce_rls_and_audit.sh --stage audit-verify
grep 'connection authorized' /var/log/postgresql/postgresql-*-main.log | tail -3
grep 'LOG:  statement:' /var/log/postgresql/postgresql-*-main.log | tail -3

# 4) rollback bila perlu
sudo -u postgres psql -p 5433 -d postgres \
  -c "ALTER SYSTEM RESET log_connections" \
  -c "ALTER SYSTEM RESET log_disconnections" \
  -c "ALTER SYSTEM RESET log_statement" \
  -c "SELECT pg_reload_conf()"
```

Catatan: `log_statement='ddl'` hanya mencatat DDL (volume kecil). `log_connections`/`log_disconnections`
menambah satu baris per koneksi; pantau `df -h` dan pastikan `logrotate` untuk `/var/log/postgresql/*.log`
aktif (default paket Debian sudah menyediakannya). Untuk audit DML penuh gunakan `pgaudit`, bukan `log_statement='all'`.


---

## 7. Prosedur operasional

1. **Menambah pengguna** — `INSERT INTO public.member_profiles (canonical_user_id, email, whatsapp_id, segment, unit_code, functional_role, tier, updated_at) VALUES (...)`; verifikasi `/mcp/tools` menampilkan tool sesuai peran.
2. **Mengubah peran** — ubah `functional_role`; cache profil 60 detik (`clear_profile_cache()` untuk instan).
3. **Rotasi kredensial** — lihat §4.
4. **Migrasi namespace** — lihat §3; wajib `--dry-run` + backup.
5. **Insiden kebocoran LTM** — (a) hentikan penulis, (b) identifikasi namespace/pelaku via `metadata.sender_id`, (c) `memory_delete`/karantina, (d) rotasi `WA_SCOPE_SALT` bila identifier bocor, (e) catat di `TASK-333`.
6. **Menambah tabel ke `db_select`** — pastikan bukan tabel identitas; bila ber-tenant, tambahkan ke `_TENANT_FILTER_REQUIRED` dan tulis test.
7. **`whatsapp_bot.memories`** (LTM bot WhatsApp, Node `:3001`) — **TERTUTUP 26 Nov 2026 (TASK-334)**
   - Kepemilikan: schema + tabel + view + sequence → `satria_bot`; `mcp_user` **tanpa** USAGE schema
     (`has_schema_privilege=false`), sehingga SELECT langsung maupun lewat view ditolak.
   - RLS: `ENABLE + FORCE`, policy `whatsapp_bot_memories_scope`
     (`scope_id_hash = current_setting('app.wa_scope_hash') OR app.identity_lookup='on'`).
     Tanpa GUC = 0 baris, **termasuk owner**.
   - Kode: `memory/db.js` membungkus setiap operasi dalam transaksi + `SET LOCAL` (hash dihitung di SQL,
     identik dengan trigger `migration_061`); `memory/store.js` membungkus 15 fungsi per-scope dan
     9 fungsi lintas-scope (laporan/GDPR/konsolidasi).
   - Konsumen baca: skrip ops & orchestrator memakai `WA_MEMORY_PG_DSN` dari `config/env/.env.memory-bot`.
   - **Jebakan terbukti:** jangan memasang `config/env/.env.whatsapp-bot` (memuat `DATABASE_URL`) sebagai
     `EnvironmentFile` di unit lain — identitas DB unit itu tertimpa dan akses `public.memories` gagal
     dengan `permission denied`.
   - Insiden transisi: `permission denied for table scope_salt/group_configs` muncul bila GRANT belum
     dijalankan; remediasi = `GRANT SELECT ON whatsapp_bot.scope_salt` + DML `group_configs` ke `satria_bot`.
   - Deteksi: `M8_whatsapp_bot_rls=on` + `M8_outside_public[].force=true`.
   - Rollback: `ALTER TABLE whatsapp_bot.memories NO FORCE ROW LEVEL SECURITY;` (satu baris);
     pemulihan kepemilikan memakai blok ROLLBACK di `config/sql/2026_11_26_owner_whatsapp_bot_ownership.sql`.

---

## 8. Verifikasi rutin (Definition of Done)

```bash
.venv/bin/python scripts/ops/rbac_ltm_metrics.py     # M2/M3/M4/M8/M11/M12
bash scripts/ops/enforce_rls_and_audit.sh --stage audit-verify   # settings + bukti log :5433
make tasks-check
make gate                                             # lint + seluruh test
bash scripts/ops/mcp_health_check.sh
curl -s http://127.0.0.1:8105/health | python3 -m json.tool   # ltm_*
curl -s http://127.0.0.1:8001/health | python3 -m json.tool   # runtime=maf
```

Ambang: M3=0, M4≥95 %, M11=0, `M8_rls 2/2`, `M8_satria_rls 4/4`, `M8_whatsapp_bot_rls=on`, `make gate` exit 0.
Status 26 Nov 2026: seluruh ambang terpenuhi — `whatsapp_bot.memories` **ENABLE + FORCE** sejak 13:23 (TASK-334).

---

## 9. Eskalasi

| Gejala | Pemeriksaan pertama | PIC |
|---|---|---|
| Pengguna valid ditolak 403 | `member_profiles` (email/role/unit), cache 60 s | AGENT |
| Tool PRO tidak muncul | `satria_user_entitlements` + `tier` | OWNER |
| LTM kosong setelah RLS | GUC `app.namespace` / `app.tenant_id` ter-set? | AGENT/DBA |
| Migrasi mengulang namespace lama | cari penulis (`grep -rn "<namespace>" scripts/ services/`) | AGENT |
| `:5433` butuh FORCE/role baru | jalankan §5 sebagai DBA | DBA |

