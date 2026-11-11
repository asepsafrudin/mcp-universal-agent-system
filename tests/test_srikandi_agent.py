"""
Tests for SRIKANDI Browser Agent & Scraper Suite
"""

import os
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "core" / "mcp-unified"))

from core.browser.srikandi.auth_manager import SrikandiAuthManager, SrikandiAccountProfile
from core.browser.srikandi.scraper import SrikandiScraper
from core.browser.srikandi.downloader import SrikandiDownloader
from core.browser.srikandi.db_sync import SrikandiDbSync
from tools.browser.srikandi_tools import (
    SrikandiListProfilesTool,
    SrikandiCheckSessionTool,
    SrikandiFetchSuratTool,
)
from core.task import Task


class TestSrikandiAgentSuite(unittest.TestCase):

    def setUp(self):
        self.auth_mgr = SrikandiAuthManager()
        self.scraper = SrikandiScraper()
        self.downloader = SrikandiDownloader()
        self.db_sync = SrikandiDbSync()

    def test_multi_profile_creation_and_listing(self):
        test_prof = SrikandiAccountProfile(
            profile_id="unit_test_prof",
            label="Unit Test Profile",
            username="tester01",
            password="secretpassword",
            unit_kerja="Unit Pengujian"
        )
        saved = self.auth_mgr.save_profile(test_prof)
        self.assertTrue(saved)

        loaded = self.auth_mgr.get_profile("unit_test_prof")
        self.assertIsNotNone(loaded)
        self.assertEqual(loaded.username, "tester01")

        profiles_dict = self.auth_mgr.list_profiles(mask_secret=True)
        found = next((p for p in profiles_dict if p["profile_id"] == "unit_test_prof"), None)
        self.assertIsNotNone(found)
        self.assertEqual(found["password"], "******")

    def test_row_normalization(self):
        sample_raw = {
            "row_index": 1,
            "cells": [
                "1",
                "100.3.1/123/Bangda",
                "Undangan Rapat Koordinasi Evaluasi UU 23/2014",
                "Biro Hukum Kemendagri",
                "Proses Tindak Lanjut"
            ],
            "links": [
                {"text": "Unduh Lampiran", "href": "https://srikandi.arsip.go.id/download/doc123.pdf"}
            ],
            "raw_text": "100.3.1/123/Bangda\nUndangan Rapat Koordinasi"
        }
        normalized = self.scraper._normalize_row(sample_raw, module="surat_masuk", profile_id="unit_test_prof")
        self.assertIsNotNone(normalized)
        self.assertEqual(normalized["nomor_naskah"], "100.3.1/123/Bangda")
        self.assertEqual(normalized["perihal"], "Undangan Rapat Koordinasi Evaluasi UU 23/2014")
        self.assertEqual(normalized["pengirim"], "Biro Hukum Kemendagri")
        self.assertEqual(normalized["scraped_by_profile"], "unit_test_prof")
        self.assertEqual(len(normalized["lampiran_urls"]), 1)

    def test_database_sync_sqlite(self):
        sample_records = [
            {
                "nomor_naskah": "TEST/001/2026",
                "tanggal_naskah": "2026-09-15",
                "tanggal_diterima": "2026-09-15",
                "pengirim": "Setditjen Bina Bangda",
                "penerima": "Direktur SUPD II",
                "perihal": "Pengujian Sinkronisasi Otomatis Database",
                "sifat_naskah": "Penting",
                "status_disposisi": "Diteruskan",
                "lampiran_urls": ["https://srikandi.arsip.go.id/files/test.pdf"],
                "scraped_by_profile": "unit_test_prof",
                "module_source": "surat_masuk"
            }
        ]
        res = self.db_sync.sync_records(sample_records, profile_id="unit_test_prof", module="surat_masuk")
        self.assertTrue(res.get("success"))
        self.assertGreaterEqual(res.get("sqlite_saved"), 1)

    def test_downloader_filename_sanitization(self):
        sanitized = self.downloader._sanitize_filename("100.3.1/456:Bangda?*<>|")
        self.assertNotIn("/", sanitized)
        self.assertNotIn(":", sanitized)
        self.assertNotIn("?", sanitized)
        self.assertNotIn("*", sanitized)

    async def async_test_mcp_tools(self):
        tool = SrikandiListProfilesTool()
        task = Task(id="task_test_01", type="tool_call", payload={})
        result = await tool.execute(task)
        self.assertEqual(result.status, "success")
        self.assertIn("profiles", result.data)


if __name__ == "__main__":
    unittest.main()
