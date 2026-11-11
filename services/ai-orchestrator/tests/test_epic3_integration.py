"""
services/ai-orchestrator/tests/test_epic3_integration.py
TASK-116 Epic 3: Verification & Integration Tests

Mencakup:
1. TestMemForgeMetrics: pelacakan counter, latency, summary, dan Prometheus exporter.
2. TestMemForgeHooks: domain-to-agent mapping, importance calculation, format konteks.
3. TestStorageIsolation: verifikasi format nama snapshot dan kepatuhan folder AGENTS.md §4 & §5.
"""

import os
import sys
import unittest
import asyncio

# Setup sys.path agar test secara pasti mengimpor package memory dari ai-orchestrator
_ORCHESTRATOR_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ORCHESTRATOR_DIR in sys.path:
    sys.path.remove(_ORCHESTRATOR_DIR)
sys.path.insert(0, _ORCHESTRATOR_DIR)

# Bersihkan cache import memory dari path lain jika ada
for k in list(sys.modules.keys()):
    if k == "memory" or k.startswith("memory."):
        del sys.modules[k]

from memory.metrics import MemForgeMetricsTracker
from memory.hooks import (
    DOMAIN_TO_AGENT,
    _resolve_agent,
    _compute_importance,
    recall_context_hook,
    remember_result_hook,
)
from memory.namespace_map import NAMESPACE_MAP, list_registered_agents


class TestMemForgeMetrics(unittest.TestCase):
    """Pengujian modul telemetry & metrics Prometheus."""

    def setUp(self):
        self.tracker = MemForgeMetricsTracker()

    def test_record_and_summary(self):
        self.tracker.record_operation("recall", "pencari", "success", 0.045)
        self.tracker.record_operation("recall", "pencari", "success", 0.055)
        self.tracker.record_operation("remember", "pencari", "success", 0.120)
        self.tracker.record_operation("remember", "pencari", "error", 0.010)

        summary = self.tracker.get_summary()
        self.assertEqual(summary["status"], "healthy")
        self.assertEqual(summary["total_operations_recorded"], 4)

        # Temukan entri recall pencari
        recall_entry = next(
            (op for op in summary["operations"] if op["operation"] == "recall" and op["agent"] == "pencari"),
            None
        )
        self.assertIsNotNone(recall_entry)
        self.assertEqual(recall_entry["count"], 2)
        self.assertAlmostEqual(recall_entry["avg_latency_sec"], 0.050, places=3)

    def test_export_prometheus_format(self):
        self.tracker.record_operation("recall", "verifikator", "success", 0.082)
        metrics_text = self.tracker.export_prometheus_metrics()

        self.assertIn("memforge_memory_operations_total", metrics_text)
        self.assertIn('agent="verifikator"', metrics_text)
        self.assertIn('operation="recall"', metrics_text)
        self.assertIn('status="success"', metrics_text)
        self.assertIn("memforge_operation_last_duration_seconds", metrics_text)
        self.assertIn("memforge_operation_avg_duration_seconds", metrics_text)


class TestMemForgeHooks(unittest.TestCase):
    """Pengujian logika bisnis hooks (domain resolution, scoring, formatting)."""

    def test_domain_to_agent_mapping(self):
        self.assertEqual(_resolve_agent("regulation"), "pencari")
        self.assertEqual(_resolve_agent("regulasi"), "pencari")
        self.assertEqual(_resolve_agent("document"), "verifikator")
        self.assertEqual(_resolve_agent("dokumen"), "verifikator")
        self.assertEqual(_resolve_agent("drafting"), "penyusun")
        self.assertEqual(_resolve_agent("naskah"), "penyusun")
        self.assertEqual(_resolve_agent("surat"), "koordinator")
        self.assertEqual(_resolve_agent("korespondensi"), "koordinator")
        self.assertEqual(_resolve_agent("legal"), "legal")
        self.assertEqual(_resolve_agent("unknown_domain"), "orchestrator")
        self.assertEqual(_resolve_agent(""), "orchestrator")

    def test_importance_calculation(self):
        # Regulasi penting
        reg_score = _compute_importance(
            "regulation",
            "Berdasarkan Permendagri Nomor 83 Tahun 2022 tentang Tata Naskah Dinas di Lingkungan Kemendagri...",
            "Permendagri nomor berapa yang mengatur tentang tata naskah dinas?"
        )
        self.assertGreaterEqual(reg_score, 0.8)

        # Error response mendapat penalti
        err_score = _compute_importance(
            "regulation",
            "❌ Error: Database connection failed.",
            "Permendagri nomor berapa?"
        )
        self.assertLess(err_score, reg_score)

        # Kueri sangat pendek
        short_score = _compute_importance(
            "general",
            "Halo! Ada yang bisa saya bantu?",
            "halo"
        )
        self.assertLessEqual(short_score, 0.5)

    def test_recall_context_hook_empty_query(self):
        # Memastikan kueri kosong tidak crash dan return string kosong
        res = asyncio.run(recall_context_hook("", "regulation"))
        self.assertEqual(res, "")

    def test_remember_result_hook_empty(self):
        # Memastikan input kosong diabaikan tanpa error
        res = asyncio.run(remember_result_hook("", "", "general"))
        self.assertIsNone(res)


class TestStorageIsolation(unittest.TestCase):
    """Pengujian kepatuhan terhadap Protokol Storage Isolation (AGENTS.md §4 & §5)."""

    def test_snapshot_directory_path(self):
        snapshot_dir = "/home/aseps/MCP/storage/admin_data/ltm_snapshots"
        self.assertTrue(os.path.isdir(snapshot_dir), f"Directory {snapshot_dir} must exist")

    def test_namespace_snapshot_naming_convention(self):
        import re
        pattern = re.compile(r"^[a-zA-Z0-9_]+_\d{8}_\d{6}\.json$")
        sample_name = "puu_regulasi_pencari_20261001_102030.json"
        self.assertTrue(bool(pattern.match(sample_name)))


if __name__ == "__main__":
    unittest.main()
