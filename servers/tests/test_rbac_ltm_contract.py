"""Kontrak artefak keamanan data (TASK-333 S3-1, S3-2, S3-5).

Test ini tidak menyentuh database: memastikan berkas migrasi & kode tetap memuat
kontrol yang disepakati, sehingga penghapusan tidak sengaja akan gagal di gate.
"""
from __future__ import annotations

from pathlib import Path

import pytest

# Root repo diturunkan dari lokasi berkas agar tes portabel
# (CI memakai /home/runner/work/...). TASK-347 Fase E.
_REPO = str(Path(__file__).resolve().parents[2])

ROOT = Path(__file__).resolve().parents[2]

# TASK-349 Fase E: artefak layanan ini 177 MB / 21.459 berkas -> sengaja tidak di-commit.
pytestmark = pytest.mark.skipif(
    not (ROOT / "services" / "whatsapp-bot-ai" / "memory" / "db.js").is_file(),
    reason="butuh artefak services/whatsapp-bot-ai (tidak di-commit karena 177 MB) — TASK-349 Fase E",
)


def _read(relative: str) -> str:
    path = ROOT / relative
    assert path.is_file(), f"artefak hilang: {relative}"
    return path.read_text(encoding="utf-8")


class TestRlsMemoriesProfilesContract:
    def test_memuat_enable_rls_untuk_dua_tabel(self) -> None:
        sql = _read("config/sql/2026_11_26_rls_memories_profiles.sql")
        assert "ALTER TABLE public.memories ENABLE ROW LEVEL SECURITY" in sql
        assert "ALTER TABLE public.member_profiles ENABLE ROW LEVEL SECURITY" in sql

    def test_memuat_policy_namespace_dan_identity(self) -> None:
        sql = _read("config/sql/2026_11_26_rls_memories_profiles.sql")
        assert "memories_namespace_isolation" in sql
        assert "member_profiles_identity_lookup" in sql
        assert "current_setting('app.namespace'" in sql
        assert "current_setting('app.identity_lookup'" in sql

    def test_menyediakan_langkah_force_terdokumentasi(self) -> None:
        sql = _read("config/sql/2026_11_26_rls_memories_profiles.sql")
        assert "FORCE ROW LEVEL SECURITY" in sql
        assert "ENFORCEMENT" in sql


class TestRlsSatriaContract:
    def test_pg_stores_memaksa_rls_tenant(self) -> None:
        source = _read("services/satria-mcp/src/pg_stores.py")
        assert "ENABLE ROW LEVEL SECURITY" in source
        assert "FORCE ROW LEVEL SECURITY" in source
        assert "satria_profiles_tenant" in source
        assert "satria_corr_tenant" in source
        assert "_set_tenant(cur" in source


class TestScopePrivacyContract:
    def test_migrasi_memuat_kolom_dan_trigger(self) -> None:
        sql = _read("services/whatsapp-bot-ai/memory/migration_061_scope_privacy.sql")
        assert "scope_id_hash" in sql
        assert "scope_id_masked" in sql
        assert "trg_memories_scope_privacy" in sql
        assert "hmac(" in sql


class TestDbSelectGuardContract:
    def test_denylist_pii_dan_tabel_identitas(self) -> None:
        source = _read("servers/memory/tools/postgres_tools.py")
        assert "_DENIED_TABLES" in source
        assert "member_profiles" in source
        assert "_TENANT_FILTER_REQUIRED" in source
        assert "requires an explicit" in source


class TestMemberProfileUpsertContract:
    """TASK-338: upsert kontak bot via fungsi SECURITY DEFINER (hak minimum)."""

    SQL = "config/sql/2026_11_26_upsert_member_profile_function.sql"

    def test_fungsi_security_definer_dengan_hak_minimum(self) -> None:
        sql = _read(self.SQL)
        assert "CREATE OR REPLACE FUNCTION public.upsert_member_profile" in sql
        assert "SECURITY DEFINER" in sql
        assert "REVOKE ALL ON FUNCTION public.upsert_member_profile" in sql
        assert "GRANT EXECUTE ON FUNCTION public.upsert_member_profile" in sql
        assert "TO satria_bot" in sql
        assert "app.identity_lookup" in sql

    def test_nilai_source_sesuai_check_constraint(self) -> None:
        # Kolom source varchar(16) + CHECK ('google','whatsapp','manual','merged').
        body = _read(self.SQL).split("-- 1) Fungsi upsert")[1]
        assert "'whatsapp'" in body
        assert "whatsapp_realtime" not in body

    def test_bot_memanggil_fungsi_bukan_insert_langsung(self) -> None:
        source = _read("services/whatsapp-bot-ai/index.js")
        assert "public.upsert_member_profile" in source
        assert "INSERT INTO public.member_profiles" not in source


class TestWhatsappBotRlsContract:
    """TASK-334 tahap 3 — konteks scope di Node + policy RLS per-scope."""

    SQL = "config/sql/2026_11_26_rls_whatsapp_bot_memories.sql"

    def test_sql_memuat_policy_per_scope_dan_rollback(self) -> None:
        sql = _read(self.SQL)
        assert "ALTER TABLE whatsapp_bot.memories ENABLE ROW LEVEL SECURITY" in sql
        assert "whatsapp_bot_memories_scope" in sql
        assert "current_setting('app.wa_scope_hash', true)" in sql
        assert "current_setting('app.identity_lookup', true) = 'on'" in sql
        assert "FORCE ROW LEVEL SECURITY" in sql
        assert "NO FORCE ROW LEVEL SECURITY" in sql

    def test_db_menyediakan_konteks_scope(self) -> None:
        source = _read("services/whatsapp-bot-ai/memory/db.js")
        assert "AsyncLocalStorage" in source
        assert "runWithScope" in source
        assert "app.wa_scope_hash" in source
        assert "hmac(" in source
        assert "app.identity_lookup" in source
        # query() wajib memakai client transaksi saat berada dalam konteks scope
        assert "ctx.client" in source

    def test_store_membungkus_per_scope_dan_lintas_scope(self) -> None:
        source = _read("services/whatsapp-bot-ai/memory/store.js")
        assert "function scoped(fn, scopeIndex)" in source
        assert "function crossScope(fn)" in source
        assert "saveMessage: scoped(saveMessage, 1)" in source
        assert "getMemoryStats: crossScope(getMemoryStats)" in source
        assert "runConsolidationJob: crossScope(runConsolidationJob)" in source
        # transaksi manual (merge & undo) juga wajib men-set bypass audit
        assert source.count("SELECT set_config('app.identity_lookup', 'on', true)") >= 2

    def test_skrip_cli_lintas_scope_memakai_bypass(self) -> None:
        assert "db.runWithScope(null" in _read("services/whatsapp-bot-ai/list_groups_db.js")
        assert "app.identity_lookup" in _read(
            "services/whatsapp-bot-ai/test_e2e/TASK-055-migration.test.js"
        )


class TestWhatsappBotOwnershipContract:
    """TASK-334 tahap 2 — kepemilikan & least-privilege ``whatsapp_bot.memories``.

    Mencegah regresi: SQL ownership tidak boleh kehilangan REVOKE, unit systemd
    harus memuat env bot sebagai baris terakhir (agar DATABASE_URL menimpa
    .env.core), dan konsumen operasional harus memakai DSN khusus + bypass
    eksplisit agar tidak ikut mati saat ``mcp_user`` dicabut.
    """

    SQL = "config/sql/2026_11_26_owner_whatsapp_bot_ownership.sql"

    def test_sql_memindahkan_kepemilikan_dan_mencabut_mcp_user(self) -> None:
        sql = _read(self.SQL)
        assert "ALTER SCHEMA whatsapp_bot OWNER TO satria_bot" in sql
        assert "OWNER TO satria_bot" in sql
        assert "REVOKE ALL ON whatsapp_bot.memories FROM mcp_user" in sql
        assert "has_table_privilege('mcp_user', 'whatsapp_bot.memories', 'SELECT')" in sql
        assert "bot_password" in sql

    def test_view_tidak_menembus_rls(self) -> None:
        # View dieksekusi sebagai pemilik; tanpa security_invoker ia melewati RLS.
        assert "security_invoker = true" in _read(self.SQL)

    def test_unit_memuat_env_bot_sebagai_baris_terakhir(self) -> None:
        unit = _read("infrastructure/systemd/whatsapp-bot-ai.service")
        env_lines = [ln.strip() for ln in unit.splitlines() if ln.startswith("EnvironmentFile")]
        assert env_lines, "unit tidak memuat EnvironmentFile"
        assert env_lines[-1] == "EnvironmentFile=-" + _REPO + "/config/env/.env.whatsapp-bot"

    def test_unit_orchestrator_memuat_env_bot(self) -> None:
        # Tool SUPERADMIN `list_durable_memory` membaca whatsapp_bot.memories dari
        # orchestrator; tanpa DSN bot tool itu kehilangan akses setelah TASK-334.
        unit = _read("infrastructure/systemd/mcp-ai-orchestrator.service")
        assert "EnvironmentFile=-" + _REPO + "/config/env/.env.memory-bot" in unit
        # .env.whatsapp-bot memuat DATABASE_URL; memakainya di sini akan menimpa
        # identitas DB utama orchestrator (terbukti 26 Nov 2026: public.memories
        # jadi "permission denied").
        assert "config/env/.env.whatsapp-bot" not in unit

    def test_konsumen_memakai_dsn_khusus_dan_bypass(self) -> None:
        for relative in (
            "scripts/ops/rbac_ltm_metrics.py",
            "scripts/ops/set_wa_scope_salt.py",
            "services/ai-orchestrator/mcp_tools.py",
        ):
            source = _read(relative)
            assert "WA_MEMORY_PG_DSN" in source, relative
            assert "app.identity_lookup" in source, relative
