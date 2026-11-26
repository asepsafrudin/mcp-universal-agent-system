"""Sinkronisasi entitlement & kuota berbayar per-user dari satria_user_entitlements (:5432)."""

from __future__ import annotations

from typing import Protocol

import psycopg
from pydantic import BaseModel

from rbac import TIER_RANK, RoleTier, UserContext

# TASK-335: policy RLS satria_user_entitlements membaca GUC ini per transaksi.
_RLS_USER_EMAIL_SQL = "SELECT set_config('app.user_email', %s, true)"


async def _set_entitlement_context(cur, email: str) -> None:
    """Siapkan konteks RLS per-user sebelum menyentuh satria_user_entitlements."""
    await cur.execute(_RLS_USER_EMAIL_SQL, (email,))


class UserEntitlement(BaseModel):
    """Status paket aktif dan sisa kuota berbayar milik satu pengguna."""

    email: str
    active_tier: RoleTier = RoleTier.FREE
    ocr_pages_remaining: int = 0
    heavy_ops_remaining: int = 0


class EntitlementStoreProtocol(Protocol):
    """Kontrak repositori entitlement antara satria-billing dan satria-mcp."""

    async def get_entitlement(self, email: str) -> UserEntitlement | None: ...

    async def consume_paid_quota(
        self,
        email: str,
        quota_unit: str,
        cost: int = 1,
    ) -> tuple[bool, int]: ...


def compute_effective_context(
    ctx: UserContext,
    entitlement: UserEntitlement | None,
) -> UserContext:
    """Hitung tier efektif berdasarkan token koneksi DAN entitlement user nyata.

    Fail-closed (S1-10): tanpa email terverifikasi, tier selalu diturunkan ke
    ``FREE``. Untuk email nyata, tier efektif = min(token, entitlement); email
    yang tidak punya entitlement juga berakhir ``FREE``.
    """
    if not ctx.email:
        if ctx.tier == RoleTier.FREE:
            return ctx
        return ctx.model_copy(update={"tier": RoleTier.FREE})
    ent_tier = entitlement.active_tier if entitlement is not None else RoleTier.FREE
    effective_tier = ctx.tier if TIER_RANK[ctx.tier] <= TIER_RANK[ent_tier] else ent_tier
    if effective_tier == ctx.tier:
        return ctx
    return ctx.model_copy(update={"tier": effective_tier})


class InMemoryEntitlementStore:
    """Store entitlement in-memory untuk pengujian unit offline."""

    def __init__(self, records: dict[str, UserEntitlement] | None = None) -> None:
        self._records: dict[str, UserEntitlement] = {
            k.strip().lower(): v for k, v in (records or {}).items()
        }

    def set_entitlement(self, entitlement: UserEntitlement) -> None:
        self._records[entitlement.email.strip().lower()] = entitlement

    async def get_entitlement(self, email: str) -> UserEntitlement | None:
        return self._records.get(email.strip().lower())

    async def consume_paid_quota(
        self,
        email: str,
        quota_unit: str,
        cost: int = 1,
    ) -> tuple[bool, int]:
        rec = self._records.get(email.strip().lower())
        if rec is None or cost <= 0:
            return False, 0
        if quota_unit == "ocr_pages_monthly":
            if rec.ocr_pages_remaining < cost:
                return False, rec.ocr_pages_remaining
            rec.ocr_pages_remaining -= cost
            return True, rec.ocr_pages_remaining
        if quota_unit == "heavy_monthly":
            if rec.heavy_ops_remaining < cost:
                return False, rec.heavy_ops_remaining
            rec.heavy_ops_remaining -= cost
            return True, rec.heavy_ops_remaining
        return True, -1


class PostgresEntitlementStore:
    """Membaca & memotong kuota berbayar di tabel satria_user_entitlements (:5432)."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    async def get_entitlement(self, email: str) -> UserEntitlement | None:
        clean = email.strip().lower()
        if not clean:
            return None
        async with await psycopg.AsyncConnection.connect(self._dsn) as conn:
            async with conn.cursor() as cur:
                await _set_entitlement_context(cur, clean)
                await cur.execute(
                    """
                    SELECT email, active_tier, ocr_pages_remaining, heavy_ops_remaining
                    FROM satria_user_entitlements
                    WHERE email = %s
                    """,
                    (clean,),
                )
                row = await cur.fetchone()
        if row is None:
            return None
        return UserEntitlement(
            email=row[0],
            active_tier=RoleTier(row[1]),
            ocr_pages_remaining=int(row[2]),
            heavy_ops_remaining=int(row[3]),
        )

    async def consume_paid_quota(
        self,
        email: str,
        quota_unit: str,
        cost: int = 1,
    ) -> tuple[bool, int]:
        clean = email.strip().lower()
        if not clean or cost <= 0:
            return False, 0
        if quota_unit == "ocr_pages_monthly":
            col = "ocr_pages_remaining"
        elif quota_unit == "heavy_monthly":
            col = "heavy_ops_remaining"
        else:
            return True, -1

        query = (
            f"UPDATE satria_user_entitlements "
            f"SET {col} = {col} - %s, updated_at = NOW() "
            f"WHERE email = %s AND {col} >= %s "
            f"RETURNING {col}"
        )
        async with await psycopg.AsyncConnection.connect(self._dsn) as conn:
            async with conn.cursor() as cur:
                await _set_entitlement_context(cur, clean)
                await cur.execute(query, (cost, clean, cost))
                row = await cur.fetchone()
            await conn.commit()
        if row is None:
            return False, 0
        return True, int(row[0])

