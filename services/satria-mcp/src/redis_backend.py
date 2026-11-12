"""Backend Redis (:6379) untuk kuota dan antrean job asinkron (dengan fallback in-memory)."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Protocol

import redis.asyncio as aioredis

from quota import DEFAULT_TIER_LIMITS
from rbac import RoleTier


class QuotaManagerProtocol(Protocol):
    """Kontrak antarmuka pengelola kuota tool."""

    async def consume_async(
        self,
        tenant_id: str,
        user_id: str,
        tier: RoleTier,
        quota_unit: str | None,
        cost: int = 1,
    ) -> tuple[bool, int, int]: ...


class JobQueueProtocol(Protocol):
    """Kontrak antarmuka antrean tugas berat asinkron."""

    async def create_job(
        self,
        tenant_id: str,
        user_id: str,
        tool_name: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]: ...

    async def update_job(
        self,
        tenant_id: str,
        user_id: str,
        job_id: str,
        status: str,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> dict[str, Any] | None: ...

    async def get_job(
        self,
        tenant_id: str,
        user_id: str,
        job_id: str,
    ) -> dict[str, Any] | None: ...


class AsyncInMemoryQuotaManager:
    """Adapter asinkron in-memory untuk pengujian unit tanpa server Redis."""

    def __init__(self) -> None:
        self._usage: dict[tuple[str, str, str], int] = {}

    async def consume_async(
        self,
        tenant_id: str,
        user_id: str,
        tier: RoleTier,
        quota_unit: str | None,
        cost: int = 1,
    ) -> tuple[bool, int, int]:
        if not quota_unit or cost <= 0:
            return True, 0, -1
        limit = DEFAULT_TIER_LIMITS[tier].get(quota_unit, 0)
        key = (tenant_id, user_id, quota_unit)
        used = self._usage.get(key, 0)
        if used + cost > limit:
            return False, used, limit
        self._usage[key] = used + cost
        return True, used + cost, limit


class RedisQuotaManager:
    """Pengelola kuota atomik berbasis Redis (:6379) dengan TTL harian/bulanan."""

    def __init__(self, client: aioredis.Redis) -> None:
        self._redis = client

    @staticmethod
    def _ttl_seconds(quota_unit: str) -> int:
        return 86400 if quota_unit.endswith("_daily") else 2592000

    async def consume_async(
        self,
        tenant_id: str,
        user_id: str,
        tier: RoleTier,
        quota_unit: str | None,
        cost: int = 1,
    ) -> tuple[bool, int, int]:
        if not quota_unit or cost <= 0:
            return True, 0, -1
        limit = DEFAULT_TIER_LIMITS[tier].get(quota_unit, 0)
        period = (
            datetime.now(timezone.utc).strftime("%Y-%m-%d")
            if quota_unit.endswith("_daily")
            else datetime.now(timezone.utc).strftime("%Y-%m")
        )
        key = f"satria:quota:{tenant_id}:{user_id}:{quota_unit}:{period}"
        new_val = await self._redis.incrby(key, cost)
        if new_val == cost:
            await self._redis.expire(key, self._ttl_seconds(quota_unit))
        if new_val > limit:
            await self._redis.decrby(key, cost)
            return False, max(0, new_val - cost), limit
        return True, int(new_val), limit


class InMemoryJobQueue:
    """Antrean job asinkron terisolasi per (tenant_id, user_id) untuk unit test."""

    def __init__(self) -> None:
        self._jobs: dict[tuple[str, str, str], dict[str, Any]] = {}

    async def create_job(
        self,
        tenant_id: str,
        user_id: str,
        tool_name: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        job_id = f"job-{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc).isoformat()
        record: dict[str, Any] = {
            "job_id": job_id,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "tool_name": tool_name,
            "status": "queued",
            "payload": payload,
            "result": None,
            "error": None,
            "created_at": now,
            "updated_at": now,
        }
        self._jobs[(tenant_id, user_id, job_id)] = record
        return record

    async def update_job(
        self,
        tenant_id: str,
        user_id: str,
        job_id: str,
        status: str,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> dict[str, Any] | None:
        key = (tenant_id, user_id, job_id)
        rec = self._jobs.get(key)
        if rec is None:
            return None
        rec["status"] = status
        rec["result"] = result
        rec["error"] = error
        rec["updated_at"] = datetime.now(timezone.utc).isoformat()
        return rec

    async def get_job(
        self,
        tenant_id: str,
        user_id: str,
        job_id: str,
    ) -> dict[str, Any] | None:
        return self._jobs.get((tenant_id, user_id, job_id))


class RedisJobQueue:
    """Antrean job asinkron di Redis (:6379) dengan isolasi kunci per user & TTL 24 jam."""

    def __init__(self, client: aioredis.Redis, ttl_seconds: int = 86400) -> None:
        self._redis = client
        self._ttl = ttl_seconds

    @staticmethod
    def _key(tenant_id: str, user_id: str, job_id: str) -> str:
        return f"satria:job:{tenant_id}:{user_id}:{job_id}"

    async def create_job(
        self,
        tenant_id: str,
        user_id: str,
        tool_name: str,
        payload: dict[str, Any],
    ) -> dict[str, Any]:
        job_id = f"job-{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc).isoformat()
        record: dict[str, Any] = {
            "job_id": job_id,
            "tenant_id": tenant_id,
            "user_id": user_id,
            "tool_name": tool_name,
            "status": "queued",
            "payload": payload,
            "result": None,
            "error": None,
            "created_at": now,
            "updated_at": now,
        }
        await self._redis.set(
            self._key(tenant_id, user_id, job_id),
            json.dumps(record),
            ex=self._ttl,
        )
        return record

    async def update_job(
        self,
        tenant_id: str,
        user_id: str,
        job_id: str,
        status: str,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> dict[str, Any] | None:
        rec = await self.get_job(tenant_id, user_id, job_id)
        if rec is None:
            return None
        rec["status"] = status
        rec["result"] = result
        rec["error"] = error
        rec["updated_at"] = datetime.now(timezone.utc).isoformat()
        await self._redis.set(
            self._key(tenant_id, user_id, job_id),
            json.dumps(rec),
            ex=self._ttl,
        )
        return rec

    async def get_job(
        self,
        tenant_id: str,
        user_id: str,
        job_id: str,
    ) -> dict[str, Any] | None:
        raw = await self._redis.get(self._key(tenant_id, user_id, job_id))
        if not raw:
            return None
        return json.loads(raw)

