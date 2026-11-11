"""test_satria_feedback_loop.py — TASK-162.

Unit test & verifikasi integrasi untuk Mekanisme Feedback Loop (👍 / 👎)
dan analitik kualitas pada SelfLearningEngine.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CORE_ROOT = REPO_ROOT / "core" / "mcp-unified"
for _p in (str(REPO_ROOT), str(CORE_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from integrations.whatsapp.legal_madya_handler import (  # noqa: E402
    detect_feedback_reaction,
    handle_user_feedback_reaction,
)
from integrations.whatsapp.self_learning_engine import SelfLearningEngine  # noqa: E402


def test_detect_feedback_reaction_positive_and_negative():
    assert detect_feedback_reaction("👍") == {"rating": "positive", "note": ""}
    assert detect_feedback_reaction("👍🏻") == {"rating": "positive", "note": ""}
    assert detect_feedback_reaction("sangat membantu") == {"rating": "positive", "note": ""}

    neg = detect_feedback_reaction("👎 pasal yang dikutip kurang tepat")
    assert neg is not None
    assert neg["rating"] == "negative"
    assert "pasal yang dikutip kurang tepat" in neg["note"]

    # Pertanyaan reguler tidak boleh terdeteksi sebagai feedback
    assert detect_feedback_reaction("tolong jelaskan pembagian urusan konkuren UU 23/2014") is None


def test_handle_user_feedback_reaction_correlates_previous_turn():
    user = {"full_name": "Asep Safrudin, S.Kom", "role": "SUPER_ADMIN"}
    history = [
        {"role": "user", "content": "cek Permendagri Nomor 10 Tahun 2021 tentang SPM"},
        {"role": "assistant", "content": "Berikut hasil telaah SPM...", "intent": "search_regulation_knowledge"},
    ]
    reply_pos = handle_user_feedback_reaction("👍", user, "+6285717223889", history=history)
    assert reply_pos is not None
    assert "Terima kasih atas apresiasinya" in reply_pos

    reply_neg = handle_user_feedback_reaction("👎 nomor tahunnya kurang lengkap", user, "+6285717223889", history=history)
    assert reply_neg is not None
    assert "Terima kasih atas masukannya" in reply_neg
    assert "nomor tahunnya kurang lengkap" in reply_neg


def test_self_learning_engine_includes_feedback_and_cache_metrics():
    sle = SelfLearningEngine()
    rep = sle.generate_evaluation_report(days=7)
    assert "feedback_metrics" in rep
    assert "cache_hit_rate" in rep
    assert "citation_compliance_rate" in rep
    assert rep["feedback_metrics"]["total"] >= 1

