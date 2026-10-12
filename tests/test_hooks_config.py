"""Drift-test: hook yang dirujuk `.commandcode/settings.json` harus ada & executable.

Melanjutkan filosofi `servers/tests/test_modular_manifest.py` — konfigurasi mesin tidak
boleh diam-diam menyimpang dari kenyataan. Jika seseorang menghapus/mengganti nama skrip
hook tanpa memperbarui settings, atau lupa `chmod +x`, tes ini gagal.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = ROOT / ".commandcode" / "settings.json"

REQUIRED_EVENTS = ("PreToolUse", "PostToolUse", "Stop", "SessionStart")


def _settings() -> dict:
    assert SETTINGS.is_file(), f"settings.json tidak ada: {SETTINGS}"
    return json.loads(SETTINGS.read_text(encoding="utf-8"))


def _hook_commands() -> list[str]:
    cmds: list[str] = []
    for event_defs in (_settings().get("hooks") or {}).values():
        for definition in event_defs:
            for entry in definition.get("hooks", []):
                if entry.get("type") == "command" and entry.get("command"):
                    cmds.append(entry["command"])
    return cmds


def _resolve(cmd: str) -> Path:
    return (ROOT / cmd[2:]) if cmd.startswith("./") else Path(cmd)


class TestHooksConfig:
    def test_settings_parses_as_object(self):
        assert isinstance(_settings(), dict)

    def test_required_events_registered(self):
        events = set((_settings().get("hooks") or {}).keys())
        missing = [e for e in REQUIRED_EVENTS if e not in events]
        assert not missing, f"event hook tidak terdaftar: {missing}"

    def test_every_hook_command_exists(self):
        missing = [c for c in _hook_commands() if not _resolve(c).is_file()]
        assert not missing, f"skrip hook hilang: {missing}"

    def test_every_hook_command_is_executable(self):
        not_exec = [
            c for c in _hook_commands()
            if _resolve(c).is_file() and not os.access(_resolve(c), os.X_OK)
        ]
        assert not not_exec, f"skrip hook tidak executable (±x): {not_exec}"

    def test_at_least_one_hook_per_tool_event(self):
        data = _settings().get("hooks") or {}
        for event in ("PreToolUse", "PostToolUse"):
            defs = data.get(event) or []
            assert defs, f"{event} tidak punya definisi hook"
