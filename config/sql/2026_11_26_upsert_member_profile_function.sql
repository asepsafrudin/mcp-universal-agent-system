-- =============================================================================
-- TASK-338: upsert kontak WhatsApp via fungsi SECURITY DEFINER
-- =============================================================================
-- Latar: bot WhatsApp kini terhubung sebagai role `satria_bot` (TASK-334) yang
-- TIDAK punya hak pada `public.member_profiles`. Upsert kontak realtime menjadi
-- gagal (best-effort) sehingga kontak baru hanya terisi oleh backfill mingguan.
--
-- Pendekatan (opsi A, hak minimum):
--   * fungsi SECURITY DEFINER dimiliki `mcp_user` (pemilik tabel)
--   * `GRANT EXECUTE` hanya ke `satria_bot`; hak tabel tetap dicabut
--   * bypass RLS `app.identity_lookup='on'` dibatasi DI DALAM fungsi (SET LOCAL),
--     sehingga bot tidak memperoleh kemampuan membaca seluruh profil
--
-- Jalankan sebagai pemilik tabel (`mcp_user`) atau superuser:
--   cd /home/aseps/MCP
--   set -a; . config/env/.env.core; set +a
--   PGPASSWORD="$POSTGRES_PASSWORD" psql -h 127.0.0.1 -p 5433 -U mcp_user \
--        -d mcp_knowledge -v ON_ERROR_STOP=1 \
--        < config/sql/2026_11_26_upsert_member_profile_function.sql
--
-- Idempoten (CREATE OR REPLACE). Tidak ada DROP/DELETE data.
-- =============================================================================

-- =============================================================================
-- 0) Catatan nilai `source` (tanpa perubahan skema)
-- =============================================================================
-- Temuan 26 Nov 2026: kode lama menulis source='whatsapp_realtime' (17 karakter)
-- padahal kolom `source` varchar(16) DAN check constraint hanya mengizinkan
-- ('google','whatsapp','manual','merged'). Jadi jalur upsert kontak SELALU gagal
-- ("value too long" / check violation) dan tertutup oleh catch + console.warn —
-- sudah rusak sejak sebelum TASK-334, bukan akibat perpindahan role.
-- Perbaikan dipilih: gunakan nilai sah 'whatsapp' (tanpa ALTER tipe, karena
-- `v_member_profiles` bergantung pada kolom tersebut).
-- =============================================================================

-- =============================================================================
-- 1) Fungsi upsert (SECURITY DEFINER, hak minimum)
-- =============================================================================
CREATE OR REPLACE FUNCTION public.upsert_member_profile(
    p_whatsapp_id text,
    p_name        text,
    p_phone       text,
    p_metadata    jsonb
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_is_insert boolean;
BEGIN
    IF p_whatsapp_id IS NULL OR btrim(p_whatsapp_id) = '' THEN
        RAISE EXCEPTION 'upsert_member_profile: p_whatsapp_id wajib diisi';
    END IF;

    -- member_profiles ber-RLS FORCE; bypass audit hanya untuk operasi ini.
    PERFORM set_config('app.identity_lookup', 'on', true);

    INSERT INTO public.member_profiles
        (whatsapp_id, name, role, segment, source, phone, metadata,
         last_synced_at, updated_at)
    VALUES
        (p_whatsapp_id, p_name, 'default', 'default', 'whatsapp', p_phone,
         COALESCE(p_metadata, '{}'::jsonb), NOW(), NOW())
    ON CONFLICT (whatsapp_id) DO UPDATE SET
        name           = COALESCE(EXCLUDED.name, public.member_profiles.name),
        source         = CASE
                             WHEN public.member_profiles.source IN ('google', 'manual')
                                 THEN public.member_profiles.source
                             ELSE 'whatsapp'
                         END,
        phone          = COALESCE(EXCLUDED.phone, public.member_profiles.phone),
        metadata       = EXCLUDED.metadata,
        last_synced_at = NOW(),
        updated_at     = NOW()
    RETURNING (xmax = 0) INTO v_is_insert;

    RETURN v_is_insert;
END;
$$;

COMMENT ON FUNCTION public.upsert_member_profile(text, text, text, jsonb) IS
    'TASK-338: upsert kontak WhatsApp dari bot (SECURITY DEFINER, hak minimum untuk satria_bot).';

REVOKE ALL ON FUNCTION public.upsert_member_profile(text, text, text, jsonb) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.upsert_member_profile(text, text, text, jsonb) TO satria_bot;

-- Verifikasi
SELECT 'fungsi_owner=' || pg_get_userbyid(p.proowner) AS fungsi_owner,
       'security_definer=' || p.prosecdef AS security_definer,
       'acl=' || COALESCE(array_to_string(p.proacl, ','), '(default)') AS acl
FROM pg_proc p
WHERE p.oid = 'public.upsert_member_profile(text,text,text,jsonb)'::regprocedure;

SELECT 'satria_bot_execute=' ||
       has_function_privilege('satria_bot',
           'public.upsert_member_profile(text,text,text,jsonb)', 'EXECUTE') AS hak_execute,
       'satria_bot_select_tabel=' ||
       has_table_privilege('satria_bot', 'public.member_profiles', 'SELECT') AS hak_tabel;

-- =============================================================================
-- ROLLBACK
-- =============================================================================
-- REVOKE EXECUTE ON FUNCTION public.upsert_member_profile(text, text, text, jsonb) FROM satria_bot;
-- DROP FUNCTION IF EXISTS public.upsert_member_profile(text, text, text, jsonb);
-- (bot akan kembali gagal upsert; backfill mingguan tetap berjalan)
