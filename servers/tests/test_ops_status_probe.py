"""Tes probe status/readiness pada alat ops `scripts/ops/mcp_servers.py`.

Fase 3 memisahkan liveness dari readiness. Alat ops resmi harus dapat
membedakan proses yang hidup dari layanan yang siap menerima operasi, dan
tidak boleh menyamakan proses pra-Fase-3 (belum punya `/health/ready`) dengan
layanan yang gagal readiness.
"""
from __future__ import annotations

import importlib.util
import json
import urllib.error
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = ROOT / "scripts" / "ops" / "mcp_servers.py"


def _load_manager():
    spec = importlib.util.spec_from_file_location("mcp_servers_probe", MODULE_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def read(self):
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False


def _http_error(url: str, code: int) -> urllib.error.HTTPError:
    return urllib.error.HTTPError(url, code, "error", None, None)


def test_readiness_probe_reports_ready(monkeypatch):
    manager = _load_manager()
    monkeypatch.setattr(
        manager.urllib.request,
        "urlopen",
        lambda url, timeout=3.0: _FakeResponse({"status": "ready"}),
    )

    assert manager.probe_readiness(8002) is True


def test_readiness_probe_reports_not_ready_on_503(monkeypatch):
    manager = _load_manager()

    def unavailable(url, timeout=3.0):
        raise _http_error(url, 503)

    monkeypatch.setattr(manager.urllib.request, "urlopen", unavailable)

    assert manager.probe_readiness(8002) is False


def test_readiness_probe_returns_none_when_endpoint_absent(monkeypatch):
    manager = _load_manager()

    def legacy_process(url, timeout=3.0):
        raise _http_error(url, 404)

    monkeypatch.setattr(manager.urllib.request, "urlopen", legacy_process)

    assert manager.probe_readiness(8002) is None


def test_readiness_probe_returns_none_when_process_unreachable(monkeypatch):
    manager = _load_manager()

    def down(url, timeout=3.0):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(manager.urllib.request, "urlopen", down)

    assert manager.probe_readiness(8002) is None


def test_status_read_pid_does_not_clean_stale_pidfile(monkeypatch, tmp_path):
    manager = _load_manager()
    monkeypatch.setattr(manager, "RUN_DIR", tmp_path)
    monkeypatch.setattr(manager, "pid_alive", lambda pid: False)
    spec = {"id": "orchestrator"}
    pidfile = tmp_path / "orchestrator.pid"
    stale_file = tmp_path / "orchestrator.pid.stale"
    pidfile.write_text("2209", encoding="utf-8")

    assert manager.read_pid(spec, cleanup_stale=False) is None

    assert pidfile.read_text(encoding="utf-8") == "2209"
    assert not stale_file.exists()


def test_status_read_pid_does_not_remove_malformed_pidfile(monkeypatch, tmp_path):
    manager = _load_manager()
    monkeypatch.setattr(manager, "RUN_DIR", tmp_path)
    spec = {"id": "orchestrator"}
    pidfile = tmp_path / "orchestrator.pid"
    pidfile.write_text("invalid", encoding="utf-8")

    assert manager.read_pid(spec, cleanup_stale=False) is None

    assert pidfile.read_text(encoding="utf-8") == "invalid"


def test_collect_status_uses_read_only_pid_lookup(monkeypatch):
    manager = _load_manager()
    cleanup_values = []
    monkeypatch.setattr(
        manager,
        "read_pid",
        lambda spec, cleanup_stale=True: cleanup_values.append(cleanup_stale),
    )
    monkeypatch.setattr(manager, "port_is_open", lambda port: False)

    manager.collect_status({"servers": [{"id": "core", "port": 8002}]})

    assert cleanup_values == [False]


def test_probe_health_includes_readiness_without_hiding_liveness(monkeypatch):
    manager = _load_manager()
    monkeypatch.setattr(
        manager,
        "http_json",
        lambda url, timeout=3.0: {"status": "ok", "tools_available": 12},
    )
    monkeypatch.setattr(manager, "probe_readiness", lambda port: False)

    health = manager.probe_health({"id": "core", "port": 8002, "expected_tools": 12})

    assert health["reachable"] is True
    assert health["readiness"] is False
    assert health["tools_match"] is True


def test_status_columns_stay_aligned_with_color(monkeypatch):
    """Padding harus dihitung tanpa escape ANSI agar kolom tidak menempel."""
    import re as _re

    manager = _load_manager()
    monkeypatch.setattr(manager, "_TTY", True)

    plain = _re.sub(r"\x1b\[[0-9;]*m", "", manager._readiness_label(True))

    assert plain == f"{'ready':<11}"


def test_status_header_and_rows_use_same_widths(monkeypatch):
    import re as _re

    manager = _load_manager()
    monkeypatch.setattr(manager, "_TTY", True)
    monkeypatch.setattr(manager, "read_pid", lambda spec, **kwargs: None)
    monkeypatch.setattr(manager, "port_is_open", lambda port: True)
    monkeypatch.setattr(
        manager,
        "probe_health",
        lambda spec: {"reachable": True, "tools_available": 12, "readiness": True},
    )

    manifest = {"servers": [{"id": "core", "port": 8002, "expected_tools": 12}]}
    printed = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: printed.append("".join(map(str, a))))

    exit_code = manager.cmd_status(manifest)
    plain_lines = [_re.sub(r"\x1b\[[0-9;]*m", "", line) for line in printed]
    row = next(line for line in plain_lines if line.lstrip("✓!•✗ ").startswith("core"))

    assert exit_code == 0
    assert "ok" in row and "ready" in row
    # kolom HEALTH, READY, dan TOOLS harus dipisah minimal satu spasi
    assert _re.search(r"ok\s+ready\s+12/12", row)


def test_collect_status_publishes_readiness(monkeypatch):
    manager = _load_manager()
    monkeypatch.setattr(manager, "read_pid", lambda spec, **kwargs: None)
    monkeypatch.setattr(manager, "port_is_open", lambda port: True)
    monkeypatch.setattr(
        manager,
        "probe_health",
        lambda spec: {"reachable": True, "tools_available": 1, "readiness": False},
    )

    manifest = {"servers": [{"id": "core", "port": 8002, "expected_tools": 1}]}
    rows = manager.collect_status(manifest)

    assert rows[0]["healthy"] is True
    assert rows[0]["readiness"] is False


def test_orchestrator_health_probe_timeout_is_bounded():
    manifest = json.loads((ROOT / "config" / "modular-servers.json").read_text(encoding="utf-8"))
    orchestrator = next(
        server for server in manifest["servers"] if server["id"] == "orchestrator"
    )

    assert orchestrator["health_probe_timeout_seconds"] <= 10


def test_python_runtime_remains_the_default():
    manager = _load_manager()
    spec = {"id": "skills", "port": 8006, "module": "servers.skills.main"}
    manifest = {"venv_python": "/workspace/.venv/bin/python"}

    assert manager.runtime_of(spec) == "python"
    assert manager.build_server_command(spec, manifest) == [
        "/workspace/.venv/bin/python",
        "-m", "uvicorn", "servers.skills.main:app",
        "--host", "127.0.0.1", "--port", "8006", "--log-level", "info",
    ]


def test_rust_runtime_command_uses_http_sidecar():
    manager = _load_manager()
    spec = {"id": "skills", "port": 8006, "runtime": "rust"}

    assert manager.build_server_command(spec, {}) == [
        str(ROOT / "target/release/mcp-rust-hub"),
        "--module", "skills", "--transport", "http",
        "--host", "127.0.0.1", "--port", "8006",
    ]


def test_runtime_environment_override_supports_python_rollback(monkeypatch):
    manager = _load_manager()
    monkeypatch.setenv("MCP_RUNTIME", "python")

    assert manager.runtime_of({"id": "skills", "runtime": "rust"}) == "python"


def test_unknown_runtime_is_rejected():
    import pytest

    manager = _load_manager()
    with pytest.raises(ValueError, match="runtime"):
        manager.runtime_of({"id": "skills", "runtime": "wasm"})


def test_rust_health_gate_requires_ready_and_exact_tool_count():
    gate_path = ROOT / "scripts" / "ops" / "mcp_health_gate.py"
    gate_spec = importlib.util.spec_from_file_location("mcp_health_gate_test", gate_path)
    assert gate_spec is not None and gate_spec.loader is not None
    gate = importlib.util.module_from_spec(gate_spec)
    gate_spec.loader.exec_module(gate)

    class Manager:
        def __init__(self, health):
            self.health = health

        def probe_health(self, spec):
            return self.health

        def runtime_of(self, spec):
            return "rust"

    server_spec = {"id": "skills", "port": 8006}
    manifest = {"servers": [server_spec], "health_timeout_seconds": 1}
    assert not gate.check(
        "skills",
        Manager({"reachable": True, "tools_match": True, "readiness": False}),
        manifest,
    )
    assert gate.check(
        "skills",
        Manager({"reachable": True, "tools_match": True, "readiness": True}),
        manifest,
    )
    assert not gate.check(
        "skills",
        Manager({"reachable": True, "tools_match": None, "readiness": True}),
        manifest,
    )
