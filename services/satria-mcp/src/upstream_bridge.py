"""Adapter asinkron menuju layanan upstream (mcp-unified, JEV, MAF, Vane, docTR)."""

from __future__ import annotations

import logging
from datetime import timedelta
from pathlib import Path
from typing import Any

import httpx
from mcp import ClientSession
from mcp.client.sse import sse_client

from config import SatriaMcpSettings
from profile_store import LegalTrackPreference, RecursiveUserProfile

logger = logging.getLogger("satria_mcp.upstream")

# Direktori unggahan yang diizinkan untuk tool ekstrak_dokumen (sandbox path)
_ALLOWED_UPLOAD_SUBDIRS = ("storage/librechat/uploads", "storage/satria_uploads")


def resolve_safe_upload_path(raw_path: str, repo_root: Path) -> Path:
    """Validasi path file agar tidak bisa keluar dari direktori upload yang diizinkan."""
    if not raw_path or raw_path.strip().startswith("/"):
        raise ValueError("Path dokumen harus berupa path relatif di dalam folder upload.")
    if ".." in Path(raw_path).parts:
        raise ValueError("Path traversal ('..') tidak diizinkan.")

    allowed_roots = [(repo_root / sub).resolve() for sub in _ALLOWED_UPLOAD_SUBDIRS]
    for root in allowed_roots:
        candidate = (root / raw_path).resolve()
        if candidate.is_relative_to(root):
            return candidate
    raise ValueError("Lokasi file berada di luar sandbox direktori upload.")


def determine_legal_track(
    text: str,
    requested_track: str,
    profile: RecursiveUserProfile,
) -> str:
    """Tentukan jalur MAF Dual-Track (Track A Drafting vs Track B Counsel) secara deterministik."""
    if requested_track in ("track_a", "track_b"):
        return requested_track

    lowered = text.lower()
    drafting_signals = ("raperda", "perkada", "pasal", "ayat", "naskah akademik", "harmonisasi")
    counsel_signals = ("pendapat hukum", "irac", "kontrak", "perjanjian", "ptun", "sengketa")

    if any(k in lowered for k in drafting_signals):
        return "track_a"
    if any(k in lowered for k in counsel_signals):
        return "track_b"
    if profile.preferred_legal_track == LegalTrackPreference.TRACK_A_DRAFTING:
        return "track_a"
    if profile.preferred_legal_track == LegalTrackPreference.TRACK_B_COUNSEL:
        return "track_b"
    return "track_a"


class UpstreamBridge:
    """Penghubung non-blocking menuju mcp-unified (:8000), JEV (:8009), dan docTR (:8090)."""

    def __init__(self, settings: SatriaMcpSettings, repo_root: Path | None = None) -> None:
        self._cfg = settings
        self._repo_root = repo_root or Path(__file__).resolve().parents[3]

    async def call_mcp_unified(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        timeout_seconds: float = 30.0,
    ) -> dict[str, Any]:
        """Panggil tool spesifik di mcp-unified SSE (:8000) dengan timeout eksplisit."""
        sse_url = f"{self._cfg.mcp_unified_url.rstrip('/')}/sse"
        try:
            async with sse_client(
                url=sse_url,
                timeout=min(timeout_seconds, 10.0),
                sse_read_timeout=timeout_seconds,
            ) as (read_stream, write_stream):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()
                    res = await session.call_tool(
                        tool_name,
                        arguments=arguments,
                        read_timeout_seconds=timedelta(seconds=timeout_seconds),
                    )
                    texts = [
                        getattr(item, "text", str(item))
                        for item in getattr(res, "content", [])
                    ]
                    return {
                        "ok": not bool(getattr(res, "isError", False)),
                        "upstream_tool": tool_name,
                        "output": "\n".join(texts),
                    }
        except Exception as exc:  # noqa: BLE001
            logger.warning("Gagal memanggil mcp-unified tool '%s': %s", tool_name, exc)
            return {
                "ok": False,
                "upstream_tool": tool_name,
                "error": f"Upstream mcp-unified belum merespons: {type(exc).__name__}",
            }

    async def triage_with_jev(
        self,
        text: str,
        profile: RecursiveUserProfile,
    ) -> dict[str, Any]:
        """Coba klasifikasi via JEV (:8009); fallback ringan bila daemon JEV belum aktif."""
        url = f"{self._cfg.jev_url.rstrip('/')}/tools/decision_classify"
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.post(url, json={"task": text[:1500]})
                if resp.status_code == 200:
                    data = resp.json()
                    return {"source": "jev_cpu", "data": data}
        except Exception as exc:  # noqa: BLE001
            logger.debug("JEV (:8009) tidak aktif, memakai fallback lokal: %s", exc)

        return {
            "source": "local_deterministic_fallback",
            "jurisdiction_hint": profile.jurisdiction_level.value,
            "track_hint": determine_legal_track(text, "auto", profile),
        }

    async def extract_document_via_doctr(self, safe_path: Path) -> dict[str, Any]:
        """Kirim file dokumen tervalidasi ke docTR (:8090) menggunakan context manager."""
        if not safe_path.exists() or not safe_path.is_file():
            return {"ok": False, "error": "Berkas dokumen tidak ditemukan di folder upload."}

        url = f"{self._cfg.doctr_ocr_url.rstrip('/')}/extract"
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                with safe_path.open("rb") as fh:
                    files = {"file": (safe_path.name, fh, "application/octet-stream")}
                    resp = await client.post(url, files=files, data={"mode": "layout"})
                if resp.status_code != 200:
                    return {
                        "ok": False,
                        "error": f"docTR mengembalikan status {resp.status_code}.",
                    }
                ocr_payload = resp.json()
                try:
                    import sys

                    repo_root_str = str(self._repo_root)
                    if repo_root_str not in sys.path:
                        sys.path.insert(0, repo_root_str)
                    from servers.security_primitives import scrub_sensitive_data, tag_untrusted

                    return tag_untrusted(
                        {"ok": True, "ocr": scrub_sensitive_data(ocr_payload)},
                        text_fields=("ocr",),
                    )
                except Exception:
                    return {"ok": True, "ocr": ocr_payload}
        except Exception as exc:  # noqa: BLE001
            logger.warning("docTR OCR gagal: %s", exc)
            return {
                "ok": False,
                "error": f"Layanan docTR tidak dapat dijangkau: {type(exc).__name__}",
            }

    def validate_upload_path(self, raw_path: str) -> Path:
        """Ekspos validasi path upload agar dipakai dispatcher sebelum membuat job."""
        return resolve_safe_upload_path(raw_path, self._repo_root)
