# TASK-334: Isolasi & Least-Privilege `whatsapp_bot.memories` (LTM Bot WhatsApp)

**Dibuat:** 2026-11-26
**Status:** ACTIVE — tahap 1 (least privilege) **SELESAI 26 Nov 2026** (G4-1 ✅, G4-2 ✅); tahap 2 (RLS per-scope, G4-3/G4-4) menunggu F5
**Priority:** HIGH
**Assignee:** Cline (kode & verifikasi) + OWNER (restart Node) + DBA (role/kepemilikan PostgreSQL)
**Terkait:** TASK-333 (induk), `docs/02-architecture/27-rbac-dan-ltm-runbook.md` §7.7, `scripts/ops/rbac_ltm_metrics.py`

---

## 1. Latar belakang (temuan 26 November 2026)

Saat verifikasi `FORCE` pada `public.memories`, query `pg_class` mengembalikan **3 baris**:

| schema | tabel | RLS | FORCE | ukuran | baris |
|---|---|---|---|---|---|
| public | memories | t | f (menunggu tahap 1b) | 6,6 MB | — |
| public | member_profiles | t | **t** | 200 kB | — |
| whatsapp_bot | memories | **f** | f | **14 MB** | **5.905** |

`whatsapp_bot.memories` adalah LTM aktif bot WhatsApp (Node `:3001`, `services/whatsapp-bot-ai/memory/db.js`,
`search_path=whatsapp_bot`), berisi `content` percakapan per `scope_type`/`scope_id` (identifier sudah
di-hash/masked oleh migrasi 061). Tabel ini **tidak tercakup** policy `public.*` sehingga tetap terbuka
bagi siapa pun yang memegang kredensial `mcp_user`.

**Kompensasi yang sudah aktif:** `db_select` hanya schema `public`; ACL tabel hanya `mcp_user`
(tidak ada `PUBLIC` maupun `satria_readonly`). Risiko residu: proses MCP/orchestrator/script yang
memakai `mcp_user` masih dapat membaca seluruh memori bot via SQL mentah.

## 2. Mengapa belum di-FORCE

`db.js` memakai connection pool tanpa men-set GUC. `ENABLE`/`FORCE` tanpa GUC → bot membaca **0 baris**
dan gagal menyimpan. Karena itu penegakan wajib dua tahap dan tidak boleh dilakukan bersamaan dengan
`public.memories`.

## 3. Rencana

### Tahap 1 — Least privilege (tanpa RLS, tanpa ubah kode Node)

1. DBA membuat role `satria_bot LOGIN` + `GRANT CONNECT`/`USAGE ON SCHEMA whatsapp_bot`, lalu
   `ALTER TABLE whatsapp_bot.memories OWNER TO satria_bot` dan `ALTER SCHEMA whatsapp_bot OWNER TO satria_bot`.
2. Owner mengganti kredensial DB bot (`services/whatsapp-bot-ai/.env`) ke `satria_bot`, restart `:3001`.
3. Verifikasi: `mcp_user` **tidak** lagi punya SELECT (`has_table_privilege('mcp_user', 'whatsapp_bot.memories','SELECT') = false`),
   bot tetap membalas (uji kirim/terima 1 pesan), baris baru bertambah.
4. Rollback: `ALTER TABLE ... OWNER TO mcp_user;` + kembalikan env.

> Catatan: `ALTER TABLE ... OWNER TO` membutuhkan keanggotaan role tujuan; DBA menjalankan sebagai `postgres`.

### Tahap 2 — RLS per-scope (setelah tahap 1 stabil)

1. Tambah policy: baca/tulis hanya bila `scope_id_hash = current_setting('app.wa_scope_hash', true)`.
2. `db.js`: setiap `pool.connect()` menjalankan `SET LOCAL app.wa_scope_hash = $1` (transaksi per operasi).
3. `ENABLE` → uji → `FORCE` (owner pun tunduk).
4. Verifikasi: query tanpa GUC = 0 baris; dengan GUC scope A hanya baris A; `M8_whatsapp_bot_rls=on`.

**Aturan**: setiap tahap hanya ditandai selesai bila perintah verifikasi dan ambang lulusnya terbukti;
bukti disimpan di `storage/reports/rbac-ltm/`.

## 3a. Status eksekusi — 26 November 2026

### Tahap 1 (least privilege) — persiapan selesai, menunggu OWNER

| # | Berkas | Perubahan | Status |
|---|---|---|---|
| 1 | `infrastructure/systemd/whatsapp-bot-ai.service` | `EnvironmentFile=-/home/aseps/MCP/config/env/.env.whatsapp-bot` ditambahkan sebagai **baris terakhir** | ✅ repo |
| 2 | `config/sql/2026_11_26_owner_whatsapp_bot_ownership.sql` | `ALTER SCHEMA/TABLE/VIEW/SEQUENCE → satria_bot`, GRANT bot, REVOKE `mcp_user`, verifikasi + rollback | ✅ baru |
| 3 | `scripts/ops/rbac_ltm_metrics.py` | M11 lewat `WA_MEMORY_PG_DSN` + `app.identity_lookup='on'`; fallback lama bila DSN kosong | ✅ |
| 4 | `scripts/ops/set_wa_scope_salt.py` | DSN khusus + bypass (rotasi salt bersifat lintas-scope) | ✅ |
| 5 | `services/ai-orchestrator/mcp_tools.py` | `list_durable_memory` (SUPERADMIN) DSN khusus + bypass | ✅ |
| 6 | `servers/tests/test_rbac_ltm_contract.py` | 4 test kontrak baru (SQL, `security_invoker`, urutan env, konsumen) | ✅ 10 passed |

**Temuan penting — jalur bocor yang ditutup:** `whatsapp_bot.v_recent_memories` dan
`v_durable_memories` dieksekusi sebagai **pemilik view**. Terbukti `mcp_user` membaca
**5.762 baris** lewat `v_recent_memories` meski RLS tabel belum aktif. Berkas SQL kini
menetapkan `ALTER VIEW ... SET (security_invoker = true)` sehingga query lewat view tetap
tunduk pada RLS. Tanpa langkah ini, FORCE pada tabel tidak akan menutup kebocoran.

### Langkah OWNER (berurutan, tidak boleh dibalik)

```bash
cd /home/aseps/MCP
umask 077
# 1) env bot — nilai diisi OWNER, jangan di-commit
printf '%s\n' \
  'DATABASE_URL=postgresql://satria_bot:<PASSWORD>@127.0.0.1:5433/mcp_knowledge' \
  'WA_MEMORY_PG_DSN=postgresql://satria_bot:<PASSWORD>@127.0.0.1:5433/mcp_knowledge' \
  > config/env/.env.whatsapp-bot
chmod 600 config/env/.env.whatsapp-bot

# 2) pasang unit + restart (system unit → butuh sudo)
sudo cp infrastructure/systemd/whatsapp-bot-ai.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl restart whatsapp-bot-ai
systemctl show whatsapp-bot-ai -p EnvironmentFiles | tail -2   # env bot harus terakhir

# 3) uji 1 pesan WhatsApp dulu — agen memverifikasi baris baru bertambah

# 4) baru jalankan SQL ownership (WAJIB via stdin; /home/aseps mode 750)
set -a; . config/env/.env.core; set +a
sudo -u postgres psql -p 5433 -d mcp_knowledge -v ON_ERROR_STOP=1 \
     -v bot_password="$SATRIA_BOT_DB_PASSWORD" \
     < config/sql/2026_11_26_owner_whatsapp_bot_ownership.sql
```

**Jangan** menaruh `DATABASE_URL` di `.env.messaging` — berkas itu dipakai 6 unit lain.

## 4. Kriteria selesai (G4)

| # | Kriteria | Ambang | Hasil 26 Nov 2026 |
|---|---|---|---|
| G4-1 | `mcp_user` tidak dapat membaca `whatsapp_bot.memories` | `has_table_privilege(...)=false` | ✅ **false**; ditambah `has_schema_privilege(USAGE)=false` dan SELECT nyata ditolak (`permission denied for schema whatsapp_bot`) |
| G4-2 | Bot tetap berfungsi | 1 pesan masuk+keluar sukses, baris `created_at` bertambah | ✅ 5.907 → **5.909**; `max(created_at)` 10:09:46 → **13:12:52**; 0 error `saveMessage`; health `healthy` |
| G4-3 | RLS per-scope (tahap 2) | tanpa GUC = 0 baris; GUC A = hanya A | ⏳ belum — tabel masih `rls=false force=false policies=0` (F5) |
| G4-4 | Metrik | `M8_whatsapp_bot_rls=on`, `M8_outside_public` memuat `rls:true` | ⏳ `off` (menunggu F5) |
| G4-5 | Gate | `make gate` exit 0 | ⏳ dijalankan pada F6 |

Bukti: `storage/reports/rbac-ltm/TASK-334-G4-1-mcp-user-revoked.txt`,
`TASK-334-G4-2-bot-writes.txt`, baseline `TASK-334-baseline-tahap2.json`.

## 5. Log

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-11-26 | ACTIVE | Cline | Temuan 5.905 baris/14 MB RLS off saat verifikasi FORCE `member_profiles`; metrik `M8_whatsapp_bot_rls` ditambahkan; kompensasi `db_select` public-only terverifikasi |
| 2026-11-26 | ACTIVE | Cline | **Tahap 1 persiapan selesai**: unit systemd memuat `.env.whatsapp-bot` sebagai baris terakhir; SQL ownership baru (schema/table/view/sequence → `satria_bot`, REVOKE `mcp_user`); 3 konsumen operasional beralih ke `WA_MEMORY_PG_DSN` + `app.identity_lookup`; **temuan bocor**: 2 view tanpa `security_invoker` membaca 5.762 baris sebagai owner → diperbaiki di SQL. 10 test kontrak lulus. Menunggu OWNER: env 600 + restart + SQL |
| 2026-11-26 | ACTIVE | OWNER+Cline | **Tahap 1 SELESAI**: SQL ownership dieksekusi — schema+tabel+view+sequence → `satria_bot`, kedua view `security_invoker=true`, REVOKE `mcp_user`. **G4-1 ✅** `has_table_privilege=false`, `has_schema_privilege(USAGE)=false`, SELECT nyata ditolak. **G4-2 ✅** 5.907→5.909 baris, `max(created_at)` 13:12:52, 0 error `saveMessage`. Insiden transisi `permission denied for scope_salt/group_configs` diremediasi lewat GRANT aditif (tanpa sudo, tanpa kehilangan data). Bukti: `TASK-334-G4-1-*.txt`, `TASK-334-G4-2-*.txt` |
