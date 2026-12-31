"""Engine eksekusi terpadu untuk HTTP `/mcp/call` dan protokol MCP SSE."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any

from catalog import TOOL_BY_NAME
from config import SatriaMcpSettings
from correspondence_store import (
    CorrespondenceDirection,
    CorrespondenceStatus,
)
from entitlement_store import EntitlementStoreProtocol, compute_effective_context
from medsos_catalog import suggest_ig_accounts
from peraturan_scraped_index import query_peraturan_scraped, search_peraturan_scraped
from produk_hukum_index import query_produk_hukum
from profile_store import (
    JurisdictionLevel,
    LegalTrackPreference,
    ProfileUpdateInput,
    RecursiveUserProfile,
    _validate_safe_short_text,
)
from rbac import UserContext, can_access_tool
from redis_backend import JobQueueProtocol, QuotaManagerProtocol
from rust_crawler_client import SatriaRustCrawlerClient
from semantic_cache import SemanticQueryCache
from source_catalog import (
    get_alternative_sources,
    is_tos_restricted,
    lookup_site_by_url,
    suggest_sources,
)
from structured_query_cli import (
    StructuredQueryInput,
    query_correspondence_readonly,
    query_knowledge_readonly,
)
from struktur_tim_index import query_struktur_tim
from upstream_bridge import UpstreamBridge, determine_legal_track
from visualizer import VisualizationInputError, generate_visualization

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
        self._semantic_cache = SemanticQueryCache()
        self._bg_tasks: set[asyncio.Task[Any]] = set()

    @staticmethod
    def _private_memory_namespace(ctx: UserContext) -> str:
        raw = f"{ctx.tenant_id}_{ctx.user_id}".lower()
        safe = re.sub(r"[^a-z0-9_-]+", "_", raw).strip("_-") or "anon"
        return f"puu:satria:{safe[:48]}"

    @staticmethod
    def _rerank_and_compress_search_result(
        query: str,
        result: dict[str, Any],
        max_output_chars: int = 12_000,
        top_n: int = 6,
    ) -> dict[str, Any]:
        """Terapkan Stage-2 cross-encoder reranking & kompresi konteks hasil pencarian."""
        if not isinstance(result, dict):
            return result

        updated = dict(result)
        raw_data = updated.get("raw_data")
        items_key: str | None = None
        items: list[Any] | None = None
        if isinstance(raw_data, dict):
            for key in ("results", "sources", "chunks"):
                val = raw_data.get(key)
                if isinstance(val, list) and len(val) > 1:
                    items_key = key
                    items = val
                    break
        elif isinstance(raw_data, list) and len(raw_data) > 1:
            items = raw_data

        if items is not None:
            snippets: list[str] = []
            for item in items:
                if isinstance(item, dict):
                    text = (
                        item.get("content")
                        or item.get("snippet")
                        or item.get("summary")
                        or item.get("title")
                        or json.dumps(item, ensure_ascii=False)
                    )
                else:
                    text = str(item)
                snippets.append(str(text)[:2000])

            try:
                from shared.embedding_client import SIDECAR_ENABLED, rerank_documents

                if SIDECAR_ENABLED:
                    ranked = rerank_documents(query, snippets, top_n=min(top_n, len(snippets)))
                    if ranked and any(float(r.get("relevance_score", 0.0)) != 0.0 for r in ranked):
                        reordered = [
                            items[r["index"]]
                            for r in ranked
                            if isinstance(r.get("index"), int) and 0 <= r["index"] < len(items)
                        ]
                        if reordered:
                            if items_key and isinstance(raw_data, dict):
                                new_raw = dict(raw_data)
                                new_raw[items_key] = reordered
                                updated["raw_data"] = new_raw
                            else:
                                updated["raw_data"] = reordered
                            updated["reranked"] = True
                            updated["output"] = json.dumps(
                                updated["raw_data"], ensure_ascii=False, indent=2
                            )
            except Exception:  # noqa: BLE001
                pass

        out_text = updated.get("output")
        if isinstance(out_text, str) and len(out_text) > max_output_chars:
            updated["output"] = (
                out_text[:max_output_chars].rstrip()
                + "\n\n...[ringkasan terkompresi untuk efisiensi konteks agent]"
            )
            updated["context_compressed"] = True
        return updated

    async def resolve_context(self, ctx: UserContext) -> UserContext:
        """Sinkronkan tier RBAC efektif dengan entitlement user (fail-closed S1-10)."""
        entitlement = None
        if self._entitlements is not None and ctx.email:
            entitlement = await self._entitlements.get_entitlement(ctx.email)
        return compute_effective_context(ctx, entitlement)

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
        if action == "remember":
            note = str(args.get("note") or args.get("content") or "").strip()
            if not note:
                raise ToolExecutionError(422, "note/content wajib diisi untuk aksi remember.")
            try:
                safe_note = _validate_safe_short_text(note[:400])
            except ValueError as exc:
                raise ToolExecutionError(422, str(exc)) from exc
            ns = self._private_memory_namespace(ctx)
            mem_res = await self._upstream.call_modular_server(
                "memory_save",
                {
                    "key": str(args.get("key") or "preferensi_kerja")[:80],
                    "content": safe_note,
                    "namespace": ns,
                    "category": "preference",
                    "importance": 5,
                },
                timeout_seconds=10.0,
            )
            return {"status": "remembered", "namespace": ns, "memory": mem_res}
        if action == "recall":
            query = str(args.get("query") or "").strip()
            if not query:
                raise ToolExecutionError(422, "query wajib diisi untuk aksi recall.")
            ns = self._private_memory_namespace(ctx)
            mem_res = await self._upstream.call_modular_server(
                "memory_search",
                {"query": query, "namespace": ns, "limit": int(args.get("limit") or 5)},
                timeout_seconds=10.0,
            )
            return {"status": "recalled", "namespace": ns, "memory": mem_res}
        raise ToolExecutionError(
            400,
            "Aksi kelola_profil_saya harus salah satu dari: view, update, reset, remember, recall.",
        )

    async def _search_internal_kedinasan(
        self,
        query: str = "",
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        """Akses arsip internal kedinasan Ditjen Bina Bangda (khusus Administrator)."""
        try:
            import sys
            ks_path = "/home/aseps/MCP/workspace/korespondensi-server/src"
            if ks_path not in sys.path:
                sys.path.insert(0, ks_path)
            from database import execute_query

            sql = """
                SELECT id, unique_id, tanggal_surat, nomor_nd, dari, dari_full, hal,
                       no_agenda_dispo, agenda_puu, status_pengiriman, posisi
                FROM v_surat_masuk_puu
            """
            params: list[Any] = []
            if query:
                sql += " WHERE nomor_nd ILIKE %s OR hal ILIKE %s OR dari_full ILIKE %s OR dari ILIKE %s"
                like = f"%{query}%"
                params.extend([like, like, like, like])
            sql += " ORDER BY id DESC LIMIT %s"
            params.append(limit)

            rows = await asyncio.to_thread(execute_query, sql, params)
            results = []
            for r in rows:
                tgl = str(r.get("tanggal_surat") or "")
                results.append({
                    "record_id": f"kedinasan-{r.get('id')}",
                    "tenant_id": "instansi",
                    "user_id": "kedinasan_internal",
                    "nomor_surat": r.get("nomor_nd") or "-",
                    "perihal": r.get("hal") or "-",
                    "pihak_terkait": r.get("dari_full") or r.get("dari") or "-",
                    "arah": "masuk",
                    "status": "diproses" if not r.get("status_pengiriman") else "selesai",
                    "catatan_progres": f"Agenda: {r.get('agenda_puu') or '-'} | Posisi: {r.get('posisi') or '-'}",
                    "updated_at": tgl,
                    "source": "arsip_internal_kedinasan",
                })
            return results
        except Exception as e:
            logger.warning("Gagal mengambil arsip internal kedinasan: %s", e)
            return []

    async def _search_srikandi_archive(
        self,
        query: str = "",
        limit: int = 30,
    ) -> list[dict[str, Any]]:
        """Akses database hasil scraping SRIKANDI (srikandi_surat & srikandi_vector_index, khusus Administrator)."""
        import sqlite3
        from pathlib import Path

        repo_root = getattr(self._upstream, "_repo_root", None) or Path(__file__).resolve().parents[3]
        db_path = (repo_root / "storage/admin_data/srikandi_korespondensi.db").resolve()
        if not db_path.is_file():
            return []

        def _query_sqlite() -> list[dict[str, Any]]:
            results: list[dict[str, Any]] = []
            seen_nomors: set[str] = set()
            uri = f"file:{db_path}?mode=ro"
            with sqlite3.connect(uri, uri=True, timeout=5.0) as conn:
                conn.row_factory = sqlite3.Row
                cur = conn.cursor()

                # 1. Cari di tabel induk srikandi_surat
                if query:
                    like = f"%{query}%"
                    cur.execute(
                        """
                        SELECT id, module_source, nomor_naskah, tanggal_naskah, pengirim,
                               penerima, perihal, status_disposisi, isi_ringkas, local_file_path
                        FROM srikandi_surat
                        WHERE nomor_naskah LIKE ? OR perihal LIKE ? OR pengirim LIKE ?
                              OR penerima LIKE ? OR COALESCE(isi_ringkas, '') LIKE ?
                        ORDER BY id DESC LIMIT ?
                        """,
                        (like, like, like, like, like, limit),
                    )
                else:
                    cur.execute(
                        """
                        SELECT id, module_source, nomor_naskah, tanggal_naskah, pengirim,
                               penerima, perihal, status_disposisi, isi_ringkas, local_file_path
                        FROM srikandi_surat
                        ORDER BY id DESC LIMIT ?
                        """,
                        (limit,),
                    )

                for r in cur.fetchall():
                    nomor = (r["nomor_naskah"] or "-").strip()
                    seen_nomors.add(nomor)
                    status_disp = (r["status_disposisi"] or "").strip()
                    ringkas = (r["isi_ringkas"] or "").strip()
                    f_path = (r["local_file_path"] or "").strip()
                    notes = f"Modul: {r['module_source'] or '-'} | Disposisi/Verifikasi: {status_disp or '-'}"
                    if ringkas:
                        notes += f" | Ringkasan: {ringkas[:180]}"
                    if f_path:
                        notes += f" | Berkas: {Path(f_path).name}"
                    results.append(
                        {
                            "record_id": f"srikandi-{r['id']}",
                            "tenant_id": "instansi",
                            "user_id": "srikandi_archive",
                            "nomor_surat": nomor,
                            "perihal": r["perihal"] or "-",
                            "pihak_terkait": r["pengirim"] or r["penerima"] or "-",
                            "arah": "keluar" if "keluar" in (r["module_source"] or "") or "verifikasi" in (r["module_source"] or "") else "masuk",
                            "status": "selesai" if status_disp.upper() in ("SETUJU", "SELESAI", "TERKIRIM") else "diproses",
                            "catatan_progres": notes[:500],
                            "updated_at": str(r["tanggal_naskah"] or ""),
                            "source": "srikandi_korespondensi",
                        }
                    )

                # 2. Cari di srikandi_vector_index (isi teks lampiran PDF/DOCX) bila query spesifik
                if query and len(results) < limit:
                    need = limit - len(results)
                    like = f"%{query}%"
                    cur.execute(
                        """
                        SELECT id, nomor_naskah, perihal, tanggal_naskah, pengirim, filename, chunk_text
                        FROM srikandi_vector_index
                        WHERE chunk_text LIKE ? OR perihal LIKE ? OR nomor_naskah LIKE ? OR filename LIKE ?
                        ORDER BY id DESC LIMIT ?
                        """,
                        (like, like, like, like, need * 2),
                    )
                    for vr in cur.fetchall():
                        nomor = (vr["nomor_naskah"] or "-").strip()
                        fname = (vr["filename"] or "").strip()
                        dedup_key = f"{nomor}::{fname}"
                        if dedup_key in seen_nomors:
                            continue
                        seen_nomors.add(dedup_key)
                        snippet = " ".join((vr["chunk_text"] or "").split())[:240]
                        results.append(
                            {
                                "record_id": f"srikandi-vec-{vr['id']}",
                                "tenant_id": "instansi",
                                "user_id": "srikandi_archive",
                                "nomor_surat": nomor,
                                "perihal": vr["perihal"] or "-",
                                "pihak_terkait": vr["pengirim"] or "-",
                                "arah": "keluar",
                                "status": "selesai",
                                "catatan_progres": f"Lampiran/Indeks: {fname} | Cuplikan: {snippet}"[:500],
                                "updated_at": str(vr["tanggal_naskah"] or ""),
                                "source": "srikandi_vector_index",
                            }
                        )
                        if len(results) >= limit:
                            break

            return results

        try:
            return await asyncio.to_thread(_query_sqlite)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Gagal membaca arsip scraping SRIKANDI: %s", exc)
            return []

    async def _handle_correspondence_tool(
        self,
        ctx: UserContext,
        args: dict[str, Any],
    ) -> dict[str, Any]:
        action = str(args.get("action", "search")).strip().lower()
        scope = str(args.get("scope", "privat")).strip().lower()
        target_user_id = str(args.get("target_user_id", "")).strip() or None
        all_users = bool(args.get("all_users", False))

        # Pengecualian & Verifikasi Hak Akses Administrator
        if scope in ("internal_kedinasan", "kedinasan", "srikandi", "semua"):
            if not ctx.is_admin:
                raise ToolExecutionError(
                    403,
                    "Akses ditolak: Lingkup arsip internal kedinasan & SRIKANDI hanya diizinkan untuk Administrator.",
                )

        if target_user_id or all_users:
            if not ctx.is_admin:
                raise ToolExecutionError(
                    403,
                    "Akses ditolak: Audit korespondensi lintas pengguna hanya diizinkan untuk Administrator.",
                )

        if action == "create":
            nomor = str(args.get("nomor_surat", "")).strip()
            perihal = str(args.get("perihal", "")).strip()
            if not nomor or not perihal:
                raise ToolExecutionError(422, "nomor_surat dan perihal wajib diisi.")
            arah_raw = str(args.get("arah", CorrespondenceDirection.MASUK.value)).strip().lower()
            effective_user_id = target_user_id if (ctx.is_admin and target_user_id) else ctx.user_id

            res = self._corr.create(
                tenant_id=ctx.tenant_id,
                user_id=effective_user_id,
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
            query_str = str(args.get("query", "")).strip()

            private_records: list[dict[str, Any]] = []

            # 1. Pencarian privat (jika scope == 'privat' atau scope == 'semua')
            if scope in ("privat", "semua"):
                if ctx.is_admin and all_users and hasattr(self._corr, "search_all"):
                    res = self._corr.search_all(
                        tenant_id=None,
                        query=query_str,
                        status=status_filter,
                    )
                else:
                    effective_user_id = target_user_id if (ctx.is_admin and target_user_id) else ctx.user_id
                    res = self._corr.search(
                        tenant_id=ctx.tenant_id,
                        user_id=effective_user_id,
                        query=query_str,
                        status=status_filter,
                    )
                rows = await res if asyncio.iscoroutine(res) else res
                private_records = [dict(r.model_dump(), source="privat") for r in rows]

            # 2. Pencarian arsip internal kedinasan (khusus Administrator)
            kedinasan_records: list[dict[str, Any]] = []
            if ctx.is_admin and scope in ("internal_kedinasan", "kedinasan", "semua"):
                kedinasan_records = await self._search_internal_kedinasan(query_str)

            # 3. Pencarian database hasil scraping SRIKANDI (khusus Administrator)
            srikandi_records: list[dict[str, Any]] = []
            if ctx.is_admin and scope in ("srikandi", "internal_kedinasan", "kedinasan", "semua"):
                srikandi_records = await self._search_srikandi_archive(query_str)

            combined = private_records + kedinasan_records + srikandi_records
            return {
                "count": len(combined),
                "scope": scope,
                "is_admin": ctx.is_admin,
                "records": combined,
            }

        if action == "update_status":
            record_id = str(args.get("record_id", "")).strip()
            new_status = CorrespondenceStatus(str(args.get("status", "")).strip().lower())
            effective_user_id = target_user_id if (ctx.is_admin and target_user_id) else ctx.user_id

            res = self._corr.update_status(
                tenant_id=ctx.tenant_id,
                user_id=effective_user_id,
                record_id=record_id,
                status=new_status,
                catatan_progres=args.get("catatan_progres"),
            )
            updated = await res if asyncio.iscoroutine(res) else res
            if updated is None and ctx.is_admin and hasattr(self._corr, "update_status_any"):
                updated = self._corr.update_status_any(
                    record_id=record_id,
                    status=new_status,
                    catatan_progres=args.get("catatan_progres"),
                )
                if asyncio.iscoroutine(updated):
                    updated = await updated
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

    def _resolve_canonical_user_id(self, ctx: UserContext) -> str | None:
        """Resolve canonical_user_id dari email/user_id untuk jembatan berkas WA -> LibreChat."""
        if not (ctx.email or ctx.user_id):
            return None
        try:
            from servers.identity_rbac import resolve_canonical_profile

            profile = resolve_canonical_profile(
                email=ctx.email,
                canonical_user_id=ctx.user_id if not ctx.email else None,
            )
            cid = (profile.canonical_user_id or "").strip()
            return cid or None
        except Exception:
            return None

    def _inspect_ocr_target(
        self,
        raw_path: str,
        user_id: str | None = None,
        canonical_user_id: str | None = None,
    ) -> tuple[Any, int]:
        """Validasi path upload, batas ukuran 15MB, dan hitung jumlah halaman PDF (maks 30)."""
        try:
            try:
                safe_path = self._upstream.validate_upload_path(
                    raw_path,
                    user_id=user_id,
                    canonical_user_id=canonical_user_id,
                )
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

    def _resolve_verified_or_latest_text(
        self,
        user_id: str | None = None,
        canonical_user_id: str | None = None,
    ) -> str:
        """Ambil konten teks terverifikasi (verified_latest.md) atau naskah unggahan terbaru milik user."""
        from pathlib import Path
        repo_root = getattr(self._upstream, "_repo_root", None) or Path(__file__).resolve().parents[3]
        search_dirs: list[Path] = []
        librechat_root = (repo_root / "storage/librechat/uploads").resolve()
        if user_id and user_id.strip():
            safe_uid = Path(user_id.strip()).name
            user_dir = (librechat_root / safe_uid).resolve()
            if user_dir.is_relative_to(librechat_root) and user_dir.is_dir():
                search_dirs.append(user_dir)
        if canonical_user_id and canonical_user_id.strip():
            import re

            by_user_root = (repo_root / "storage/satria_uploads/by_user").resolve()
            safe_cid = re.sub(r"[^A-Za-z0-9._-]+", "_", canonical_user_id.strip()).strip("._-")
            if safe_cid:
                wa_dir = (by_user_root / safe_cid).resolve()
                if wa_dir.is_relative_to(by_user_root) and wa_dir.is_dir():
                    search_dirs.append(wa_dir)
        if not (user_id and user_id.strip()) and not (canonical_user_id and canonical_user_id.strip()) and not search_dirs:
            for sub in ("storage/librechat/uploads", "storage/satria_uploads"):
                d = (repo_root / sub).resolve()
                if d.is_dir():
                    search_dirs.append(d)

        # 1. Cek verified_latest.md
        for d in search_dirs:
            v_file = d / "verified_latest.md"
            if v_file.is_file():
                return v_file.read_text(encoding="utf-8", errors="replace")

        # 2. Cek file .md terbaru
        md_files: list[Path] = []
        for d in search_dirs:
            for p in d.rglob("*.md"):
                if p.is_file() and not p.name.startswith("."):
                    md_files.append(p)
        if md_files:
            md_files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            return md_files[0].read_text(encoding="utf-8", errors="replace")

        # 3. Fallback ambil berkas unggahan terbaru via validate_upload_path
        try:
            try:
                latest_path = self._upstream.validate_upload_path(
                    "latest",
                    user_id=user_id,
                    canonical_user_id=canonical_user_id,
                )
            except TypeError:
                latest_path = self._upstream.validate_upload_path("latest", user_id=user_id)
            if latest_path.suffix.lower() in {".txt", ".md"}:
                return latest_path.read_text(encoding="utf-8", errors="replace")
            if latest_path.suffix.lower() == ".docx":
                import docx
                doc = docx.Document(latest_path)
                return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
            if latest_path.suffix.lower() == ".pdf":
                import fitz
                doc = fitz.open(latest_path)
                return "\n".join(page.get_text() for page in doc)
        except Exception as exc:
            logger.warning("Gagal auto-read dokumen terbaru: %s", exc)

        raise ToolExecutionError(404, "Tidak ditemukan naskah terverifikasi atau berkas unggahan terbaru.")

    async def _scrape_public_url(
        self,
        ctx: UserContext,
        url: str,
        timeout_secs: int = 15,
        max_chars: int = 16_000,
    ) -> dict[str, Any]:
        """Ekstrak URL publik via `rust-crawler` (:8110) dengan fallback `vane_scrape_url`."""
        clean_url = url.strip()
        if not clean_url.startswith(("http://", "https://")):
            raise ToolExecutionError(422, "url wajib diawali http:// atau https://.")

        restricted, tos_note = is_tos_restricted(clean_url)
        if restricted:
            raise ToolExecutionError(
                403,
                f"Akses otomatis ditolak (ethics:tos-restricted): {tos_note}",
            )

        safe_timeout = max(1, min(30, int(timeout_secs)))
        safe_max_chars = max(100, min(200_000, int(max_chars)))

        crawler = SatriaRustCrawlerClient()
        crawl_res = await crawler.scrape_url(
            clean_url,
            request_id=f"mcp-{ctx.user_id[:16]}",
            timeout_secs=safe_timeout,
            max_chars=safe_max_chars,
        )
        if crawl_res.get("success"):
            entry = lookup_site_by_url(clean_url)
            if entry:
                crawl_res["catalog_tags"] = entry.get("tags", [])
            return crawl_res
        if crawl_res.get("code") == "CRAWLER_UNAVAILABLE":
            return await self._upstream.call_mcp_unified(
                "vane_scrape_url",
                {"url": clean_url, "timeout": safe_timeout},
                timeout_seconds=max(25.0, float(safe_timeout) + 10.0),
            )
        err_msg = str(crawl_res.get("error", "Gagal membaca URL."))
        diag = crawl_res.get("access_diagnostics")
        catalog_alts = get_alternative_sources(clean_url)
        if isinstance(diag, dict):
            diag_alts = diag.get("alt_sources") or catalog_alts
            alts = ", ".join(
                f"{a.get('tag')} ({a.get('domain')})"
                for a in diag_alts
                if isinstance(a, dict)
            )
            diag_summary = (
                f" [env={diag.get('env_tag')}, resp={diag.get('resp_tag')}, "
                f"block={diag.get('block_tag')}, data={diag.get('data_tag')}"
            )
            if alts:
                diag_summary += f", alt={alts}"
            diag_summary += "]"
            err_msg = f"{err_msg}{diag_summary}"
        elif catalog_alts:
            alts = ", ".join(f"{a['tag']} ({a['domain']})" for a in catalog_alts)
            err_msg = f"{err_msg} [alt={alts}]"
        raise ToolExecutionError(
            int(crawl_res.get("status_code", 400)),
            err_msg,
        )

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

        canonical_uid = self._resolve_canonical_user_id(ctx)
        safe_ocr_path = None
        effective_cost = meta.quota_cost
        if tool_name == "ekstrak_dokumen":
            raw_path = str(arguments.get("file_path", "latest")).strip() or "latest"
            safe_ocr_path, page_count = self._inspect_ocr_target(
                raw_path,
                user_id=ctx.user_id,
                canonical_user_id=canonical_uid,
            )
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
        elif tool_name == "kueri_korpus_terstruktur":
            try:
                req = StructuredQueryInput(**arguments)
            except Exception as exc:
                raise ToolExecutionError(422, f"Parameter kueri_korpus_terstruktur tidak valid: {exc}") from exc
            if req.domain in {"knowledge", "produk_hukum", "struktur_tim", "peraturan_scraped"}:
                cache_key = req.model_dump_json()
                cached = self._semantic_cache.get(
                    "kueri_korpus_terstruktur", cache_key, allow_semantic=False
                )
                if cached is not None:
                    result = cached
                else:
                    if req.domain == "knowledge":
                        result = await asyncio.to_thread(query_knowledge_readonly, req)
                    elif req.domain == "produk_hukum":
                        result = await asyncio.to_thread(query_produk_hukum, req)
                    elif req.domain == "peraturan_scraped":
                        result = await asyncio.to_thread(query_peraturan_scraped, req)
                    else:
                        result = await asyncio.to_thread(query_struktur_tim, req)
                    if isinstance(result, dict) and result.get("ok") is not False:
                        self._semantic_cache.put(
                            "kueri_korpus_terstruktur",
                            cache_key,
                            result,
                            allow_semantic=False,
                        )
            else:
                result = await asyncio.to_thread(
                    query_correspondence_readonly,
                    req,
                    ctx.tenant_id,
                    ctx.user_id,
                    pg_dsn=self._cfg.pg_dsn,
                    in_memory_store=self._corr,
                )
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
            reg_filter = str(arguments.get("regulation") or "").strip()
            cache_key = f"{query}::{reg_filter}" if reg_filter else query
            cached = await asyncio.to_thread(
                self._semantic_cache.get, "cari_regulasi", cache_key
            )
            if cached is not None:
                result = cached
            else:
                payload_reg: dict[str, Any] = {"query": query}
                if reg_filter:
                    payload_reg["regulation"] = reg_filter
                if arguments.get("top_k"):
                    payload_reg["num_results"] = int(arguments["top_k"])
                raw_res = await self._upstream.call_mcp_unified(
                    "vane_legal_search",
                    payload_reg,
                    timeout_seconds=35.0,
                )
                result = self._rerank_and_compress_search_result(query, raw_res)
                local_total, local_hits = await asyncio.to_thread(
                    search_peraturan_scraped,
                    f"{query} {reg_filter}".strip(),
                    limit=min(int(arguments.get("top_k") or 5), 10),
                )
                if isinstance(result, dict) and local_hits:
                    result["local_scraped_index"] = {
                        "total": local_total,
                        "items": local_hits,
                    }
                await asyncio.to_thread(
                    self._semantic_cache.put, "cari_regulasi", cache_key, result
                )
        elif tool_name == "riset_cepat":
            query = str(arguments.get("query", "")).strip()
            target_url = str(arguments.get("url", "")).strip()
            if not query and not target_url:
                raise ToolExecutionError(422, "query wajib diisi.")
            # Jika caller mengirim URL langsung di url atau query, ekstrak menggunakan Lightpanda V8
            direct_url = target_url if target_url.startswith(("http://", "https://")) else (
                query if query.startswith(("http://", "https://")) and " " not in query else ""
            )
            if direct_url:
                result = await self._scrape_public_url(ctx, direct_url)
            else:
                mode = str(arguments.get("mode", "speed")).strip().lower()
                if mode not in {"speed", "balanced", "quality"}:
                    mode = "speed"
                cache_key = f"{mode}::{query}"
                cached = await asyncio.to_thread(
                    self._semantic_cache.get, "riset_cepat", cache_key
                )
                if cached is not None:
                    result = cached
                else:
                    timeout_s = 65.0 if mode == "quality" else (48.0 if mode == "balanced" else 32.0)
                    raw_res = await self._upstream.call_mcp_unified(
                        "vane_search",
                        {"query": query, "mode": mode},
                        timeout_seconds=timeout_s,
                    )
                    result = self._rerank_and_compress_search_result(query, raw_res)
                    if isinstance(result, dict):
                        hints = suggest_sources(query)
                        if hints:
                            result["catalog_hints"] = hints
                        ig_hints = suggest_ig_accounts(query)
                        if ig_hints:
                            result["ig_account_hints"] = ig_hints
                        if result.get("ok") is True:
                            await asyncio.to_thread(
                                self._semantic_cache.put, "riset_cepat", cache_key, result
                            )
        elif tool_name == "baca_halaman_web":
            target_url = str(arguments.get("url", "")).strip()
            if not target_url:
                raise ToolExecutionError(422, "url wajib diisi.")
            try:
                timeout_secs = int(arguments.get("timeout_secs", 15))
            except (TypeError, ValueError) as exc:
                raise ToolExecutionError(422, "timeout_secs harus berupa angka.") from exc
            try:
                max_chars = int(arguments.get("max_chars", 16_000))
            except (TypeError, ValueError) as exc:
                raise ToolExecutionError(422, "max_chars harus berupa angka.") from exc
            result = await self._scrape_public_url(
                ctx,
                target_url,
                timeout_secs=timeout_secs,
                max_chars=max_chars,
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

            # Resolusi otomatis jika caller mengirimkan indikator 'latest' / 'verified'
            if text.lower() in {"latest", "terbaru", "verified", "terverifikasi", "dokumen"}:
                text = self._resolve_verified_or_latest_text(
                    user_id=ctx.user_id,
                    canonical_user_id=canonical_uid,
                )

            profile = await self._get_profile(ctx)
            triage = await self._upstream.triage_with_jev(text, profile)
            track = determine_legal_track(
                text, str(arguments.get("track", "auto")), profile
            )
            if track == "7_pillars":
                title_val = str(arguments.get("title", "")).strip() or "Evaluasi 7 Pilar DIM v2.0"
                upstream_res = await self._upstream.call_mcp_unified(
                    "vane_7pillars_analyze",
                    {
                        "title": title_val,
                        "draft_content": text,
                        "context": str(arguments.get("context_notes", "")).strip(),
                        "save_to_kb": False,
                    },
                    timeout_seconds=60.0,
                )
            elif track == "bphn_6d":
                title_val = str(arguments.get("title", "")).strip() or "Evaluasi Peraturan Berdasarkan Pedoman BPHN"
                upstream_res = await self._upstream.call_mcp_unified(
                    "legal_evaluate_bphn_6d",
                    {
                        "text": text,
                        "title": title_val,
                        "context_notes": str(arguments.get("context_notes", "")).strip(),
                    },
                    timeout_seconds=60.0,
                )
            elif track == "track_a":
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
            sub_qs = (
                [str(sq) for sq in arguments["sub_queries"][:4]]
                if isinstance(arguments.get("sub_queries"), list) and arguments["sub_queries"]
                else []
            )
            cache_key = f"{query}::{'|'.join(sub_qs)}"
            cached = await asyncio.to_thread(
                self._semantic_cache.get, "riset_mendalam", cache_key
            )
            if cached is not None:
                upstream_res = cached
            else:
                deep_payload: dict[str, Any] = {"query": query, "save_to_kb": False}
                if sub_qs:
                    deep_payload["sub_queries"] = sub_qs
                # Guardrail: cegah user ritel menulis ke database global :5433 (mcp_knowledge)
                upstream_res = await self._upstream.call_mcp_unified(
                    "vane_deep_research",
                    deep_payload,
                    timeout_seconds=90.0,
                )
                upstream_res = self._rerank_and_compress_search_result(
                    query, upstream_res, max_output_chars=16_000, top_n=8
                )
                if isinstance(upstream_res, dict) and upstream_res.get("ok") is True:
                    await asyncio.to_thread(
                        self._semantic_cache.put, "riset_mendalam", cache_key, upstream_res
                    )
            result = {
                "private_namespace": ctx.namespace,
                "global_kb_write_blocked": True,
                "research": upstream_res,
            }
            hints = suggest_sources(query)
            if hints:
                result["catalog_hints"] = hints
            ig_hints = suggest_ig_accounts(query)
            if ig_hints:
                result["ig_account_hints"] = ig_hints
        elif tool_name == "ekstrak_dokumen":
            safe_path = safe_ocr_path if safe_ocr_path is not None else self._inspect_ocr_target(
                str(arguments.get("file_path", "latest")).strip() or "latest",
                user_id=ctx.user_id,
                canonical_user_id=canonical_uid,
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

                # Persistensi otomatis ke verified_latest.md di direktori upload user
                try:
                    extracted_text = ""
                    if isinstance(result, dict):
                        extracted_text = (
                            result.get("canvas_artifact_markdown")
                            or result.get("reconstructed_markdown")
                            or result.get("output")
                            or ""
                        )
                    if extracted_text and safe_path.parent.is_dir():
                        v_file = safe_path.parent / "verified_latest.md"
                        v_file.write_text(extracted_text, encoding="utf-8")
                        stem_file = safe_path.parent / f"{safe_path.stem}_extracted.md"
                        stem_file.write_text(extracted_text, encoding="utf-8")
                        logger.info("Auto-cache naskah tersimpan di %s", v_file)
                except Exception as auto_cache_exc:
                    logger.warning("Auto-cache verified_latest.md gagal: %s", auto_cache_exc)
        elif tool_name == "buat_visualisasi":
            try:
                result = generate_visualization(arguments)
            except VisualizationInputError as exc:
                raise ToolExecutionError(422, str(exc)) from exc
        else:
            raise ToolExecutionError(404, f"Handler untuk '{tool_name}' belum tersedia.")

        return {
            "tool": tool_name,
            "tier": ctx.tier.value,
            "quota": {"unit": meta.quota_unit, "used": used, "limit": limit},
            "result": result,
        }

