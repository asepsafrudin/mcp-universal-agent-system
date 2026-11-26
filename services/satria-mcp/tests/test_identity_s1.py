"""Regresi identitas server-side Satria MCP (TASK-333 S1-4, S1-9, S1-10, S1-11)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from config import SatriaMcpSettings
from identity import IdentityProfile
from rbac import RoleTier, UserContext
from server import create_app


def _settings() -> SatriaMcpSettings:
    return SatriaMcpSettings(
        host="127.0.0.1",
        port=8107,
        deployment_mode="retail",
        free_token="tok-free",
        pro_token="tok-pro",
        instansi_token="tok-instansi",
        pg_dsn="",
        redis_url="",
        mcp_unified_url="http://127.0.0.1:8000",
        jev_url="http://127.0.0.1:8009",
        maf_url="http://127.0.0.1:8010",
        vane_searxng_url="http://127.0.0.1:8091",
        doctr_ocr_url="http://127.0.0.1:8090",
    )


@pytest.fixture()
def client() -> TestClient:
    return TestClient(create_app(_settings()))


@pytest.fixture()
def stub_identity(monkeypatch):
    """Stub profil: admin@satria.test=SUPERADMIN, staf@satria.test=STAF_UNIT."""
    import server as server_module

    profiles = {
        "admin@satria.test": IdentityProfile(
            canonical_user_id="admin-puu",
            email="admin@satria.test",
            name="Admin",
            segment="superadmin",
            unit_code="SETDITJEN",
            functional_role="SUPERADMIN",
            tier="instansi",
        ),
        "staf@satria.test": IdentityProfile(
            canonical_user_id="staf-1",
            email="staf@satria.test",
            name="Staf",
            segment="kantor",
            unit_code="SUPD_I",
            functional_role="STAF_UNIT",
            tier="instansi",
        ),
    }
    monkeypatch.setattr(
        server_module,
        "resolve_identity_by_email",
        lambda email: profiles.get((email or "").strip().lower()),
    )
    return profiles


def test_is_admin_hanya_superadmin() -> None:
    """S1-9: tier instansi atau role generik tidak otomatis menjadi admin."""
    assert UserContext(user_id="u", role="SUPERADMIN", tier=RoleTier.INSTANSI).is_admin is True
    assert UserContext(user_id="u", role="STAF_UNIT", tier=RoleTier.INSTANSI).is_admin is False
    assert UserContext(user_id="superadmin", role="ritel", tier=RoleTier.FREE).is_admin is False


def test_tanpa_email_tier_diturunkan_ke_free(client: TestClient) -> None:
    """S1-10: token PRO tanpa email terverifikasi tidak mendapat tool PRO."""
    res = client.get("/mcp/tools", headers={"Authorization": "Bearer tok-pro"})
    assert res.status_code == 200
    assert res.json()["tier"] == "free"


def test_email_tanpa_profil_tetap_free(client: TestClient, stub_identity) -> None:
    """Email yang tidak ada di member_profiles tidak menaikkan tier."""
    res = client.get(
        "/mcp/tools",
        headers={"Authorization": "Bearer tok-pro", "X-User-Email": "orang@luar.test"},
    )
    assert res.status_code == 200
    assert res.json()["tier"] == "free"


def test_admin_terverifikasi_diambil_dari_profil(client: TestClient, stub_identity) -> None:
    """S1-4: identitas efektif berasal dari profil, bukan X-User-Id."""
    res = client.get(
        "/mcp/tools",
        headers={
            "Authorization": "Bearer tok-instansi",
            "X-User-Id": "bebas-apa-saja",
            "X-User-Email": "admin@satria.test",
        },
    )
    assert res.status_code == 200
    assert res.json()["namespace"] == "satria:user:setditjen:admin-puu"


def test_header_whatsapp_tidak_cocok_ditolak(client: TestClient, stub_identity) -> None:
    """S1-4: header bertipe WhatsApp yang tidak cocok dengan profil = spoof."""
    res = client.get(
        "/mcp/tools",
        headers={
            "Authorization": "Bearer tok-instansi",
            "X-User-Id": "628999999999@s.whatsapp.net",
            "X-User-Email": "admin@satria.test",
        },
    )
    assert res.status_code == 403


def test_tenant_tidak_sesuai_profil_ditolak(client: TestClient, stub_identity) -> None:
    """S1-11: tenant eksplisit harus sesuai profil terverifikasi."""
    res = client.get(
        "/mcp/tools",
        headers={
            "Authorization": "Bearer tok-instansi",
            "X-User-Email": "staf@satria.test",
            "X-Tenant-Id": "tenant-liar",
        },
    )
    assert res.status_code == 403


def test_tenant_publik_tidak_boleh_klaim_instansi(client: TestClient, stub_identity) -> None:
    """S1-11: identitas publik tidak boleh memilih tenant instansi."""
    res = client.get(
        "/mcp/tools",
        headers={
            "Authorization": "Bearer tok-free",
            "X-User-Id": "pengguna-asing",
            "X-Tenant-Id": "instansi",
        },
    )
    assert res.status_code == 403
