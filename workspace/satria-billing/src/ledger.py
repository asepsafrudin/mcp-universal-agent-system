"""Ledger order PostgreSQL (:5432) & sink kredit MongoDB LibreChat (:27017)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Protocol

import psycopg
from bson import ObjectId
from pymongo import AsyncMongoClient, ReturnDocument

ENSURE_BILLING_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS satria_billing_orders (
    order_id TEXT PRIMARY KEY,
    email TEXT NOT NULL,
    librechat_user_id TEXT NOT NULL,
    package_code TEXT NOT NULL,
    amount_idr INTEGER NOT NULL,
    token_credits BIGINT NOT NULL,
    granted_tier TEXT NOT NULL,
    ocr_pages_quota INTEGER NOT NULL DEFAULT 0,
    heavy_ops_quota INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending',
    snap_token TEXT NOT NULL DEFAULT '',
    redirect_url TEXT NOT NULL DEFAULT '',
    midtrans_transaction_id TEXT NOT NULL DEFAULT '',
    payment_type TEXT NOT NULL DEFAULT '',
    paid_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS satria_user_entitlements (
    email TEXT PRIMARY KEY,
    librechat_user_id TEXT NOT NULL,
    active_tier TEXT NOT NULL DEFAULT 'free',
    ocr_pages_remaining INTEGER NOT NULL DEFAULT 0,
    heavy_ops_remaining INTEGER NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_satria_billing_email
    ON satria_billing_orders (email, created_at DESC);
"""

# TASK-335: sesi layanan billing sah melihat lintas email (pembuatan order,
# rekonsiliasi webhook). Policy RLS memakai GUC ini.
_RLS_BILLING_CONTEXT_SQL = "SELECT set_config('app.identity_lookup', 'on', true)"


async def _set_billing_rls_context(cur) -> None:
    """Aktifkan konteks layanan billing sebelum menyentuh tabel ber-RLS."""
    await cur.execute(_RLS_BILLING_CONTEXT_SQL)


async def ensure_billing_schema(dsn: str) -> None:
    """Inisialisasi tabel billing & entitlement pada PostgreSQL :5432 secara idempoten."""
    async with await psycopg.AsyncConnection.connect(dsn) as conn:
        async with conn.cursor() as cur:
            await cur.execute(ENSURE_BILLING_SCHEMA_SQL)
        await conn.commit()


class BillingStoreProtocol(Protocol):
    """Kontrak repositori order billing."""

    async def create_order(self, order: dict[str, Any]) -> dict[str, Any]: ...
    async def get_order(self, order_id: str) -> dict[str, Any] | None: ...
    async def claim_paid_order(
        self,
        order_id: str,
        transaction_id: str,
        payment_type: str,
    ) -> dict[str, Any] | None: ...
    async def mark_order_status(self, order_id: str, status: str) -> dict[str, Any] | None: ...


class CreditSinkProtocol(Protocol):
    """Kontrak penghubung ke database user & saldo LibreChat."""

    async def find_user_by_email(self, email: str) -> dict[str, Any] | None: ...
    async def credit_user_balance(
        self,
        user_id: str,
        token_credits: int,
        order_id: str,
    ) -> int: ...


class InMemoryBillingStore:
    """Store order billing in-memory untuk pengujian unit offline."""

    def __init__(self) -> None:
        self._orders: dict[str, dict[str, Any]] = {}
        self.entitlements: dict[str, dict[str, Any]] = {}

    async def create_order(self, order: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        rec = {
            **order,
            "status": "pending",
            "midtrans_transaction_id": "",
            "payment_type": "",
            "paid_at": None,
            "created_at": now,
            "updated_at": now,
        }
        self._orders[rec["order_id"]] = rec
        return dict(rec)

    async def get_order(self, order_id: str) -> dict[str, Any] | None:
        rec = self._orders.get(order_id)
        return dict(rec) if rec else None

    async def claim_paid_order(
        self,
        order_id: str,
        transaction_id: str,
        payment_type: str,
    ) -> dict[str, Any] | None:
        rec = self._orders.get(order_id)
        if rec is None or rec["status"] == "paid":
            return None
        now = datetime.now(timezone.utc).isoformat()
        rec["status"] = "paid"
        rec["midtrans_transaction_id"] = transaction_id
        rec["payment_type"] = payment_type
        rec["paid_at"] = now
        rec["updated_at"] = now

        email = rec["email"]
        ent = self.entitlements.get(
            email,
            {
                "email": email,
                "librechat_user_id": rec["librechat_user_id"],
                "active_tier": "free",
                "ocr_pages_remaining": 0,
                "heavy_ops_remaining": 0,
            },
        )
        ent["active_tier"] = rec["granted_tier"]
        ent["ocr_pages_remaining"] += int(rec["ocr_pages_quota"])
        ent["heavy_ops_remaining"] += int(rec["heavy_ops_quota"])
        ent["updated_at"] = now
        self.entitlements[email] = ent
        return dict(rec)

    async def mark_order_status(self, order_id: str, status: str) -> dict[str, Any] | None:
        rec = self._orders.get(order_id)
        if rec is None or rec["status"] == "paid":
            return None
        rec["status"] = status
        rec["updated_at"] = datetime.now(timezone.utc).isoformat()
        return dict(rec)


class PostgresBillingStore:
    """Repositori order & entitlement di PostgreSQL :5432 dengan claim idempoten atomik."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    @staticmethod
    def _row_to_dict(row: tuple[Any, ...]) -> dict[str, Any]:
        return {
            "order_id": row[0],
            "email": row[1],
            "librechat_user_id": row[2],
            "package_code": row[3],
            "amount_idr": int(row[4]),
            "token_credits": int(row[5]),
            "granted_tier": row[6],
            "ocr_pages_quota": int(row[7]),
            "heavy_ops_quota": int(row[8]),
            "status": row[9],
            "snap_token": row[10],
            "redirect_url": row[11],
            "midtrans_transaction_id": row[12],
            "payment_type": row[13],
            "paid_at": row[14].isoformat() if row[14] else None,
            "created_at": row[15].isoformat() if row[15] else None,
            "updated_at": row[16].isoformat() if row[16] else None,
        }

    async def create_order(self, order: dict[str, Any]) -> dict[str, Any]:
        async with await psycopg.AsyncConnection.connect(self._dsn) as conn:
            async with conn.cursor() as cur:
                await _set_billing_rls_context(cur)
                await cur.execute(
                    """
                    INSERT INTO satria_billing_orders (
                        order_id, email, librechat_user_id, package_code, amount_idr,
                        token_credits, granted_tier, ocr_pages_quota, heavy_ops_quota,
                        status, snap_token, redirect_url
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending', %s, %s)
                    RETURNING order_id, email, librechat_user_id, package_code, amount_idr,
                              token_credits, granted_tier, ocr_pages_quota, heavy_ops_quota,
                              status, snap_token, redirect_url, midtrans_transaction_id,
                              payment_type, paid_at, created_at, updated_at
                    """,
                    (
                        order["order_id"],
                        order["email"],
                        order["librechat_user_id"],
                        order["package_code"],
                        order["amount_idr"],
                        order["token_credits"],
                        order["granted_tier"],
                        order["ocr_pages_quota"],
                        order["heavy_ops_quota"],
                        order.get("snap_token", ""),
                        order.get("redirect_url", ""),
                    ),
                )
                row = await cur.fetchone()
            await conn.commit()
        assert row is not None
        return self._row_to_dict(row)

    async def get_order(self, order_id: str) -> dict[str, Any] | None:
        async with await psycopg.AsyncConnection.connect(self._dsn) as conn:
            async with conn.cursor() as cur:
                await _set_billing_rls_context(cur)
                await cur.execute(
                    """
                    SELECT order_id, email, librechat_user_id, package_code, amount_idr,
                           token_credits, granted_tier, ocr_pages_quota, heavy_ops_quota,
                           status, snap_token, redirect_url, midtrans_transaction_id,
                           payment_type, paid_at, created_at, updated_at
                    FROM satria_billing_orders
                    WHERE order_id = %s
                    """,
                    (order_id,),
                )
                row = await cur.fetchone()
        return self._row_to_dict(row) if row else None

    async def claim_paid_order(
        self,
        order_id: str,
        transaction_id: str,
        payment_type: str,
    ) -> dict[str, Any] | None:
        """Tandai order paid secara atomik (hanya berhasil 1x meski webhook datang ganda)."""
        async with await psycopg.AsyncConnection.connect(self._dsn) as conn:
            async with conn.cursor() as cur:
                await _set_billing_rls_context(cur)
                await cur.execute(
                    """
                    UPDATE satria_billing_orders
                    SET status = 'paid',
                        midtrans_transaction_id = %s,
                        payment_type = %s,
                        paid_at = NOW(),
                        updated_at = NOW()
                    WHERE order_id = %s AND status != 'paid'
                    RETURNING order_id, email, librechat_user_id, package_code, amount_idr,
                              token_credits, granted_tier, ocr_pages_quota, heavy_ops_quota,
                              status, snap_token, redirect_url, midtrans_transaction_id,
                              payment_type, paid_at, created_at, updated_at
                    """,
                    (transaction_id, payment_type, order_id),
                )
                row = await cur.fetchone()
                if row is not None:
                    await cur.execute(
                        """
                        INSERT INTO satria_user_entitlements (
                            email, librechat_user_id, active_tier,
                            ocr_pages_remaining, heavy_ops_remaining, updated_at
                        )
                        VALUES (%s, %s, %s, %s, %s, NOW())
                        ON CONFLICT (email) DO UPDATE SET
                            active_tier = EXCLUDED.active_tier,
                            ocr_pages_remaining =
                                satria_user_entitlements.ocr_pages_remaining
                                + EXCLUDED.ocr_pages_remaining,
                            heavy_ops_remaining =
                                satria_user_entitlements.heavy_ops_remaining
                                + EXCLUDED.heavy_ops_remaining,
                            updated_at = NOW()
                        """,
                        (row[1], row[2], row[6], row[7], row[8]),
                    )
            await conn.commit()
        return self._row_to_dict(row) if row else None

    async def mark_order_status(self, order_id: str, status: str) -> dict[str, Any] | None:
        async with await psycopg.AsyncConnection.connect(self._dsn) as conn:
            async with conn.cursor() as cur:
                await _set_billing_rls_context(cur)
                await cur.execute(
                    """
                    UPDATE satria_billing_orders
                    SET status = %s, updated_at = NOW()
                    WHERE order_id = %s AND status != 'paid'
                    RETURNING order_id, email, librechat_user_id, package_code, amount_idr,
                              token_credits, granted_tier, ocr_pages_quota, heavy_ops_quota,
                              status, snap_token, redirect_url, midtrans_transaction_id,
                              payment_type, paid_at, created_at, updated_at
                    """,
                    (status, order_id),
                )
                row = await cur.fetchone()
            await conn.commit()
        return self._row_to_dict(row) if row else None


class InMemoryCreditSink:
    """Mock database user & saldo LibreChat untuk unit test."""

    def __init__(self, initial_users: dict[str, dict[str, Any]] | None = None) -> None:
        self.users: dict[str, dict[str, Any]] = initial_users or {}
        self.balances: dict[str, int] = {}
        self.transactions: list[dict[str, Any]] = []

    async def find_user_by_email(self, email: str) -> dict[str, Any] | None:
        user = self.users.get(email.strip().lower())
        return dict(user) if user else None

    async def credit_user_balance(
        self,
        user_id: str,
        token_credits: int,
        order_id: str,
    ) -> int:
        new_bal = self.balances.get(user_id, 0) + token_credits
        self.balances[user_id] = new_bal
        self.transactions.append(
            {
                "user": user_id,
                "tokenType": "credits",
                "context": "topup",
                "rawAmount": token_credits,
                "tokenValue": token_credits,
                "rate": 1,
                "order_id": order_id,
            }
        )
        return new_bal


class MongoLibreChatCreditSink:
    """Penghubung asinkron ke koleksi users, balances, & transactions MongoDB LibreChat."""

    def __init__(self, mongo_uri: str, db_name: str = "librechat_app") -> None:
        self._client: AsyncMongoClient[dict[str, Any]] = AsyncMongoClient(mongo_uri)
        self._db = self._client[db_name]

    async def close(self) -> None:
        await self._client.close()

    async def find_user_by_email(self, email: str) -> dict[str, Any] | None:
        doc = await self._db["users"].find_one(
            {"email": email.strip().lower()},
            {"_id": 1, "email": 1, "role": 1},
        )
        if not doc:
            return None
        return {
            "user_id": str(doc["_id"]),
            "email": doc["email"],
            "role": doc.get("role", "USER"),
        }

    async def credit_user_balance(
        self,
        user_id: str,
        token_credits: int,
        order_id: str,
    ) -> int:
        """Tambah saldo `balances.tokenCredits` & catat ledger di `transactions`."""
        oid = ObjectId(user_id)
        now = datetime.now(timezone.utc)
        await self._db["transactions"].insert_one(
            {
                "user": oid,
                "tokenType": "credits",
                "context": "topup",
                "rawAmount": token_credits,
                "tokenValue": token_credits,
                "rate": 1,
                "model": f"midtrans:{order_id}",
                "createdAt": now,
                "updatedAt": now,
            }
        )
        bal = await self._db["balances"].find_one_and_update(
            {"user": oid},
            {
                "$inc": {"tokenCredits": token_credits},
                "$setOnInsert": {
                    "user": oid,
                    "autoRefillEnabled": False,
                    "refillAmount": 0,
                    "refillIntervalUnit": "days",
                    "refillIntervalValue": 30,
                    "lastRefill": now,
                },
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return int((bal or {}).get("tokenCredits", 0))

