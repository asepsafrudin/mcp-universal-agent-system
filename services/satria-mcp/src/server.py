"""Entrypoint FastAPI & MCP SSE Server untuk Satria MCP Facade (:8107)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

import redis.asyncio as aioredis
import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field

from catalog import TOOL_BY_NAME, build_public_catalog, list_allowed_tools
from config import SatriaMcpSettings, load_settings
from correspondence_store import InMemoryCorrespondenceStore
from dispatcher import ToolDispatcher, ToolExecutionError
from entitlement_store import (
    EntitlementStoreProtocol,
    InMemoryEntitlementStore,
    PostgresEntitlementStore,
)
from identity import IdentityProfile, resolve_identity_by_email
from mcp_sse import mount_mcp_sse
from pg_stores import PostgresCorrespondenceStore, PostgresProfileStore, ensure_retail_schema
from profile_store import InMemoryProfileStore
from rbac import UserContext, resolve_tier_from_token
from redis_backend import (
    AsyncInMemoryQuotaManager,
    InMemoryJobQueue,
    JobQueueProtocol,
    QuotaManagerProtocol,
    RedisJobQueue,
    RedisQuotaManager,
)
from upstream_bridge import UpstreamBridge


class ToolCallRequest(BaseModel):
    """Payload standar pemanggilan tool via facade HTTP/MCP."""

    tool_name: str = Field(..., min_length=1, max_length=128)
    arguments: dict[str, Any] = Field(default_factory=dict)


_PUBLIC_ROLE = "PUBLIC_RETAIL"


def _resolve_tenant(identity: IdentityProfile | None, requested: str | None) -> str:
    """Tentukan tenant efektif; tenant eksplisit harus sesuai profil (S1-11)."""
    clean = (requested or "").strip().lower()
    if identity is None:
        if clean and clean != "retail":
            raise HTTPException(
                status_code=403,
                detail="Tenant tidak sah untuk identitas yang belum terverifikasi.",
            )
        return "retail"

    internal = identity.functional_role != _PUBLIC_ROLE
    if internal:
        allowed = {"instansi", "setditjen", "admin"}
        if identity.unit_code and identity.unit_code != "EXTERNAL":
            allowed.add(identity.unit_code.strip().lower())
    else:
        allowed = {"retail", "external"}

    if clean and clean not in allowed:
        raise HTTPException(
            status_code=403,
            detail=f"Tenant '{clean}' tidak sesuai dengan profil pengguna.",
        )
    if clean:
        return clean
    return (identity.unit_code.strip().lower() if internal and identity.unit_code else
            ("instansi" if internal else "retail"))


def create_app(
    settings: SatriaMcpSettings | None = None,
    *,
    profile_store: Any | None = None,
    correspondence_store: Any | None = None,
    quota_manager: QuotaManagerProtocol | None = None,
    job_queue: JobQueueProtocol | None = None,
    upstream_bridge: UpstreamBridge | None = None,
    entitlement_store: EntitlementStoreProtocol | None = None,
    use_external_backends: bool = False,
) -> FastAPI:
    """Bangun instance FastAPI + MCP SSE dengan dependensi terisolasi."""
    cfg = settings or load_settings()

    redis_client: aioredis.Redis | None = None
    if use_external_backends and cfg.redis_url:
        redis_client = aioredis.from_url(cfg.redis_url, decode_responses=True)

    active_profiles = profile_store or (
        PostgresProfileStore(cfg.pg_dsn)
        if use_external_backends and cfg.pg_dsn
        else InMemoryProfileStore()
    )
    active_corr = correspondence_store or (
        PostgresCorrespondenceStore(cfg.pg_dsn)
        if use_external_backends and cfg.pg_dsn
        else InMemoryCorrespondenceStore()
    )
    active_quota: QuotaManagerProtocol = quota_manager or (
        RedisQuotaManager(redis_client)
        if redis_client is not None
        else AsyncInMemoryQuotaManager()
    )
    active_jobs: JobQueueProtocol = job_queue or (
        RedisJobQueue(redis_client) if redis_client is not None else InMemoryJobQueue()
    )
    active_upstream = upstream_bridge or UpstreamBridge(cfg)
    active_entitlements: EntitlementStoreProtocol = entitlement_store or (
        PostgresEntitlementStore(cfg.pg_dsn)
        if use_external_backends and cfg.pg_dsn
        else InMemoryEntitlementStore()
    )

    dispatcher = ToolDispatcher(
        settings=cfg,
        profile_store=active_profiles,
        correspondence_store=active_corr,
        quota_manager=active_quota,
        job_queue=active_jobs,
        upstream=active_upstream,
        entitlement_store=active_entitlements,
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if use_external_backends and cfg.pg_dsn:
            await ensure_retail_schema(cfg.pg_dsn)
        try:
            yield
        finally:
            if redis_client is not None:
                await redis_client.aclose()

    app = FastAPI(
        title="Satria MCP Facade Server",
        description="Gateway RBAC, profil rekursif non-PII, dan kuota tool untuk LibreChat.",
        version="0.2.0",
        lifespan=lifespan,
    )

    def extract_user_context(
        authorization: str | None,
        x_user_id: str | None,
        x_tenant_id: str | None,
        x_user_email: str | None = None,
    ) -> UserContext | None:
        if not authorization or not authorization.lower().startswith("bearer "):
            return None
        token = authorization.split(" ", 1)[1].strip()
        tier = resolve_tier_from_token(token, cfg)
        if tier is None:
            return None

        email = (x_user_email or "").strip().lower()
        identity = resolve_identity_by_email(email) if email else None
        header_user = (x_user_id or "").strip()

        if identity is not None:
            # Header bertipe WhatsApp/LID yang tidak cocok dengan profil = spoof (S1-4).
            if header_user and "@" in header_user:
                candidates = {
                    (identity.canonical_user_id or "").lower(),
                    (identity.email or "").lower(),
                }
                if header_user.lower() not in candidates:
                    raise HTTPException(
                        status_code=403,
                        detail="Identitas header tidak cocok dengan profil terverifikasi.",
                    )
            user_id = identity.canonical_user_id or identity.email or header_user
            role = identity.functional_role
        else:
            user_id = header_user or "anonymous-session"
            role = "ritel"

        return UserContext(
            user_id=user_id,
            tenant_id=_resolve_tenant(identity, x_tenant_id),
            email=email,
            tier=tier,
            role=role,
        )

    async def get_user_context(
        authorization: str | None = Header(default=None),
        x_user_id: str | None = Header(default=None),
        x_tenant_id: str | None = Header(default=None),
        x_user_email: str | None = Header(default=None),
    ) -> UserContext:
        ctx = extract_user_context(authorization, x_user_id, x_tenant_id, x_user_email)
        if ctx is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token akses Satria MCP tidak valid atau belum disertakan.",
            )
        return ctx

    @app.get("/health")
    async def health() -> dict[str, Any]:
        """Status kesiapan layanan Satria MCP."""
        return {
            "status": "ok",
            "service": "satria-mcp",
            "mode": cfg.deployment_mode,
            "port": cfg.port,
            "transport": "SSE+HTTP",
            "tools_registered": len(TOOL_BY_NAME),
        }

    @app.get("/catalog")
    async def public_catalog() -> dict[str, Any]:
        """Katalog fitur publik untuk sinkronisasi halaman promosi & pricing."""
        return {
            "mode": cfg.deployment_mode,
            "features": build_public_catalog(),
        }

    @app.get("/mcp/tools")
    async def mcp_list_tools(ctx: UserContext = Depends(get_user_context)) -> dict[str, Any]:
        """Kembalikan daftar tool yang diizinkan untuk profil RBAC aktif."""
        effective_ctx = await dispatcher.resolve_context(ctx)
        tools = list_allowed_tools(effective_ctx, cfg.deployment_mode)
        return {
            "tier": effective_ctx.tier.value,
            "namespace": effective_ctx.namespace,
            "tools": [t.model_dump() for t in tools],
        }

    @app.post("/mcp/call")
    async def mcp_call_tool(
        req: ToolCallRequest,
        ctx: UserContext = Depends(get_user_context),
    ) -> dict[str, Any]:
        """Gerbang otorisasi, kuota, dan eksekusi tool Satria MCP."""
        try:
            return await dispatcher.execute_tool(ctx, req.tool_name, req.arguments)
        except ToolExecutionError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc

    mcp_server = mount_mcp_sse(app, cfg, dispatcher, extract_user_context)
    app.state.mcp_server = mcp_server
    app.state.dispatcher = dispatcher

    return app


app = create_app(use_external_backends=bool(load_settings().pg_dsn or load_settings().redis_url))


if __name__ == "__main__":
    cfg = load_settings()
    uvicorn.run(app, host=cfg.host, port=cfg.port)
