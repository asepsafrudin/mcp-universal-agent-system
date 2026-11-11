"""
tests/test_policy_inventory_aggregator.py — Unit tests for SATRIA Policy Inventory Aggregator.
Tests intent classification, fast-path detection, SQLite querying, and WhatsApp formatting.
"""

import sys
import os
import asyncio
import unittest
from pathlib import Path

# Setup paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "core" / "mcp-unified"))

from integrations.knowledge.policy_inventory_engine import policy_inventory_engine, PolicyInventoryEngine
from integrations.whatsapp.tool_selector import satria_tool_selector, IntentType
from integrations.whatsapp.pydantic_adapter import satria_pydantic_adapter


class TestPolicyInventoryAggregator(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        # Pastikan engine terinisialisasi dan tersinkronisasi
        cls.engine = policy_inventory_engine
        cls.total_synced = cls.engine.sync_from_tree_file(force=False)

    def test_01_engine_sync_count(self):
        """Memastikan minimal 500 dokumen kebijakan terindeks ke SQLite."""
        self.assertGreaterEqual(self.total_synced, 500, f"Total synced: {self.total_synced} should be >= 500")

    def test_02_query_kepmendagri_2026(self):
        """Menguji inventarisasi Kepmendagri 2026."""
        res = self.engine.query_inventory(kategori="KEPMENDAGRI", tahun=2026, limit=15)
        self.assertGreater(res["total_documents"], 0, "Kepmendagri 2026 harus memiliki dokumen terdata")
        self.assertEqual(res["tahun"], 2026)
        self.assertEqual(res["filter_kategori"], "KEPMENDAGRI")
        self.assertIn("KEPMENDAGRI", res["stats_by_category"])
        self.assertLessEqual(len(res["documents"]), 15)

    def test_03_query_permendagri(self):
        """Menguji inventarisasi Permendagri."""
        res = self.engine.query_inventory(kategori="PERMENDAGRI", tahun=None, limit=10)
        self.assertGreater(res["total_documents"], 0, "Permendagri harus terdata di database")
        for doc in res["documents"]:
            self.assertEqual(doc["kategori"], "PERMENDAGRI")

    def test_04_query_with_keyword(self):
        """Menguji pencarian inventaris dengan kata kunci tematik (RPJMD / RTRW)."""
        res = self.engine.query_inventory(keyword="RPJMD", tahun=None, limit=10)
        self.assertGreater(res["total_documents"], 0, "Pencarian keyword RPJMD harus menemukan dokumen")

    def test_05_whatsapp_formatting(self):
        """Menguji pemformatan respon teks resmi WhatsApp."""
        res = self.engine.query_inventory(kategori="KEPMENDAGRI", tahun=2026, limit=5)
        formatted = self.engine.format_whatsapp_response(res, query_label="Kepmendagri 2026")
        self.assertIn("INVENTARISASI PRODUK HUKUM & KEBIJAKAN", formatted)
        self.assertIn("Periode / Tahun:", formatted)
        self.assertIn("KEPMENDAGRI", formatted)

    def test_06_intent_classification_amir_salim(self):
        """Menguji klasifikasi intent pada query aktual Pak Amir Salim."""
        user_query = "bantu saya inventaris keputusan menteri dalam negeri periode januari hingga juni Tahun 2026"
        intent_res = satria_tool_selector.classifier.classify(user_query)

        self.assertEqual(intent_res.intent, IntentType.POLICY_INVENTORY)
        self.assertTrue(intent_res.is_fast_path, "Query inventaris Kepmendagri 2026 harus memicu Fast-Path")
        self.assertEqual(intent_res.tool_arguments.get("kategori"), "KEPMENDAGRI")
        self.assertEqual(intent_res.tool_arguments.get("tahun"), 2026)

    def test_07_intent_classification_variants(self):
        """Menguji variasi frase inventarisasi kebijakan lainnya."""
        queries = [
            "rekap kebijakan pusat dibangda tahun 2026",
            "daftar kepmen yang sudah terbit di 2026",
            "inventarisasi permendagri tahun 2025",
            "master katalog regulasi bangda"
        ]
        for q in queries:
            intent_res = satria_tool_selector.classifier.classify(q)
            self.assertEqual(intent_res.intent, IntentType.POLICY_INVENTORY, f"Failed for query: {q}")
            self.assertTrue(intent_res.is_fast_path, f"Fast-path failed for query: {q}")

    def test_08_pydantic_validation(self):
        """Menguji sanitasi dan validasi argumen tool via Pydantic."""
        raw_args = {"kategori": "KEPMENDAGRI", "tahun": "2026", "limit": "10"}
        is_valid, clean_args, val_err = satria_pydantic_adapter.sanitize_and_validate("policy_inventory_aggregator", raw_args)
        self.assertTrue(is_valid, f"Pydantic validation failed: {val_err}")
        self.assertEqual(clean_args.get("tahun"), 2026)
        self.assertEqual(clean_args.get("limit"), 10)

    def test_09_async_tool_execution(self):
        """Menguji eksekusi asynchronous _execute_satria_tool."""
        from integrations.whatsapp.legal_madya_handler import _execute_satria_tool

        async def _run():
            args = {"kategori": "KEPMENDAGRI", "tahun": 2026, "limit": 5}
            output = await _execute_satria_tool("policy_inventory_aggregator", args)
            self.assertIn("INVENTARISASI PRODUK HUKUM", output)
            self.assertIn("KEPMENDAGRI", output)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main(verbosity=2)
