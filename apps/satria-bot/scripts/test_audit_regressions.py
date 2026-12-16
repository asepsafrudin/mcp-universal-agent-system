#!/usr/bin/env python3
"""scripts/test_audit_regressions.py — Unit Test Regresi Rekomendasi Audit (Fase 3).

Memverifikasi secara deterministik dan terisolasi:
1. P0-1: /health mencerminkan kegagalan LTM (dinamis, bukan literal True).
2. P0-3: Penolakan token literal admin (admin_asep, superadmin) dengan HTTP 401.
3. P1-1: Exit code timeout konsisten 124 & success=False pada eksekusi sandbox.
4. P1-8: Guard direktori kerja sandbox menolak cwd di luar workspace root.
5. P1-6: TTL tiket HITL (410 bila kedaluwarsa) & ikatan identitas (403 tanpa membakar tiket).
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

# Bootstrap paths & environment
WORKSPACE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(WORKSPACE_DIR / "src"))
from _bootstrap_path import MCP_ROOT, ensure_paths

ensure_paths()

from main import app
from memory_manager import satria_memory
from routers.common import PENDING_HITL_TICKETS, issue_hitl_ticket

# S0-5: jalur admin memakai kredensial khusus (SATRIA_ADMIN_SECRET), bukan secret
# webhook gateway. Runner CI tidak memiliki `config/env/` (gitignored), jadi tes
# menyediakan kredensial deterministik lewat fixture — BUKAN `os.environ.setdefault`
# tingkat modul, karena variabel proses akan bocor ke tes lain dalam satu sesi
# pytest (mis. `test_staging_endpoints` menjadi 401 terhadap layanan sungguhan).
# Nilai sengaja memuat penanda dummy baku ("placeholder") agar `scan_secrets.py`
# mengenalinya sebagai BUKAN kredensial nyata — bukan kredensial yang dinetralkan
# lewat pragma.
TEST_ADMIN_SECRET = "uji-admin-placeholder-token"


@pytest.fixture
def admin_headers(monkeypatch) -> dict[str, str]:
    """Header admin deterministik, dipulihkan otomatis setelah tiap tes."""
    monkeypatch.setenv("SATRIA_ADMIN_SECRET", TEST_ADMIN_SECRET)
    return {"X-Admin-Token": TEST_ADMIN_SECRET}


@pytest.fixture
def client():
    """TestClient in-process untuk FastAPI app."""
    return TestClient(app)


@pytest.mark.unit
def test_regression_p01_health_reflects_ltm_status(client: TestClient):
    """P0-1: Verifikasi flag ltm_active pada /health bersifat dinamis.

    Jika LTM gagal/tidak siap, /health harus melaporkan False, bukan hardcode True.
    """
    with patch.object(satria_memory, "ensure_ready", return_value=False):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data.get("ltm_active") is False, "ltm_active harus False saat LTM tidak siap"

    with patch.object(satria_memory, "ensure_ready", return_value=True):
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data.get("ltm_active") is True, "ltm_active harus True saat LTM siap"


@pytest.mark.unit
def test_regression_p03_reject_literal_admin_tokens(client: TestClient, admin_headers: dict[str, str]):
    """P0-3: Token literal admin_asep dan superadmin harus ditolak dengan 401."""
    # 1. Token literal admin_asep
    r1 = client.post(
        "/api/v1/sandbox/exec",
        json={"command": "python3 --version"},
        headers={"X-Admin-Token": "admin_asep"},
    )
    assert r1.status_code == 401, f"admin_asep seharusnya 401, didapat {r1.status_code}"

    # 2. Bearer token superadmin
    r2 = client.post(
        "/api/v1/sandbox/exec",
        json={"command": "python3 --version"},
        headers={"Authorization": "Bearer superadmin"},
    )
    assert r2.status_code == 401, f"Bearer superadmin seharusnya 401, didapat {r2.status_code}"

    # 3. Tanpa token sama sekali
    r3 = client.post(
        "/api/v1/sandbox/exec",
        json={"command": "python3 --version"},
    )
    assert r3.status_code == 401, f"Request tanpa auth seharusnya 401, didapat {r3.status_code}"

    # 4. Token valid dari environment + identitas resmi (S1-7: user_id wajib)
    r4 = client.post(
        "/api/v1/sandbox/exec",
        json={"command": "python3 --version", "user_id": "191022999048285@lid"},
        headers=admin_headers,
    )
    assert r4.status_code == 200, f"Token environment sah harus 200, didapat {r4.status_code}"
    assert r4.json().get("success") is True


@pytest.mark.unit
def test_regression_p11_timeout_exit_code_124(client: TestClient, admin_headers: dict[str, str]):
    """P1-1: Eksekusi yang mengalami timeout harus menghasilkan exit_code 124 dan success=False."""
    payload = {
        "command": "sleep 5",
        "cwd": str(MCP_ROOT),
        "timeout_seconds": 1,
        "user_id": "191022999048285@lid",
    }
    resp = client.post("/api/v1/sandbox/exec", json=payload, headers=admin_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data.get("exit_code") == 124, f"Exit code timeout harus 124, didapat {data.get('exit_code')}"
    assert data.get("success") is False, "Timeout tidak boleh dilaporkan sebagai success=True"


@pytest.mark.unit
def test_regression_p18_cwd_sandbox_guard(client: TestClient, admin_headers: dict[str, str]):
    """P1-8: Sandbox executor harus menolak direktori kerja di luar WORKSPACE_ROOT."""
    # 1. Direktori di luar workspace (/etc)
    payload_invalid = {
        "command": "pwd",
        "cwd": "/etc",
        "user_id": "191022999048285@lid",
    }
    resp_invalid = client.post("/api/v1/sandbox/exec", json=payload_invalid, headers=admin_headers)
    assert resp_invalid.status_code == 200
    data_inv = resp_invalid.json()
    assert data_inv.get("exit_code") == -1, "cwd di luar workspace harus menghasilkan exit_code -1"
    assert data_inv.get("success") is False
    assert "di luar workspace root" in (data_inv.get("stderr") or "")

    # 2. Direktori sah dalam workspace
    payload_valid = {
        "command": "pwd",
        "cwd": str(MCP_ROOT),
        "user_id": "191022999048285@lid",
    }
    resp_valid = client.post("/api/v1/sandbox/exec", json=payload_valid, headers=admin_headers)
    assert resp_valid.status_code == 200
    data_val = resp_valid.json()
    assert data_val.get("exit_code") == 0
    assert data_val.get("success") is True


@pytest.mark.unit
def test_regression_p16_hitl_ticket_ttl_and_identity(client: TestClient, admin_headers: dict[str, str]):
    """P1-6: Validasi TTL tiket HITL dan isolasi hak konfirmasi antar-identitas."""
    # 1. Uji Tiket Kedaluwarsa (> 600s)
    ticket_expired = issue_hitl_ticket("systemctl restart satria", user_id="admin_a")
    # Mundurkan waktu tiket ke 700 detik lalu
    PENDING_HITL_TICKETS[ticket_expired]["created_at"] = time.time() - 700

    resp_exp = client.post(
        "/api/v1/sandbox/confirm",
        json={
            "action_ticket_id": ticket_expired,
            "command": "systemctl restart satria",
            "decision": "approve",
            "user_id": "admin_a",
        },
        headers=admin_headers,
    )
    assert resp_exp.status_code == 410, f"Tiket expired harus 410, didapat {resp_exp.status_code}"
    assert ticket_expired not in PENDING_HITL_TICKETS, "Tiket expired harus dibuang dari memory"

    # 2. Uji Isolasi Identitas Pemohon
    ticket_user_a = issue_hitl_ticket("systemctl restart satria", user_id="admin_a")
    resp_wrong_user = client.post(
        "/api/v1/sandbox/confirm",
        json={
            "action_ticket_id": ticket_user_a,
            "command": "systemctl restart satria",
            "decision": "approve",
            "user_id": "admin_b",
        },
        headers=admin_headers,
    )
    assert resp_wrong_user.status_code == 403, f"User beda harus 403, didapat {resp_wrong_user.status_code}"
    # Tiket TIDAK boleh hangus akibat upaya konfirmasi user lain
    assert ticket_user_a in PENDING_HITL_TICKETS, "Tiket sah tidak boleh terhapus saat upaya 403"

    # 3. Konfirmasi Sah oleh Pemilik Tiket (Reject)
    resp_reject = client.post(
        "/api/v1/sandbox/confirm",
        json={
            "action_ticket_id": ticket_user_a,
            "command": "systemctl restart satria",
            "decision": "reject",
            "user_id": "admin_a",
        },
        headers=admin_headers,
    )
    assert resp_reject.status_code == 200
    assert resp_reject.json().get("status") == "cancelled"
    assert ticket_user_a not in PENDING_HITL_TICKETS, "Tiket harus dikonsumsi setelah konfirmasi berhasil"
