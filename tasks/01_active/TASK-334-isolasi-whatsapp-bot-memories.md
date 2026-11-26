# TASK-334: Isolasi & Least-Privilege `whatsapp_bot.memories` (LTM Bot WhatsApp)

**Dibuat:** 2026-11-26
**Status:** ACTIVE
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

## 4. Kriteria selesai (G4)

| # | Kriteria | Ambang |
|---|---|---|
| G4-1 | `mcp_user` tidak dapat membaca `whatsapp_bot.memories` | `has_table_privilege(...)=false` |
| G4-2 | Bot tetap berfungsi | 1 pesan masuk+keluar sukses, baris `created_at` bertambah |
| G4-3 | RLS per-scope (tahap 2) | tanpa GUC = 0 baris; GUC A = hanya A |
| G4-4 | Metrik | `M8_whatsapp_bot_rls=on`, `M8_outside_public` memuat `rls:true` |
| G4-5 | Gate | `make gate` exit 0 |

## 5. Log

| Tanggal | Status | Oleh | Catatan |
|---|---|---|---|
| 2026-11-26 | ACTIVE | Cline | Temuan 5.905 baris/14 MB RLS off saat verifikasi FORCE `member_profiles`; metrik `M8_whatsapp_bot_rls` ditambahkan; kompensasi `db_select` public-only terverifikasi |
