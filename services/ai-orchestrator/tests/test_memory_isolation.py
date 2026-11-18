"""
services/ai-orchestrator/tests/test_memory_isolation.py
TASK-116 Epic 2 (116-I): Unit tests untuk isolasi namespace MemForge Native.

Pengujian mencakup:
- Namespace resolution yang benar per agen
- Penolakan agen yang tidak dikenal
- Isolasi akses antar agen (zero-leakage policy)
- Hak akses super untuk orchestrator
- Akses shared namespace
- NativeMemoryClient graceful degradation

Jalankan dengan:
    cd /home/aseps/MCP/services/ai-orchestrator
    python -m pytest tests/test_memory_isolation.py -v
"""

import sys
import os
import pytest

# Setup path agar bisa import memory package
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from memory.namespace_map import (
    get_namespace,
    get_agent_from_namespace,
    is_access_allowed,
    list_all_namespaces,
    NAMESPACE_MAP,
    SUPER_AGENTS,
    SHARED_NAMESPACES,
)
from memory.native_memory_client import NativeMemoryClient


# ─────────────────────────────────────────────────────────────────────────────
# §1. Namespace Resolution Tests (116-G)
# ─────────────────────────────────────────────────────────────────────────────

class TestNamespaceResolution:
    def test_pencari_resolves_correctly(self):
        assert get_namespace("pencari") == "puu:regulasi:pencari"

    def test_verifikator_resolves_correctly(self):
        assert get_namespace("verifikator") == "puu:dokumen:verifikator"

    def test_penyusun_resolves_correctly(self):
        assert get_namespace("penyusun") == "puu:naskah:penyusun"

    def test_koordinator_resolves_correctly(self):
        assert get_namespace("koordinator") == "puu:surat:koordinator"

    def test_orchestrator_resolves_correctly(self):
        assert get_namespace("orchestrator") == "puu:orchestrator:main"

    def test_legal_analyst_resolves_correctly(self):
        assert get_namespace("legal") == "puu:legal:analyst"

    def test_alias_search_regulation(self):
        """Alias harus resolve ke namespace yang sama dengan canonical."""
        assert get_namespace("search_regulation") == get_namespace("pencari")

    def test_alias_srikandi(self):
        assert get_namespace("srikandi") == get_namespace("koordinator")

    def test_unknown_agent_returns_none(self):
        assert get_namespace("unknown_agent") is None

    def test_empty_string_returns_none(self):
        assert get_namespace("") is None

    def test_case_insensitive_lookup(self):
        assert get_namespace("PENCARI") == "puu:regulasi:pencari"
        assert get_namespace("Orchestrator") == "puu:orchestrator:main"

    def test_reverse_lookup(self):
        ns = "puu:regulasi:pencari"
        agent = get_agent_from_namespace(ns)
        assert agent is not None
        assert get_namespace(agent) == ns

    def test_all_namespaces_not_default(self):
        """Tidak ada namespace yang menggunakan 'default' (AGENTS.md Rule #5)."""
        for agent, ns in NAMESPACE_MAP.items():
            assert ns != "default", f"Agen '{agent}' menggunakan namespace 'default' — DILARANG!"

    def test_all_namespaces_valid_format(self):
        """Semua namespace harus mengikuti pola (puu|bot|ghs):x:y atau shared_x."""
        import re
        pattern = re.compile(r"^((puu|bot|ghs):[a-z_]+:[a-z_]+|shared_[a-z_]+)$")
        for agent, ns in NAMESPACE_MAP.items():
            assert pattern.match(ns), f"Namespace '{ns}' (agen '{agent}') tidak valid!"

    def test_hasanah_resolves_to_isolated_ghs_namespace(self):
        """Hasanah Bot wajib terisolasi di ghs:komunitas:hasanah (bukan puu:*)."""
        assert get_namespace("hasanah") == "ghs:komunitas:hasanah"
        assert get_namespace("hasanah_bot") == "ghs:komunitas:hasanah"
        assert is_access_allowed("hasanah", "ghs:komunitas:hasanah") is True
        assert is_access_allowed("hasanah", "puu:orchestrator:main") is False
        assert is_access_allowed("hasanah", "puu:regulasi:pencari") is False


# ─────────────────────────────────────────────────────────────────────────────
# §2. Namespace Isolation / Access Control Tests (116-I)
# ─────────────────────────────────────────────────────────────────────────────

class TestNamespaceIsolation:
    def test_agent_can_access_own_namespace(self):
        """Agen boleh akses namespace-nya sendiri."""
        assert is_access_allowed("pencari", "puu:regulasi:pencari") is True
        assert is_access_allowed("verifikator", "puu:dokumen:verifikator") is True

    def test_agent_cannot_access_other_namespace(self):
        """Agen TIDAK BOLEH akses namespace agen lain (zero-leakage)."""
        assert is_access_allowed("pencari", "puu:dokumen:verifikator") is False
        assert is_access_allowed("verifikator", "puu:regulasi:pencari") is False
        assert is_access_allowed("penyusun", "puu:surat:koordinator") is False
        assert is_access_allowed("koordinator", "puu:naskah:penyusun") is False

    def test_orchestrator_can_access_all_namespaces(self):
        """Orchestrator (super agen) boleh akses semua namespace."""
        all_namespaces = list_all_namespaces()
        for ns in all_namespaces:
            assert is_access_allowed("orchestrator", ns) is True, \
                f"Orchestrator seharusnya boleh akses '{ns}'"

    def test_all_agents_can_access_shared_namespaces(self):
        """Semua agen boleh read shared_* namespace."""
        agents = ["pencari", "verifikator", "penyusun", "koordinator"]
        for agent in agents:
            for shared_ns in SHARED_NAMESPACES:
                assert is_access_allowed(agent, shared_ns) is True, \
                    f"Agen '{agent}' seharusnya bisa akses '{shared_ns}'"

    def test_unknown_agent_denied_from_any_namespace(self):
        """Agen tidak dikenal tidak boleh akses namespace manapun (kecuali shared)."""
        assert is_access_allowed("hacker_bot", "puu:regulasi:pencari") is False
        assert is_access_allowed("unknown", "puu:orchestrator:main") is False

    def test_super_agents_set(self):
        """Pastikan hanya agen yang seharusnya ada di SUPER_AGENTS."""
        assert "orchestrator" in SUPER_AGENTS
        assert "pencari" not in SUPER_AGENTS
        assert "verifikator" not in SUPER_AGENTS

    def test_cross_domain_isolation(self):
        """Pastikan tidak ada kebocoran lintas domain."""
        # legal tidak boleh akses surat
        assert is_access_allowed("legal", "puu:surat:koordinator") is False
        # pencari tidak boleh akses naskah
        assert is_access_allowed("pencari", "puu:naskah:penyusun") is False
        # penyusun tidak boleh akses legal
        assert is_access_allowed("penyusun", "puu:legal:analyst") is False


# ─────────────────────────────────────────────────────────────────────────────
# §3. NativeMemoryClient Tests (116-H)
# ─────────────────────────────────────────────────────────────────────────────

class TestNativeMemoryClientInit:
    def test_instantiation_with_default(self):
        """Client bisa diinstansiasi tanpa argumen."""
        client = NativeMemoryClient()
        assert client.caller_agent_id == "orchestrator"

    def test_instantiation_with_agent_id(self):
        client = NativeMemoryClient(caller_agent_id="test_agent")
        assert client.caller_agent_id == "test_agent"

    def test_resolve_namespace_known_agent(self):
        client = NativeMemoryClient(caller_agent_id="orchestrator")
        ns = client._resolve_namespace("pencari")
        assert ns == "puu:regulasi:pencari"

    def test_resolve_namespace_unknown_agent_returns_none(self):
        client = NativeMemoryClient(caller_agent_id="orchestrator")
        ns = client._resolve_namespace("agen_tidak_dikenal")
        assert ns is None

    def test_resolve_namespace_access_denied(self):
        """Jika caller_agent_id adalah 'pencari' dan coba akses namespace verifikator, harus None."""
        client = NativeMemoryClient(caller_agent_id="pencari")
        # pencari mencoba akses namespace verifikator secara eksplisit
        ns = client._resolve_namespace("verifikator")
        # verifikator tidak ada di akses pencari
        assert ns is None

    def test_resolve_namespace_orchestrator_can_access_all(self):
        """Orchestrator boleh akses namespace agen manapun."""
        client = NativeMemoryClient(caller_agent_id="orchestrator")
        for agent_name in ["pencari", "verifikator", "penyusun", "koordinator"]:
            ns = client._resolve_namespace(agent_name)
            assert ns is not None, f"Orchestrator harus bisa akses namespace {agent_name}"

    def test_resolve_explicit_namespace_valid(self):
        client = NativeMemoryClient(caller_agent_id="orchestrator")
        ns = client._resolve_namespace("pencari", explicit_namespace="puu:regulasi:pencari")
        assert ns == "puu:regulasi:pencari"

    def test_degraded_mode_recall_returns_empty_string(self):
        """Jika MCP tidak tersedia, recall harus return '' (bukan raise exception)."""
        import asyncio
        client = NativeMemoryClient()
        client._available = False  # Paksa mode degraded

        result = asyncio.run(
            client.recall("query apapun", agent_name="pencari")
        )
        assert result == ""

    def test_degraded_mode_remember_returns_unavailable(self):
        """Jika MCP tidak tersedia, remember harus return status unavailable."""
        import asyncio
        client = NativeMemoryClient()
        client._available = False  # Paksa mode degraded

        result = asyncio.run(
            client.remember("konten apapun", agent_name="pencari")
        )
        assert result["status"] in ("unavailable", "skipped")


# ─────────────────────────────────────────────────────────────────────────────
# §4. Integration: list_all_namespaces
# ─────────────────────────────────────────────────────────────────────────────

class TestListNamespaces:
    def test_returns_list(self):
        result = list_all_namespaces()
        assert isinstance(result, list)
        assert len(result) > 0

    def test_no_duplicates(self):
        result = list_all_namespaces()
        assert len(result) == len(set(result))

    def test_puu_namespaces_present(self):
        result = list_all_namespaces()
        assert "puu:regulasi:pencari" in result
        assert "puu:orchestrator:main" in result


# ─────────────────────────────────────────────────────────────────────────────
# Main (run tests langsung)
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Quick runner tanpa pytest
    import traceback
    tests = [
        TestNamespaceResolution,
        TestNamespaceIsolation,
        TestNativeMemoryClientInit,
        TestListNamespaces,
    ]
    passed = failed = 0
    for cls in tests:
        obj = cls()
        for method_name in [m for m in dir(obj) if m.startswith("test_")]:
            try:
                getattr(obj, method_name)()
                print(f"  [OK] {cls.__name__}.{method_name}")
                passed += 1
            except AssertionError as e:
                print(f"  [FAIL] {cls.__name__}.{method_name}: {e}")
                failed += 1
            except Exception as e:
                print(f"  [ERROR] {cls.__name__}.{method_name}: {e}")
                traceback.print_exc()
                failed += 1

    print(f"\n{'='*50}")
    print(f"TASK-116 Epic 2 Tests: {passed} passed, {failed} failed")
    if failed > 0:
        sys.exit(1)
