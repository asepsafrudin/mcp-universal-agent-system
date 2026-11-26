-- =============================================================================
-- TASK-335: RLS untuk satria_user_entitlements & satria_billing_orders (:5432)
-- =============================================================================
-- Prasyarat kode (sudah terpasang 26 Nov 2026):
--   * services/satria-mcp/src/entitlement_store.py → set_config('app.user_email', …)
--   * workspace/satria-billing/src/ledger.py       → set_config('app.identity_lookup','on')
--   Test kontrak: services/satria-mcp/tests/test_rls_guc_contract.py (6 test)
--
-- Idempoten: aman dijalankan berulang.
-- Pemilik tabel: satria_app (bukan superuser aplikasi); FORCE wajib agar owner tunduk.
-- =============================================================================

ALTER TABLE public.satria_user_entitlements ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.satria_billing_orders ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS entitlements_owner_or_service ON public.satria_user_entitlements;
CREATE POLICY entitlements_owner_or_service ON public.satria_user_entitlements
    USING (
        current_setting('app.identity_lookup', true) = 'on'
        OR email = current_setting('app.user_email', true)
    )
    WITH CHECK (
        current_setting('app.identity_lookup', true) = 'on'
        OR email = current_setting('app.user_email', true)
    );

DROP POLICY IF EXISTS billing_owner_or_service ON public.satria_billing_orders;
CREATE POLICY billing_owner_or_service ON public.satria_billing_orders
    USING (
        current_setting('app.identity_lookup', true) = 'on'
        OR email = current_setting('app.user_email', true)
    )
    WITH CHECK (
        current_setting('app.identity_lookup', true) = 'on'
        OR email = current_setting('app.user_email', true)
    );

COMMENT ON POLICY entitlements_owner_or_service ON public.satria_user_entitlements IS
    'TASK-335: pemilik email atau sesi layanan billing (app.identity_lookup=on).';
COMMENT ON POLICY billing_owner_or_service ON public.satria_billing_orders IS
    'TASK-335: pemilik email atau sesi layanan billing (app.identity_lookup=on).';

-- =============================================================================
-- ENFORCEMENT (jalankan HANYA setelah uji manual 1 akun berbayar + laporan)
-- =============================================================================
-- ALTER TABLE public.satria_user_entitlements FORCE ROW LEVEL SECURITY;
-- ALTER TABLE public.satria_billing_orders FORCE ROW LEVEL SECURITY;

-- Verifikasi flag
SELECT relname, relrowsecurity, relforcerowsecurity
FROM pg_class
WHERE relname IN ('satria_user_entitlements', 'satria_billing_orders')
  AND relnamespace = 'public'::regnamespace
ORDER BY relname;

-- Verifikasi policy
SELECT polname, polrelid::regclass AS tabel, polcmd
FROM pg_policy
WHERE polrelid IN ('public.satria_user_entitlements'::regclass,
                   'public.satria_billing_orders'::regclass)
ORDER BY 2, 1;
