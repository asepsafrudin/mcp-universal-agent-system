"""Klien asinkron Midtrans Snap/QRIS & verifikasi signature webhook SHA-512."""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
from typing import Any

import httpx

from config import BillingSettings

logger = logging.getLogger("satria_billing.midtrans")


def compute_midtrans_signature(
    order_id: str,
    status_code: str,
    gross_amount: str,
    server_key: str,
) -> str:
    """Hitung hash SHA-512 resmi Midtrans: SHA512(order_id+status_code+gross_amount+ServerKey)."""
    raw = f"{order_id}{status_code}{gross_amount}{server_key}"
    return hashlib.sha512(raw.encode("utf-8")).hexdigest()


def verify_midtrans_signature(
    order_id: str,
    status_code: str,
    gross_amount: str,
    server_key: str,
    signature_key: str,
) -> bool:
    """Verifikasi tanda tangan webhook Midtrans secara constant-time."""
    if not server_key or not signature_key:
        return False
    expected = compute_midtrans_signature(order_id, status_code, gross_amount, server_key)
    return hmac.compare_digest(expected.lower(), signature_key.strip().lower())


def is_paid_transaction(transaction_status: str, fraud_status: str | None = None) -> bool:
    """Tentukan apakah notifikasi Midtrans menyatakan pembayaran sukses terkonfirmasi."""
    tx = transaction_status.strip().lower()
    fraud = (fraud_status or "").strip().lower()
    if tx == "settlement":
        return True
    if tx == "capture":
        return fraud in ("", "accept")
    return False


def is_failed_or_expired(transaction_status: str) -> bool:
    """Tentukan apakah transaksi gagal, dibatalkan, atau kedaluwarsa."""
    return transaction_status.strip().lower() in {"deny", "cancel", "expire", "failure"}


class MidtransSnapClient:
    """Penghubung non-blocking ke Midtrans Snap API atau simulator lokal bertanda tangan."""

    def __init__(self, settings: BillingSettings) -> None:
        self._cfg = settings

    @property
    def _snap_url(self) -> str:
        if self._cfg.is_production:
            return "https://app.midtrans.com/snap/v1/transactions"
        return "https://app.sandbox.midtrans.com/snap/v1/transactions"

    def _has_real_server_key(self) -> bool:
        key = self._cfg.midtrans_server_key.strip()
        return bool(key) and not key.startswith("replace-") and not key.startswith("sim-")

    async def create_snap_transaction(
        self,
        order_id: str,
        gross_amount: int,
        customer_email: str,
        package_name: str,
    ) -> dict[str, Any]:
        """Buat transaksi Snap atau kembalikan token simulasi saat mode lokal aktif."""
        if not self._has_real_server_key():
            if not self._cfg.allow_local_simulator:
                raise RuntimeError(
                    "MIDTRANS_SERVER_KEY belum dikonfigurasi dan simulator nonaktif."
                )
            return {
                "mode": "simulator",
                "snap_token": f"sim-snap-{order_id}",
                "redirect_url": f"/api/v1/billing/simulator/pay/{order_id}",
            }

        auth_raw = f"{self._cfg.midtrans_server_key}:".encode("utf-8")
        auth_b64 = base64.b64encode(auth_raw).decode("ascii")
        payload = {
            "transaction_details": {
                "order_id": order_id,
                "gross_amount": gross_amount,
            },
            "customer_details": {
                "email": customer_email,
            },
            "item_details": [
                {
                    "id": order_id,
                    "price": gross_amount,
                    "quantity": 1,
                    "name": package_name[:50],
                }
            ],
        }
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Authorization": f"Basic {auth_b64}",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(self._snap_url, json=payload, headers=headers)
            if resp.status_code not in (200, 201):
                logger.warning("Midtrans Snap HTTP %s: %s", resp.status_code, resp.text[:200])
                raise RuntimeError(f"Midtrans Snap error ({resp.status_code}).")
            data = resp.json()
            return {
                "mode": "production" if self._cfg.is_production else "sandbox",
                "snap_token": data.get("token", ""),
                "redirect_url": data.get("redirect_url", ""),
            }
