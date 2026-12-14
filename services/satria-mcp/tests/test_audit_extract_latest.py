"""Unit test untuk resolusi 'latest' per-user dan ekstraksi Tier-0 pada menu Audit & Ekstraksi."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import fitz
import pytest

_SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from config import SatriaMcpSettings  # noqa: E402
from document_formatter import (  # noqa: E402
    classify_document_archetype,
    format_structured_document_markdown,
)
from rbac import RoleTier, UserContext  # noqa: E402
from server import create_app  # noqa: E402
from upstream_bridge import UpstreamBridge, resolve_safe_upload_path  # noqa: E402
from vision_reconstructor import is_weak_ocr, prepare_image_bytes  # noqa: E402

PRO_EMAIL = "pro@satria.test"


def _pro_store():
    """Entitlement PRO untuk email uji (kontrak S1-10)."""
    from entitlement_store import InMemoryEntitlementStore, UserEntitlement

    return InMemoryEntitlementStore(
        {
            PRO_EMAIL: UserEntitlement(
                email=PRO_EMAIL,
                active_tier=RoleTier.PRO,
                ocr_pages_remaining=1000,
                heavy_ops_remaining=1000,
            )
        }
    )


def test_resolve_latest_upload_isolated_per_user(tmp_path: Path) -> None:
    u1_dir = tmp_path / "storage" / "librechat" / "uploads" / "user-a"
    u2_dir = tmp_path / "storage" / "librechat" / "uploads" / "user-b"
    u1_dir.mkdir(parents=True)
    u2_dir.mkdir(parents=True)

    f1_old = u1_dir / "lama.pdf"
    f1_new = u1_dir / "baru.pdf"
    f2_other = u2_dir / "milik_b.pdf"

    f1_old.write_bytes(b"%PDF-1.4 old")
    f1_new.write_bytes(b"%PDF-1.4 new")
    f2_other.write_bytes(b"%PDF-1.4 other")

    os.utime(f1_old, (1000, 1000))
    os.utime(f1_new, (2000, 2000))
    os.utime(f2_other, (3000, 3000))

    resolved = resolve_safe_upload_path("latest", tmp_path, user_id="user-a")
    assert resolved == f1_new.resolve()


@pytest.mark.asyncio
async def test_ekstrak_dokumen_sync_tier0_pdf_latest(tmp_path: Path) -> None:
    user_dir = tmp_path / "storage" / "librechat" / "uploads" / "u-audit"
    user_dir.mkdir(parents=True)
    pdf_path = user_dir / "sample_audit.pdf"

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "KEPUTUSAN SEKRETARIS DIREKTORAT JENDERAL BINA PEMBANGUNAN DAERAH\n"
        "Nomor: 100.4.3/123/Bangda\n"
        "Menimbang bahwa dalam rangka pelaksanaan evaluasi rancangan peraturan daerah "
        "tentang pajak daerah dan retribusi daerah perlu dibentuk tim kerja terpadu "
        "untuk memastikan keselarasan norma kewenangan pemerintahan daerah.",
    )
    doc.save(str(pdf_path))
    doc.close()

    cfg = SatriaMcpSettings(
        host="127.0.0.1",
        port=8107,
        deployment_mode="retail",
        free_token="tok-free-test",
        pro_token="tok-pro-test",
        instansi_token="tok-instansi-test",
        pg_dsn="",
        redis_url="",
        mcp_unified_url="http://127.0.0.1:8000",
        jev_url="http://127.0.0.1:8009",
        maf_url="http://127.0.0.1:8010",
        vane_searxng_url="http://127.0.0.1:8091",
        doctr_ocr_url="http://127.0.0.1:8090",
    )
    bridge = UpstreamBridge(cfg, repo_root=tmp_path)
    app = create_app(cfg, upstream_bridge=bridge, entitlement_store=_pro_store())
    dispatcher = app.state.dispatcher

    ctx = UserContext(user_id="u-audit", tier=RoleTier.PRO, email=PRO_EMAIL)
    res = await dispatcher.execute_tool(ctx, "ekstrak_dokumen", {"file_path": "latest"})

    payload = res["result"]
    assert payload["ok"] is True
    assert payload["method"] == "pymupdf_tier0_structured"
    assert payload["file_name"] == "sample_audit.pdf"
    assert payload["total_pages"] == 1
    assert "KEPUTUSAN SEKRETARIS" in payload["verbatim_text"]
    assert "KEPUTUSAN SEKRETARIS" in payload["canvas_artifact_markdown"]
    assert payload["subtype"] in {"PERATURAN_PERUNDANG_UNDANGAN", "SURAT_KEPUTUSAN", "SURAT_DINAS"}
    assert payload["grounding_summary"]["source_type"] == "digital_native"
    assert payload["grounding_summary"]["pages_covered"] == [1]


def test_document_formatter_statutory_and_correspondence(tmp_path: Path) -> None:
    uu_pages = [
        "UNDANG-UNDANG REPUBLIK INDONESIA\n"
        "Menimbang :\n"
        "a. bahwa penyelenggaraan pemerintahan daerah...\n"
        "BAB I\n"
        "KETENTUAN UMUM\n"
        "Pasal 1\n"
        "(1) Pemerintahan Daerah adalah penyelenggaraan urusan pemerintahan.\n"
        "LAMPIRAN\n"
    ]
    cls_uu = classify_document_archetype(tmp_path / "uu23.pdf", uu_pages, repo_root=Path("/home/aseps/MCP"))
    md_uu = format_structured_document_markdown(
        file_name="uu23.pdf",
        classification=cls_uu,
        page_texts=uu_pages,
        tables=[{"page": 1, "rows": [["Urusan", "Pusat"], ["Pendidikan", "NSPK"]]}],
        total_pages=1,
        method="pymupdf_tier0_structured",
    )
    assert "## BAB I — KETENTUAN UMUM" in md_uu
    assert "### Pasal 1" in md_uu
    assert "**(1)** Pemerintahan Daerah" in md_uu
    assert "| Urusan | Pusat |" in md_uu

    st_pages = [
        "SURAT TUGAS\n"
        "Nomor: 094/123/Bangda\n"
        "Dasar:\n"
        "Undangan Rapat Koordinasi\n"
        "Kepada:\n"
        "1. Budi Santoso\n"
        "Untuk:\n"
        "Menghadiri rapat.\n"
        "Tembusan:\n"
        "Yth. Sesditjen Bina Bangda"
    ]
    cls_st = classify_document_archetype(tmp_path / "surat_tugas.pdf", st_pages, repo_root=Path("/home/aseps/MCP"))
    md_st = format_structured_document_markdown(
        file_name="surat_tugas.pdf",
        classification=cls_st,
        page_texts=st_pages,
        tables=[],
        total_pages=1,
        method="pymupdf_tier0_structured",
    )
    assert cls_st["subtype"] == "SURAT_TUGAS"
    assert "| **Nomor** | 094/123/Bangda |" in md_st
    assert "### Dasar" in md_st
    assert "### Tembusan" in md_st


def test_is_weak_ocr_and_image_downscale(tmp_path: Path) -> None:
    from PIL import Image

    assert is_weak_ocr("") is True
    assert is_weak_ocr("A\nB\nC\nD\nE") is True
    prose = "Ini adalah paragraf lengkap peraturan daerah yang terdiri dari banyak kata " * 6
    assert is_weak_ocr(prose) is False

    img_path = tmp_path / "big_slide.png"
    Image.new("RGB", (2400, 1600), color=(240, 240, 240)).save(img_path)
    out_bytes = prepare_image_bytes(img_path, max_side=1200)
    import io

    with Image.open(io.BytesIO(out_bytes)) as resized:
        assert max(resized.size) == 1200


@pytest.mark.asyncio
async def test_ekstrak_dokumen_image_and_weak_ocr_vlm_reconstruction(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from PIL import Image

    import upstream_bridge as ub

    user_dir = tmp_path / "storage" / "librechat" / "uploads" / "u-vis"
    user_dir.mkdir(parents=True)
    img_path = user_dir / "diagram_alur.png"
    Image.new("RGB", (800, 600), color=(255, 255, 255)).save(img_path)

    async def fake_vlm(*args, **kwargs):
        return {
            "ok": True,
            "provider": "gemini_vision",
            "model": "gemini-2.5-flash",
            "markdown": "```mermaid\nflowchart TD\n  A[\"Mulai\"] --> B[\"Selesai\"]\n```",
        }

    monkeypatch.setattr(ub, "reconstruct_image_with_vlm", fake_vlm)

    cfg = SatriaMcpSettings(
        host="127.0.0.1",
        port=8107,
        deployment_mode="retail",
        free_token="tok-free-test",
        pro_token="tok-pro-test",
        instansi_token="tok-instansi-test",
        pg_dsn="",
        redis_url="",
        mcp_unified_url="http://127.0.0.1:8000",
        jev_url="http://127.0.0.1:8009",
        maf_url="http://127.0.0.1:8010",
        vane_searxng_url="http://127.0.0.1:8091",
        doctr_ocr_url="http://127.0.0.1:8090",
    )
    bridge = UpstreamBridge(cfg, repo_root=tmp_path)
    app = create_app(cfg, upstream_bridge=bridge, entitlement_store=_pro_store())
    dispatcher = app.state.dispatcher

    ctx = UserContext(user_id="u-vis", tier=RoleTier.PRO, email=PRO_EMAIL)
    res = await dispatcher.execute_tool(
        ctx,
        "ekstrak_dokumen",
        {"file_path": "latest", "mode": "diagram"},
    )
    payload = res["result"]
    assert payload["ok"] is True
    assert payload["method"] == "gemini_vision"
    assert "```mermaid" in payload["canvas_artifact_markdown"]
    assert payload["grounding_summary"]["source_type"] == "vlm_visual"
    assert payload["grounding_summary"]["visual_pages"] == [1]


@pytest.mark.asyncio
async def test_analisis_naskah_hukum_bphn_6d_and_verified_cache(tmp_path: Path, monkeypatch) -> None:
    user_dir = tmp_path / "storage" / "librechat" / "uploads" / "u-faisal"
    user_dir.mkdir(parents=True)
    verified_file = user_dir / "verified_latest.md"
    verified_file.write_text(
        "# DRAF RANCANGAN PERATURAN DAERAH\n\nPasal 1\nDaerah Kepulauan berhak atas alokasi DAU maritim.",
        encoding="utf-8",
    )

    cfg = SatriaMcpSettings(
        host="127.0.0.1",
        port=8107,
        deployment_mode="retail",
        free_token="tok-free-test",
        pro_token="tok-pro-test",
        instansi_token="tok-instansi-test",
        pg_dsn="",
        redis_url="",
        mcp_unified_url="http://127.0.0.1:8019",
        jev_url="http://127.0.0.1:8009",
        maf_url="http://127.0.0.1:8010",
        vane_searxng_url="http://127.0.0.1:8091",
        doctr_ocr_url="http://127.0.0.1:8090",
    )
    bridge = UpstreamBridge(cfg, repo_root=tmp_path)

    async def _mock_call_mcp(tool_name: str, arguments: dict, timeout_seconds: float = 30.0):
        if tool_name == "legal_evaluate_bphn_6d":
            return {
                "ok": True,
                "upstream_tool": tool_name,
                "output": f"# Evaluasi 6 Dimensi BPHN: {arguments.get('title')}\nRekomendasi: PERTAHANKAN\nTeks: {arguments.get('text')[:30]}",
            }
        return {"ok": False}

    monkeypatch.setattr(bridge, "call_mcp_unified", _mock_call_mcp)

    app = create_app(cfg, upstream_bridge=bridge, entitlement_store=_pro_store())
    dispatcher = app.state.dispatcher

    ctx = UserContext(user_id="u-faisal", tier=RoleTier.PRO, email=PRO_EMAIL)

    # 1. Panggil analisis_naskah_hukum dengan text="latest" dan track="bphn_6d"
    res = await dispatcher.execute_tool(
        ctx,
        "analisis_naskah_hukum",
        {"text": "latest", "track": "bphn_6d", "title": "Raperda Daerah Kepulauan"},
    )
    data = res["result"]
    assert data["track_selected"] == "bphn_6d"
    assert data["analysis"]["ok"] is True
    assert "Evaluasi 6 Dimensi BPHN" in data["analysis"]["output"]
    assert "Daerah Kepulauan" in data["analysis"]["output"]


