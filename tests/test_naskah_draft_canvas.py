"""Pengujian unit untuk servers/office/tools/naskah_draft_canvas.py."""

from __future__ import annotations

import pathlib
from unittest.mock import patch

import pytest

from servers.office.tools.naskah_draft_canvas import (
    DraftNaskahCanvasTool,
    _validate_draft_id,
    draft_naskah_create_sync,
    draft_naskah_get_sync,
    draft_naskah_patch_sync,
)


def test_validate_draft_id_rejects_traversal() -> None:
    assert _validate_draft_id("nd-abc123_01") == "nd-abc123_01"
    for bad in ("../etc", "a/b", "ab", "nd spaces", "nd.json"):
        with pytest.raises(ValueError):
            _validate_draft_id(bad)


def test_create_patch_get_and_no_cdn_xss(tmp_path: pathlib.Path) -> None:
    created = draft_naskah_create_sync(
        {
            "draft_id": "nd-test-001",
            "tier": 1,
            "metadata": {"hal": "Laporan Koordinasi <script>alert</script>"},
            "sections": {
                "opening": "Menindaklanjuti arahan pimpinan, kami laporkan sebagai berikut:",
                "points": ["Butir pertama mengenai koordinasi daerah.", "Butir kedua mengenai jadwal."],
                "closing_request": "Mohon perkenan arahan lebih lanjut.",
                "closing": "Demikian disampaikan.",
            },
        },
        draft_dir=tmp_path,
    )
    assert created["draft_id"] == "nd-test-001"
    assert created["valid"] is True
    assert "<script>" not in created["html_preview"]
    assert "&lt;script&gt;" in created["html_preview"]
    assert "cdn.jsdelivr.net" not in created["html_preview"]
    assert "unpkg.com" not in created["html_preview"]

    patched = draft_naskah_patch_sync(
        "nd-test-001",
        {
            "sifat": "Sangat Segera",
            "points_set": {1: "Butir kedua diperbarui tanpa menulis ulang butir pertama."},
        },
        draft_dir=tmp_path,
    )
    assert "metadata.sifat" in patched["changed_fields"]
    assert "sections.points[1]" in patched["changed_fields"]
    assert "Sangat Segera" in patched["html_preview"]
    assert "Butir pertama mengenai koordinasi daerah." in patched["html_preview"]
    assert "Butir kedua diperbarui" in patched["html_preview"]

    loaded = draft_naskah_get_sync("nd-test-001", draft_dir=tmp_path)
    assert loaded["state"]["metadata"]["sifat"] == "Sangat Segera"


@pytest.mark.asyncio
async def test_tool_finalize_calls_builder(tmp_path: pathlib.Path) -> None:
    draft_naskah_create_sync(
        {
            "draft_id": "nd-fin-001",
            "tier": 1,
            "metadata": {"hal": "Penyampaian Laporan"},
            "sections": {
                "opening": "Dalam rangka koordinasi, dilaporkan hal sebagai berikut:",
                "points": ["Pelaksanaan berjalan lancar."],
                "closing_request": "Mohon arahan lebih lanjut.",
                "closing": "Demikian kami laporkan.",
            },
        },
        draft_dir=tmp_path,
    )
    tool = DraftNaskahCanvasTool()
    out_docx = tmp_path / "out.docx"
    with (
        patch("servers.office.tools.naskah_draft_canvas._DRAFT_DIR", tmp_path),
        patch("servers.office.tools.naskah_draft_canvas.is_safe_path", return_value=True),
        patch(
            "servers.office.tools.naskah_draft_canvas._build_nota_dinas_sync",
            return_value={"docx_path": str(out_docx), "download_url": "https://example.local/out.docx"},
        ) as mock_build,
    ):
        res = await tool.execute(
            {
                "action": "finalize",
                "draft_id": "nd-fin-001",
                "output_path": str(out_docx),
                "export_pdf": True,
            }
        )
    assert res.success is True
    assert res.data["download_url"] == "https://example.local/out.docx"
    mock_build.assert_called_once()
