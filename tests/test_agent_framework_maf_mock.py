"""Tes mock (tanpa LLM/DB live) untuk inti Microsoft Agent Framework (MAF) — TASK-355 Fase E.

`core/agent-framework/test_*.py` adalah skrip yang dijalankan `run_all_tests.py`
(bukan modul pytest), sehingga tidak dapat dikoleksi langsung oleh gate. Berkas ini
menyediakan subset murni (pembuatan klien/agen/registry tanpa koneksi, session store,
guardrail, dan prompt builder) yang aman untuk `make test` dan `make test-ci`.
"""
from __future__ import annotations

from core.agent_framework.client import ModelClientFactory, SupportedProvider
from core.agent_framework.mcp_registry import DynamicMCPRegistry
from core.agent_framework.prompt_builder import DynamicPromptBuilder, RbacRole, UserRbacProfile
from core.agent_framework.session_store import PersistentSessionStore
from core.agent_framework.telemetry import MAFTelemetryGuardrails


def test_model_client_factory_ollama_and_agent():
    client = ModelClientFactory.create_client(SupportedProvider.OLLAMA, model_name="qwen2.5-coder:7b")
    assert client is not None

    agent = ModelClientFactory.create_agent(
        name="TestAgent", instructions="You are a test assistant.", provider=SupportedProvider.OLLAMA
    )
    assert agent is not None
    assert agent.name == "TestAgent"


def test_mcp_registry_stdio_tool_and_legal_profile():
    registry = DynamicMCPRegistry()
    tool = registry.get_unified_stdio_tool(allowed_tools=["query_db", "describe_table"])
    assert tool is not None
    assert tool.name == "mcp-unified"
    assert len(registry.get_tools_for_profile("legal")) > 0


def test_session_store_resolve_and_cross_channel_map():
    store = PersistentSessionStore()
    sid = store.resolve_session_id("telegram", "user_9988")
    assert sid == "session_telegram_user_9988"

    store.map_channel_identity("whatsapp", "62812345678", sid)
    assert store.resolve_session_id("whatsapp", "62812345678") == sid


def test_telemetry_sql_safety_guardrails():
    guard = MAFTelemetryGuardrails
    assert guard.validate_sql_safety("SELECT * FROM surat_masuk WHERE id = 1") is True
    assert guard.validate_sql_safety("DROP TABLE surat_masuk") is False
    assert guard.validate_sql_safety("DELETE FROM surat_masuk") is False


def test_telemetry_storage_isolation_guardrails():
    guard = MAFTelemetryGuardrails
    assert guard.validate_storage_path("storage/reports/doc.pdf") is True
    assert guard.validate_storage_path("core/agent-framework/bad_state.json") is False


def test_prompt_builder_super_admin_anchor():
    admin_user = UserRbacProfile(
        user_id="asep_safrudin",
        full_name="Asep Safrudin, S.Kom",
        nip="198501012010011001",
        jabatan="Penata Layanan Operasional / Administrator",
        unit_kerja="Sekretariat Ditjen Bina Bangda",
        tim_kerja="Tata Usaha & Sistem Informasi",
        role=RbacRole.SUPER_ADMIN.value,
        permissions=["admin_manage", "full_audit"],
    )
    prompt = DynamicPromptBuilder.build_prompt(admin_user)
    assert "Asep Safrudin, S.Kom" in prompt
    assert "MICROSOFT AGENT FRAMEWORK" in prompt
    assert "WEWENANG SUPER ADMINISTRATOR" in prompt