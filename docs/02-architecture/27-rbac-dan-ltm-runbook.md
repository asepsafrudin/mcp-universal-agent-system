# Runbook RBAC & LTM — Satria (WhatsApp, LibreChat, MCP)

> **Tanggal:** 26 November 2026
> **Status:** Aktif — Fase 0–2 terpasang, Fase 3 terpasang dengan satu langkah DBA tertunda (RLS `FORCE` di `:5433`)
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
| `MCP_IDENTITY_PG_*` | lookup `member_profiles` | `config/env/.env.satria-mcp` | restart satria-mcp |

Prosedur rotasi: (1) tambahkan nilai baru, (2) restart konsumen, (3) verifikasi 200/401, (4) hapus nilai lama.
Jangan pernah menulis nilai ke repo/log; semua berkas env mode `600` dan di-*ignore* Git.

---

## 5. RLS & database

| Klaster | Tabel | Status | Keterangan |
|---|---|---|---|
| `:5433` mcp_knowledge | `public.memories` | **ENABLE + FORCE** (26 Nov 2026 09:34) | tanpa GUC = 0 baris; 801 baris utuh; `app.namespace_all='on'` untuk audit |
| `:5433` | `public.member_profiles` | **ENABLE + FORCE** (26 Nov 2026 09:21) | lookup identitas men-set `app.identity_lookup` |
| `:5432` satria_retail | `satria_user_profiles` | **ENABLE + FORCE** | policy `app.tenant_id` |
| `:5432` | `satria_private_correspondence` | **ENABLE + FORCE** | policy `app.tenant_id` |
| `:5432` | `satria_user_entitlements`, `satria_billing_orders` | **ENABLE + FORCE** (26 Nov 2026 12:20) | tanpa GUC = 0; `app.user_email` = 1; `app.identity_lookup='on'` = 4 |

**Penting — `:5432` adalah container Docker** (`mcp-postgres`), bukan klaster socket lokal.
Perintah yang benar: `docker exec -i mcp-postgres psql -U aseps -d satria_retail …`
(`sudo -u postgres psql -p 5432` akan gagal: socket tidak ada).

GUC yang dipakai: `app.namespace` (memori), `app.namespace_all` (audit/migrasi), `app.identity_lookup`, `app.tenant_id` (`*` = admin).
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
7. **Celah diketahui — `whatsapp_bot.memories`** (LTM bot WhatsApp, Node `:3001`):
   - Kondisi 26 Nov 2026: **5.905 baris / 14 MB**, `relrowsecurity=f`, `relforcerowsecurity=f`.
   - Mengapa belum ditegakkan: `services/whatsapp-bot-ai/memory/db.js` memakai pool `search_path=whatsapp_bot`
     tanpa GUC; `FORCE` akan memutus percakapan (insert ditolak).
   - Kompensasi aktif: `db_select` hard-coded schema `public`; ACL tabel hanya `mcp_user`
     (tidak ada `PUBLIC`/`satria_readonly`).
   - Deteksi: `M8_whatsapp_bot_rls` pada `rbac_ltm_metrics.py` (kini `off`).
   - Rencana penutupan: **TASK-334** — tahap 1 role khusus `satria_bot` + transfer kepemilikan tabel;
     tahap 2 RLS + GUC `app.wa_scope_hash` di Node.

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

Ambang: M3=0, M4≥95 %, M11=0, `M8_rls 2/2`, `M8_satria_rls 4/4` (kini **2/4** → TASK-335), `make gate` exit 0.
`M8_whatsapp_bot_rls=off` masih **diketahui dan diterima** sampai TASK-334 selesai; setelahnya wajib `on`.

---

## 9. Eskalasi

| Gejala | Pemeriksaan pertama | PIC |
|---|---|---|
| Pengguna valid ditolak 403 | `member_profiles` (email/role/unit), cache 60 s | AGENT |
| Tool PRO tidak muncul | `satria_user_entitlements` + `tier` | OWNER |
| LTM kosong setelah RLS | GUC `app.namespace` / `app.tenant_id` ter-set? | AGENT/DBA |
| Migrasi mengulang namespace lama | cari penulis (`grep -rn "<namespace>" scripts/ services/`) | AGENT |
| `:5433` butuh FORCE/role baru | jalankan §5 sebagai DBA | DBA |

