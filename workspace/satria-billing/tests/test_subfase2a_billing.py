"""Unit test Sub-fase 2A: checkout, verifikasi SHA-512 Midtrans, & idempotency saldo."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from config import BillingSettings
from ledger import InMemoryBillingStore, InMemoryCreditSink
from midtrans import compute_midtrans_signature
from server import create_app


def _test_settings(*, is_prod: bool = False, allow_sim: bool = True) -> BillingSettings:
    return BillingSettings(
        host="127.0.0.1",
        port=8108,
        pg_dsn="",
        mongo_uri="",
        satria_mcp_url="http://127.0.0.1:19999",  # offline fallback test
        midtrans_server_key="sim-server-secret-key",
        midtrans_client_key="sim-client-key",
        is_production=is_prod,
        allow_local_simulator=allow_sim,
    )


@pytest.fixture()
def billing_setup() -> tuple[TestClient, InMemoryBillingStore, InMemoryCreditSink]:
    store = InMemoryBillingStore()
    sink = InMemoryCreditSink(
        initial_users={"analis@pemda.go.id": {"user_id": "u-123", "email": "analis@pemda.go.id"}}
    )
    sink.balances["u-123"] = 50000
    app = create_app(_test_settings(), billing_store=store, credit_sink=sink)
    return TestClient(app), store, sink


def test_packages_and_checkout_requires_registered_librechat_user(
    billing_setup: tuple[TestClient, InMemoryBillingStore, InMemoryCreditSink],
) -> None:
    client, _, _ = billing_setup
    pkg_res = client.get("/api/v1/billing/packages")
    assert pkg_res.status_code == 200
    assert len(pkg_res.json()["packages"]) == 3

    missing_user = client.post(
        "/api/v1/billing/checkout",
        json={"email": "belumdaftar@pemda.go.id", "package_code": "hemat"},
    )
    assert missing_user.status_code == 404

    ok_checkout = client.post(
        "/api/v1/billing/checkout",
        json={"email": "analis@pemda.go.id", "package_code": "hemat"},
    )
    assert ok_checkout.status_code == 200
    assert ok_checkout.json()["order"]["amount_idr"] == 35000
    assert ok_checkout.json()["payment_mode"] == "simulator"


def test_webhook_rejects_invalid_signature_and_is_strictly_idempotent(
    billing_setup: tuple[TestClient, InMemoryBillingStore, InMemoryCreditSink],
) -> None:
    client, store, sink = billing_setup
    order = client.post(
        "/api/v1/billing/checkout",
        json={"email": "analis@pemda.go.id", "package_code": "hemat"},
    ).json()["order"]
    order_id = order["order_id"]

    # Signature palsu wajib ditolak 403
    bad_sig = client.post(
        "/api/v1/billing/midtrans/webhook",
        json={
            "order_id": order_id,
            "status_code": "200",
            "gross_amount": "35000.00",
            "signature_key": "deadbeef",
            "transaction_status": "settlement",
        },
    )
    assert bad_sig.status_code == 403
    assert sink.balances["u-123"] == 50000

    # Simulator webhook bertanda tangan sah -> saldo bertambah +1.000.000 sekali
    sim_res = client.post(f"/api/v1/billing/simulator/pay/{order_id}")
    assert sim_res.status_code == 200
    assert sim_res.json()["status"] == "credited"
    assert sink.balances["u-123"] == 1_050_000
    assert store.entitlements["analis@pemda.go.id"]["active_tier"] == "pro"
    assert store.entitlements["analis@pemda.go.id"]["ocr_pages_remaining"] == 50

    # Webhook duplikat untuk order yang sama TIDAK boleh menambah saldo lagi
    sig = compute_midtrans_signature(order_id, "200", "35000.00", "sim-server-secret-key")
    dup_res = client.post(
        "/api/v1/billing/midtrans/webhook",
        json={
            "order_id": order_id,
            "status_code": "200",
            "gross_amount": "35000.00",
            "signature_key": sig,
            "transaction_status": "settlement",
            "transaction_id": "dup-tx",
        },
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["status"] == "already_processed"
    assert sink.balances["u-123"] == 1_050_000
    assert len(sink.transactions) == 1


def test_expired_webhook_does_not_credit_and_simulator_blocked_in_prod(
    billing_setup: tuple[TestClient, InMemoryBillingStore, InMemoryCreditSink],
) -> None:
    client, _, sink = billing_setup
    order_id = client.post(
        "/api/v1/billing/checkout",
        json={"email": "analis@pemda.go.id", "package_code": "analis"},
    ).json()["order"]["order_id"]

    sig = compute_midtrans_signature(order_id, "202", "99000.00", "sim-server-secret-key")
    exp_res = client.post(
        "/api/v1/billing/midtrans/webhook",
        json={
            "order_id": order_id,
            "status_code": "202",
            "gross_amount": "99000.00",
            "signature_key": sig,
            "transaction_status": "expire",
        },
    )
    assert exp_res.status_code == 200
    assert exp_res.json()["status"] == "expire"
    assert sink.balances["u-123"] == 50000

    prod_client = TestClient(create_app(_test_settings(is_prod=True, allow_sim=True)))
    blocked = prod_client.post(f"/api/v1/billing/simulator/pay/{order_id}")
    assert blocked.status_code == 403

    proxied_blocked = client.post(
        f"/api/v1/billing/simulator/pay/{order_id}",
        headers={"cf-connecting-ip": "203.0.113.10"},
    )
    assert proxied_blocked.status_code == 403


def test_checkout_page_never_leaks_server_key() -> None:
    cfg = BillingSettings(
        host="127.0.0.1",
        port=8108,
        pg_dsn="",
        mongo_uri="",
        satria_mcp_url="http://127.0.0.1:19999",
        midtrans_server_key="SB-Mid-server-SECRET-DO-NOT-LEAK",
        midtrans_client_key="SB-Mid-client-PUBLIC-KEY",
        is_production=False,
        allow_local_simulator=False,
    )
    client = TestClient(create_app(cfg))
    html_res = client.get("/billing")
    assert html_res.status_code == 200
    assert "SB-Mid-client-PUBLIC-KEY" in html_res.text
    assert "app.sandbox.midtrans.com/snap/snap.js" in html_res.text
    assert "SB-Mid-server-SECRET-DO-NOT-LEAK" not in html_res.text
    assert "Refund Policy" in html_res.text
    assert "Rp 35.000" in html_res.text
    assert "support@supd2.net" in html_res.text

