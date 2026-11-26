-- =============================================================================
-- TASK-334 tahap 2: pindahkan kepemilikan schema whatsapp_bot ke role satria_bot
-- =============================================================================
-- Prasyarat (HARUS selesai SEBELUM blok ini dijalankan):
--   1. config/env/.env.whatsapp-bot (mode 600) berisi
--      DATABASE_URL=postgresql://satria_bot:...@127.0.0.1:5433/mcp_knowledge
--      dan WA_MEMORY_PG_DSN=<DSN yang sama> untuk skrip ops.
--   2. infrastructure/systemd/whatsapp-bot-ai.service memuat
--      EnvironmentFile=-.../.env.whatsapp-bot sebagai baris TERAKHIR; unit
--      sudah disalin ke /etc/systemd/system/, daemon-reload, dan
--      whatsapp-bot-ai sudah di-restart.
--   3. GET :3001/health = healthy dan baris baru bertambah di
--      whatsapp_bot.memories setelah satu pesan uji.
--
-- Tanpa prasyarat di atas, bot kehilangan akses dan percakapan berhenti
-- tersimpan (gejala: insert ditolak / query 0 baris — bukan error koneksi).
--
-- Jalankan sebagai superuser klaster LOKAL :5433. SQL dialirkan lewat stdin
-- karena /home/aseps bermode 750 (psql -f => Permission denied):
--   cd /home/aseps/MCP
--   set -a; . config/env/.env.core; set +a
--   sudo -u postgres psql -p 5433 -d mcp_knowledge -v ON_ERROR_STOP=1 \
--        -v bot_password="$SATRIA_BOT_DB_PASSWORD" \
--        < config/sql/2026_11_26_owner_whatsapp_bot_ownership.sql
--
-- Idempoten. Tidak ada DROP/DELETE. Rollback tersedia di akhir berkas.
-- =============================================================================

-- 1) Pengaman: role harus sudah ada dan boleh login
--    (dibuat oleh 2026_11_26_roles_satria_bot_memory_ro.sql)
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'satria_bot') THEN
        RAISE EXCEPTION 'role satria_bot belum ada — jalankan 2026_11_26_roles_satria_bot_memory_ro.sql lebih dulu';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'satria_bot' AND rolcanlogin) THEN
        RAISE EXCEPTION 'role satria_bot ada tetapi NOLOGIN — bot tidak akan bisa terhubung';
    END IF;
END $$;

-- 2) Rotasi password opsional (hanya bila -v bot_password=... diberikan).
--    Nilai tidak pernah dicetak oleh berkas ini.
\if :{?bot_password}
ALTER ROLE satria_bot PASSWORD :'bot_password';
\echo 'INFO: password satria_bot diperbarui dari variabel bot_password'
\else
\echo 'INFO: bot_password tidak diberikan — password satria_bot tidak diubah'
\endif

-- 3) Kepemilikan schema & seluruh tabel (owner bypass RLS; FORCE menyusul tahap 3)
ALTER SCHEMA whatsapp_bot OWNER TO satria_bot;

DO $$
DECLARE r record;
BEGIN
    FOR r IN
        SELECT c.relname
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'whatsapp_bot' AND c.relkind IN ('r', 'p')
        ORDER BY c.relname
    LOOP
        EXECUTE format('ALTER TABLE whatsapp_bot.%I OWNER TO satria_bot', r.relname);
    END LOOP;
END $$;

-- 4) View: pindahkan kepemilikan DAN aktifkan security_invoker.
--    Tanpa security_invoker, view dieksekusi sebagai pemilik view sehingga
--    menembus RLS tabel dasar (terbukti 26 Nov 2026: 5.762 baris terbaca
--    lewat v_recent_memories saat RLS tabel belum aktif).
DO $$
DECLARE r record;
BEGIN
    FOR r IN
        SELECT c.relname
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'whatsapp_bot' AND c.relkind = 'v'
        ORDER BY c.relname
    LOOP
        EXECUTE format('ALTER VIEW whatsapp_bot.%I OWNER TO satria_bot', r.relname);
        EXECUTE format('ALTER VIEW whatsapp_bot.%I SET (security_invoker = true)', r.relname);
    END LOOP;
END $$;

-- 5) Sequence (mencegah "permission denied for sequence memories_id_seq")
DO $$
DECLARE r record;
BEGIN
    FOR r IN
        SELECT c.relname
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'whatsapp_bot' AND c.relkind = 'S'
        ORDER BY c.relname
    LOOP
        EXECUTE format('ALTER SEQUENCE whatsapp_bot.%I OWNER TO satria_bot', r.relname);
    END LOOP;
END $$;

-- 6) Hak eksplisit untuk role bot (idempoten)
GRANT USAGE ON SCHEMA whatsapp_bot TO satria_bot;
GRANT SELECT, INSERT, UPDATE, DELETE ON whatsapp_bot.memories TO satria_bot;
GRANT SELECT, INSERT, UPDATE, DELETE ON whatsapp_bot.scope_salt TO satria_bot;
GRANT SELECT, INSERT, UPDATE, DELETE ON whatsapp_bot.group_configs TO satria_bot;
GRANT SELECT ON whatsapp_bot.v_recent_memories, whatsapp_bot.v_durable_memories TO satria_bot;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA whatsapp_bot TO satria_bot;

-- 7) Cabut akses mcp_user (inti G4-1)
REVOKE ALL ON whatsapp_bot.memories FROM mcp_user;
REVOKE ALL ON whatsapp_bot.scope_salt FROM mcp_user;
REVOKE ALL ON whatsapp_bot.group_configs FROM mcp_user;
REVOKE ALL ON whatsapp_bot.v_recent_memories FROM mcp_user;
REVOKE ALL ON whatsapp_bot.v_durable_memories FROM mcp_user;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA whatsapp_bot FROM mcp_user;

-- Catatan (terbukti 26 Nov 2026): perpindahan kepemilikan schema otomatis mencabut hak
-- implisit mcp_user, sehingga `has_schema_privilege('mcp_user','whatsapp_bot','USAGE')`
-- sudah false tanpa perintah tambahan (nspacl akhir: {satria_bot=UC/satria_bot}).
-- Bila kelak butuh akses baca terbatas untuk pelaporan, berikan GRANT eksplisit ke
-- role khusus (mis. satria_readonly / memory_ro), BUKAN ke mcp_user.

-- 8) Verifikasi
SELECT 'owner_memories=' || pg_get_userbyid(relowner) AS owner_memories
FROM pg_class WHERE oid = 'whatsapp_bot.memories'::regclass;

SELECT 'mcp_user_select=' || has_table_privilege('mcp_user', 'whatsapp_bot.memories', 'SELECT')
       || ' mcp_user_insert=' || has_table_privilege('mcp_user', 'whatsapp_bot.memories', 'INSERT')
       || ' satria_bot_select=' || has_table_privilege('satria_bot', 'whatsapp_bot.memories', 'SELECT')
       AS hak_tabel;

SELECT c.relname,
       pg_get_userbyid(c.relowner) AS owner,
       COALESCE((SELECT option_value FROM pg_options_to_table(c.reloptions)
                 WHERE option_name = 'security_invoker'), 'false') AS security_invoker
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'whatsapp_bot' AND c.relkind = 'v'
ORDER BY 1;

SELECT 'total_baris=' || count(*) FROM whatsapp_bot.memories;

-- =============================================================================
-- ROLLBACK (jalankan hanya bila bot gagal membaca/menulis setelah migrasi)
-- =============================================================================
-- ALTER TABLE whatsapp_bot.memories OWNER TO mcp_user;
-- ALTER TABLE whatsapp_bot.scope_salt OWNER TO mcp_user;
-- ALTER TABLE whatsapp_bot.group_configs OWNER TO mcp_user;
-- ALTER VIEW whatsapp_bot.v_recent_memories OWNER TO mcp_user;
-- ALTER VIEW whatsapp_bot.v_durable_memories OWNER TO mcp_user;
-- ALTER SCHEMA whatsapp_bot OWNER TO mcp_user;
-- GRANT SELECT, INSERT, UPDATE, DELETE ON whatsapp_bot.memories TO mcp_user;
-- GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA whatsapp_bot TO mcp_user;
-- Lalu kembalikan config/env/.env.whatsapp-bot + unit systemd seperti semula
-- dan `sudo systemctl restart whatsapp-bot-ai`.
-- Catatan: security_invoker=true TIDAK perlu dibalik (lebih aman dibiarkan).
