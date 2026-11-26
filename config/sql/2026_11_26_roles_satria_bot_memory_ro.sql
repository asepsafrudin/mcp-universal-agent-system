-- =============================================================================
-- TASK-334/335: role terbatas untuk klaster lokal :5433 (mcp_knowledge)
-- =============================================================================
-- Dijalankan OWNER sebagai superuser klaster LOKAL (bukan container :5432):
--   cd /home/aseps/MCP
--   set -a; . config/env/.env.core; set +a
--   sudo -u postgres psql -p 5433 -d mcp_knowledge -v ON_ERROR_STOP=1 \
--        -v bot_password="$SATRIA_BOT_DB_PASSWORD" \
--        < config/sql/2026_11_26_roles_satria_bot_memory_ro.sql
--
-- Idempoten. Tidak ada DROP/penghapusan data.
-- =============================================================================

-- Pengaman: jangan pernah membuat role dengan password kosong.
\if :{?bot_password}
\else
  \echo 'GAGAL: variabel bot_password wajib diisi (psql -v bot_password=...).'
  \quit 3
\endif

-- 1) Role bot WhatsApp (pemilik schema whatsapp_bot setelah migrasi tahap 2)
SELECT format('CREATE ROLE satria_bot LOGIN PASSWORD %L', :'bot_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'satria_bot')
\gexec

GRANT CONNECT ON DATABASE mcp_knowledge TO satria_bot;
GRANT USAGE ON SCHEMA whatsapp_bot TO satria_bot;
GRANT SELECT, INSERT, UPDATE, DELETE ON whatsapp_bot.memories TO satria_bot;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA whatsapp_bot TO satria_bot;

-- 2) Role baca-saja pelaporan (:5433) — tetap tunduk pada RLS
SELECT 'CREATE ROLE memory_ro NOLOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'memory_ro')
\gexec

GRANT CONNECT ON DATABASE mcp_knowledge TO memory_ro;
GRANT USAGE ON SCHEMA public TO memory_ro;
GRANT SELECT ON public.memories, public.member_profiles TO memory_ro;

-- 3) Verifikasi
SELECT rolname, rolcanlogin, rolsuper
FROM pg_roles WHERE rolname IN ('satria_bot', 'memory_ro') ORDER BY 1;

SELECT grantee, table_schema, table_name, string_agg(privilege_type, ',' ORDER BY privilege_type) AS privs
FROM information_schema.role_table_grants
WHERE grantee IN ('satria_bot', 'memory_ro')
GROUP BY 1, 2, 3 ORDER BY 1, 2, 3;

-- =============================================================================
-- TAHAP 2 (TASK-334) — jalankan HANYA setelah .env bot diganti ke satria_bot
-- dan service bot di-restart. Ini memindahkan kepemilikan agar mcp_user
-- kehilangan bypass owner.
-- =============================================================================
-- ALTER SCHEMA whatsapp_bot OWNER TO satria_bot;
-- ALTER TABLE whatsapp_bot.memories OWNER TO satria_bot;
-- REVOKE ALL ON whatsapp_bot.memories FROM mcp_user;
-- SELECT has_table_privilege('mcp_user', 'whatsapp_bot.memories', 'SELECT');  -- harus false
