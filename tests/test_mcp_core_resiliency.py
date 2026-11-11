"""
test_mcp_core_resiliency.py
---------------------------
Unit tests untuk utilitas ketahanan MCP Core (TASK-203):
- ProcessGuard (timeout deterministik, pencegahan zombie process)
- DependencyChecker (pemeriksa dependensi OS preflight)
- TokenBudgetSlicer (paginasi ramah context window)
- Document Quality Gate (integrasi audit langsung dari memori)
"""

import json
import pytest
import sys
from pathlib import Path

# Daftarkan modul mcp-unified ke sys.path
CORE_PATH = Path("/home/aseps/MCP/core/mcp-unified")
if str(CORE_PATH) not in sys.path:
    sys.path.insert(0, str(CORE_PATH))

from utils.process_guard import ProcessGuard, run_guarded_command
from utils.dependency_checker import DependencyChecker
from utils.token_budget import TokenBudgetSlicer


class TestProcessGuard:
    def test_normal_command_execution(self):
        res = ProcessGuard.run_sync(["echo", "MCP_RESILIENCY_OK"], timeout=5.0)
        assert res.success is True
        assert "MCP_RESILIENCY_OK" in res.stdout
        assert res.timed_out is False
        assert res.returncode == 0

    def test_timeout_and_process_termination(self):
        # Jalankan proses yang memakan waktu 5 detik dengan timeout 0.4 detik
        res = ProcessGuard.run_sync(["sleep", "5"], timeout=0.4)
        assert res.timed_out is True
        assert res.success is False
        assert res.returncode != 0
        assert res.elapsed_seconds < 2.0  # Harus berhenti cepat

    def test_guarded_command_helper(self):
        res = run_guarded_command("echo helper_test", timeout=3.0, shell=True)
        assert res.success is True
        assert "helper_test" in res.stdout


class TestDependencyChecker:
    def test_existing_system_binary(self):
        # Python3 pasti ada di sistem
        status = DependencyChecker.check_binary("python3")
        assert status.available is True
        assert status.path is not None

    def test_libreoffice_dependency(self):
        # LibreOffice telah dipasang di /usr/bin/libreoffice
        status = DependencyChecker.check("libreoffice")
        assert status.available is True
        assert status.path is not None

    def test_missing_dependency_remediation(self):
        status = DependencyChecker.check_binary("binari_fiktif_12345")
        assert status.available is False
        assert status.path is None
        assert "sudo apt-get install" in status.remediation_cmd

    def test_require_fails_with_json_diagnostics(self):
        ok, err_json = DependencyChecker.require(["binari_fiktif_12345"])
        assert ok is False
        assert err_json is not None
        payload = json.loads(err_json)
        assert payload["status"] == "DEPENDENCY_ERROR"
        assert len(payload["missing_dependencies"]) == 1


class TestTokenBudgetSlicer:
    def test_small_text_no_slice(self):
        text = "Paragraf pendek naskah dinas."
        res = TokenBudgetSlicer.slice_text(text, max_chars=1000)
        assert res["total_pages"] == 1
        assert res["has_more"] is False
        assert res["content"] == text

    def test_large_text_pagination(self):
        # 100 baris teks
        text = "\n".join([f"Baris naskah resmi ke-{i} dengan detail regulasi." for i in range(100)])
        res_p1 = TokenBudgetSlicer.slice_text(text, max_chars=500, page=1, overlap_chars=50)
        assert res_p1["total_pages"] > 1
        assert res_p1["has_more"] is True
        assert len(res_p1["content"]) <= 500

        res_p2 = TokenBudgetSlicer.slice_text(text, max_chars=500, page=2, overlap_chars=50)
        assert res_p2["page"] == 2

    def test_markdown_table_slicing_preserves_header(self):
        header = "| No | Nama | Nilai |\n|---|---|---|"
        rows = [f"| {i} | Nama-{i} | {i*10} |" for i in range(1, 30)]
        table_md = header + "\n" + "\n".join(rows)

        sliced = TokenBudgetSlicer.slice_markdown_table(table_md, max_rows=10, page=1)
        assert sliced["total_pages"] == 3
        assert sliced["has_more"] is True
        # Pastikan header tetap ada di halaman potongan
        assert "| No | Nama | Nilai |" in sliced["content"]
        assert "|---|---|---|" in sliced["content"]
        assert "| 1 | Nama-1 | 10 |" in sliced["content"]


class TestQualityGateIntegration:
    def test_audit_gate_direct_content(self):
        from tools.universal_extractor_tools import universal_document_audit_gate, document_quality_gate

        valid_md = (
            "---\n"
            "asal_instansi: Ditjen PUU\n"
            "nomor_dokumen: 123/PUU/2026\n"
            "tanggal_dokumen: 2026-10-16\n"
            "perihal: Uji Resiliensi\n"
            "total_halaman: 1\n"
            "---\n\n"
            "# Naskah Uji\n\n"
            "Paragraf pengantar dokumen.\n\n"
            "| No | Kolom A | Kolom B |\n"
            "|---|---|---|\n"
            "| 1 | Data 1 | Keterangan 1 |\n"
            "| 2 | Data 2 | Keterangan 2 |\n"
        )
        res = universal_document_audit_gate(markdown_content=valid_md)
        assert res["success"] is True
        assert res["is_pass"] is True
        assert res["quality_score"] == 100.0

        # Cek alias document_quality_gate
        res_alias = document_quality_gate(markdown_content=valid_md)
        assert res_alias["success"] is True
        assert res_alias["is_pass"] is True





