"""Kontrak artefak keamanan data (TASK-333 S3-1, S3-2, S3-5).

Test ini tidak menyentuh database: memastikan berkas migrasi & kode tetap memuat
kontrol yang disepakati, sehingga penghapusan tidak sengaja akan gagal di gate.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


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
