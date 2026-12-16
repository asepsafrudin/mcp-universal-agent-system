"""Layanan akses web Satria (TASK-273, Fase 1)."""

from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from typing import Any

from .config import AccessSettings
from .notifier import Notifier
from .security import (
    generate_code,
    hash_secret,
    iso,
    mask_nip,
    mask_phone,
    now_utc,
    parse_iso,
    sign_token,
    verify_secret,
    verify_token,
)
from .store import AccessStore
from .whitelist import Whitelist

ONBOARDING_PROMPT = (
    "Nomor Anda belum terdaftar di kanal Evaluasi UU 23.\n"
    "Untuk registrasi, balas pesan ini dengan format:\n"
    "NIP#NAMA LENGKAP\n"
    "Contoh: 197711122006141001#AMARYADI\n"
    "Data dipakai untuk autentikasi dan peningkatan layanan."
)

HANDOFF_MESSAGE = (
    "Registrasi berhasil. Buka tautan berikut (berlaku {minutes} menit):\n"
    "{link}\n"
    "Jika tautan tidak bisa dibuka di perangkat ini, masukkan kode: {code}"
)

OTP_MESSAGE = (
    "Kode akses Evaluasi UU 23: {code}\n"
    "Berlaku {minutes} menit. Jangan bagikan kode ini."
)


class AccessError(Exception):
    def __init__(self, status: int, code: str, detail: str = ""):
        self.status = status
        self.code = code
        self.detail = detail or code
        super().__init__(self.detail)


class AccessService:
    def __init__(
        self,
        store: AccessStore,
        whitelist: Whitelist,
        notifier: Notifier,
        settings: AccessSettings,
        now_fn=now_utc,
    ):
        self.store = store
        self.whitelist = whitelist
        self.notifier = notifier
        self.settings = settings
        self._now_fn = now_fn

    def _now(self) -> datetime:
        return self._now_fn()

    def _audit(self, action: str, phone: str | None, nip: str | None, result: str,
               detail: str = "") -> None:
        self.store.audit(
            iso(self._now()),
            action,
            mask_phone(phone) if phone else None,
            mask_nip(nip) if nip else None,
            result,
            detail,
        )

    def _normalize(self, phone: str) -> str:
        return self.whitelist.normalize(phone)

    async def start(self, phone: str) -> dict[str, Any]:
        phone_n = self._normalize(phone)
        if not phone_n:
            raise AccessError(400, "invalid_phone")

        user = self.whitelist.get_user(phone_n)
        if user:
            self._audit("start_login", phone_n, None, "ok")
            return {"flow_id": None, "mode": "login", "status": "REGISTERED"}

        flow = self.store.find_pending_flow(phone_n)
        if flow:
            flow_id = flow["flow_id"]
        else:
            flow_id = secrets.token_urlsafe(18)
            self.store.create_flow(flow_id, phone_n, iso(self._now()))

        since = iso(self._now() - timedelta(minutes=15))
        recent = self.store.count_audit("start_register", mask_phone(phone_n), since)
        sent = False
        if recent < 3:
            sent = await self.notifier.send(phone_n, ONBOARDING_PROMPT)
        self._audit("start_register", phone_n, None, "sent" if sent else "rate_limited")
        return {"flow_id": flow_id, "mode": "register", "status": "PENDING"}

    async def mark_registered(
        self,
        flow_id: str,
        nip: str,
        name: str,
        sender_phone: str | None = None,
    ) -> dict[str, Any]:
        flow = self.store.get_flow(flow_id)
        if not flow:
            raise AccessError(404, "flow_not_found")
        if flow["status"] != "PENDING":
            raise AccessError(409, "flow_state")
        if sender_phone and self._normalize(sender_phone) != flow["phone"]:
            raise AccessError(403, "phone_mismatch")

        try:
            user = self.whitelist.save_web_user(flow["phone"], nip, name)
        except Exception as exc:
            raise AccessError(500, "whitelist_failed", str(exc)) from exc

        handoff_token = secrets.token_urlsafe(24)
        code = generate_code(6)
        now = self._now()
        expires = iso(now + timedelta(seconds=self.settings.handoff_ttl_sec))
        self.store.set_handoff(
            flow_id,
            hash_secret(handoff_token, self.settings.session_secret),
            hash_secret(code, self.settings.session_secret),
            expires,
            iso(now),
        )
        self.store.set_flow_status(flow_id, "REGISTERED", iso(now))
        link = f"{self.settings.public_base}/akses?flow={flow_id}&handoff={handoff_token}"
        minutes = max(1, self.settings.handoff_ttl_sec // 60)
        await self.notifier.send(
            flow["phone"],
            HANDOFF_MESSAGE.format(minutes=minutes, link=link, code=code),
        )
        self._audit("registered", flow["phone"], nip, "ok")
        return {"flow_id": flow_id, "handoff_token": handoff_token, "code": code, "user": user}

    async def register_complete(self, phone: str, nip: str, name: str) -> dict[str, Any]:
        """Dipanggil hub setelah NIP+nama terverifikasi.

        Membuat flow bila belum ada, menyimpan whitelist WEB_VIEWER, dan
        mengirim handoff ke WhatsApp.
        """
        phone_n = self._normalize(phone)
        if not phone_n:
            raise AccessError(400, "invalid_phone")
        flow = self.store.find_pending_flow(phone_n)
        if flow:
            flow_id = flow["flow_id"]
        else:
            flow_id = secrets.token_urlsafe(18)
            self.store.create_flow(flow_id, phone_n, iso(self._now()))
        await self.mark_registered(flow_id, nip, name, sender_phone=phone_n)
        return {"flow_id": flow_id, "status": "REGISTERED"}

    async def complete(self, flow_id: str, code: str) -> dict[str, Any]:
        flow = self.store.get_flow(flow_id)
        if not flow:
            raise AccessError(404, "flow_not_found")
        if flow["status"] != "REGISTERED":
            raise AccessError(409, "flow_state")
        now = self._now()
        if flow.get("handoff_expires_at") and parse_iso(flow["handoff_expires_at"]) < now:
            self.store.set_flow_status(flow_id, "EXPIRED", iso(now))
            raise AccessError(401, "expired")

        provided = (code or "").strip()
        valid = (
            bool(flow.get("code_hash"))
            and verify_secret(provided, flow["code_hash"], self.settings.session_secret)
        ) or (
            bool(flow.get("handoff_hash"))
            and verify_secret(provided, flow["handoff_hash"], self.settings.session_secret)
        )
        if not valid:
            attempts = self.store.increment_flow_attempts(flow_id, iso(now))
            if attempts >= 5:
                self.store.set_flow_status(flow_id, "LOCKED", iso(now))
                raise AccessError(429, "too_many_attempts")
            raise AccessError(401, "invalid_code")

        user = self.whitelist.get_user(flow["phone"])
        if not user:
            raise AccessError(403, "not_whitelisted")
        self.store.set_flow_status(flow_id, "COMPLETED", iso(now))
        self._audit("completed", flow["phone"], user.get("nip"), "ok")
        return self._create_session(user)

    async def request_otp(self, phone: str) -> dict[str, bool]:
        phone_n = self._normalize(phone)
        if not phone_n:
            raise AccessError(400, "invalid_phone")

        user = self.whitelist.get_user(phone_n)
        if not user:
            self._audit("otp_request", phone_n, None, "unknown")
            return {"sent": False}

        since = iso(self._now() - timedelta(minutes=15))
        recent = self.store.count_audit("otp_request", mask_phone(phone_n), since)
        if recent >= 3:
            self._audit("otp_request", phone_n, None, "rate_limited")
            return {"sent": False}

        code = generate_code(6)
        now = self._now()
        self.store.upsert_otp(
            phone_n,
            hash_secret(code, self.settings.session_secret),
            iso(now + timedelta(seconds=self.settings.otp_ttl_sec)),
            iso(now),
        )
        minutes = max(1, self.settings.otp_ttl_sec // 60)
        sent = await self.notifier.send(
            phone_n, OTP_MESSAGE.format(code=code, minutes=minutes)
        )
        self._audit("otp_request", phone_n, None, "sent" if sent else "send_failed")
        return {"sent": sent}

    async def verify_otp(self, phone: str, code: str) -> dict[str, Any]:
        phone_n = self._normalize(phone)
        if not phone_n:
            raise AccessError(400, "invalid_phone")
        otp = self.store.get_otp(phone_n)
        if not otp or otp.get("used_at"):
            raise AccessError(401, "invalid_code")
        now = self._now()
        if parse_iso(otp["expires_at"]) < now:
            self.store.delete_otp(phone_n)
            raise AccessError(401, "expired")
        if int(otp.get("attempts", 0)) >= 5:
            self.store.delete_otp(phone_n)
            raise AccessError(429, "too_many_attempts")

        if not verify_secret((code or "").strip(), otp["code_hash"],
                             self.settings.session_secret):
            attempts = self.store.increment_otp_attempts(phone_n)
            if attempts >= 5:
                self.store.delete_otp(phone_n)
                raise AccessError(429, "too_many_attempts")
            raise AccessError(401, "invalid_code")

        self.store.mark_otp_used(phone_n, iso(now))
        self.store.delete_otp(phone_n)
        user = self.whitelist.get_user(phone_n)
        if not user:
            raise AccessError(403, "not_whitelisted")
        self._audit("otp_verified", phone_n, user.get("nip"), "ok")
        return self._create_session(user)

    def _create_session(self, user: dict[str, Any]) -> dict[str, Any]:
        phone = self._normalize(user.get("phone_number") or "")
        user_id = user.get("user_id") or f"user_{phone[-4:]}"
        role = user.get("role") or "WEB_VIEWER"
        name = user.get("full_name") or ""
        now = self._now()
        expires = now + timedelta(hours=self.settings.session_hours)
        session_id = secrets.token_urlsafe(18)
        self.store.create_session(
            session_id, user_id, phone, role, name, iso(now), iso(expires)
        )
        token = sign_token(
            {
                "sid": session_id,
                "uid": user_id,
                "phone": phone,
                "role": role,
                "name": name,
                "iat": int(now.timestamp()),
                "exp": int(expires.timestamp()),
                "idle_min": self.settings.session_idle_min,
            },
            self.settings.session_secret,
        )
        return {
            "token": token,
            "user": {"user_id": user_id, "name": name, "role": role, "phone": phone},
        }

    def get_session(self, token: str) -> dict[str, Any]:
        payload = verify_token(token or "", self.settings.session_secret)
        if not payload:
            raise AccessError(401, "invalid_session")
        now = self._now()
        if int(payload.get("exp", 0)) < int(now.timestamp()):
            raise AccessError(401, "session_expired")
        row = self.store.get_session(payload.get("sid", ""))
        if not row or row.get("revoked_at"):
            raise AccessError(401, "session_revoked")
        if row.get("user_id") != payload.get("uid"):
            raise AccessError(401, "session_mismatch")
        last_seen = parse_iso(row.get("last_seen") or row["created_at"])
        idle_min = int(payload.get("idle_min", self.settings.session_idle_min))
        if now - last_seen > timedelta(minutes=idle_min):
            self.store.revoke_session(row["session_id"], iso(now))
            raise AccessError(401, "idle_timeout")
        self.store.touch_session(row["session_id"], iso(now))
        return {
            "user_id": row["user_id"],
            "name": row.get("name") or "",
            "role": row["role"],
            "phone": row["phone"],
        }

    def logout(self, token: str) -> None:
        payload = verify_token(token or "", self.settings.session_secret)
        if not payload:
            raise AccessError(401, "invalid_session")
        self.store.revoke_session(payload.get("sid", ""), iso(self._now()))
