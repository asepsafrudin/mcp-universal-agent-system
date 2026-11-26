-- =============================================================================
-- TASK-333 S3-1: Row Level Security untuk LTM & profil identitas (:5433)
-- =============================================================================
-- Menyiapkan isolasi baris:
--   * public.memories          → hanya namespace yang di-set pada GUC app.namespace
--   * public.member_profiles   → hanya untuk lookup identitas (GUC app.identity_lookup)
--
-- PENTING: `ENABLE` saja belum menegakkan apa pun bagi pemilik tabel (mcp_user).
-- Untuk menegakkan, DBA menjalankan bagian "ENFORCEMENT" di bawah **setelah**
-- memastikan seluruh jalur aplikasi men-set GUC (lihat runbook
-- docs/02-architecture/27-rbac-dan-ltm-runbook.md).
--
-- Idempoten: aman dijalankan berulang.
-- =============================================================================

ALTER TABLE public.memories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.member_profiles ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS memories_namespace_isolation ON public.memories;
CREATE POLICY memories_namespace_isolation ON public.memories
    USING (
        current_setting('app.namespace_all', true) = 'on'
        OR namespace = current_setting('app.namespace', true)
    )
    WITH CHECK (
        current_setting('app.namespace_all', true) = 'on'
        OR namespace = current_setting('app.namespace', true)
    );

DROP POLICY IF EXISTS member_profiles_identity_lookup ON public.member_profiles;
CREATE POLICY member_profiles_identity_lookup ON public.member_profiles
    USING (current_setting('app.identity_lookup', true) = 'on')
    WITH CHECK (current_setting('app.identity_lookup', true) = 'on');

COMMENT ON POLICY memories_namespace_isolation ON public.memories IS
    'S3-1: baris hanya terlihat bila app.namespace cocok (atau app.namespace_all=on untuk audit).';
COMMENT ON POLICY member_profiles_identity_lookup ON public.member_profiles IS
    'S3-1: profil identitas hanya dibaca oleh jalur lookup yang men-set app.identity_lookup=on.';

-- =============================================================================
-- ENFORCEMENT (jalankan hanya setelah runbook diverifikasi — butuh DBA)
-- =============================================================================
-- ALTER TABLE public.memories FORCE ROW LEVEL SECURITY;
-- ALTER TABLE public.member_profiles FORCE ROW LEVEL SECURITY;

-- Verifikasi
SELECT relname, relrowsecurity, relforcerowsecurity
FROM pg_class
WHERE relname IN ('memories', 'member_profiles')
  AND relnamespace = 'public'::regnamespace
ORDER BY relname;

SELECT polname, polrelid::regclass AS tabel, polcmd
FROM pg_policy
WHERE polrelid IN ('public.memories'::regclass, 'public.member_profiles'::regclass)
ORDER BY 2, 1;
