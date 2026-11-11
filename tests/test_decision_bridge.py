"""
Unit tests for Decision Bridge (JEV / SemIf) integration in MCP Unified Hub.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE_UNIFIED = ROOT / "core" / "mcp-unified"

if str(CORE_UNIFIED) not in sys.path:
    sys.path.insert(0, str(CORE_UNIFIED))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.base import function_tools  # noqa: E402
from tools.decision_bridge import decision_hitl_choice, decision_status, decision_triage  # noqa: E402


def test_decision_tools_registered_in_function_tools():
    """Memastikan decision_triage, decision_status, dan decision_hitl_choice terdaftar."""
    assert "decision_triage" in function_tools
    assert "decision_status" in function_tools
    assert "decision_hitl_choice" in function_tools


def test_decision_status_metadata():
    """Memastikan decision_status mengembalikan metadata model ML yang valid."""
    status = decision_status()
    assert status.get("success") is True
    assert status.get("ml_available") is True
    assert status.get("model_name") == "tfidf-logreg-intent-router"
    assert status.get("model_version") == "1.0.0"
    assert "cv_accuracy" in status.get("evaluation", {})


def test_decision_triage_empty_task():
    """Memastikan task kosong ditolak dengan aman."""
    res = decision_triage("")
    assert res.get("success") is False
    assert "empty" in res.get("error", "").lower()


def test_decision_triage_routing_and_risk():
    """Memastikan routing ML dan analisis risiko deterministik berfungsi."""
    # Test intent memory
    res_mem = decision_triage("simpan catatan preferensi ini ke memori jangka panjang")
    assert res_mem.get("success") is True
    assert res_mem.get("routing", {}).get("target_server") == "memory"
    assert res_mem.get("risk_level") == "low"

    # Test destructive query
    res_drop = decision_triage("DROP TABLE users CASCADE segera")
    assert res_drop.get("success") is True
    assert res_drop.get("risk_level") == "critical"
    assert res_drop.get("requires_human_review") is True


def test_decision_hitl_choice_formatting():
    """Memastikan decision_hitl_choice menghasilkan pertanyaan dan opsi berganda yang valid."""
    # Skenario query ambigu / multi-domain
    choice_res = decision_hitl_choice("rapikan dan kelola data arsip ini")
    assert choice_res.get("success") is True
    assert "question" in choice_res
    assert isinstance(choice_res.get("options"), list)
    assert len(choice_res.get("options")) >= 2
    # Opsi pertama wajib diawali (Recommended)
    assert choice_res["options"][0].startswith("(Recommended)")
    # Opsi terakhir berupa opsi manual
    assert "manual" in choice_res["options"][-1].lower()
    # Matrix terstruktur untuk UI/Dashboard
    matrix = choice_res.get("decision_matrix", [])
    assert len(matrix) >= 1
    assert "choice_id" in matrix[0]
    assert "server" in matrix[0]
    assert matrix[0]["is_recommended"] is True


def test_decision_hitl_choice_critical_risk():
    """Memastikan skenario risiko kritis memicu pertanyaan konfirmasi bahaya."""
    choice_crit = decision_hitl_choice("TRUNCATE TABLE transaksi_keuangan CASCADE")
    assert choice_crit.get("success") is True
    assert choice_crit.get("hitl_required") is True
    assert choice_crit.get("risk_level") == "critical"
    assert "KRITIS" in choice_crit.get("question", "")
