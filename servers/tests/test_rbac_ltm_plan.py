"""Regresi RBAC Fase 1 (TASK-333 S1-1, S1-2, S1-3).

Menguji dua kontrak keamanan tanpa menyentuh layanan atau data nyata:

1. Otorisasi loket ULA **fail-closed**: email kosong / literal template ditolak.
2. Capability minimum per tool ditegakkan untuk ULA dan `mcp-office`, termasuk
   jalur HTTP `/tools/call` dan JSON-RPC `/messages`, serta tidak ada eksekusi
   tool sebelum otorisasi lulus.
"""
from __future__ import annotations

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from servers import capability_guard, identity_rbac
from servers.base import ToolResult

PUBLIC = identity_rbac.FunctionalRole.PUBLIC_RETAIL
STAF = identity_rbac.FunctionalRole.STAF_UNIT
LOKET = identity_rbac.FunctionalRole.LOKET_ULA


def _caps(role: identity_rbac.FunctionalRole) -> frozenset[str]:
    return identity_rbac.ROLE_CAPABILITIES[role]


@pytest.fixture
def ula():
    from servers.ula import main as module

    return module


@pytest.fixture
def office():
    from servers.office import main as module

    return module


class TestUlaFailClosed:
    def test_email_kosong_ditolak(self, ula) -> None:
        assert ula._is_authorized_ula_user(None) is False
        assert ula._is_authorized_ula_user("") is False
        assert ula._is_authorized_ula_user("   ") is False

    def test_literal_template_ditolak(self, ula) -> None:
        assert ula._is_authorized_ula_user("{{LIBRECHAT_USER_EMAIL}}") is False

    def test_operator_allowlist_diterima(self, ula) -> None:
        assert ula._is_authorized_ula_user("asepsafrudin@gmail.com") is True

    def test_email_tak_dikenal_ditolak(self, ula, monkeypatch) -> None:
        class _FallbackProfile:
            resolved_from = "fallback"
            functional_role = PUBLIC

            def has_capability(self, _capability: str) -> bool:
                return False

        monkeypatch.setattr(
            identity_rbac, "resolve_unified_profile", lambda **_: _FallbackProfile()
        )
        assert ula._is_authorized_ula_user("orang@luar.example") is False


class TestUlaCapability:
    def _prepare(self, ula, monkeypatch, role) -> None:
        monkeypatch.setattr(ula, "_is_authorized_ula_user", lambda _email: True)
        monkeypatch.setattr(
            capability_guard,
            "capabilities_for_email",
            lambda email, **_kwargs: _caps(role),
        )

    def test_staf_tidak_boleh_register_intake(self, ula, monkeypatch) -> None:
        self._prepare(ula, monkeypatch, STAF)
        with pytest.raises(HTTPException) as err:
            ula._enforce_tool_access("ula_register_intake", "staf@satria.local")
        assert err.value.status_code == 403

    def test_loket_boleh_register_intake(self, ula, monkeypatch) -> None:
        self._prepare(ula, monkeypatch, LOKET)
        ula._enforce_tool_access("ula_register_intake", "loket@satria.local")

    def test_publik_tidak_boleh_baca_intake(self, ula, monkeypatch) -> None:
        self._prepare(ula, monkeypatch, PUBLIC)
        with pytest.raises(HTTPException) as err:
            ula._enforce_tool_access("ula_search_intake", "publik@example.com")
        assert err.value.status_code == 403

class TestOfficeCapability:
    @pytest.mark.parametrize(
        "tool",
        [
            "allocate_nomor_puu",
            "query_register_puu",
            "query_preseden_naskah_dinas",
            "write_docx",
            "read_docx",
            "extract_text_pdf",
        ],
    )
    def test_publik_ditolak(self, office, monkeypatch, tool: str) -> None:
        monkeypatch.setattr(
            capability_guard,
            "capabilities_for_email",
            lambda email, **_kwargs: _caps(PUBLIC),
        )
        with pytest.raises(HTTPException) as err:
            office.enforce_capability(
                tool,
                "publik@example.com",
                office.TOOL_REQUIRED_CAPABILITY,
                server_label="mcp-office",
            )
        assert err.value.status_code == 403

    def test_staf_boleh_arsip_tetapi_tidak_boleh_penomoran(self, office, monkeypatch) -> None:
        monkeypatch.setattr(
            capability_guard,
            "capabilities_for_email",
            lambda email, **_kwargs: _caps(STAF),
        )
        office.enforce_capability(
            "query_register_puu",
            "staf@satria.local",
            office.TOOL_REQUIRED_CAPABILITY,
            server_label="mcp-office",
        )
        with pytest.raises(HTTPException) as err:
            office.enforce_capability(
                "allocate_nomor_puu",
                "staf@satria.local",
                office.TOOL_REQUIRED_CAPABILITY,
                server_label="mcp-office",
            )
        assert err.value.status_code == 403

    def test_loket_boleh_penomoran(self, office, monkeypatch) -> None:
        monkeypatch.setattr(
            capability_guard,
            "capabilities_for_email",
            lambda email, **_kwargs: _caps(LOKET),
        )
        office.enforce_capability(
            "allocate_nomor_puu",
            "loket@satria.local",
            office.TOOL_REQUIRED_CAPABILITY,
            server_label="mcp-office",
        )


class TestOfficeEndpointEnforcement:
    def test_tanpa_email_ditolak_sebelum_eksekusi(self, office, monkeypatch) -> None:
        called = {"n": 0}

        async def _fake_execute(_name, _payload):
            called["n"] += 1
            return ToolResult.success({})

        monkeypatch.setattr(office.tool_registry, "execute_tool", _fake_execute)
        client = TestClient(office.app)
        response = client.post(
            "/tools/call", json={"tool": "allocate_nomor_puu", "payload": {}}
        )
        assert response.status_code == 403
        assert called["n"] == 0, "tool tidak boleh dieksekusi sebelum otorisasi lulus"

    def test_jsonrpc_messages_menolak_penomoran(self, office, monkeypatch) -> None:
        monkeypatch.setattr(
            capability_guard,
            "capabilities_for_email",
            lambda email, **_kwargs: _caps(PUBLIC),
        )
        client = TestClient(office.app)
        response = client.post(
            "/messages",
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "allocate_nomor_puu", "arguments": {}},
            },
            headers={"X-User-Email": "publik@example.com"},
        )
        assert response.status_code == 403

    def test_tool_terbuka_tetap_jalan_untuk_staf(self, office, monkeypatch) -> None:
        called = {"n": 0}

        async def _fake_execute(_name, _payload):
            called["n"] += 1
            return ToolResult.success({"ok": True})

        monkeypatch.setattr(office.tool_registry, "execute_tool", _fake_execute)
        monkeypatch.setattr(
            capability_guard,
            "capabilities_for_email",
            lambda email, **_kwargs: _caps(STAF),
        )
        client = TestClient(office.app)
        response = client.post(
            "/tools/call",
            json={"tool": "read_docx", "payload": {}},
            headers={"X-User-Email": "staf@satria.local"},
        )
        assert response.status_code == 200
        assert called["n"] == 1

