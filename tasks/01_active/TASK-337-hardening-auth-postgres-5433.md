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
3. Pastikan **semua** konsumen memakai password sebelum reload:
   - `config/env/.env.core` → `POSTGRES_PASSWORD` (dipakai `mcp_user`)
   - `config/env/.env.whatsapp-bot` → `DATABASE_URL` (bot, `satria_bot`)
   - `config/env/.env.memory-bot` → `WA_MEMORY_PG_DSN` (skrip ops & orchestrator)
   - cek skrip yang memakai `PG_*` tanpa password: `grep -rn "PG_USER\|psycopg2.connect" scripts/ services/`
4. `sudo pg_ctlcluster 16 main reload`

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
