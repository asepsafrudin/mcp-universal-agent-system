"""Kontrak RLS TASK-335: setiap akses tabel sensitif didahului GUC yang tepat.

Tanpa GUC, `FORCE ROW LEVEL SECURITY` akan mengembalikan 0 baris (entitlement)
atau menolak tulisan (billing). Test ini mengunci urutan tersebut di level SQL.
"""

from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path

import psycopg

from entitlement_store import PostgresEntitlementStore
from rbac import RoleTier

BILLING_SRC = Path(__file__).resolve().parents[3] / "workspace" / "satria-billing" / "src"
if str(BILLING_SRC) not in sys.path:
    sys.path.insert(0, str(BILLING_SRC))

from ledger import PostgresBillingStore  # noqa: E402

ENTITLEMENT_GUC = ("SELECT set_config('app.user_email', %s, true)", ("user@example.com",))
BILLING_GUC = ("SELECT set_config('app.identity_lookup', 'on', true)", None)


class _FakeCursor:
    def __init__(self, queries: list[tuple[str, object]], results: list[object]) -> None:
        self._queries = queries
        self._results = results
        self._current = None

    async def execute(self, sql: str, params: object = None) -> None:
        self._queries.append((sql, params))
        if "set_config" in sql:
            return
        self._current = self._results.pop(0) if self._results else None

    async def fetchone(self):
        return self._current

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc) -> bool:
        return False


class _FakeConnection:
    def __init__(self, queries: list[tuple[str, object]], results: list[object]) -> None:
        self._queries = queries
        self._results = results

    def cursor(self) -> _FakeCursor:
        return _FakeCursor(self._queries, self._results)

    async def commit(self) -> None:
        return None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc) -> bool:
        return False


class _AwaitableConnection:
    def __init__(self, conn: _FakeConnection) -> None:
        self._conn = conn

    def __await__(self):
        async def _resolve() -> _FakeConnection:
            return self._conn

        return _resolve().__await__()


def _install_fake(monkeypatch, results: list[object]) -> list[tuple[str, object]]:
    queries: list[tuple[str, object]] = []

    def _connect(*_args, **_kwargs):
        return _AwaitableConnection(_FakeConnection(queries, list(results)))

    monkeypatch.setattr(psycopg.AsyncConnection, "connect", staticmethod(_connect))
    return queries


def _order_row(
    order_id: str = "ord-1", email: str = "user@example.com", status: str = "pending"
) -> tuple:
    now = datetime.now(timezone.utc)
    return (
        order_id, email, "lc-1", "pro", 100_000, 500_000, "pro", 10, 5, status,
        "", "", "", "", None, now, now,
    )


def test_entitlement_read_sets_user_email_guc(monkeypatch) -> None:
    queries = _install_fake(monkeypatch, [("user@example.com", "pro", 9, 4)])

    entitlement = asyncio.run(
        PostgresEntitlementStore("postgresql://ignored/db").get_entitlement(" User@Example.com ")
    )

    assert queries[0] == ENTITLEMENT_GUC
    assert "FROM satria_user_entitlements" in queries[1][0]
    assert entitlement is not None
    assert entitlement.email == "user@example.com"
    assert entitlement.active_tier is RoleTier.PRO
    assert entitlement.ocr_pages_remaining == 9
    assert entitlement.heavy_ops_remaining == 4


def test_entitlement_consume_sets_guc_before_update(monkeypatch) -> None:
    queries = _install_fake(monkeypatch, [(3,)])

    ok, remaining = asyncio.run(
        PostgresEntitlementStore("postgresql://ignored/db").consume_paid_quota(
            "user@example.com", "ocr_pages_monthly", 2
        )
    )

    assert queries[0] == ENTITLEMENT_GUC
    assert "UPDATE satria_user_entitlements" in queries[1][0]
    assert (ok, remaining) == (True, 3)


def test_billing_create_order_sets_service_context(monkeypatch) -> None:
    queries = _install_fake(monkeypatch, [_order_row()])
    store = PostgresBillingStore("postgresql://ignored/db")

    order = asyncio.run(
        store.create_order(
            {
                "order_id": "ord-1",
                "email": "user@example.com",
                "librechat_user_id": "lc-1",
                "package_code": "pro",
                "amount_idr": 100_000,
                "token_credits": 500_000,
                "granted_tier": "pro",
                "ocr_pages_quota": 10,
                "heavy_ops_quota": 5,
            }
        )
    )

    assert queries[0] == BILLING_GUC
    assert "INSERT INTO satria_billing_orders" in queries[1][0]
    assert order["order_id"] == "ord-1"


def test_billing_get_order_sets_service_context(monkeypatch) -> None:
    queries = _install_fake(monkeypatch, [_order_row()])

    order = asyncio.run(PostgresBillingStore("postgresql://ignored/db").get_order("ord-1"))

    assert queries[0] == BILLING_GUC
    assert "FROM satria_billing_orders" in queries[1][0]
    assert order is not None and order["order_id"] == "ord-1"


def test_billing_mark_status_sets_service_context(monkeypatch) -> None:
    queries = _install_fake(monkeypatch, [_order_row(status="paid")])

    order = asyncio.run(
        PostgresBillingStore("postgresql://ignored/db").mark_order_status("ord-1", "paid")
    )

    assert queries[0] == BILLING_GUC
    assert "UPDATE satria_billing_orders" in queries[1][0]
    assert order is not None and order["status"] == "paid"


def test_billing_claim_sets_context_before_update(monkeypatch) -> None:
    queries = _install_fake(monkeypatch, [_order_row()])

    paid = asyncio.run(
        PostgresBillingStore("postgresql://ignored/db").claim_paid_order(
            "ord-1", "midtrans-1", "qris"
        )
    )

    assert queries[0] == BILLING_GUC
    assert "UPDATE satria_billing_orders" in queries[1][0]
    assert "INSERT INTO satria_user_entitlements" in queries[2][0]
    assert paid is not None and paid["order_id"] == "ord-1"
