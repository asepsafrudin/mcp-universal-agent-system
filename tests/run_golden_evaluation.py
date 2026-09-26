"""
run_golden_evaluation.py — Golden Dataset Benchmark & Eval-Driven Runner for SATRIA.
Evaluates 50 canonical ground-truth test cases across intent classification, non-service detection,
tool selection precision/recall, and fast-path determination.
Saves comprehensive evaluation results into storage/reports/.
"""

import sys
import json
import time
import statistics
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "core" / "mcp-unified"))

from scripts.load_env import load_env
load_env()

from integrations.whatsapp.non_service_handler import (
    satria_non_service_detector,
    NonServiceCategory
)
from integrations.whatsapp.tool_selector import satria_tool_selector
from integrations.whatsapp.pii_sanitizer import satria_pii_sanitizer

DATASET_FILE = PROJECT_ROOT / "tests" / "data" / "golden_eval_dataset.json"
REPORTS_DIR = PROJECT_ROOT / "storage" / "reports"


def run_benchmark():
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    if not DATASET_FILE.exists():
        print(f"❌ Error: Dataset file not found at {DATASET_FILE}")
        sys.exit(1)

    with open(DATASET_FILE, "r", encoding="utf-8") as f:
        dataset: List[Dict[str, Any]] = json.load(f)

    total_cases = len(dataset)
    print(f"\n🚀 Memulai Evaluasi Golden Dataset SATRIA ({total_cases} Test Cases)...")
    print("=" * 80)

    # Metrics trackers
    correct_non_service = 0
    total_non_service_expected = 0

    correct_service = 0
    total_service_expected = 0

    correct_intent = 0
    correct_fast_path = 0

    tool_precisions = []
    tool_recalls = []

    processing_latencies_ms = []
    case_results = []

    start_eval_time = time.time()

    for idx, tc in enumerate(dataset, 1):
        tc_id = tc["id"]
        user_input = tc["input"]
        exp_non_service = tc["expected_non_service"]
        exp_intent = tc["expected_intent"]
        exp_tools = set(tc["expected_tools"])
        exp_fast_path = tc["expected_fast_path"]

        t0 = time.time()

        # Step 1: Evaluate Non-Service Detector
        detected_ns = satria_non_service_detector.detect(user_input)
        detected_ns_str = detected_ns.value if detected_ns else None

        # Step 2: Evaluate Intent & Tool Selector (if not non-service or testing intent)
        intent_res = satria_tool_selector.classifier.classify(user_input)
        selected_tool_objs = satria_tool_selector.select(user_input, model_size="7B")
        selected_tools = set(t.tool.name for t in selected_tool_objs)

        duration_ms = round((time.time() - t0) * 1000, 2)
        processing_latencies_ms.append(duration_ms)

        # Scoring Logic
        is_ns_expected = exp_non_service is not None
        ns_matched = False
        intent_matched = False
        fast_path_matched = False

        if is_ns_expected:
            total_non_service_expected += 1
            # Special case: personal_request can map to out_of_scope
            if detected_ns_str == exp_non_service or (
                exp_non_service == "personal_request" and detected_ns_str in ["personal_request", "out_of_scope"]
            ):
                correct_non_service += 1
                ns_matched = True
        else:
            total_service_expected += 1
            if detected_ns_str is None:
                correct_service += 1
                ns_matched = True

            # Check Intent
            if intent_res.intent.value == exp_intent:
                correct_intent += 1
                intent_matched = True

            # Check Fast-Path
            if intent_res.is_fast_path == exp_fast_path:
                correct_fast_path += 1
                fast_path_matched = True

            # Tool Precision & Recall
            if selected_tools:
                intersection = selected_tools.intersection(exp_tools)
                prec = len(intersection) / len(selected_tools)
                rec = len(intersection) / len(exp_tools) if exp_tools else 1.0
            else:
                prec = 1.0 if not exp_tools else 0.0
                rec = 1.0 if not exp_tools else 0.0

            tool_precisions.append(prec)
            tool_recalls.append(rec)

        case_results.append({
            "id": tc_id,
            "category": tc["category"],
            "input": satria_pii_sanitizer.mask_text(user_input),
            "expected_non_service": exp_non_service,
            "detected_non_service": detected_ns_str,
            "expected_intent": exp_intent,
            "detected_intent": intent_res.intent.value if not is_ns_expected else None,
            "expected_tools": list(exp_tools),
            "selected_tools": list(selected_tools),
            "expected_fast_path": exp_fast_path,
            "detected_fast_path": intent_res.is_fast_path,
            "latency_ms": duration_ms,
            "passed": ns_matched and (is_ns_expected or (intent_matched and fast_path_matched))
        })

    total_eval_duration = round(time.time() - start_eval_time, 2)

    # Compute Aggregate Stats
    ns_accuracy = round((correct_non_service / max(1, total_non_service_expected)) * 100, 2)
    service_gate_accuracy = round((correct_service / max(1, total_service_expected)) * 100, 2)
    intent_accuracy = round((correct_intent / max(1, total_service_expected)) * 100, 2)
    fast_path_accuracy = round((correct_fast_path / max(1, total_service_expected)) * 100, 2)

    avg_precision = round(statistics.mean(tool_precisions) * 100, 2) if tool_precisions else 100.0
    avg_recall = round(statistics.mean(tool_recalls) * 100, 2) if tool_recalls else 100.0
    avg_latency = round(statistics.mean(processing_latencies_ms), 2)
    p95_latency = round(statistics.quantiles(processing_latencies_ms, n=20)[18], 2) if len(processing_latencies_ms) >= 20 else max(processing_latencies_ms)

    passed_count = sum(1 for r in case_results if r["passed"])
    overall_pass_rate = round((passed_count / total_cases) * 100, 2)

    # Output Visual Scorecard
    print("\n" + "=" * 80)
    print("📊 HASIL EVALUASI GOLDEN DATASET BENCHMARK SATRIA")
    print("=" * 80)
    print(f"• Total Skenario Diuji           : {total_cases} Cases")
    print(f"• Overall Passed Test Cases     : {passed_count}/{total_cases} ({overall_pass_rate}%)")
    print(f"• Non-Service Detection Accuracy: {ns_accuracy}% ({correct_non_service}/{total_non_service_expected})")
    print(f"• Service Domain Gate Accuracy  : {service_gate_accuracy}% ({correct_service}/{total_service_expected})")
    print(f"• Domain Intent Accuracy        : {intent_accuracy}% ({correct_intent}/{total_service_expected})")
    print(f"• Fast-Path Detection Accuracy  : {fast_path_accuracy}% ({correct_fast_path}/{total_service_expected})")
    print(f"• Tool Selection Avg Precision  : {avg_precision}%")
    print(f"• Tool Selection Avg Recall     : {avg_recall}%")
    print(f"• Average Adapter Latency       : {avg_latency} ms")
    print(f"• Latensi P95 Adapter           : {p95_latency} ms")
    print(f"• Total Durasi Pengujian        : {total_eval_duration} detik")
    print("=" * 80)

    # Save Official Report
    report_data = {
        "timestamp": datetime.now().isoformat(),
        "total_test_cases": total_cases,
        "overall_pass_rate": overall_pass_rate,
        "metrics": {
            "non_service_detection_accuracy": ns_accuracy,
            "service_gate_accuracy": service_gate_accuracy,
            "intent_classification_accuracy": intent_accuracy,
            "fast_path_accuracy": fast_path_accuracy,
            "tool_selection_precision": avg_precision,
            "tool_selection_recall": avg_recall,
            "average_latency_ms": avg_latency,
            "p95_latency_ms": p95_latency,
            "total_eval_duration_seconds": total_eval_duration
        },
        "case_breakdown": case_results
    }

    report_file = REPORTS_DIR / f"golden_evaluation_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(report_file, "w", encoding="utf-8") as rf:
        json.dump(report_data, rf, indent=2, ensure_ascii=False)

    print(f"💾 Laporan evaluasi resmi tersimpan di: {report_file}")
    print("=" * 80)

    assert overall_pass_rate >= 80.0, f"Overall pass rate below threshold: {overall_pass_rate}%"
    return report_data


if __name__ == "__main__":
    run_benchmark()
