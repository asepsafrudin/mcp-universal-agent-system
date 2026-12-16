"""Unit tests untuk Hybrid Health Agent (TASK-357):
- Redaksi secret & caching triase MAF OpenRouter (`scripts/ops/health_triage_ai.py`)
- Guard kebijakan anti-blokir Baileys K1-K7 & normalisasi JID (`scripts/ops/mcp_alert.py`)
- Pemetaan dinamis 11 server modular + :8001 MAF & konsolidasi 1x digest (`scripts/mcp_health_monitor.py`)
- Pemilihan runner non-sudo & circuit-breaker (`scripts/ops/mcp_self_heal.py`)
"""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

import scripts.mcp_health_monitor as monitor
from scripts.ops import health_triage_ai as triage
from scripts.ops import mcp_alert as alert
from scripts.ops import mcp_self_heal as healer


def test_redact_sensitive_log_scrubs_credentials() -> None:
    fake_sk = "sk-" + "proj_AbCdEfGhIjKlMnOpQrSt12345"
    fake_ghp = "ghp_" + "ZyXwVuTsRqPoNmLkJiHg123456"
    raw_lines = [
        "Connecting to postgresql://mcp_user:SuperRahasia99@127.0.0.1:5433/mcp_knowledge",
        "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.payload",
        "OPENROUTER_API_KEY=or_live_value_998877",
        'payload={"webhook_secret": "wh_sec_val_1122"}',
        f"leaked tokens {fake_sk} and {fake_ghp}",
    ]
    cleaned = triage.redact_sensitive_log(raw_lines)

    assert "SuperRahasia99" not in cleaned
    assert "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9" not in cleaned
    assert "or_live_value_998877" not in cleaned
    assert "wh_sec_val_1122" not in cleaned
    assert fake_sk not in cleaned
    assert fake_ghp not in cleaned
    assert "[REDACTED]" in cleaned
    assert "[REDACTED_TOKEN]" in cleaned


def test_triage_openrouter_records_tokens_and_caches(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HEALTH_TRIAGE_AI_ENABLED", "1")
    monkeypatch.setenv("OPENROUTER_API_KEY", "dummy-key-for-mock")
    monkeypatch.setenv("HEALTH_TRIAGE_MODEL", "google/gemini-2.5-flash")

    state_file = tmp_path / "triage_state.json"
    token_db = tmp_path / "token_usage.sqlite3"
    calls = {"count": 0}

    async def _fake_invoke(prompt: str, model_name: str, timeout_sec: float):
        calls["count"] += 1
        assert "[REDACTED]" in prompt
        return {
            "analysis": "1) Akar: Modul hilang\n2) Bukti: ModuleNotFoundError\n3) Solusi: Pasang di .venv",
            "model": model_name,
            "prompt_tokens": 120,
            "completion_tokens": 45,
            "latency_ms": 310.5,
        }

    monkeypatch.setattr(triage, "_invoke_maf_openrouter", _fake_invoke)

    log_sample = [
        "DATABASE_PASSWORD=rahasia_db",
        "Traceback (most recent call last):",
        "ModuleNotFoundError: No module named 'foo_bar'",
    ]

    first = triage.triage_incident_with_openrouter(
        service="mcp-legal-server",
        port=8019,
        root_cause="Proses mati dengan traceback",
        log_lines=log_sample,
        state_file=state_file,
        token_db_path=token_db,
    )
    assert first is not None
    assert first["cached"] is False
    assert "ModuleNotFoundError" in first["analysis"]
    assert calls["count"] == 1

    # Verifikasi baris tertulis di SQLite token_usage
    conn = sqlite3.connect(str(token_db))
    try:
        row = conn.execute(
            "SELECT agent_id, model, prompt_tokens, completion_tokens, total_tokens FROM token_usage"
        ).fetchone()
    finally:
        conn.close()
    assert row == ("health-triage-agent", "google/gemini-2.5-flash", 120, 45, 165)

    # Panggilan kedua dengan error identik wajib memakai cache (tanpa memanggil API lagi)
    second = triage.triage_incident_with_openrouter(
        service="mcp-legal-server",
        port=8019,
        root_cause="Proses mati dengan traceback",
        log_lines=log_sample,
        state_file=state_file,
        token_db_path=token_db,
    )
    assert second is not None
    assert second["cached"] is True
    assert calls["count"] == 1


def test_alert_jid_validation_and_policy_gates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Validasi nomor E.164 lokal menggunakan nomor sintetis valid 12 digit
    sample_local = "0811" + "99887766"
    expected_jid = "62811" + "9988" + "7766" + "@s.whatsapp" + ".net"
    assert alert.normalize_indonesian_jid(sample_local) == expected_jid

    # Placeholder harus ditolak keras
    with pytest.raises(ValueError):
        alert.normalize_indonesian_jid("628" + "1234567890")

    monkeypatch.setenv("HEALTH_WA_ALERT_ENABLED", "1")
    monkeypatch.setenv("WA_SEND_WINDOW", "07:00-21:00")
    hold_file = tmp_path / "hold.json"
    blocked_file = tmp_path / "blocked.json"

    wib_tz = timezone(timedelta(hours=7))
    daytime = datetime(2026, 12, 10, 10, 30, tzinfo=wib_tz)
    nighttime = datetime(2026, 12, 10, 23, 15, tzinfo=wib_tz)

    # 1) Normal siang hari tanpa hold -> ALLOWED
    assert alert.check_wa_policy_gates(daytime, hold_file, blocked_file) == (True, "ALLOWED")

    # 2) Malam hari di luar window -> DEFERRED_WINDOW
    assert alert.check_wa_policy_gates(nighttime, hold_file, blocked_file) == (False, "DEFERRED_WINDOW")

    # 3) Hold aktif -> SKIPPED_HOLD
    hold_file.write_text(json.dumps({"hold": True}), encoding="utf-8")
    assert alert.check_wa_policy_gates(daytime, hold_file, blocked_file) == (False, "SKIPPED_HOLD")

    # 4) Blocked marker ada -> SKIPPED_BLOCKED
    blocked_file.write_text("{}", encoding="utf-8")
    assert alert.check_wa_policy_gates(daytime, hold_file, blocked_file) == (False, "SKIPPED_BLOCKED")


def test_monitor_loads_all_11_modular_servers_and_consolidates_digest(tmp_path: Path) -> None:
    manifest_map = monitor.load_modular_manifest()
    assert len(manifest_map) == 11

    crit, opt = monitor.build_service_targets(manifest_map)
    assert "mcp-ai-orchestrator" in crit
    assert crit["mcp-ai-orchestrator"]["port"] == 8001
    # Seluruh 11 server modular harus berada di crit atau opt
    all_monitored = set(crit.keys()) | set(opt.keys())
    for svc_name in manifest_map:
        assert svc_name in all_monitored

    # Uji konsolidasi 1x digest meskipun 3 service down bersamaan
    prev_state = {
        "critical": {"mcp-legal-server": {"status": "healthy"}},
        "optional": {
            "mcp-office-server": {"status": "healthy"},
            "mcp-ula-server": {"status": "healthy"},
        },
    }
    curr_state = {
        "summary": {"healthy": 17, "warning": 2, "critical": 1},
        "critical": {
            "mcp-legal-server": {
                "port": 8019,
                "status": "critical",
                "diagnosis": {
                    "ops_mode": "runner",
                    "server_id": "legal",
                    "root_cause": "Runner berhenti",
                    "recommended_action": "python3 scripts/ops/mcp_servers.py start legal",
                },
            }
        },
        "optional": {
            "mcp-office-server": {
                "port": 8017,
                "status": "warning",
                "diagnosis": {
                    "ops_mode": "runner",
                    "server_id": "office",
                    "root_cause": "Runner berhenti",
                    "recommended_action": "python3 scripts/ops/mcp_servers.py start office",
                },
            },
            "mcp-ula-server": {
                "port": 8018,
                "status": "warning",
                "diagnosis": {
                    "ops_mode": "runner",
                    "server_id": "ula",
                    "root_cause": "Runner berhenti",
                    "recommended_action": "python3 scripts/ops/mcp_servers.py start ula",
                },
            },
        },
    }

    report_md = tmp_path / "incident.md"
    monitor.write_incident_report(curr_state, report_file=report_md)
    text = report_md.read_text(encoding="utf-8")
    assert "python3 scripts/ops/mcp_servers.py start legal office ula" in text

    with patch.object(monitor, "ALERT_LOG", tmp_path / "alerts.log"), patch(
        "scripts.mcp_health_monitor.subprocess.run"
    ) as mock_run:
        mock_run.return_value.returncode = 0
        sent = monitor.send_consolidated_digest(prev_state, curr_state)
        assert sent is True
        # Hanya TEPAT 1 panggilan ke mcp_alert.py meskipun 3 service down!
        assert mock_run.call_count == 1


def test_self_heal_selects_only_non_sudo_runners_with_circuit_breaker() -> None:
    _, runners = healer.load_runner_specs()
    assert "mcp-legal-server" in runners
    assert "mcp-core-server" not in runners  # core adalah ops_mode == 'unit'

    now_ts = 1_000_000.0
    health_data = {
        "critical": {
            "mcp-core-server": {"status": "critical"},
            "mcp-legal-server": {"status": "critical"},
        },
        "optional": {
            "mcp-office-server": {"status": "warning"},
            "mcp-ula-server": {"status": "warning"},
            "ghs-keuangan-api": {"status": "warning"},
        },
    }
    heal_state = {
        "services": {
            # office masih dalam cooldown (<300s)
            "mcp-office-server": {"last_attempt_ts": now_ts - 60, "consecutive_failures": 0},
            # ula kena circuit-breaker (3x gagal dalam <30 menit)
            "mcp-ula-server": {
                "last_attempt_ts": now_ts - 400,
                "consecutive_failures": 3,
                "first_failure_ts": now_ts - 600,
            },
        }
    }

    eligible, skipped = healer.select_healable_runners(health_data, runners, heal_state, now_ts)
    assert eligible == ["legal"]
    assert len(skipped) == 3
    assert all("ghs-keuangan-api" not in note for note in skipped)


def test_monitor_includes_korespondensi_and_ghs_web_targets() -> None:
    critical, optional = monitor.build_service_targets({})

    assert optional["korespondensi-vite"]["port"] == 3005
    assert optional["korespondensi-server"]["port"] == 8082
    assert optional["rust-crawler"]["port"] == 8110
    assert optional["mcp-task-manager"]["port"] == 8112
    assert optional["satria-mcp"]["port"] == 8107
    assert optional["doctr-ocr-server"]["port"] == 8090
    assert optional["librechat-web"]["port"] == 3080
    assert {
        key: optional["ghs-keuangan-api"][key]
        for key in ("port", "type", "health_path", "auto_restart")
    } == {
        "port": 8088,
        "type": "http",
        "health_path": "/health",
        "auto_restart": True,
    }
    assert {
        key: optional["ghs-keuangan-frontend"][key]
        for key in ("port", "type", "health_path", "auto_restart")
    } == {
        "port": 3008,
        "type": "http",
        "health_path": "/",
        "auto_restart": True,
    }


def test_monitor_reports_ghs_tunnel_unit_status(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(monitor, "load_modular_manifest", lambda: {})
    monkeypatch.setattr(monitor, "check_port", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(monitor, "check_http_json", lambda *_args, **_kwargs: (True, {}))
    monkeypatch.setattr(monitor, "check_user_systemd_service", lambda _unit: False)
    monkeypatch.setattr(monitor, "check_user_systemd_unit_installed", lambda _unit: True)
    monkeypatch.setattr(
        monitor,
        "check_antigravity_watchdog",
        lambda: {"status": "healthy", "processes": {}, "self_healing": {}, "warnings": []},
    )

    results = monitor.run_health_check(enable_ai_triage=False)

    tunnel = results["optional"]["ghs-keuangan-tunnel"]
    assert tunnel["unit"] == "ghs-keuangan-tunnel.service"
    assert tunnel["status"] == "warning"
    assert "ghs-keuangan-tunnel.service" in tunnel["diagnosis"]["root_cause"]

    report_file = tmp_path / "health.md"
    monitor.write_incident_report(results, report_file=report_file)
    report = report_file.read_text(encoding="utf-8")
    for service in (
        "korespondensi-server",
        "korespondensi-vite",
        "ghs-keuangan-api",
        "ghs-keuangan-frontend",
        "ghs-keuangan-tunnel",
    ):
        assert f"`{service}`" in report


def test_monitor_reports_uninstalled_ghs_frontend_unit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(monitor, "load_modular_manifest", lambda: {})
    monkeypatch.setattr(monitor, "check_port", lambda _host, port: port != 3008)
    monkeypatch.setattr(monitor, "check_http_json", lambda *_args, **_kwargs: (True, {}))
    monkeypatch.setattr(monitor, "check_user_systemd_service", lambda _unit: False)
    monkeypatch.setattr(monitor, "check_user_systemd_unit_installed", lambda _unit: False)
    monkeypatch.setattr(
        monitor,
        "check_antigravity_watchdog",
        lambda: {"status": "healthy", "processes": {}, "self_healing": {}, "warnings": []},
    )

    results = monitor.run_health_check(enable_ai_triage=False)
    frontend = results["optional"]["ghs-keuangan-frontend"]

    assert frontend["unit_installed"] is False
    assert "belum terpasang" in frontend["diagnosis"]["root_cause"]
    assert "restart" not in frontend["diagnosis"]["recommended_action"]


def test_user_unit_probe_failure_is_not_reported_as_missing() -> None:
    with patch.object(monitor.subprocess, "run") as mock_run:
        mock_run.return_value.returncode = 1
        mock_run.return_value.stdout = ""
        mock_run.return_value.stderr = "Failed to connect to bus"

        installed = monitor.check_user_systemd_unit_installed(
            "ghs-keuangan-frontend.service"
        )

    assert installed is None


def test_self_heal_selects_only_allowlisted_ghs_user_units_with_guards() -> None:
    health_data = {
        "critical": {},
        "optional": {
            "ghs-keuangan-api": {"status": "warning", "unit_installed": True},
            "ghs-keuangan-frontend": {"status": "warning", "unit_installed": True},
            "ghs-keuangan-tunnel": {"status": "warning", "unit_installed": True},
            "korespondensi-server": {"status": "warning"},
        },
    }
    now_ts = 1_000_000.0
    heal_state = {
        "services": {
            "ghs-keuangan-frontend": {
                "last_attempt_ts": now_ts - 60,
                "consecutive_failures": 0,
            },
            "ghs-keuangan-tunnel": {
                "last_attempt_ts": now_ts - 400,
                "consecutive_failures": 3,
                "first_failure_ts": now_ts - 600,
            },
        }
    }

    eligible, skipped = healer.select_healable_user_units(health_data, heal_state, now_ts)

    assert eligible == [
        ("ghs-keuangan-api", "ghs-keuangan-backend.service"),
    ]
    assert any("cooldown" in note for note in skipped)
    assert any("circuit-breaker" in note for note in skipped)
    assert all(service != "korespondensi-server" for service, _unit in eligible)


def test_self_heal_user_unit_restart_uses_only_user_systemd(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with patch.object(healer.subprocess, "run") as mock_run:
        mock_run.return_value.returncode = 0
        mock_run.return_value.stdout = ""
        mock_run.return_value.stderr = ""
        monkeypatch.setattr(healer, "wait_for_http_health", lambda *_args, **_kwargs: True)
        ok, output = healer.run_user_unit_restart(
            "ghs-keuangan-backend.service",
            service_name="ghs-keuangan-api",
        )

    assert ok is True
    assert output == ""
    assert mock_run.call_args.args[0] == [
        "systemctl",
        "--user",
        "restart",
        "ghs-keuangan-backend.service",
    ]


def test_self_heal_counts_restart_as_failed_when_http_never_recovers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with patch.object(healer.subprocess, "run") as mock_run:
        mock_run.return_value.returncode = 0
        mock_run.return_value.stdout = ""
        mock_run.return_value.stderr = ""
        monkeypatch.setattr(healer, "wait_for_http_health", lambda *_args, **_kwargs: False)

        ok, output = healer.run_user_unit_restart(
            "ghs-keuangan-frontend.service",
            service_name="ghs-keuangan-frontend",
        )

    assert ok is False
    assert "HTTP health probe" in output


def test_self_heal_requires_user_unit_active_after_tunnel_restart(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with patch.object(healer.subprocess, "run") as mock_run:
        mock_run.return_value.returncode = 0
        mock_run.return_value.stdout = ""
        mock_run.return_value.stderr = ""
        monkeypatch.setattr(healer, "check_user_systemd_service", lambda _unit: False)

        ok, output = healer.run_user_unit_restart(
            "ghs-keuangan-tunnel.service",
            service_name="ghs-keuangan-tunnel",
        )

    assert ok is False
    assert "tidak aktif" in output


def test_wait_for_http_health_accepts_http_200(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Response:
        status = 200

        def __enter__(self) -> _Response:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

    monkeypatch.setattr(healer, "urlopen", lambda *_args, **_kwargs: _Response())

    assert healer.wait_for_http_health(3008, "/", timeout=1) is True


def test_wait_for_http_health_returns_false_when_timeout_expires(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def _raise_connection_error(*_args: object, **_kwargs: object) -> None:
        raise OSError("connection refused")

    monkeypatch.setattr(healer, "urlopen", _raise_connection_error)

    assert healer.wait_for_http_health(3008, "/", timeout=0) is False


def test_repeated_unhealthy_restarts_trip_the_circuit_breaker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    health_data = {
        "critical": {},
        "optional": {
            "ghs-keuangan-frontend": {"status": "warning", "unit_installed": True},
        },
    }
    heal_state = {"services": {}}
    monkeypatch.setattr(healer, "wait_for_http_health", lambda *_args, **_kwargs: False)

    with patch.object(healer.subprocess, "run") as mock_run:
        mock_run.return_value.returncode = 0
        mock_run.return_value.stdout = ""
        mock_run.return_value.stderr = ""
        for attempt in range(3):
            now_ts = 1_000_000.0 + attempt * healer.DEFAULT_COOLDOWN_SEC
            ok, output = healer.run_user_unit_restart(
                "ghs-keuangan-frontend.service",
                service_name="ghs-keuangan-frontend",
            )
            assert ok is False
            healer.record_heal_attempt(
                heal_state,
                "ghs-keuangan-frontend",
                now_ts,
                ok,
                output,
            )

    eligible, skipped = healer.select_healable_user_units(
        health_data, heal_state, now_ts=1_000_600.0
    )

    assert eligible == []
    assert any("circuit-breaker" in note for note in skipped)


def test_healthy_user_unit_clears_previous_consecutive_failures() -> None:
    health_data = {
        "critical": {},
        "optional": {
            "ghs-keuangan-frontend": {"status": "healthy", "unit_installed": True},
        },
    }
    heal_state = {
        "services": {
            "ghs-keuangan-frontend": {
                "consecutive_failures": 2,
                "first_failure_ts": 999_800.0,
                "last_error": "old failed recovery",
            },
        }
    }

    changed = healer.reset_recovered_user_units(health_data, heal_state)

    assert changed is True
    entry = heal_state["services"]["ghs-keuangan-frontend"]
    assert entry["consecutive_failures"] == 0
    assert entry["last_result"] == "healthy"
    assert "first_failure_ts" not in entry
    assert "last_error" not in entry


def test_self_heal_rejects_non_allowlisted_user_unit() -> None:
    with pytest.raises(ValueError, match="tidak diizinkan"):
        healer.run_user_unit_restart(
            "korespondensi-server.service",
            service_name="korespondensi-server",
        )


def test_self_heal_skips_ghs_unit_that_has_not_been_installed() -> None:
    health_data = {
        "critical": {},
        "optional": {
            "ghs-keuangan-frontend": {
                "status": "warning",
                "unit_installed": False,
            },
        },
    }

    eligible, skipped = healer.select_healable_user_units(
        health_data, {"services": {}}, now_ts=1_000_000.0
    )

    assert eligible == []
    assert any("ghs-keuangan-frontend" in note and "belum terpasang" in note for note in skipped)


def test_ghs_frontend_user_unit_starts_at_boot_and_restarts() -> None:
    unit_file = (
        Path(__file__).resolve().parents[1]
        / "infrastructure"
        / "systemd"
        / "ghs-keuangan-frontend.service"
    )
    unit = unit_file.read_text(encoding="utf-8")

    assert "ExecStart=/usr/bin/node " in unit
    assert "--port=3008" in unit
    assert "Restart=always" in unit
    assert "WantedBy=default.target" in unit


def test_monitor_loaders_handle_missing_invalid_and_valid_inputs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    missing = tmp_path / "missing.json"
    invalid = tmp_path / "invalid.json"
    invalid.write_text("{", encoding="utf-8")
    valid_manifest = tmp_path / "manifest.json"
    valid_manifest.write_text(
        json.dumps(
            {
                "servers": [
                    {"service": "mcp-core-server", "id": "core", "port": 8002},
                    {"service": "ignored", "id": "ignored"},
                ]
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(monitor, "STATUS_FILE", missing)
    assert monitor.load_previous_status() == {}
    assert monitor.load_modular_manifest(missing) == {}
    assert monitor.load_modular_manifest(invalid) == {}
    assert monitor.load_modular_manifest(valid_manifest) == {
        "mcp-core-server": {"service": "mcp-core-server", "id": "core", "port": 8002}
    }


def test_monitor_http_probe_parses_json_and_handles_failures() -> None:
    class _Response:
        def __init__(self, status: int, body: bytes) -> None:
            self.status = status
            self.body = body

        def __enter__(self) -> _Response:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def read(self) -> bytes:
            return self.body

    with patch.object(
        monitor.urllib.request,
        "urlopen",
        return_value=_Response(200, b'{"ok": true}'),
    ):
        assert monitor.check_http_json("127.0.0.1", 8088) == (True, {"ok": True})

    with patch.object(
        monitor.urllib.request,
        "urlopen",
        return_value=_Response(200, b"not-json"),
    ):
        assert monitor.check_http_json("127.0.0.1", 8088) == (True, None)

    with patch.object(
        monitor.urllib.request,
        "urlopen",
        return_value=_Response(503, b"{}"),
    ):
        assert monitor.check_http_json("127.0.0.1", 8088) == (False, None)

    with patch.object(monitor.urllib.request, "urlopen", side_effect=OSError("offline")):
        assert monitor.check_http_json("127.0.0.1", 8088) == (False, None)


def test_monitor_unit_probes_distinguish_load_states() -> None:
    with patch.object(monitor.subprocess, "run") as mock_run:
        mock_run.return_value.returncode = 0
        mock_run.return_value.stdout = "active\n"
        assert monitor.check_systemd_service("korespondensi-server.service") is True
        assert monitor.check_user_systemd_service("ghs-keuangan-frontend.service") is True

        mock_run.return_value.stdout = "inactive\n"
        assert monitor.check_systemd_service("korespondensi-server.service") is False
        assert monitor.check_user_systemd_service("ghs-keuangan-frontend.service") is False

        mock_run.return_value.stdout = "loaded\n"
        assert monitor.check_user_systemd_unit_installed("ghs-keuangan-frontend.service") is True

        mock_run.return_value.stdout = "not-found\n"
        assert monitor.check_user_systemd_unit_installed("ghs-keuangan-frontend.service") is False

        mock_run.return_value.returncode = 1
        mock_run.return_value.stdout = "failed\n"
        assert monitor.check_user_systemd_unit_installed("ghs-keuangan-frontend.service") is None

        mock_run.side_effect = subprocess.TimeoutExpired("systemctl", 5)
        assert monitor.check_user_systemd_service("ghs-keuangan-frontend.service") is False
        assert monitor.check_user_systemd_unit_installed("ghs-keuangan-frontend.service") is None


def test_monitor_watchdog_handles_missing_script_and_failed_command(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(monitor, "MCP_ROOT", tmp_path)
    assert monitor.check_antigravity_watchdog() == {
        "status": "healthy",
        "note": "watchdog script not found",
    }

    watchdog = tmp_path / "scripts" / "ops" / "antigravity_watchdog.py"
    watchdog.parent.mkdir(parents=True)
    watchdog.touch()
    with patch.object(monitor.subprocess, "run") as mock_run:
        mock_run.return_value.returncode = 1
        mock_run.return_value.stdout = ""
        mock_run.return_value.stderr = "watchdog failed"
        assert monitor.check_antigravity_watchdog() == {
            "status": "warning",
            "error": "watchdog failed",
        }


def test_monitor_writes_healthy_web_status_report(tmp_path: Path) -> None:
    results = {
        "timestamp": "2026-12-12T11:00:00",
        "summary": {"healthy": 5, "warning": 0, "critical": 0},
        "critical": {
            "korespondensi-vite": {"status": "healthy", "port": 3005},
        },
        "optional": {
            "korespondensi-server": {"status": "healthy", "port": 8082},
            "ghs-keuangan-api": {"status": "healthy", "port": 8088},
            "ghs-keuangan-frontend": {"status": "healthy", "port": 3008},
            "ghs-keuangan-tunnel": {
                "status": "healthy",
                "unit": "ghs-keuangan-tunnel.service",
            },
        },
    }
    report_file = tmp_path / "healthy.md"

    monitor.write_incident_report(results, report_file=report_file)

    report = report_file.read_text(encoding="utf-8")
    assert "ALL HEALTHY" in report
    assert "`ghs-keuangan-frontend` | `healthy` | `:3008`" in report
    assert "`ghs-keuangan-tunnel` | `healthy` | `ghs-keuangan-tunnel.service`" in report


def test_monitor_main_exits_zero_without_sending_alerts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    healthy_results = {
        "summary": {"healthy": 2, "warning": 0, "critical": 0},
        "critical": {"critical-service": {"status": "healthy"}},
        "optional": {"ghs-keuangan-frontend": {"status": "healthy"}},
    }
    monkeypatch.setattr(monitor.sys, "argv", ["mcp_health_monitor.py", "--no-alert", "--no-triage"])
    monkeypatch.setattr(monitor, "log_message", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(monitor, "load_previous_status", lambda: {})
    monkeypatch.setattr(monitor, "run_health_check", lambda **_kwargs: healthy_results)
    monkeypatch.setattr(monitor, "save_status", lambda _results: None)
    monkeypatch.setattr(monitor, "write_incident_report", lambda _results: None)

    with patch.object(monitor, "send_consolidated_digest") as send_digest:
        with pytest.raises(SystemExit) as exc_info:
            monitor.main()

    assert exc_info.value.code == 0
    send_digest.assert_not_called()


@pytest.mark.parametrize(
    ("summary", "expected_exit"),
    [
        ({"healthy": 1, "warning": 0, "critical": 1}, 1),
        ({"healthy": 1, "warning": 1, "critical": 0}, 2),
    ],
)
def test_monitor_main_flushes_and_reports_alerts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    summary: dict[str, int],
    expected_exit: int,
) -> None:
    alert_script = tmp_path / "scripts" / "ops" / "mcp_alert.py"
    alert_script.parent.mkdir(parents=True)
    alert_script.touch()
    results = {
        "summary": summary,
        "critical": {
            "mcp-core-server": {
                "status": "critical" if summary["critical"] else "healthy",
            }
        },
        "optional": {
            "ghs-keuangan-frontend": {
                "status": "warning" if summary["warning"] else "healthy",
            }
        },
    }
    monkeypatch.setattr(monitor, "MCP_ROOT", tmp_path)
    monkeypatch.setattr(monitor, "ALERT_LOG", tmp_path / "health-alerts.log")
    monkeypatch.setattr(monitor.sys, "argv", ["mcp_health_monitor.py"])
    monkeypatch.setattr(monitor, "log_message", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(monitor, "load_previous_status", lambda: {})
    monkeypatch.setattr(monitor, "run_health_check", lambda **_kwargs: results)
    monkeypatch.setattr(monitor, "save_status", lambda _results: None)
    monkeypatch.setattr(monitor, "write_incident_report", lambda _results: None)

    with patch.object(monitor.subprocess, "run") as mock_run:
        mock_run.return_value.returncode = 0
        mock_run.return_value.stdout = ""
        mock_run.return_value.stderr = ""
        with patch.object(monitor, "send_consolidated_digest", return_value=True) as send_digest:
            with pytest.raises(SystemExit) as exc_info:
                monitor.main()

    assert exc_info.value.code == expected_exit
    mock_run.assert_called_once()
    send_digest.assert_called_once_with({}, results)


def test_self_heal_main_resets_recovered_state_without_restarting_units(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    health_file = tmp_path / "health.json"
    health_file.write_text(
        json.dumps(
            {
                "critical": {},
                "optional": {
                    "ghs-keuangan-frontend": {
                        "status": "healthy",
                        "unit_installed": True,
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    state_file = tmp_path / "heal-state.json"
    state_file.write_text(
        json.dumps(
            {
                "services": {
                    "ghs-keuangan-frontend": {
                        "consecutive_failures": 1,
                        "first_failure_ts": 100.0,
                        "last_error": "old failure",
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(healer, "HEALTH_STATUS_FILE", health_file)
    monkeypatch.setattr(healer, "HEAL_STATE_FILE", state_file)
    monkeypatch.setattr(healer, "STATE_DIR", tmp_path)
    monkeypatch.setattr(healer, "LOG_DIR", tmp_path)
    monkeypatch.setattr(healer, "load_runner_specs", lambda: (sys.executable, {}))
    monkeypatch.setattr(healer, "log_heal", lambda *_args, **_kwargs: None)

    with patch.object(healer, "run_user_unit_restart") as mock_restart:
        with pytest.raises(SystemExit) as exc_info:
            healer.main()

    assert exc_info.value.code == 0
    mock_restart.assert_not_called()
    state = json.loads(state_file.read_text(encoding="utf-8"))
    assert state["services"]["ghs-keuangan-frontend"]["consecutive_failures"] == 0
    assert state["services"]["ghs-keuangan-frontend"]["last_result"] == "healthy"


@pytest.mark.parametrize(
    ("restart_ok", "expected_exit", "expected_failures"),
    [(False, 1, 1), (True, 0, 0)],
)
def test_self_heal_main_records_post_restart_result(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    restart_ok: bool,
    expected_exit: int,
    expected_failures: int,
) -> None:
    health_file = tmp_path / "health.json"
    health_file.write_text(
        json.dumps(
            {
                "critical": {},
                "optional": {
                    "ghs-keuangan-frontend": {
                        "status": "warning",
                        "unit_installed": True,
                        "port": 3008,
                        "health_path": "/",
                    }
                },
            }
        ),
        encoding="utf-8",
    )
    state_file = tmp_path / "heal-state.json"
    state_file.write_text(json.dumps({"services": {}}), encoding="utf-8")
    monkeypatch.setattr(healer, "HEALTH_STATUS_FILE", health_file)
    monkeypatch.setattr(healer, "HEAL_STATE_FILE", state_file)
    monkeypatch.setattr(healer, "STATE_DIR", tmp_path)
    monkeypatch.setattr(healer, "LOG_DIR", tmp_path)
    monkeypatch.setattr(healer, "load_runner_specs", lambda: (sys.executable, {}))
    monkeypatch.setattr(healer, "log_heal", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(healer.time, "time", lambda: 1_000_000.0)

    with patch.object(
        healer,
        "run_user_unit_restart",
        return_value=(restart_ok, "" if restart_ok else "health probe failed"),
    ) as restart:
        with pytest.raises(SystemExit) as exc_info:
            healer.main()

    assert exc_info.value.code == expected_exit
    restart.assert_called_once_with(
        "ghs-keuangan-frontend.service",
        service_name="ghs-keuangan-frontend",
    )
    state = json.loads(state_file.read_text(encoding="utf-8"))
    assert state["services"]["ghs-keuangan-frontend"]["consecutive_failures"] == expected_failures


@pytest.mark.parametrize("valid_json", [False, True])
def test_self_heal_main_fails_closed_for_missing_or_invalid_health_status(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    valid_json: bool,
) -> None:
    health_file = tmp_path / "health.json"
    if valid_json:
        health_file.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(healer, "HEALTH_STATUS_FILE", health_file)
    monkeypatch.setattr(healer, "log_heal", lambda *_args, **_kwargs: None)

    with pytest.raises(SystemExit) as exc_info:
        healer.main()

    assert exc_info.value.code == 1


def test_self_heal_runner_start_handles_success_and_timeout() -> None:
    with patch.object(healer.subprocess, "run") as mock_run:
        mock_run.return_value.returncode = 0
        mock_run.return_value.stdout = "started"
        mock_run.return_value.stderr = ""
        assert healer.run_batch_runner_start(sys.executable, ["legal"]) == (True, "started")

        mock_run.side_effect = subprocess.TimeoutExpired("mcp_servers.py", 160)
        ok, output = healer.run_batch_runner_start(sys.executable, ["legal"])

    assert ok is False
    assert "Timeout" in output


def test_evaluate_target_detects_modular_tool_mismatch() -> None:
    manifest_map = {"mcp-core-server": {"id": "core", "port": 8002, "expected_tools": 20, "ops_mode": "unit"}}
    cfg = {"port": 8002, "type": "http", "health_path": "/health", "probe_timeout": 2.0}
    with (
        patch.object(monitor, "check_port", return_value=True),
        patch.object(
            monitor,
            "check_http_json",
            return_value=(True, {"status": "ok", "tools_available": 19}),
        ),
    ):
        entry = monitor._evaluate_target(
            "mcp-core-server",
            cfg,
            "critical",
            manifest_map,
            enable_ai_triage=False,
            force_ai_triage=False,
        )

    assert entry["status"] == "critical"
    assert entry["health_data"] == {"tools_available": 19, "expected_tools": 20}
    assert "tools_available=19 (expected=20)" in entry["diagnosis"]["root_cause"]
