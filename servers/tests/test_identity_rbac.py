"""Unit test untuk helper resolusi identitas & RBAC lintas-kanal."""

from __future__ import annotations

from servers.identity_rbac import (
    FunctionalRole,
    clear_profile_cache,
    resolve_unified_profile,
)


def test_resolve_profile_by_email_and_wa_share_canonical_id() -> None:
    clear_profile_cache()
    calls: list[dict] = []

    def fake_loader(**kwargs):
        calls.append(kwargs)
        return {
            "whatsapp_id": "6287871393744@s.whatsapp.net",
            "email": "agenda.ulabangda@gmail.com",
            "name": "Ahmad Haidir",
            "segment": "kantor",
            "canonical_user_id": "cid-haidir-001",
            "unit_code": "ULA",
            "functional_role": "LOKET_ULA",
            "tier": "instansi",
        }

    p_email = resolve_unified_profile(email="Agenda.UlaBangda@gmail.com", db_loader=fake_loader)
    p_wa = resolve_unified_profile(whatsapp_id="6287871393744@s.whatsapp.net", db_loader=fake_loader)

    assert p_email.canonical_user_id == "cid-haidir-001"
    assert p_wa.canonical_user_id == "cid-haidir-001"
    assert p_email.functional_role == FunctionalRole.LOKET_ULA
    assert p_email.has_capability("ula_write_register") is True
    assert p_email.has_capability("admin_system") is False
    assert p_email.can_view_ula_unit("SUPD_II") is True
    assert len(calls) == 2


def test_unknown_user_falls_back_to_public_retail() -> None:
    clear_profile_cache()
    profile = resolve_unified_profile(
        email="warga@example.com",
        db_loader=lambda **_: None,
    )
    assert profile.functional_role == FunctionalRole.PUBLIC_RETAIL
    assert profile.unit_code == "EXTERNAL"
    assert profile.tier == "free"
    assert profile.resolved_from == "fallback"
    assert profile.has_capability("public_research") is True
    assert profile.has_capability("office_naskah") is False
    assert profile.has_capability("ula_write_register") is False


def test_staf_unit_scope_filtering() -> None:
    clear_profile_cache()
    profile = resolve_unified_profile(
        whatsapp_id="628111111@s.whatsapp.net",
        db_loader=lambda **_: {
            "whatsapp_id": "628111111@s.whatsapp.net",
            "segment": "kantor",
            "unit_code": "SUPD_II",
            "functional_role": "STAF_UNIT",
            "tier": "instansi",
        },
    )
    assert profile.has_capability("office_naskah") is True
    assert profile.has_capability("ula_write_register") is False
    assert profile.can_view_ula_unit("SUPD_II") is True
    assert profile.can_view_ula_unit("SUPD_III") is False


def test_profile_ttl_cache_prevents_repeated_db_calls() -> None:
    clear_profile_cache()
    counter = {"n": 0}

    def counting_loader(**_):
        counter["n"] += 1
        return {
            "email": "asepsafrudin@gmail.com",
            "segment": "superadmin",
            "unit_code": "SETDITJEN",
            "functional_role": "SUPERADMIN",
            "tier": "instansi",
        }

    p1 = resolve_unified_profile(email="asepsafrudin@gmail.com", ttl_seconds=60.0, db_loader=counting_loader)
    p2 = resolve_unified_profile(email="asepsafrudin@gmail.com", ttl_seconds=60.0, db_loader=counting_loader)
    assert counter["n"] == 1
    assert p1 == p2
    assert p1.has_capability("admin_system") is True


def test_role_guidance_menu_varies_by_role(monkeypatch) -> None:
    import importlib.util
    from pathlib import Path

    orch_file = Path(__file__).resolve().parents[2] / "services" / "ai-orchestrator" / "rbac.py"
    spec = importlib.util.spec_from_file_location("ai_orch_rbac", orch_file)
    assert spec is not None and spec.loader is not None
    orch_rbac = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(orch_rbac)

    clear_profile_cache()
    monkeypatch.setattr(
        orch_rbac,
        "get_unified_profile",
        lambda uid: resolve_unified_profile(
            whatsapp_id=uid,
            db_loader=lambda **_: {
                "whatsapp_id": uid,
                "unit_code": "ULA",
                "functional_role": "LOKET_ULA",
            },
        ),
    )
    ula_menu = orch_rbac.build_role_guidance_menu("6287871393744@s.whatsapp.net")
    assert "Petugas Loket ULA" in ula_menu
    assert "Unit: *ULA*" in ula_menu
    assert "Loket ULA Bangda" in ula_menu
    assert "https://satria.supd2.net" in ula_menu

