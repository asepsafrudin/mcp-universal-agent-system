# TASK-337: Hardening Autentikasi PostgreSQL `:5433` (temuan residu TASK-334)

**Dibuat:** 2026-11-26
**Status:** ACTIVE
**Priority:** HIGH (defense-in-depth)
**Assignee:** OWNER (perubahan `pg_hba.conf` + reload) + Cline (uji regresi)
**Terkait:** TASK-333/TASK-334 (RLS), `config/env/.env.core`, `.env.whatsapp-bot`, `.env.memory-bot`

---

## 1. Temuan (26 November 2026)

Saat verifikasi TASK-334 ditemukan klaster lokal `:5433` memakai autentikasi **`trust`** untuk loopback:

```
$ PGPASSWORD=salah-sekali psql "postgresql://satria_bot:salah-sekali@127.0.0.1:5433/mcp_knowledge" -c "select current_user"
 satria_bot
$ PGPASSWORD=salah-sekali psql "postgresql://mcp_user:salah-sekali@127.0.0.1:5433/mcp_knowledge" -c "select current_user"
 mcp_user
```

**Dampak:** proses lokal mana pun dapat menyamar sebagai `mcp_user` lalu menjalankan
`SET app.identity_lookup='on'` sehingga **melewati RLS FORCE** dan membaca seluruh memori LTM.
Seluruh kontrol RLS (`public.memories`, `member_profiles`, `whatsapp_bot.memories`) bergantung pada
asumsi bahwa kredensial tidak dapat dipalsukan.

**Konteks risiko:** klaster hanya listen `127.0.0.1` (S0-1), workstation satu pengguna (`aseps`).
Risiko praktis terbatas, tetapi audit trail dan defense-in-depth hilang.

## 2. Rencana

1. OWNER membaca konfigurasi: `sudo cat /etc/postgresql/16/main/pg_hba.conf`
2. Ubah baris `host all all 127.0.0.1/32 trust` → `scram-sha-256`
   (biarkan `local ... peer` untuk `postgres` agar prosedur DBA tetap berjalan).
3. Pastikan **semua** konsumen memakai password sebelum reload (sudah diverifikasi — lihat §2a):
   - `config/env/.env.core` → `POSTGRES_PASSWORD` (`mcp_user`)
   - `config/env/.env.whatsapp-bot` → `DATABASE_URL` + `WA_MEMORY_PG_DSN` (`satria_bot`)
   - `config/env/.env.memory-bot` → `WA_MEMORY_PG_DSN` (`satria_bot`)
   - `config/env/.env.satria-mcp` / `.env.satria-billing` → DSN `satria_app` (**port 5432**, container; tidak terpengaruh)
4. `sudo pg_ctlcluster 16 main reload`

> **Penting:** ubah **dua** baris bila ada — `host all all 127.0.0.1/32 …` **dan** `host all all ::1/128 …`
> (`.env.core` memakai `localhost`, yang bisa resolve ke `::1`).
> Koneksi `local … peer` (socket, dipakai `sudo -u postgres psql`) **jangan** diubah.

## 2a. Hasil preflight — 26 Nov 2026 (agen)

Perintah: `.venv/bin/python scripts/ops/check_pg_auth_readiness.py --strict` → **exit 0**
(bukti: `storage/reports/rbac-ltm/TASK-337-preflight.txt`)

| Berkas | Kunci | Host:Port | User | Password |
|---|---|---|---|---|
| `.env.core` | `DATABASE_URL` | localhost:5433 | `mcp_user` | ✅ ADA |
| `.env.whatsapp-bot` | `DATABASE_URL` | 127.0.0.1:5433 | `satria_bot` | ✅ ADA |
| `.env.whatsapp-bot` | `WA_MEMORY_PG_DSN` | 127.0.0.1:5433 | `satria_bot` | ✅ ADA |
| `.env.memory-bot` | `WA_MEMORY_PG_DSN` | 127.0.0.1:5433 | `satria_bot` | ✅ ADA |
| `.env.satria-mcp` | `SATRIA_MCP_PG_DSN` | 127.0.0.1:5432 | `satria_app` | ✅ ADA (container) |
| `.env.satria-billing` | `SATRIA_BILLING_PG_DSN` | 127.0.0.1:5432 | `satria_app` | ✅ ADA (container) |

Konsumen yang diaudit dan statusnya:
`scripts/ops/{rbac_ltm_metrics,set_wa_scope_salt,enforce_rls_and_audit,mcp_health_check}`,
`scripts/{check_dispo,ingest_internal_data_rag,migration_static_schema,setup_monorepo}`,
bot `:3001`, orchestrator `:8001`, satria-mcp `:8107` → semuanya memakai `PGPASSWORD`/DSN ber-password
atau socket `peer`. `~/.pgpass` tidak ada.

## 2b. Verifikasi pasca-reload (agen)

```bash
# 1) password salah HARUS ditolak (sebelumnya diterima)
PGPASSWORD=salah-sekali psql "postgresql://mcp_user:salah-sekali@127.0.0.1:5433/mcp_knowledge" -c "select 1"   # -> gagal
PGPASSWORD=salah-sekali psql "postgresql://satria_bot:salah-sekali@127.0.0.1:5433/mcp_knowledge" -c "select 1" # -> gagal
# 2) konsumen utama
.venv/bin/python scripts/ops/rbac_ltm_metrics.py        # tanpa db_error
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3001/health   # 200
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8001/health   # 200
# 3) gate
make gate
```

**Catatan:** setelah `scram`, probe yang memakai DSN **tanpa** password (mis. `postgresql://satria_bot@127.0.0.1:5433/...`)
akan gagal — itu memang tujuannya. Gunakan DSN dari `config/env/.env.*`.

## 3. Verifikasi

| # | Kriteria | Ambang |
|---|---|---|
| T337-1 | Password salah ditolak | `psql` dengan password salah → `password authentication failed` untuk `mcp_user` & `satria_bot` |
| T337-2 | Konsumen utama sehat | bot `:3001` healthy + pesan tersimpan; `satria-mcp :8107` 200; `mcp-ai-orchestrator` aktif |
| T337-3 | Metrik | `rbac_ltm_metrics.py` tanpa `db_error`; `M8_whatsapp_bot_rows` terisi |
| T337-4 | Gate | `make gate` exit 0 |

## 4. Rollback

Kembalikan baris `pg_hba` ke `trust` + `sudo pg_ctlcluster 16 main reload` (tanpa perubahan data).

## 5. Log

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-11-26 | ACTIVE | Cline | Task dibuat dari temuan verifikasi TASK-334; `pg_hba.conf` mode 640 `postgres:postgres` sehingga hanya OWNER yang dapat membacanya. Belum ada perubahan konfigurasi |
| 2026-11-26 | ACTIVE | Cline | **Preflight selesai** (`scripts/ops/check_pg_auth_readiness.py --strict` → exit 0): 6 DSN, semuanya ber-password; 4 pemakaian `psql` ke 5433 diaudit (2 = skrip ini, 1 setup, 1 dokumentasi); `~/.pgpass` tidak ada. Menunggu OWNER mengubah `pg_hba` (127.0.0.1 **dan** ::1) + `reload` |
