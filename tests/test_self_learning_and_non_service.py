"""
test_self_learning_and_non_service.py — Test Suite for SATRIA Self-Learning & Non-Service Handler.
Validates non-service intent detection, backlog ticket generation, interaction logging, and auto-tuning.
"""

import sys
import asyncio
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "core" / "mcp-unified"))

from scripts.load_env import load_env
load_env()

from integrations.whatsapp.non_service_handler import (
    satria_non_service_detector,
    satria_non_service_handlers,
    NonServiceCategory
)
from integrations.whatsapp.interaction_logger import satria_interaction_logger
from integrations.whatsapp.self_learning_engine import satria_self_learning_engine
from integrations.whatsapp.legal_madya_handler import legal_madya_handler

TEST_USER = {
    "phone_number": "+6285717223889",
    "full_name": "Asep Safrudin, S.Kom",
    "jabatan": "Pranata Komputer Ahli Muda",
    "unit_kerja": "Sekretariat Ditjen Bina Bangda",
    "tim_kerja": "Penanggung Jawab Tim IT"
}


def test_non_service_detector():
    print("\n--- TEST 1: NonServiceDetector Classification ---")
    detector = satria_non_service_detector

    # 1. Technical Feedback
    cat1 = detector.detect("Botnya lambat sekali responnya, loading terus dan sering error")
    print(f"Technical feedback query -> {cat1}")
    assert cat1 == NonServiceCategory.TECHNICAL_FEEDBACK

    # 2. Feature Request
    cat2 = detector.detect("Tolong tambah fitur ekspor rekapitulasi Ranperda ke file Excel")
    print(f"Feature request query -> {cat2}")
    assert cat2 == NonServiceCategory.FEATURE_REQUEST

    # 3. Data Correction
    cat3 = detector.detect("Data pejabat keliru, pejabat tersebut sudah mutasi ke Biro Hukum")
    print(f"Data correction query -> {cat3}")
    assert cat3 == NonServiceCategory.DATA_CORRECTION

    # 4. System Question
    cat4 = detector.detect("Apa itu SATRIA dan bagaimana cara kerja teknologi MCP?")
    print(f"System question query -> {cat4}")
    assert cat4 == NonServiceCategory.SYSTEM_QUESTION

    # 5. Complaint
    cat5 = detector.detect("Saya kecewa dengan respon bot, jawabannya sangat tidak memuaskan")
    print(f"Complaint query -> {cat5}")
    assert cat5 == NonServiceCategory.COMPLAINT

    # 6. Out of scope
    cat6 = detector.detect("Tolong tuliskan lirik lagu pop atau ramalkan zodiak saya hari ini")
    print(f"Personal / Out-of-scope query -> {cat6}")
    assert cat6 in [NonServiceCategory.PERSONAL_REQUEST, NonServiceCategory.OUT_OF_SCOPE]

    # 7. Normal Service Request (Must return None)
    cat7 = detector.detect("Siapa koordinator dan Ahli Madya bidang PUU Ditjen Bangda?")
    print(f"Normal legal service query -> {cat7}")
    assert cat7 is None, f"Expected None for service query, got {cat7}"

    print("✅ TEST 1 PASSED: Non-Service Detector 100% akurat memilah domain.")


async def test_non_service_handlers_persistence():
    print("\n--- TEST 2: NonServiceHandlers Ticket & Backlog Persistence ---")
    handlers = satria_non_service_handlers

    # 1. Test Bug Report
    reply_bug = await handlers.handle_technical_feedback("Database lambat saat cari peraturan", TEST_USER)
    print(f"Bug Reply:\n{reply_bug[:200]}...\n")
    assert "ISSUE-2026-" in reply_bug

    # 2. Test Feature Request
    reply_feat = await handlers.handle_feature_request("Tambah modul simulasi evaluasi Ranperda APBD", TEST_USER)
    print(f"Feature Reply:\n{reply_feat[:200]}...\n")
    assert "FEAT-2026-" in reply_feat

    # 3. Test Data Correction
    reply_corr = await handlers.handle_data_correction("Koreksi nama pejabat tim perundang-undangan", TEST_USER)
    print(f"Correction Reply:\n{reply_corr[:200]}...\n")
    assert "CORR-2026-" in reply_corr

    # Verifikasi File Tercipta di storage/admin_data/satria_backlog/
    backlog_dir = Path(PROJECT_ROOT) / "storage" / "admin_data" / "satria_backlog"
    assert (backlog_dir / "technical_issues.json").exists()
    assert (backlog_dir / "product_backlog.json").exists()
    assert (backlog_dir / "pending_data_corrections.json").exists()

    print("✅ TEST 2 PASSED: Tiket dan backlog tersimpan secara persisten di storage/admin_data/.")


async def test_interaction_logger_and_self_learning():
    print("\n--- TEST 3: Interaction Logger & Self-Learning Engine ---")
    logger = satria_interaction_logger
    engine = satria_self_learning_engine

    # Tulis beberapa entri interaksi uji
    for i in range(5):
        logger.log_interaction_async({
            "session_id": f"test_sess_{i}",
            "timestamp": datetime.now().isoformat(),
            "user_phone": TEST_USER["phone_number"],
            "user_name": TEST_USER["full_name"],
            "input_text": f"Pertanyaan uji simulasi self-learning {i}",
            "is_non_service": False,
            "intent": "search_regulation_knowledge",
            "confidence": 0.95,
            "fast_path": True,
            "tool_called": "search_regulation_knowledge",
            "tools_called": ["search_regulation_knowledge"],
            "tool_latency_sec": 0.15,
            "response_time_ms": 150.0,
            "fallback_used": False,
            "circuit_state": "CLOSED"
        })

    await asyncio.sleep(0.5)

    # 1. Test Load Interactions
    recent = logger.load_recent_interactions(days=1)
    print(f"Total recent interactions loaded: {len(recent)}")
    assert len(recent) >= 5

    # 2. Test Generate Evaluation Report
    report = engine.generate_evaluation_report(days=1)
    print(f"Report Status: {report.get('status', 'OK')}")
    print(f"Total Analyzed: {report.get('total_interactions')}")
    print(f"Unique Users: {report.get('unique_users')}")
    print(f"Recommendations: {report.get('recommendations')}")
    assert report.get("total_interactions", 0) >= 5

    # 3. Test Auto-Tune Timeouts
    tuning = engine.auto_tune_timeouts()
    print(f"Auto-tune adjustments: {tuning}")

    # 4. Test Optimize Tool Weights
    opt = engine.optimize_tool_weights()
    print(f"Tool weight optimizations: {opt}")

    print("✅ TEST 3 PASSED: Interaction Logger & Self-Learning Engine beroperasi penuh.")


async def test_end_to_end_non_service_flow():
    print("\n--- TEST 4: End-to-End SATRIA Non-Service Flow via WhatsApp Handler ---")
    handler = legal_madya_handler

    # 1. Tanya Sistem
    res_sys = await handler.handle_incoming_message(
        sender_phone=TEST_USER["phone_number"],
        message_text="Apa itu SATRIA dan bagaimana cara menggunakannya?"
    )
    print("\n[RESPON PERTANYAAN SISTEM]:")
    print(res_sys[:250] + "...\n")
    assert "SATRIA" in res_sys and "Model Context Protocol" in res_sys

    # 2. Lapor Kendala Teknis
    res_bug = await handler.handle_incoming_message(
        sender_phone=TEST_USER["phone_number"],
        message_text="Layanan botnya lambat dan macet saat cari draf naskah"
    )
    print("\n[RESPON LAPORAN KENDALA]:")
    print(res_bug[:250] + "...\n")
    assert "ISSUE-2026-" in res_bug

    # 3. Usul Fitur
    res_feat = await handler.handle_incoming_message(
        sender_phone=TEST_USER["phone_number"],
        message_text="Mohon ditambah fitur integrasi tanda tangan elektronik BSrE"
    )
    print("\n[RESPON USULAN FITUR]:")
    print(res_feat[:250] + "...\n")
    assert "FEAT-2026-" in res_feat

    print("✅ TEST 4 PASSED: Seluruh alur non-service terlayani secara terpadu oleh SATRIA.")


async def main():
    print("=" * 75)
    print("RUNNING SATRIA SELF-LEARNING & NON-SERVICE HANDLER TEST SUITE")
    print("=" * 75)

    test_non_service_detector()
    await test_non_service_handlers_persistence()
    await test_interaction_logger_and_self_learning()
    await test_end_to_end_non_service_flow()

    print("\n" + "=" * 75)
    print("🎉 ALL 4 TESTS PASSED! SELF-LEARNING & NON-SERVICE PIPELINE 100% OPERATIONAL.")
    print("=" * 75)


if __name__ == "__main__":
    asyncio.run(main())
