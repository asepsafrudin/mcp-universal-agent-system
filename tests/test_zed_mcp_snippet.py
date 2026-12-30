"""Uji zed_mcp_snippet.py: konversi .mcp.json -> context_servers Zed, merge, prune, check drift."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import json5

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "ops"))

import zed_mcp_snippet as zms  # noqa: E402


def _mcp_servers() -> dict:
    return {
        "mcp-core-server": {
            "type": "stdio",
            "command": ".venv/bin/python",
            "args": ["-m", "servers.stdio_runner", "core"],
            "env": {"MCP_ROOT": "/home/aseps/MCP"},
        },
        "mcp-memory-server": {
            "type": "stdio",
            "command": ".venv/bin/python",
            "args": ["-m", "servers.stdio_runner", "memory"],
            "env": {"MCP_ROOT": "/home/aseps/MCP"},
        },
        "mcp-remote": {
            "type": "http",
            "url": "https://example.invalid/mcp",
            "headers": {"Authorization": "Bearer x"},
        },
    }


def test_to_zed_entry_strips_type_and_flat_shape():
    entry = zms.to_zed_entry(
        "mcp-core-server",
        {
            "type": "stdio",
            "command": ".venv/bin/python",
            "args": ["-m", "servers.stdio_runner", "core"],
            "env": {"MCP_ROOT": "/home/aseps/MCP"},
        },
    )
    assert entry == {
        "command": ".venv/bin/python",
        "args": ["-m", "servers.stdio_runner", "core"],
        "env": {"MCP_ROOT": "/home/aseps/MCP"},
    }
    assert "type" not in entry


def test_to_zed_entry_omits_empty_optional_fields():
    entry = zms.to_zed_entry("x", {"command": "node", "args": [], "env": {}})
    assert entry == {"command": "node"}


def test_to_zed_entry_remote_http():
    entry = zms.to_zed_entry(
        "rem", {"type": "http", "url": "https://example.invalid/mcp", "headers": {"A": "b"}}
    )
    assert entry == {"url": "https://example.invalid/mcp", "headers": {"A": "b"}}


def test_sse_warns_and_unknown_type_skipped(capsys):
    assert zms.to_zed_entry("s", {"type": "sse", "url": "http://127.0.0.1:8019/sse"}) == {
        "url": "http://127.0.0.1:8019/sse"
    }
    assert "sse" in capsys.readouterr().err.lower()
    assert zms.to_zed_entry("u", {"type": "carrier-pigeon", "command": "x"}) is None


def test_build_filters_by_domain_token():
    servers = _mcp_servers()
    out = zms.build_context_servers(servers, only=["memory"])
    assert list(out) == ["mcp-memory-server"]

    out = zms.build_context_servers(servers, exclude=["core", "remote"])
    assert list(out) == ["mcp-memory-server"]


def test_build_skips_non_object_entry():
    out = zms.build_context_servers({"bad": "not-a-dict", "ok": {"command": "node"}})
    assert list(out) == ["ok"]


def test_merge_settings_preserves_other_keys_and_can_prune():
    settings = {
        "agent": {"version": "2"},
        "context_servers": {"legacy": {"command": "node", "args": ["old.js"]}},
    }
    generated = {"mcp-core-server": {"command": "py"}}

    merged = zms.merge_settings(settings, generated)
    assert merged["agent"] == {"version": "2"}
    assert set(merged["context_servers"]) == {"legacy", "mcp-core-server"}
    assert set(settings["context_servers"]) == {"legacy"}  # input tidak dimutasi

    pruned = zms.merge_settings(settings, generated, prune=True)
    assert set(pruned["context_servers"]) == {"mcp-core-server"}


def test_find_drift_reports_missing_and_changed():
    generated = {"a": {"command": "py"}, "b": {"command": "py"}}
    settings = {"context_servers": {"a": {"command": "old"}, "c": {"command": "x"}}}
    drift = zms.find_drift(settings, generated)
    assert sorted(drift) == ["berbeda: a", "hilang: b"]


def test_validate_commands_flags_missing(tmp_path: Path):
    real = tmp_path / "real-python"
    real.write_text("#!/bin/sh\n", encoding="utf-8")
    entries = {
        "ok": {"command": str(real)},
        "gone": {"command": str(tmp_path / "nope")},
    }
    missing = zms.validate_commands(entries)
    assert len(missing) == 1
    assert "gone" in missing[0]


def _write_mcp(tmp_path: Path) -> Path:
    path = tmp_path / ".mcp.json"
    path.write_text(json.dumps({"mcpServers": _mcp_servers()}), encoding="utf-8")
    return path


def test_cli_prints_snippet_only_subset(tmp_path: Path, capsys):
    rc = zms.main(
        ["--mcp", str(_write_mcp(tmp_path)), "--only", "core", "--no-validate"]
    )
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert list(payload["context_servers"]) == ["mcp-core-server"]


def test_cli_output_file(tmp_path: Path):
    out = tmp_path / "nested" / "snippet.json"
    rc = zms.main(
        ["--mcp", str(_write_mcp(tmp_path)), "--exclude", "remote", "-o", str(out), "--no-validate"]
    )
    assert rc == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert set(payload["context_servers"]) == {"mcp-core-server", "mcp-memory-server"}


def test_to_zed_entry_wsl_bridge():
    entry = zms.to_zed_entry(
        "mcp-core-server",
        {
            "type": "stdio",
            "command": "/home/aseps/MCP/.venv/bin/python",
            "args": ["-m", "servers.stdio_runner", "core"],
            "env": {"MCP_ROOT": "/home/aseps/MCP"},
        },
        wsl=True,
        distro="Ubuntu",
    )
    assert entry["command"] == "wsl.exe"
    assert entry["env"] == {}
    assert entry["args"][:5] == ["-d", "Ubuntu", "--", "bash", "-c"]
    shell = entry["args"][5]
    assert "MCP_ROOT=" in shell and "exec /home/aseps/MCP/.venv/bin/python" in shell
    assert "servers.stdio_runner core" in shell


def test_apply_preserves_jsonc_comments():
    text = (
        "// header comment\n"
        "{\n"
        '  "theme": "dark",\n'
        "}\n"
    )
    out = zms.apply_to_settings_text(text, {"srv": {"command": "wsl.exe"}}, prune=False)
    assert "// header comment" in out
    assert '"theme": "dark"' in out
    d = json5.loads(out)
    assert d["context_servers"] == {"srv": {"command": "wsl.exe"}}
    assert d["theme"] == "dark"


def test_apply_replaces_existing_compact_key_prune():
    text = json.dumps({"context_servers": {"old": {"command": "node"}}})
    out = zms.apply_to_settings_text(text, {"new": {"command": "py"}}, prune=True)
    d = json.loads(out)
    assert d["context_servers"] == {"new": {"command": "py"}}


def test_default_zed_path_wsl():
    p = zms.default_zed_path(True)
    assert "/mnt/c/Users/" in str(p) and str(p).endswith("Zed/settings.json")


def test_apply_is_idempotent():
    text = "// c\n{\n  \"theme\": \"dark\",\n}\n"
    gen = {"srv": {"command": "wsl.exe", "args": ["-d", "Ubuntu"]}}
    once = zms.apply_to_settings_text(text, gen, prune=False)
    twice = zms.apply_to_settings_text(once, gen, prune=False)
    assert once == twice


def test_cli_apply_second_time_no_new_backup(tmp_path: Path):
    zed = tmp_path / "zed.json"
    zed.write_text("{}\n", encoding="utf-8")
    mcp = _write_mcp(tmp_path)
    argv = ["--mcp", str(mcp), "--zed-settings", str(zed), "--apply", "--only", "core", "--no-validate"]
    assert zms.main(argv) == 0
    assert len(list(tmp_path.glob("zed.json.bak.*"))) == 1
    assert zms.main(argv) == 0
    assert len(list(tmp_path.glob("zed.json.bak.*"))) == 1


def test_cli_apply_backup_then_check_synced(tmp_path: Path):
    zed = tmp_path / "zed-settings.json"
    zed.write_text(
        json.dumps({"agent": {"version": "2"}, "context_servers": {}}), encoding="utf-8"
    )
    mcp = _write_mcp(tmp_path)

    rc = zms.main(
        [
            "--mcp", str(mcp),
            "--zed-settings", str(zed),
            "--apply",
            "--no-validate",
        ]
    )
    assert rc == 0
    backups = list(tmp_path.glob("zed-settings.json.bak.*"))
    assert len(backups) == 1

    settings = json.loads(zed.read_text(encoding="utf-8"))
    assert settings["agent"] == {"version": "2"}
    assert "mcp-core-server" in settings["context_servers"]

    rc = zms.main(
        ["--mcp", str(mcp), "--zed-settings", str(zed), "--check", "--no-validate"]
    )
    assert rc == 0


def test_cli_check_detects_drift(tmp_path: Path, capsys):
    zed = tmp_path / "zed-settings.json"
    zed.write_text(
        json.dumps({"context_servers": {"mcp-unified": {"settings": {"command": "node"}}}}),
        encoding="utf-8",
    )
    rc = zms.main(
        ["--mcp", str(_write_mcp(tmp_path)), "--zed-settings", str(zed), "--check", "--no-validate"]
    )
    assert rc == 1
    assert "DRIFT" in capsys.readouterr().out


def test_cli_check_missing_settings_file(tmp_path: Path):
    rc = zms.main(
        [
            "--mcp", str(_write_mcp(tmp_path)),
            "--zed-settings", str(tmp_path / "absent.json"),
            "--check",
            "--no-validate",
        ]
    )
    assert rc == 1


def test_cli_bad_manifest_returns_2(tmp_path: Path, capsys):
    bad = tmp_path / ".mcp.json"
    bad.write_text(json.dumps({"servers": {}}), encoding="utf-8")
    rc = zms.main(["--mcp", str(bad), "--no-validate"])
    assert rc == 2
    assert "mcpServers" in capsys.readouterr().err


def test_cli_apply_prune_drops_foreign_entries(tmp_path: Path):
    zed = tmp_path / "zed-settings.json"
    zed.write_text(
        json.dumps({"context_servers": {"mcp-unified": {"settings": {"command": "node"}}}}),
        encoding="utf-8",
    )
    rc = zms.main(
        [
            "--mcp", str(_write_mcp(tmp_path)),
            "--zed-settings", str(zed),
            "--apply",
            "--prune",
            "--only", "core",
            "--no-validate",
        ]
    )
    assert rc == 0
    assert list(json.loads(zed.read_text(encoding="utf-8"))["context_servers"]) == [
        "mcp-core-server"
    ]
