"""test_satria_docx_autodraft.py — TASK-161.

Unit test & E2E verification untuk Auto-Draft Naskah Dinas / Telaah (.docx)
dan ekstraksi lampiran otomatis pada pipeline webhook WhatsApp.
"""

import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CORE_ROOT = REPO_ROOT / "core" / "mcp-unified"
ORCH_ROOT = REPO_ROOT / "services" / "ai-orchestrator"
for _p in (str(REPO_ROOT), str(CORE_ROOT), str(ORCH_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from integrations.whatsapp.naskah_dinas_generator import satria_naskah_generator  # noqa: E402
from integrations.whatsapp.legal_madya_handler import _execute_generate_nota_dinas  # noqa: E402
from main import _extract_generated_document_attachment  # noqa: E402


def test_generate_nota_dinas_creates_docx_file():
    draft_text = _execute_generate_nota_dinas(
        hal="Rapat Koordinasi Harmonisasi SPM Urusan Kesehatan",
        poin_pembahasan="1. Evaluasi capaian SPM Kesehatan.\n2. Sinkronisasi RKPD 2026.",
        jenis="nd_laporan",
    )
    assert ".docx" in draft_text
    cleaned, doc_path, doc_name, doc_mime = _extract_generated_document_attachment(draft_text)
    assert doc_path is not None and os.path.isfile(doc_path)
    assert doc_name.endswith(".docx")
    assert doc_mime == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    assert "📎 Lampiran Berkas:" in cleaned
    assert doc_path not in cleaned


def test_generate_telaah_docx_from_markdown():
    md_body = (
        "# PENDAPAT HUKUM (LEGAL OPINION)\n\n"
        "*I. ISU HUKUM*\n"
        "Kewenangan diskresi Kepala Daerah menurut UU No. 30 Tahun 2014.\n\n"
        "*II. ANALISIS*\n"
        "Berdasarkan Pasal 24 UU 30/2014, pejabat pemerintahan wajib memenuhi syarat tujuan dan AUPB."
    )
    out_path = satria_naskah_generator.generate_telaah_docx_from_markdown(
        title="Pendapat Hukum Diskresi Kepala Daerah",
        markdown_body=md_body,
        prefix="Test_LO_IRAC",
    )
    assert os.path.isfile(out_path)
    assert out_path.endswith(".docx")

    sample_reply = f"{md_body}\n\n📁 *Berkas Word (.docx) Resmi Berhasil Digenerasi:*\nPath: `{out_path}`"
    cleaned, doc_path, doc_name, doc_mime = _extract_generated_document_attachment(sample_reply)
    assert doc_path == out_path
    assert doc_name == os.path.basename(out_path)
    assert doc_mime == "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    assert "📎 Lampiran Berkas:" in cleaned

