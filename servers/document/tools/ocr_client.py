"""
OCR Client for Document Server

Default backend is the on-demand Rust `oar-ocr` worker (`services/ocr-worker`,
PP-OCRv5 + OARStructure). The legacy docTR HTTP service (`POST /extract`,
`:8090`) is retired by default (PRD 41 Fase 0) and only used when explicitly
enabled via `OCR_ALLOW_DOCTR_FALLBACK=true` or `OCR_LOCAL_BACKEND=doctr`.

Features:
- automatic page chunking for large PDFs when docTR HTTP path is used
- graceful fallback to local text extraction for digital PDFs / office docs
- honest reporting when an optional VLM backend is unavailable

The legacy HTTP contract:
    POST {DOCTR_OCR_URL}/extract   (multipart: file=<file>, mode=<mode>)
    -> {"status": "success", "data": <str | list>}

Supported backend modes: text | layout | geometry | layout_with_bbox | layout_with_bbox_conf
"""
import logging
import os
import tempfile
from typing import Any, Dict, List, Optional, Tuple

import requests

from shared import ocr_worker

logger = logging.getLogger(__name__)

# --- Configuration -----------------------------------------------------------
DOCTR_OCR_URL = os.environ.get("DOCTR_OCR_URL", "http://127.0.0.1:8090").rstrip("/")
OCR_HTTP_TIMEOUT = int(os.environ.get("DOCTR_OCR_TIMEOUT", "240"))
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434").rstrip("/")
VISION_VLM_MODEL = os.environ.get("VISION_VLM_MODEL", "minicpm-v:8b")
VISION_VLM_TIMEOUT = int(os.environ.get("VISION_VLM_TIMEOUT", "120"))
MAX_FILE_SIZE_MB = int(os.environ.get("OCR_MAX_FILE_MB", "25"))

# PDFs with more pages than this are processed page-by-page
LARGE_PDF_PAGE_THRESHOLD = int(os.environ.get("OCR_LARGE_PDF_PAGES", "5"))

def _env_flag(name: str, default: bool = False) -> bool:
    """Parse a boolean environment flag (1/true/yes/on)."""
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


# Local OCR backend: "oar" (on-demand Rust oar-ocr) or legacy "doctr" HTTP.
OCR_LOCAL_BACKEND = os.environ.get("OCR_LOCAL_BACKEND", "oar").strip().lower()
# docTR fallback is disabled by default (PRD 41 Fase 0: retire doctr-worker).
DOCTR_FALLBACK_ENABLED = _env_flag("OCR_ALLOW_DOCTR_FALLBACK", default=False)
_LAST_ENGINE_USED = "oar:pending"

# High-level mode -> backend doctr mode
MODE_MAP: Dict[str, str] = {
    "fast": "text",
    "standard": "text",
    "deep": "layout",
    "structured": "layout",
}

# Modes that require a vision-language model
VLM_MODES = frozenset({"vision", "handwriting"})

STRUCTURE_MODE = "layout"


class OcrServiceError(RuntimeError):
    """Raised when the OCR backend returns an error or is unreachable."""


# --- Availability ------------------------------------------------------------
def _doctr_allowed() -> bool:
    """Return True when the legacy docTR HTTP backend may be used."""
    return OCR_LOCAL_BACKEND == "doctr" or DOCTR_FALLBACK_ENABLED


def _is_doctr_http_available(timeout: int = 3) -> bool:
    """Probe the legacy docTR HTTP service."""
    try:
        resp = requests.get(f"{DOCTR_OCR_URL}/openapi.json", timeout=timeout)
        return resp.status_code == 200
    except requests.RequestException:
        return False


def is_service_available(timeout: int = 3) -> bool:
    """Check whether the active OCR backend is available.

    With `OCR_LOCAL_BACKEND=oar` (default) this checks the local Rust
    `oar-ocr` worker installation. The legacy docTR HTTP probe is only used
    when docTR is the primary backend or `OCR_ALLOW_DOCTR_FALLBACK=true`.
    """
    if OCR_LOCAL_BACKEND == "oar":
        if is_oar_worker_available():
            return True
        if not _doctr_allowed():
            return False
    return _is_doctr_http_available(timeout=timeout)


def vlm_available(timeout: int = 3) -> Tuple[bool, List[str]]:
    """Check whether the configured VLM model is present in Ollama."""
    try:
        resp = requests.get(f"{OLLAMA_URL}/api/tags", timeout=timeout)
        resp.raise_for_status()
        models = [m.get("name", "") for m in resp.json().get("models", [])]
    except requests.RequestException as exc:
        logger.warning("vlm_backend_unreachable: %s", str(exc))
        return False, []

    base = VISION_VLM_MODEL.split(":")[0]
    present = any(m.split(":")[0] == base for m in models)
    return present, models


def get_file_size_mb(path: str) -> float:
    """Return the size of a file in megabytes."""
    return os.path.getsize(path) / (1024 * 1024)


# --- PDF helpers -------------------------------------------------------------
def count_pdf_pages(path: str) -> int:
    """Count PDF pages. Returns 0 when the page count cannot be determined."""
    try:
        from pypdf import PdfReader
        return len(PdfReader(path).pages)
    except Exception as exc:  # noqa: BLE001
        logger.warning("pdf_page_count_failed: path=%s error=%s", path, str(exc))
        return 0


def _render_pdf_page(path: str, page_number: int, dpi: int = 200) -> Optional[str]:
    """Render a single PDF page to a temporary JPEG. Caller owns the file."""
    try:
        from pdf2image import convert_from_path
    except ImportError:
        logger.warning("pdf2image_unavailable: cannot chunk large PDFs")
        return None

    try:
        images = convert_from_path(path, first_page=page_number, last_page=page_number, dpi=dpi)
    except Exception as exc:  # noqa: BLE001
        logger.warning("pdf_render_failed: page=%d error=%s", page_number, str(exc))
        return None

    if not images:
        return None

    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
        tmp_path = tmp.name

    images[0].save(tmp_path, "JPEG")
    return tmp_path


# --- Core backend call -------------------------------------------------------
def _post_extract(path: str, mode: str) -> Any:
    """Send a single file to the OCR service and return its `data` field."""
    if not os.path.exists(path):
        raise OcrServiceError(f"File not found: {path}")

    size_mb = get_file_size_mb(path)
    if size_mb > MAX_FILE_SIZE_MB:
        raise OcrServiceError(
            f"File too large: {size_mb:.1f}MB exceeds OCR_MAX_FILE_MB={MAX_FILE_SIZE_MB}"
        )

    try:
        with open(path, "rb") as fh:
            files = {"file": (os.path.basename(path), fh)}
            data = {"mode": mode}
            resp = requests.post(
                f"{DOCTR_OCR_URL}/extract",
                files=files,
                data=data,
                timeout=OCR_HTTP_TIMEOUT,
            )
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise OcrServiceError(f"OCR service request failed: {exc}") from exc

    try:
        payload = resp.json()
    except ValueError as exc:
        raise OcrServiceError(f"OCR service returned non-JSON response: {exc}") from exc

    if payload.get("status") != "success":
        raise OcrServiceError(f"OCR service returned error: {payload}")

    return payload.get("data")


def is_oar_worker_available() -> bool:
    """Return True when the Rust ocr-worker binary, models, and ORT library exist."""
    return ocr_worker.is_oar_worker_available()


def get_last_engine_label() -> str:
    """Return the identifier of the OCR backend used in the most recent call."""
    return _LAST_ENGINE_USED


def call_service(path: str, mode: str) -> Any:
    """
    Run OCR using the configured local backend (`oar` on-demand or `doctr` HTTP).

    Returns the raw `data` payload (str for text/layout modes, list for geometry).
    Raises `OcrServiceError` (structured failure) when the configured backend is
    unavailable and docTR fallback is disabled.
    """
    global _LAST_ENGINE_USED
    is_pdf = path.lower().endswith(".pdf")

    if OCR_LOCAL_BACKEND == "oar":
        if mode in {"text", "layout", "geometry"}:
            if is_oar_worker_available():
                try:
                    data, engine_used = ocr_worker.extract_with_oar(path, mode=mode)
                    _LAST_ENGINE_USED = engine_used
                    return data
                except ocr_worker.OarWorkerError as exc:
                    if not _doctr_allowed():
                        _LAST_ENGINE_USED = "oar:failed"
                        raise OcrServiceError(
                            f"Local OCR worker (oar-ocr) failed: {exc}. "
                            "docTR fallback is disabled (OCR_ALLOW_DOCTR_FALLBACK=false)."
                        ) from exc
                    logger.warning("oar_worker_failed_falling_back_to_doctr: %s", str(exc))
            elif not _doctr_allowed():
                _LAST_ENGINE_USED = "oar:unavailable"
                raise OcrServiceError(
                    "Local OCR worker (oar-ocr) is unavailable and docTR fallback is disabled "
                    "(OCR_ALLOW_DOCTR_FALLBACK=false)."
                )
        elif not _doctr_allowed():
            _LAST_ENGINE_USED = "oar:unsupported_mode"
            raise OcrServiceError(
                f"Mode '{mode}' is not supported by the local oar-ocr worker and "
                "docTR fallback is disabled (OCR_ALLOW_DOCTR_FALLBACK=false)."
            )

    if not _doctr_allowed():
        _LAST_ENGINE_USED = "doctr:disabled"
        raise OcrServiceError(
            "Legacy docTR backend is disabled (set OCR_ALLOW_DOCTR_FALLBACK=true to enable)."
        )

    _LAST_ENGINE_USED = f"doctr:{DOCTR_OCR_URL}"
    num_pages = count_pdf_pages(path) if is_pdf else 0

    if is_pdf and num_pages > LARGE_PDF_PAGE_THRESHOLD:
        logger.info("large_pdf_chunked: path=%s pages=%d", path, num_pages)
        combined: Any = None
        tmp_paths: List[str] = []
        try:
            for page in range(1, num_pages + 1):
                tmp_path = _render_pdf_page(path, page)
                if not tmp_path:
                    continue
                tmp_paths.append(tmp_path)
                try:
                    res = _post_extract(tmp_path, mode)
                except OcrServiceError as exc:
                    logger.warning("page_failed: page=%d error=%s", page, str(exc))
                    continue

                if combined is None:
                    combined = res
                elif isinstance(combined, str) and isinstance(res, str):
                    combined += f"\n\n--- Page Break ({page}) ---\n\n{res}"
                elif isinstance(combined, list) and isinstance(res, list):
                    combined.extend(res)
        finally:
            for tmp in tmp_paths:
                if os.path.exists(tmp):
                    os.remove(tmp)
        return combined if combined is not None else ""

    return _post_extract(path, mode)


# --- Local fallback ----------------------------------------------------------
def local_fallback_text(path: str) -> str:
    """Extract text locally when the OCR service is unavailable."""
    try:
        from shared.text_extractor import extract_text
        return extract_text(path)
    except Exception as exc:  # noqa: BLE001
        logger.warning("local_fallback_failed: path=%s error=%s", path, str(exc))
        return ""


# --- VLM path ----------------------------------------------------------------
def run_vlm(path: str, prompt: str) -> str:
    """Run the configured license-free VLM through Ollama on an image."""
    import base64

    with open(path, "rb") as fh:
        b64 = base64.b64encode(fh.read()).decode("ascii")

    try:
        resp = requests.post(
            f"{OLLAMA_URL}/api/generate",
            json={
                "model": VISION_VLM_MODEL,
                "prompt": prompt,
                "images": [b64],
                "stream": False,
            },
            timeout=VISION_VLM_TIMEOUT,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        raise OcrServiceError(f"VLM request failed: {exc}") from exc

    data = resp.json()
    text = data.get("response", "")
    if not text:
        raise OcrServiceError("VLM returned an empty response")
    return text


# --- Markdown normalisation --------------------------------------------------
def layout_to_markdown(text: str) -> str:
    """
    Normalise docTR `layout` output into clean Markdown.

    Blank lines already separate blocks; this collapses the runs and trims
    trailing whitespace per line.
    """
    if not isinstance(text, str):
        return str(text)

    import re
    lines = [ln.rstrip() for ln in text.splitlines()]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def resolve_input(
    image_path: Optional[str],
    image_base64: Optional[str],
) -> Tuple[str, Optional[str]]:
    """
    Resolve tool input into (path, temp_path_to_cleanup).

    Exactly one of image_path / image_base64 must be provided.
    """
    if image_base64:
        import base64 as _b64
        raw = _b64.b64decode(image_base64)
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp.write(raw)
            tmp_path = tmp.name
        return tmp_path, tmp_path

    if image_path:
        return image_path, None

    raise ValueError("Harus menyertakan image_path atau image_base64")


def describe_backends() -> Dict[str, Any]:
    """Report backend availability for health/status endpoints."""
    vlm_ok, models = vlm_available()
    doctr_enabled = _doctr_allowed()
    return {
        "ocr_local_backend": OCR_LOCAL_BACKEND,
        "oar_worker": {
            "available": is_oar_worker_available(),
        },
        "doctr_service": {
            "url": DOCTR_OCR_URL,
            "enabled": doctr_enabled,
            "available": _is_doctr_http_available() if doctr_enabled else False,
        },
        "vlm": {
            "url": OLLAMA_URL,
            "model": VISION_VLM_MODEL,
            "available": vlm_ok,
            "installed_models": models,
        },
    }
