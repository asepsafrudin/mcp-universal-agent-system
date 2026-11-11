"""
services/ai-orchestrator/tests/test_api_endpoints.py
TASK-116 Epic 3 (116-M): Unit test untuk endpoint FastAPI /metrics dan /api/v1/memory/stats.
"""

import os
import sys
import unittest

_ORCHESTRATOR_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _ORCHESTRATOR_DIR in sys.path:
    sys.path.remove(_ORCHESTRATOR_DIR)
sys.path.insert(0, _ORCHESTRATOR_DIR)

for k in list(sys.modules.keys()):
    if k == "memory" or k.startswith("memory."):
        del sys.modules[k]

from fastapi.testclient import TestClient
from main import app


class TestApiEndpoints(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_metrics_endpoint_includes_memforge(self):
        resp = self.client.get("/metrics")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("memforge_memory_operations_total", resp.text)
        self.assertIn("memforge_operation_last_duration_seconds", resp.text)

    def test_memory_stats_endpoint(self):
        resp = self.client.get("/api/v1/memory/stats")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data.get("status"), "healthy")
        self.assertIsInstance(data.get("registered_agents"), list)
        self.assertGreaterEqual(len(data["registered_agents"]), 10)
        self.assertIn("pencari", data["registered_agents"])
        self.assertIn("verifikator", data["registered_agents"])
        self.assertIn("penyusun", data["registered_agents"])
        self.assertIn("koordinator", data["registered_agents"])


if __name__ == "__main__":
    unittest.main()
