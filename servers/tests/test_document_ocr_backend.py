"""Unit test backend OCR `ocr_client` setelah docTR di-retire (PRD 41 Fase 0).

Memastikan:
- backend default `oar` tidak lagi bergantung pada daemon docTR HTTP;
- kegagalan/ketiadaan `oar-worker` menghasilkan `OcrServiceError` terstruktur
  (bukan hang atau panggilan jaringan tak terduga) saat fallback docTR nonaktif;
- fallback docTR tetap tersedia bila diaktifkan eksplisit;
- `describe_backends()` melaporkan status docTR nonaktif dengan benar.
"""
from __future__ import annotations

import pytest

from servers.document.tools import ocr_client
from shared import ocr_worker


@pytest.fixture(autouse=True)
def _backend_defaults(monkeypatch):
    monkeypatch.setattr(ocr_client, "OCR_LOCAL_BACKEND", "oar")
    monkeypatch.setattr(ocr_client, "DOCTR_FALLBACK_ENABLED", False)


def _forbid_doctr(monkeypatch):
    called = {"doctr": False}

    def _fail(*args, **kwargs):
        called["doctr"] = True
        raise AssertionError("docTR tidak boleh dipanggil saat fallback nonaktif")

    monkeypatch.setattr(ocr_client, "_is_doctr_http_available", _fail)
    monkeypatch.setattr(ocr_client, "_post_extract", _fail)
    return called


def test_oar_unavailable_raises_structured_error_without_doctr(monkeypatch):
    monkeypatch.setattr(ocr_client, "is_oar_worker_available", lambda: False)
    called = _forbid_doctr(monkeypatch)

    with pytest.raises(ocr_client.OcrServiceError) as excinfo:
        ocr_client.call_service("/tmp/tidak-ada.png", "text")

    assert "oar-ocr" in str(excinfo.value)
    assert "docTR fallback is disabled" in str(excinfo.value)
    assert called["doctr"] is False
    assert ocr_client.get_last_engine_label() == "oar:unavailable"


def test_oar_failure_raises_structured_error_when_doctr_disabled(monkeypatch):
    monkeypatch.setattr(ocr_client, "is_oar_worker_available", lambda: True)
    called = _forbid_doctr(monkeypatch)

    def _boom(path: str, mode: str = "text"):
        raise ocr_worker.OarWorkerError("worker crash")

    monkeypatch.setattr(ocr_worker, "extract_with_oar", _boom)

    with pytest.raises(ocr_client.OcrServiceError) as excinfo:
        ocr_client.call_service("/tmp/gambar.png", "text")

    assert "worker crash" in str(excinfo.value)
    assert "docTR fallback is disabled" in str(excinfo.value)
    assert called["doctr"] is False
    assert ocr_client.get_last_engine_label() == "oar:failed"


def test_unsupported_mode_raises_structured_error(monkeypatch):
    monkeypatch.setattr(ocr_client, "is_oar_worker_available", lambda: True)
    called = _forbid_doctr(monkeypatch)

    with pytest.raises(ocr_client.OcrServiceError) as excinfo:
        ocr_client.call_service("/tmp/gambar.png", "layout_with_bbox")

    assert "not supported" in str(excinfo.value)
    assert called["doctr"] is False


def test_doctr_fallback_still_used_when_explicitly_enabled(monkeypatch):
    monkeypatch.setattr(ocr_client, "DOCTR_FALLBACK_ENABLED", True)
    monkeypatch.setattr(ocr_client, "is_oar_worker_available", lambda: False)
    monkeypatch.setattr(ocr_client, "_post_extract", lambda path, mode: "teks-doctr")

    assert ocr_client.call_service("/tmp/gambar.png", "text") == "teks-doctr"
    assert ocr_client.get_last_engine_label().startswith("doctr:")


def test_service_available_prefers_oar_without_doctr_probe(monkeypatch):
    monkeypatch.setattr(ocr_client, "is_oar_worker_available", lambda: True)
    called = _forbid_doctr(monkeypatch)

    assert ocr_client.is_service_available() is True
    assert called["doctr"] is False


def test_service_unavailable_when_oar_missing_and_doctr_disabled(monkeypatch):
    monkeypatch.setattr(ocr_client, "is_oar_worker_available", lambda: False)
    called = _forbid_doctr(monkeypatch)

    assert ocr_client.is_service_available() is False
    assert called["doctr"] is False


def test_describe_backends_marks_doctr_disabled(monkeypatch):
    monkeypatch.setattr(ocr_client, "is_oar_worker_available", lambda: True)
    monkeypatch.setattr(ocr_client, "vlm_available", lambda timeout=3: (False, []))
    called = _forbid_doctr(monkeypatch)

    info = ocr_client.describe_backends()

    assert info["ocr_local_backend"] == "oar"
    assert info["oar_worker"]["available"] is True
    assert info["doctr_service"]["enabled"] is False
    assert info["doctr_service"]["available"] is False
    assert called["doctr"] is False
    assert info["vlm"]["available"] is False
