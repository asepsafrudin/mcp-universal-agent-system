"""Tes cakupan `servers/capability_guard.py` (TASK-346 Fase D).

Modul ini adalah penjaga otorisasi per-tool untuk `mcp-office-server` dan `mcp-ula-server`.
Sebelum tes ini, cakupannya 44–60%: seluruh badan `capabilities_for_email` dan cabang
`raise HTTPException` belum tersentuh, sehingga regresi fail-closed bisa lolos tanpa gejala.

Kontrak yang ditegakkan:
1. Tanpa identitas sah (kosong / literal template `{{...}}`) → **tanpa** capability (fail-closed).
2. Fallback allowlist eksplisit → capability SUPERADMIN (jalur operator tepercaya).
3. Profil yang tidak berasal dari PostgreSQL → tanpa capability.
4. Profil PostgreSQL → capability sesuai peran; peran tak dikenal → kosong.
5. `enforce_capability` menolak dengan 403 yang menyebut server, tool, dan capability.
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from servers import capability_guard, identity_rbac
from servers.identity_rbac import FunctionalRole


def _profile(role: FunctionalRole, resolved_from: str = "postgres") -> SimpleNamespace:
    return SimpleNamespace(resolved_from=resolved_from, functional_role=role)


class TestCapabilitiesForEmailFailClosed:
    @pytest.mark.parametrize("email", [None, "", "   ", "{{EMAIL}}", "{{ user_email }}"])
    def test_identitas_tidak_sah_tanpa_capability(self, email) -> None:
        assert capability_guard.capabilities_for_email(email) == frozenset()

    def test_literal_template_tidak_dianggap_email(self) -> None:
        # Literal template tidak boleh dianggap identitas sah walau non-kosong.
        assert capability_guard.capabilities_for_email("{{email}}") == frozenset()

    def test_fallback_allowlist_memberi_capability_superadmin(self) -> None:
        caps = capability_guard.capabilities_for_email(
            "Operator@Example.Gov", fallback_allowlist=["operator@example.gov"]
        )
        assert caps == identity_rbac.ROLE_CAPABILITIES[FunctionalRole.SUPERADMIN]

    def test_fallback_allowlist_tidak_cocok(self) -> None:
        assert capability_guard.capabilities_for_email(
            "lain@example.gov", fallback_allowlist=["operator@example.gov"]
        ) == frozenset()

    def test_resolusi_profil_melempar_exception_tanpa_capability(self, monkeypatch) -> None:
        def _boom(**_kwargs):
            raise RuntimeError("db tidak tersedia")

        monkeypatch.setattr(identity_rbac, "resolve_unified_profile", _boom)
        assert capability_guard.capabilities_for_email("staf@example.gov") == frozenset()

    def test_profil_bukan_postgres_tanpa_capability(self, monkeypatch) -> None:
        monkeypatch.setattr(
            identity_rbac,
            "resolve_unified_profile",
            lambda **_kw: _profile(FunctionalRole.STAF_UNIT, resolved_from="fallback"),
        )
        assert capability_guard.capabilities_for_email("staf@example.gov") == frozenset()

    def test_profil_postgres_memakai_capability_peran(self, monkeypatch) -> None:
        monkeypatch.setattr(
            identity_rbac,
            "resolve_unified_profile",
            lambda **_kw: _profile(FunctionalRole.LOKET_ULA),
        )
        assert (
            capability_guard.capabilities_for_email("loket@example.gov")
            == identity_rbac.ROLE_CAPABILITIES[FunctionalRole.LOKET_ULA]
        )

    def test_peran_tak_dikenal_tanpa_capability(self, monkeypatch) -> None:
        monkeypatch.setattr(
            identity_rbac,
            "resolve_unified_profile",
            lambda **_kw: SimpleNamespace(resolved_from="postgres", functional_role="ROLE_ASING"),
        )
        assert capability_guard.capabilities_for_email("asing@example.gov") == frozenset()


class TestEnforceCapability:
    REQUIRED = {"generate_nota_dinas": "office_naskah", "query_register_puu": "office_arsip_internal"}

    def test_tool_tanpa_syarat_capability_diizinkan(self) -> None:
        # Tidak ada entri → tidak ada pengecekan (utilitas/read-only tetap terbuka).
        capability_guard.enforce_capability("read_docx", None, self.REQUIRED)

    def test_identitas_dengan_capability_diizinkan(self, monkeypatch) -> None:
        monkeypatch.setattr(
            identity_rbac,
            "resolve_unified_profile",
            lambda **_kw: _profile(FunctionalRole.STAF_UNIT),
        )
        capability_guard.enforce_capability("generate_nota_dinas", "staf@example.gov", self.REQUIRED)

    def test_identitas_tanpa_capability_ditolak_403(self, monkeypatch) -> None:
        monkeypatch.setattr(
            identity_rbac,
            "resolve_unified_profile",
            lambda **_kw: _profile(FunctionalRole.PUBLIC_RETAIL),
        )
        with pytest.raises(HTTPException) as exc:
            capability_guard.enforce_capability(
                "query_register_puu", "publik@example.gov", self.REQUIRED, server_label="mcp-office"
            )
        assert exc.value.status_code == 403
        detail = str(exc.value.detail)
        assert "mcp-office" in detail
        assert "query_register_puu" in detail
        assert "office_arsip_internal" in detail

    def test_email_kosong_selalu_ditolak_untuk_tool_berkebutuhan(self) -> None:
        with pytest.raises(HTTPException) as exc:
            capability_guard.enforce_capability("generate_nota_dinas", "", self.REQUIRED)
        assert exc.value.status_code == 403
