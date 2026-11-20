"""Unit test runner dual-audit (TASK-306): higiene workspace & verdict gate."""

import importlib.util
from pathlib import Path

_script_path = Path(__file__).resolve().parents[1] / "scripts" / "ops" / "run_project_dual_audit.py"
if not _script_path.exists():
    _script_path = Path(__file__).resolve().parents[1] / "scripts" / "run_project_dual_audit.py"

_SPEC = importlib.util.spec_from_file_location("dual_audit", _script_path)
da = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(da)


def _rules(tmp_path, name, content):
    (tmp_path / name).write_text(content, encoding="utf-8")
    return [f["rule"] for f in da.audit_hygiene(tmp_path)]


def test_sudo_terdeteksi_di_shell(tmp_path):
    assert "workspace-no-sudo" in _rules(tmp_path, "a.sh", "sudo pip install x\n")


def test_sudo_chown_diizinkan(tmp_path):
    assert _rules(tmp_path, "a.sh", "sudo chown -R aseps:aseps .\n") == []


def test_sudo_di_komentar_dan_kata_lain_diabaikan(tmp_path):
    assert _rules(tmp_path, "a.sh", "# sudo rm -rf\necho pseudo value\n") == []


def test_sudo_di_tsx_tidak_dipindai(tmp_path):
    assert _rules(tmp_path, "a.tsx", "const s = 'jangan pakai sudo apt';\n") == []


def test_secret_hardcode_terdeteksi_dan_disensor(tmp_path):
    (tmp_path / "c.py").write_text('API_KEY = "sk-abcdef1234567890"\n', encoding="utf-8")
    f = da.audit_hygiene(tmp_path)
    assert f[0]["rule"] == "hardcoded-secret" and "sk-" not in f[0]["snippet"]


def test_secret_placeholder_diabaikan(tmp_path):
    assert _rules(tmp_path, "c.py", 'password = "changeme-please"\n') == []


def test_namespace_default_terdeteksi(tmp_path):
    assert "ltm-namespace-default" in _rules(tmp_path, "m.py", 'namespace="default"\n')


def test_node_modules_dilewati(tmp_path):
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "x.sh").write_text("sudo ls\n", encoding="utf-8")
    assert da.audit_hygiene(tmp_path) == []


def _ui(exit_code=0, findings=(), errors=()):
    return {"exit_code": exit_code, "findings": list(findings), "has_design_doc": True, "errors": list(errors)}


_EMPTY = {"issues": []}


def test_verdict_lolos():
    assert da.verdict([], _EMPTY, _EMPTY, _ui())["overall_status"] == "PASSED"


def test_verdict_blocker_kode_gagal():
    ts = {"issues": [{"severity": "error", "type": "typecheck", "message": "x"}]}
    assert da.verdict([], ts, _EMPTY, _ui())["code_passed"] is False


def test_verdict_warning_saja_tetap_lolos():
    py = {"issues": [{"severity": "warning", "type": "ruff:F401", "message": "x"}]}
    assert da.verdict([], _EMPTY, py, _ui())["overall_status"] == "PASSED"


def test_verdict_galat_detector_tidak_dianggap_lolos():
    v = da.verdict([], _EMPTY, _EMPTY, _ui(exit_code=None, errors=["frontend_detect gagal: x"]))
    assert v["ui_passed"] is False


def test_verdict_semantic_error_memblokir():
    sem = {"findings": [{"severity": "error", "description": "race condition"}]}
    v = da.verdict([], _EMPTY, _EMPTY, _ui(), sem)
    assert v["code_passed"] is False and v["overall_status"] == "NEEDS_REVISION"


def test_semantic_disabled_default(tmp_path):
    res = da.audit_semantic(tmp_path, enabled=False)
    assert res["enabled"] is False and res["ran"] is False


def test_mcp_tool_run_project_audit_terdaftar_dan_validasi():
    import asyncio
    import pytest

    frontend_mod = pytest.importorskip("tools.frontend", reason="tools.frontend retired with monolithic backend (F6 backlog)")
    register_frontend_tools = frontend_mod.register_frontend_tools
    run_project_audit = frontend_mod.run_project_audit

    class _DummyRegistry:
        def __init__(self):
            self.items = {}

        def get_tool(self, name):
            return self.items.get(name)

        def register(self, fn, name, category):
            self.items[name] = (fn, category)

    reg = _DummyRegistry()
    n = register_frontend_tools(reg)
    assert n == 2 and "run_project_audit" in reg.items and "frontend_detect" in reg.items
    bad = asyncio.run(run_project_audit("relatif/path"))
    assert bad["success"] is False and "absolut" in bad["error"]


