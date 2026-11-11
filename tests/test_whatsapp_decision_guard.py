"""
Unit tests untuk WhatsApp Decision Guard (JEV / SemIf HITL untuk Bot WhatsApp).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SATRIA_SRC = ROOT / "workspace" / "satria-bot" / "src"
CORE_UNIFIED = ROOT / "core" / "mcp-unified"

for p in (SATRIA_SRC, CORE_UNIFIED, ROOT):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from whatsapp_decision_guard import WhatsAppDecisionGuard  # noqa: E402


def test_decision_guard_direct_clear_task():
    """Tugas dengan konteks jelas dan confidence tinggi langsung dieksekusi tanpa prompt HITL."""
    guard = WhatsAppDecisionGuard()
    user_id = "628111222333@s.whatsapp.net"

    res = guard.verify_and_triage(user_id, "baca isi file README.md dan cetak")
    assert res.get("action") == "PROCEED_DIRECT"
    assert res.get("target_server") == "core"
    assert res.get("confidence", 0) > 50.0
    assert not guard.has_pending_choice(user_id)


def test_decision_guard_ambiguous_task_triggers_poll():
    """Tugas ambigu (low confidence) memicu HITL WhatsApp Poll dan menyimpan pending state."""
    guard = WhatsAppDecisionGuard()
    user_id = "628999888777@s.whatsapp.net"

    res = guard.verify_and_triage(user_id, "tolong rapikan data dokumen")
    assert res.get("action") == "PROMPT_HITL"
    assert "poll" in res
    assert res["poll"]["selectable_count"] == 1
    assert len(res["poll"]["values"]) >= 2
    assert "formatted_text" in res
    assert guard.has_pending_choice(user_id)


def test_decision_guard_resolve_user_choice():
    """Pengguna memilih opsi '1' berhasil mengonfirmasi konteks target domain."""
    guard = WhatsAppDecisionGuard()
    user_id = "628999888777@s.whatsapp.net"

    # 1. Picu pending choice
    triage_res = guard.verify_and_triage(user_id, "tolong rapikan data dokumen")
    assert triage_res.get("action") == "PROMPT_HITL"

    # 2. Pengguna membalas "1"
    resolve_res = guard.verify_and_triage(user_id, "1")
    assert resolve_res.get("action") == "CONFIRMED"
    assert resolve_res.get("resolved") is True
    assert "target_server" in resolve_res
    assert resolve_res.get("original_task") == "tolong rapikan data dokumen"
    # Pastikan pending state sudah dihapus setelah di-resolve
    assert not guard.has_pending_choice(user_id)


def test_decision_guard_cancel_choice():
    """Pengguna memilih opsi '0' atau 'batal' membatalkan pending dialog."""
    guard = WhatsAppDecisionGuard()
    user_id = "628555444333@s.whatsapp.net"

    guard.verify_and_triage(user_id, "tolong rapikan data dokumen")
    assert guard.has_pending_choice(user_id)

    cancel_res = guard.verify_and_triage(user_id, "0")
    assert cancel_res.get("action") == "CANCELLED"
    assert not guard.has_pending_choice(user_id)


def test_decision_guard_critical_risk_task():
    """Tugas destruktif memicu PROMPT_HITL dengan risk_level critical."""
    guard = WhatsAppDecisionGuard()
    user_id = "628777666555@s.whatsapp.net"

    res = guard.verify_and_triage(user_id, "DROP TABLE arsip CASCADE segera")
    assert res.get("action") == "PROMPT_HITL"
    assert res.get("risk_level") == "critical"
    assert guard.has_pending_choice(user_id)


def test_decision_guard_document_triage_flow(tmp_path):
    """Pengguna melampirkan berkas tanpa teks memicu polling opsi dokumen dan dapat diselesaikan."""
    guard = WhatsAppDecisionGuard()
    user_id = "628123456789@s.whatsapp.net"

    # Buat file dummy
    doc_file = tmp_path / "Draft_Permendagri.pdf"
    doc_file.write_text("dummy content dokumen resmi")

    # 1. Kirim file tanpa caption/teks
    res = guard.verify_and_triage(
        user_id=user_id,
        message="",
        media_path=str(doc_file),
        file_name="Draft_Permendagri.pdf",
    )

    assert res.get("action") == "PROMPT_HITL"
    assert res.get("is_document_triage") is True
    assert "poll" in res
    assert len(res["poll"]["values"]) == 5
    assert "Draft_Permendagri.pdf" in res["poll"]["name"]
    assert "formatted_text" in res
    assert guard.has_pending_choice(user_id)

    # 2. Pengguna membalas "1" (Ringkasan Eksekutif)
    choice_res = guard.verify_and_triage(user_id=user_id, message="1")
    assert choice_res.get("action") == "CONFIRMED"
    assert choice_res.get("resolved") is True
    assert choice_res.get("is_document_triage") is True
    assert choice_res.get("media_path") == str(doc_file)
    assert choice_res.get("file_name") == "Draft_Permendagri.pdf"
    assert "ringkasan eksekutif" in choice_res.get("action_prompt", "").lower()
    assert not guard.has_pending_choice(user_id)


def test_decision_guard_document_triage_keyword_and_cancel(tmp_path):
    """Pengguna dapat memilih lewat kata kunci 'telaah' atau membatalkan dengan 'batal'."""
    guard = WhatsAppDecisionGuard()
    user_id = "628987654321@s.whatsapp.net"

    doc_file = tmp_path / "Surat_Edaran.docx"
    doc_file.write_text("dummy docx")

    # Picu triage dokumen
    guard.verify_and_triage(
        user_id=user_id,
        message="",
        media_path=str(doc_file),
        file_name="Surat_Edaran.docx",
    )
    assert guard.has_pending_choice(user_id)

    # Pilih dengan kata kunci "telaah"
    choice_res = guard.verify_and_triage(user_id=user_id, message="Tolong telaah yuridis")
    assert choice_res.get("action") == "CONFIRMED"
    assert "telaah" in choice_res.get("action_prompt", "").lower()
    assert not guard.has_pending_choice(user_id)

    # Uji pembatalan
    guard.verify_and_triage(
        user_id=user_id,
        message="",
        media_path=str(doc_file),
        file_name="Surat_Edaran.docx",
    )
    assert guard.has_pending_choice(user_id)
    cancel_res = guard.verify_and_triage(user_id=user_id, message="batal")
    assert cancel_res.get("action") == "CANCELLED"
    assert cancel_res.get("is_document_triage") is True
    assert not guard.has_pending_choice(user_id)

