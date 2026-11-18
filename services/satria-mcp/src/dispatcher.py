"""Engine eksekusi terpadu untuk HTTP `/mcp/call` dan protokol MCP SSE."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from catalog import TOOL_BY_NAME
from config import SatriaMcpSettings
from correspondence_store import (
    CorrespondenceDirection,
    CorrespondenceStatus,
)
from entitlement_store import EntitlementStoreProtocol, compute_effective_context
from profile_store import (
    JurisdictionLevel,
    LegalTrackPreference,
    ProfileUpdateInput,
    RecursiveUserProfile,
)
from rbac import UserContext, can_access_tool
from redis_backend import JobQueueProtocol, QuotaManagerProtocol
from upstream_bridge import UpstreamBridge, determine_legal_track

logger = logging.getLogger("satria_mcp.dispatcher")


class ToolExecutionError(Exception):
    """Kesalahan terstruktur dengan status HTTP yang jelas untuk caller."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class ToolDispatcher:
    """Dispatcher tunggal yang menegakkan RBAC, kuota, isolasi profil, dan upstream bridge."""

    def __init__(
        self,
        settings: SatriaMcpSettings,
        profile_store: Any,
        correspondence_store: Any,
        quota_manager: QuotaManagerProtocol,
        job_queue: JobQueueProtocol,
        upstream: UpstreamBridge,
        entitlement_store: EntitlementStoreProtocol | None = None,
    ) -> None:
        self._cfg = settings
        self._profiles = profile_store
        self._corr = correspondence_store
        self._quota = quota_manager
        self._jobs = job_queue
        self._upstream = upstream
        self._entitlements = entitlement_store
        self._bg_tasks: set[asyncio.Task[Any]] = set()

    async def resolve_context(self, ctx: UserContext) -> UserContext:
        """Sinkronkan tier RBAC efektif dengan tabel entitlement user (:5432)."""
        if self._entitlements is None or not ctx.email:
            return ctx
        ent = await self._entitlements.get_entitlement(ctx.email)
        return compute_effective_context(ctx, ent)

    async def _get_profile(self, ctx: UserContext) -> RecursiveUserProfile:
        res = self._profiles.get(ctx.tenant_id, ctx.user_id)
        if asyncio.iscoroutine(res):
            return await res
        return res

    async def _update_profile(
        self,
        ctx: UserContext,
        patch: ProfileUpdateInput,
        confidence_delta: float = 0.05,
    ) -> RecursiveUserProfile:
        res = self._profiles.update(
            ctx.tenant_id,
            ctx.user_id,
            patch,
            confidence_delta=confidence_delta,
        )
        if asyncio.iscoroutine(res):
            return await res
        return res

    async def _reset_profile(self, ctx: UserContext) -> RecursiveUserProfile:
        res = self._profiles.reset(ctx.tenant_id, ctx.user_id)
        if asyncio.iscoroutine(res):
            return await res
        return res

    async def _recursive_enrich(
        self,
        ctx: UserContext,
        tool_name: str,
        args: dict[str, Any],
    ) -> None:
        """Perbarui sinyal profil kerja non-PII secara aman jika interaksi berhasil."""
        patch_kwargs: dict[str, Any] = {}
        if tool_name == "cek_kewenangan_daerah":
            tingkat = str(args.get("tingkat_pemerintahan", "")).strip().lower()
            if tingkat in {"pusat", "provinsi", "kabupaten_kota"}:
                patch_kwargs["jurisdiction_level"] = JurisdictionLevel(tingkat)
        elif tool_name == "analisis_naskah_hukum":
            track = str(args.get("track", "")).strip().lower()
            if track == "track_a":
                patch_kwargs["preferred_legal_track"] = LegalTrackPreference.TRACK_A_DRAFTING
            elif track == "track_b":
                patch_kwargs["preferred_legal_track"] = LegalTrackPreference.TRACK_B_COUNSEL

        if not patch_kwargs:
            return
        try:
            await self._update_profile(ctx, ProfileUpdateInput(**patch_kwargs))
        except Exception as exc:  # noqa: BLE001
            logger.debug("Pembaruan profil rekursif dilewati: %s", exc)

    async def _handle_profile_tool(self, ctx: UserContext, args: dict[str, Any]) -> dict[str, Any]:
        action = str(args.get("action", "view")).strip().lower()
        if action == "view":
            prof = await self._get_profile(ctx)
            return {"profile": prof.model_dump()}
        if action == "reset":
            prof = await self._reset_profile(ctx)
            return {"status": "reset", "profile": prof.model_dump()}
        if action == "update":
            try:
                patch = ProfileUpdateInput(**(args.get("patch") or {}))
                updated = await self._update_profile(ctx, patch, confidence_delta=0.1)
                return {"status": "updated", "profile": updated.model_dump()}
            except ValueError as exc:
                raise ToolExecutionError(422, str(exc)) from exc
        raise ToolExecutionError(
            400,
            "Aksi kelola_profil_saya harus salah satu dari: view, update, reset.",
        )

    async def _handle_correspondence_tool(
        self,
        ctx: UserContext,
        args: dict[str, Any],
    ) -> dict[str, Any]:
        action = str(args.get("action", "search")).strip().lower()
        if action == "create":
            nomor = str(args.get("nomor_surat", "")).strip()
            perihal = str(args.get("perihal", "")).strip()
            if not nomor or not perihal:
                raise ToolExecutionError(422, "nomor_surat dan perihal wajib diisi.")
            arah_raw = str(args.get("arah", CorrespondenceDirection.MASUK.value)).strip().lower()
            res = self._corr.create(
                tenant_id=ctx.tenant_id,
                user_id=ctx.user_id,
                nomor_surat=nomor,
                perihal=perihal,
                pihak_terkait=str(args.get("pihak_terkait", "-")),
                arah=CorrespondenceDirection(arah_raw),
                catatan_progres=str(args.get("catatan_progres", "")),
            )
            rec = await res if asyncio.iscoroutine(res) else res
            return {"status": "created", "record": rec.model_dump()}

        if action == "search":
            status_raw = args.get("status")
            status_filter = CorrespondenceStatus(status_raw) if status_raw else None
            res = self._corr.search(
                tenant_id=ctx.tenant_id,
                user_id=ctx.user_id,
                query=str(args.get("query", "")),
                status=status_filter,
            )
            rows = await res if asyncio.iscoroutine(res) else res
            return {"count": len(rows), "records": [r.model_dump() for r in rows]}

        if action == "update_status":
            record_id = str(args.get("record_id", "")).strip()
            new_status = CorrespondenceStatus(str(args.get("status", "")).strip().lower())
            res = self._corr.update_status(
                tenant_id=ctx.tenant_id,
                user_id=ctx.user_id,
                record_id=record_id,
                status=new_status,
                catatan_progres=args.get("catatan_progres"),
            )
            updated = await res if asyncio.iscoroutine(res) else res
            if updated is None:
                raise ToolExecutionError(
                    404,
                    "Catatan korespondensi tidak ditemukan pada ruang privat Anda.",
                )
            return {"status": "updated", "record": updated.model_dump()}

        raise ToolExecutionError(
            400,
            "Aksi lacak_korespondensi harus: create, search, atau update_status.",
        )

    async def _run_ocr_job_background(
        self,
        ctx: UserContext,
        job_id: str,
        safe_path_str: str,
    ) -> None:
        from pathlib import Path

        try:
            res = await self._upstream.extract_document_via_doctr(Path(safe_path_str))
            status_str = "completed" if res.get("ok") else "failed"
            await self._jobs.update_job(
                ctx.tenant_id,
                ctx.user_id,
                job_id,
                status=status_str,
                result=res if res.get("ok") else None,
                error=None if res.get("ok") else res.get("error"),
            )
        except Exception as exc:  # noqa: BLE001
            await self._jobs.update_job(
                ctx.tenant_id,
                ctx.user_id,
                job_id,
                status="failed",
                error=str(exc),
            )

    def _inspect_ocr_target(self, raw_path: str, user_id: str | None = None) -> tuple[Any, int]:
        """Validasi path upload, batas ukuran 15MB, dan hitung jumlah halaman PDF (maks 30)."""
        try:
            try:
                safe_path = self._upstream.validate_upload_path(raw_path, user_id=user_id)
            except TypeError:
                safe_path = self._upstream.validate_upload_path(raw_path)
        except ValueError as exc:
            raise ToolExecutionError(422, str(exc)) from exc

        max_bytes = 15 * 1024 * 1024
        max_pages = 30
        if safe_path.exists() and safe_path.is_file():
            if safe_path.stat().st_size > max_bytes:
                raise ToolExecutionError(422, "Ukuran berkas melebihi batas maksimal 15 MB.")
            if safe_path.suffix.lower() == ".pdf":
                try:
                    import fitz

                    with fitz.open(str(safe_path)) as doc:
                        page_count = len(doc)
                    if page_count > max_pages:
                        raise ToolExecutionError(
                            422,
                            f"Dokumen PDF memiliki {page_count} halaman (batas maksimal {max_pages} halaman).",
                        )
                    return safe_path, max(1, page_count)
                except ToolExecutionError:
                    raise
                except Exception:
                    # Fallback aman untuk berkas uji stub atau PDF minimal
                    return safe_path, 1
        return safe_path, 1

    async def execute_tool(
        self,
        ctx: UserContext,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        """Eksekusi satu pemanggilan tool dengan RBAC, kuota, dan isolasi penuh."""
        meta = TOOL_BY_NAME.get(tool_name)
        if meta is None:
            raise ToolExecutionError(
                404,
                f"Tool '{tool_name}' tidak terdaftar di manifest Satria MCP.",
            )

        ctx = await self.resolve_context(ctx)
        allowed, reason = can_access_tool(ctx, meta.min_tier, meta.zone, self._cfg.deployment_mode)
        if not allowed:
            raise ToolExecutionError(403, reason)

        safe_ocr_path = None
        effective_cost = meta.quota_cost
        if tool_name == "ekstrak_dokumen":
            raw_path = str(arguments.get("file_path", "latest")).strip() or "latest"
            safe_ocr_path, page_count = self._inspect_ocr_target(raw_path, user_id=ctx.user_id)
            effective_cost = max(meta.quota_cost, page_count)

        if (
            self._entitlements is not None
            and ctx.email
            and meta.quota_unit in {"ocr_pages_monthly", "heavy_monthly"}
        ):
            paid_ok, remaining = await self._entitlements.consume_paid_quota(
                ctx.email,
                meta.quota_unit,
                effective_cost,
            )
            if not paid_ok:
                raise ToolExecutionError(
                    429,
                    (
                        f"Kuota '{meta.quota_unit}' paket Anda tidak mencukupi (butuh {effective_cost}); "
                        "silakan top-up di Satria Billing."
                    ),
                )
            used, limit = 0, remaining
        else:
            quota_ok, used, limit = await self._quota.consume_async(
                ctx.tenant_id, ctx.user_id, ctx.tier, meta.quota_unit, effective_cost
            )
            if not quota_ok:
                raise ToolExecutionError(429, f"Kuota '{meta.quota_unit}' habis ({used}/{limit}).")

        if tool_name == "kelola_profil_saya":
            result = await self._handle_profile_tool(ctx, arguments)
        elif tool_name == "lacak_korespondensi":
            result = await self._handle_correspondence_tool(ctx, arguments)
        elif tool_name == "cek_status_job":
            job_id = str(arguments.get("job_id", "")).strip()
            if not job_id:
                raise ToolExecutionError(422, "job_id wajib diisi.")
            job = await self._jobs.get_job(ctx.tenant_id, ctx.user_id, job_id)
            if job is None:
                raise ToolExecutionError(404, "Job tidak ditemukan pada ruang privat Anda.")
            result = {"job": job}
        elif tool_name == "cari_regulasi":
            query = str(arguments.get("query", "")).strip()
            if not query:
                raise ToolExecutionError(422, "query wajib diisi.")
            result = await self._upstream.call_mcp_unified(
                "vane_legal_search",
                {"query": query},
                timeout_seconds=25.0,
            )
        elif tool_name == "riset_cepat":
            query = str(arguments.get("query", "")).strip()
            if not query:
                raise ToolExecutionError(422, "query wajib diisi.")
            mode = str(arguments.get("mode", "speed")).strip()
            result = await self._upstream.call_mcp_unified(
                "vane_search",
                {"query": query, "mode": mode},
                timeout_seconds=25.0,
            )
        elif tool_name == "cek_kewenangan_daerah":
            text = str(arguments.get("text", "")).strip()
            if not text:
                raise ToolExecutionError(422, "text wajib diisi.")
            profile = await self._get_profile(ctx)
            tingkat = str(
                arguments.get("tingkat_pemerintahan", profile.jurisdiction_level.value)
            )
            jenis = str(arguments.get("jenis_peraturan", "PERDA"))
            jur_res = await self._upstream.call_mcp_unified(
                "legal_verify_jurisdiction",
                {"text": text, "tingkat_pemerintahan": tingkat},
                timeout_seconds=25.0,
            )
            hier_res = await self._upstream.call_mcp_unified(
                "legal_verify_hierarchy",
                {"text": text, "jenis_peraturan": jenis},
                timeout_seconds=25.0,
            )
            result = {
                "profile_context": {"jurisdiction_level": tingkat},
                "jurisdiction": jur_res,
                "hierarchy": hier_res,
            }
            await self._recursive_enrich(ctx, tool_name, arguments)
        elif tool_name == "analisis_naskah_hukum":
            text = str(arguments.get("text", "")).strip()
            if not text:
                raise ToolExecutionError(422, "text wajib diisi.")
            profile = await self._get_profile(ctx)
            triage = await self._upstream.triage_with_jev(text, profile)
            track = determine_legal_track(
                text, str(arguments.get("track", "auto")), profile
            )
            if track == "track_a":
                upstream_res = await self._upstream.call_mcp_unified(
                    "legal_harmonization_matrix",
                    {
                        "rancangan_text": text,
                        "jenis_peraturan": str(arguments.get("jenis_peraturan", "PERDA")),
                    },
                    timeout_seconds=45.0,
                )
            else:
                upstream_res = await self._upstream.call_mcp_unified(
                    "legal_opinion_irac",
                    {"case_summary": text},
                    timeout_seconds=45.0,
                )
            result = {
                "track_selected": track,
                "jev_triage": triage,
                "analysis": upstream_res,
            }
            await self._recursive_enrich(ctx, tool_name, {"track": track})
        elif tool_name == "riset_mendalam":
            query = str(arguments.get("query", "")).strip()
            if not query:
                raise ToolExecutionError(422, "query wajib diisi.")
            # Guardrail: cegah user ritel menulis ke database global :5433 (mcp_knowledge)
            upstream_res = await self._upstream.call_mcp_unified(
                "vane_deep_research",
                {"query": query, "save_to_kb": False},
                timeout_seconds=60.0,
            )
            result = {
                "private_namespace": ctx.namespace,
                "global_kb_write_blocked": True,
                "research": upstream_res,
            }
        elif tool_name == "ekstrak_dokumen":
            safe_path = safe_ocr_path if safe_ocr_path is not None else self._inspect_ocr_target(
                str(arguments.get("file_path", "latest")).strip() or "latest",
                user_id=ctx.user_id,
            )[0]

            mode_val = str(arguments.get("mode", "auto")).strip().lower()
            if mode_val not in {"auto", "verbatim", "diagram", "table"}:
                mode_val = "auto"

            async_mode = bool(arguments.get("async_mode", False))
            if async_mode:
                job = await self._jobs.create_job(
                    ctx.tenant_id,
                    ctx.user_id,
                    tool_name,
                    {"file_name": safe_path.name},
                )
                task = asyncio.create_task(
                    self._run_ocr_job_background(ctx, job["job_id"], str(safe_path))
                )
                self._bg_tasks.add(task)
                task.add_done_callback(self._bg_tasks.discard)
                result = {
                    "status": "queued",
                    "job_id": job["job_id"],
                    "message": "Ekstraksi dijalankan di antrean asinkron; cek via cek_status_job.",
                }
            else:
                try:
                    result = await self._upstream.extract_document_via_doctr(safe_path, mode=mode_val)
                except TypeError:
                    result = await self._upstream.extract_document_via_doctr(safe_path)
        else:
            raise ToolExecutionError(404, f"Handler untuk '{tool_name}' belum tersedia.")

        return {
            "tool": tool_name,
            "tier": ctx.tier.value,
            "quota": {"unit": meta.quota_unit, "used": used, "limit": limit},
            "result": result,
        }

