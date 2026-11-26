-- =============================================================================
-- TASK-334 tahap 3: RLS per-scope untuk whatsapp_bot.memories (:5433)
-- =============================================================================
-- Prasyarat (HARUS selesai sebelum FORCE):
--   1. Tahap 2 selesai: schema whatsapp_bot dimiliki satria_bot,
--      kedua view security_invoker=true, mcp_user tanpa akses.
--   2. Kode bot sudah memuat konteks scope (memory/db.js `runWithScope`,
--      memory/store.js pembungkus per-scope) dan sudah di-deploy + restart.
--   3. Uji normal TANPA RLS lolos (pesan masuk tersimpan, laporan admin jalan).
--
-- Urutan wajib: ENABLE (owner masih bypass) -> uji -> FORCE (owner pun tunduk).
-- Idempoten. Tidak ada DROP/DELETE data.
--
-- Jalankan sebagai superuser klaster LOKAL :5433 via stdin:
--   cd /home/aseps/MCP
--   sudo -u postgres psql -p 5433 -d mcp_knowledge -v ON_ERROR_STOP=1 \
--        < config/sql/2026_11_26_rls_whatsapp_bot_memories.sql
-- =============================================================================

ALTER TABLE whatsapp_bot.memories ENABLE ROW LEVEL SECURITY;

-- Policy tunggal untuk SELECT/INSERT/UPDATE/DELETE.
--   * per-scope      : scope_id_hash = current_setting('app.wa_scope_hash')
--   * lintas-scope   : current_setting('app.identity_lookup') = 'on'
-- GUC tidak di-set -> current_setting(..., true) = NULL -> baris tidak terlihat
-- (dan WITH CHECK menolak tulisan). Inilah bukti "tanpa GUC = 0 baris".
DROP POLICY IF EXISTS whatsapp_bot_memories_scope ON whatsapp_bot.memories;
CREATE POLICY whatsapp_bot_memories_scope ON whatsapp_bot.memories
    FOR ALL
    USING (
        scope_id_hash = current_setting('app.wa_scope_hash', true)
        OR current_setting('app.identity_lookup', true) = 'on'
    )
    WITH CHECK (
        scope_id_hash = current_setting('app.wa_scope_hash', true)
        OR current_setting('app.identity_lookup', true) = 'on'
    );

COMMENT ON POLICY whatsapp_bot_memories_scope ON whatsapp_bot.memories IS
    'TASK-334: isolasi per-scope berbasis HMAC scope_id; bypass audit app.identity_lookup=on.';

-- Index pendukung: policy memfilter scope_id_hash, sedangkan index dari
-- migration_061 berawalan scope_type sehingga tidak selektif untuk filter hash.
CREATE INDEX IF NOT EXISTS idx_memories_scope_hash
    ON whatsapp_bot.memories (scope_id_hash);

-- Verifikasi flag & policy
SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity,
       (SELECT count(*) FROM pg_policy p WHERE p.polrelid = c.oid) AS jumlah_policy
FROM pg_class c
WHERE c.oid = 'whatsapp_bot.memories'::regclass;

SELECT polname, polcmd FROM pg_policy
WHERE polrelid = 'whatsapp_bot.memories'::regclass;

-- =============================================================================
-- ENFORCEMENT (jalankan HANYA setelah uji ENABLE lolos)
-- =============================================================================
-- ALTER TABLE whatsapp_bot.memories FORCE ROW LEVEL SECURITY;

-- Verifikasi pasca-FORCE (sebagai satria_bot, di dalam transaksi):
--   BEGIN;
--   SELECT count(*) FROM whatsapp_bot.memories;       -- harus 0 (tanpa GUC)
--   SELECT set_config('app.identity_lookup','on',true);
--   SELECT count(*) FROM whatsapp_bot.memories;       -- semua baris (laporan)
--   ROLLBACK;
--
-- Uji per-scope (ganti <scope_id> dengan JID uji yang punya baris):
--   BEGIN;
--   SELECT set_config('app.wa_scope_hash',
--     encode(hmac('<scope_id>', (SELECT salt FROM whatsapp_bot.scope_salt WHERE id=1),'sha256'),'hex'), true);
--   SELECT scope_id_hash, count(*) FROM whatsapp_bot.memories GROUP BY 1;  -- hanya 1 hash
--   ROLLBACK;

-- =============================================================================
-- ROLLBACK (satu baris; data tidak berubah)
-- =============================================================================
-- ALTER TABLE whatsapp_bot.memories NO FORCE ROW LEVEL SECURITY;
-- Bila perlu mematikan sepenuhnya: ALTER TABLE whatsapp_bot.memories DISABLE ROW LEVEL SECURITY;
