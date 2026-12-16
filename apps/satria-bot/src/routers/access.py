"""Router akses web Satria (TASK-273, Fase 1).

Diaktifkan hanya bila `SATRIA_ACCESS_V2=1` (lihat src/main.py).
"""

from __future__ import annotations

import hmac
import os
from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, Field

from access.config import load_settings
from access.notifier import WhatsAppNotifier
from access.service import AccessError, AccessService
from access.store import AccessStore
from access.whitelist import RealWhitelist

router = APIRouter(prefix="/api/v1/access", tags=["access"])


@lru_cache(maxsize=1)
def get_service() -> AccessService:
    settings = load_settings()
    return AccessService(
        AccessStore(settings.db_path),
        RealWhitelist(),
        WhatsAppNotifier(),
        settings,
    )


def require_access_secret(
    x_access_secret: Annotated[str | None, Header()] = None,
) -> bool:
    expected = os.getenv("ACCESS_SHARED_SECRET", "")
    if not x_access_secret or not expected:
        raise HTTPException(status_code=401, detail="access_denied")
    if not hmac.compare_digest(x_access_secret, expected):
        raise HTTPException(status_code=401, detail="access_denied")
    return True


class StartRequest(BaseModel):
    phone: str = Field(..., min_length=6, max_length=32)


class CompleteRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=128)


class OtpRequest(BaseModel):
    phone: str = Field(..., min_length=6, max_length=32)


class OtpVerifyRequest(BaseModel):
    phone: str = Field(..., min_length=6, max_length=32)
    code: str = Field(..., min_length=1, max_length=16)


class RegisterCompleteRequest(BaseModel):
    phone: str = Field(..., min_length=6, max_length=32)
    nip: str = Field(..., min_length=9, max_length=32)
    name: str = Field(..., min_length=2, max_length=200)


def _bearer_token(authorization: str | None, x_access_token: str | None) -> str:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return (x_access_token or "").strip()


@router.post("/start")
async def start(
    req: StartRequest,
    _: Annotated[bool, Depends(require_access_secret)],
    service: Annotated[AccessService, Depends(get_service)],
):
    try:
        return await service.start(req.phone)
    except AccessError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.code) from exc


@router.get("/flow/{flow_id}")
def flow_status(
    flow_id: str,
    _: Annotated[bool, Depends(require_access_secret)],
    service: Annotated[AccessService, Depends(get_service)],
):
    flow = service.store.get_flow(flow_id)
    if not flow:
        raise HTTPException(status_code=404, detail="flow_not_found")
    return {"status": flow["status"]}


@router.post("/flow/{flow_id}/complete")
async def complete(
    flow_id: str,
    req: CompleteRequest,
    _: Annotated[bool, Depends(require_access_secret)],
    service: Annotated[AccessService, Depends(get_service)],
):
    try:
        return await service.complete(flow_id, req.code)
    except AccessError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.code) from exc


@router.post("/register/complete")
async def register_complete(
    req: RegisterCompleteRequest,
    _: Annotated[bool, Depends(require_access_secret)],
    service: Annotated[AccessService, Depends(get_service)],
):
    """Internal: dipanggil hub setelah NIP+nama terverifikasi."""
    try:
        return await service.register_complete(req.phone, req.nip, req.name)
    except AccessError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.code) from exc


@router.post("/otp/request")
async def request_otp(
    req: OtpRequest,
    _: Annotated[bool, Depends(require_access_secret)],
    service: Annotated[AccessService, Depends(get_service)],
):
    try:
        await service.request_otp(req.phone)
    except AccessError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.code) from exc
    return {"status": "sent"}


@router.post("/otp/verify")
async def verify_otp(
    req: OtpVerifyRequest,
    _: Annotated[bool, Depends(require_access_secret)],
    service: Annotated[AccessService, Depends(get_service)],
):
    try:
        return await service.verify_otp(req.phone, req.code)
    except AccessError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.code) from exc


@router.get("/session")
def session(
    _: Annotated[bool, Depends(require_access_secret)],
    service: Annotated[AccessService, Depends(get_service)],
    authorization: Annotated[str | None, Header()] = None,
    x_access_token: Annotated[str | None, Header()] = None,
):
    try:
        return service.get_session(_bearer_token(authorization, x_access_token))
    except AccessError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.code) from exc


@router.post("/logout")
def logout(
    _: Annotated[bool, Depends(require_access_secret)],
    service: Annotated[AccessService, Depends(get_service)],
    authorization: Annotated[str | None, Header()] = None,
    x_access_token: Annotated[str | None, Header()] = None,
):
    try:
        service.logout(_bearer_token(authorization, x_access_token))
    except AccessError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.code) from exc
    return Response(status_code=204)
