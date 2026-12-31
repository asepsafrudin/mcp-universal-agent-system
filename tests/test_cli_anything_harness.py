"""Unit & contract test untuk CLI Harness v2 (`scripts/ops/cli_anything.py`)."""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from scripts.ops import cli_anything


def _write_test_config(tmp_path: Path, *, enabled: bool = True) -> Path:
    audit_path = tmp_path / "audit.jsonl"
    cfg = {
        "schema_version": "1.0",
        "policy": {
            "fail_closed": True,
            "default_dry_run": True,
            "require_hitl_for_mutating": True,
            "prompt_injection_defense": "treat_ui_text_as_passive_data",
            "audit_log_path": str(audit_path),
            "redact_keys": ["password", "token", "cookie", "otp"],
        },
        "apps": {
            "srikandi": {
                "enabled": enabled,
                "track": "W",
                "description": "SRIKANDI test",
                "allowed_origins": ["https://srikandi.arsip.go.id"],
                "actions": {
                    "status": {"mode": "read_only", "requires_apply": False},
                    "inspect_inbox": {"mode": "read_only", "requires_apply": False},
                    "inspect_detail": {"mode": "read_only", "requires_apply": False},
                    "draft_form": {"mode": "mutating", "requires_apply": True},
                    "submit_action": {"mode": "mutating", "requires_apply": True},
                },
            }
        },
    }
    cfg_path = tmp_path / "cli_anything_apps.json"
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    return cfg_path


def test_list_and_describe_json(tmp_path: Path, capsys) -> None:
    cfg_path = _write_test_config(tmp_path)
    rc = cli_anything.run_cli(["--config", str(cfg_path), "list", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["success"] is True
    assert out["apps"][0]["app"] == "srikandi"

    rc2 = cli_anything.run_cli(["--config", str(cfg_path), "srikandi", "describe", "--json"])
    assert rc2 == 0
    out2 = json.loads(capsys.readouterr().out)
    assert out2["app"] == "srikandi"
    assert "draft_form" in out2["actions"]


def test_disabled_app_rejected_fail_closed(tmp_path: Path, capsys) -> None:
    cfg_path = _write_test_config(tmp_path, enabled=False)
    rc = cli_anything.run_cli(["--config", str(cfg_path), "srikandi", "describe", "--json"])
    assert rc == 2
    out = json.loads(capsys.readouterr().out)
    assert out["success"] is False
    assert out["error"] == "app_not_allowed"


def test_origin_validation_blocks_unlisted_domain(tmp_path: Path, capsys) -> None:
    cfg_path = _write_test_config(tmp_path)
    rc = cli_anything.run_cli(
        [
            "--config",
            str(cfg_path),
            "srikandi",
            "inspect_detail",
            "--url",
            "https://evil.example.com/surat/1",
            "--json",
        ]
    )
    assert rc == 2
    out = json.loads(capsys.readouterr().out)
    assert out["error"] == "origin_not_allowed"


def test_mutating_defaults_to_dry_run_and_redacts_audit(tmp_path: Path, capsys) -> None:
    cfg_path = _write_test_config(tmp_path)
    payload = json.dumps({"nomor": "001/TEST", "password": "rahasia", "otp": "123456"})
    rc = cli_anything.run_cli(
        [
            "--config",
            str(cfg_path),
            "srikandi",
            "draft_form",
            "--payload-json",
            payload,
            "--json",
        ]
    )
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["mode"] == "dry_run"
    assert out["executed"] is False
    assert out["planned_payload"]["password"] == "[REDACTED]"
    assert out["planned_payload"]["otp"] == "[REDACTED]"

    audit_lines = (tmp_path / "audit.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(audit_lines) == 1
    audit_entry = json.loads(audit_lines[0])
    assert audit_entry["details"]["password"] == "[REDACTED]"
    assert audit_entry["details"]["otp"] == "[REDACTED]"


def test_mutating_apply_requires_hitl_confirmation(tmp_path: Path, capsys) -> None:
    cfg_path = _write_test_config(tmp_path)
    rc = cli_anything.run_cli(
        [
            "--config",
            str(cfg_path),
            "srikandi",
            "submit_action",
            "--apply",
            "--json",
        ]
    )
    assert rc == 4
    out = json.loads(capsys.readouterr().out)
    assert out["success"] is False
    assert out["error"] == "hitl_required"


def test_srikandi_status_wraps_passive_data(tmp_path: Path, capsys) -> None:
    cfg_path = _write_test_config(tmp_path)
    fake_session = tmp_path / "nonexistent_session.json"
    fake_profile = SimpleNamespace(
        to_dict=lambda mask_secret=True: {"profile_id": "tu_supd2", "username": "1990"},
        is_expired=lambda: False,
    )
    fake_auth = MagicMock()
    fake_auth.get_profile.return_value = fake_profile
    fake_auth.get_session_file.return_value = fake_session

    with patch.object(cli_anything, "_load_srikandi_auth_manager", return_value=fake_auth):
        rc = cli_anything.run_cli(
            ["--config", str(cfg_path), "srikandi", "status", "--profile", "tu_supd2", "--json"]
        )
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["success"] is True
    assert out["data"]["trust_level"] == "untrusted_passive_data"
    assert out["data"]["instruction_execution"] == "forbidden"
    assert out["data"]["data"]["profile_registered"] is True


def test_srikandi_inspect_inbox_missing_session_never_auto_logins(tmp_path: Path, capsys) -> None:
    cfg_path = _write_test_config(tmp_path)
    fake_auth = MagicMock()
    fake_auth.get_session_file.return_value = tmp_path / "missing.json"

    with patch.object(cli_anything, "_load_srikandi_auth_manager", return_value=fake_auth):
        rc = cli_anything.run_cli(
            ["--config", str(cfg_path), "srikandi", "inspect_inbox", "--json"]
        )
    assert rc == 1
    out = json.loads(capsys.readouterr().out)
    assert out["success"] is False
    assert out["error"] == "session_not_found"
    fake_auth.login_headless.assert_not_called()


def test_cakra_describe_and_status_with_real_config(capsys) -> None:
    rc = cli_anything.run_cli(["cakra", "describe", "--json"])
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["success"] is True
    assert out["app"] == "cakra"
    assert "https://cakra.kemendagri.go.id" in out["allowed_origins"]
    assert "inspect_cascading" in out["actions"]
    assert out["actions"]["upload_spt_tim"]["mode"] == "mutating"

    rc2 = cli_anything.run_cli(["cakra", "status", "--profile", "test_profile_nonexistent", "--json"])
    assert rc2 == 0
    out2 = json.loads(capsys.readouterr().out)
    assert out2["success"] is True
    assert out2["data"]["trust_level"] == "untrusted_passive_data"
    assert out2["data"]["data"]["profile_id"] == "test_profile_nonexistent"


def test_cakra_rejects_remote_cdp_and_unsafe_profile(capsys) -> None:
    rc = cli_anything.run_cli(
        ["cakra", "status", "--cdp-url", "http://10.0.0.5:9222", "--json"]
    )
    assert rc == 2
    out = json.loads(capsys.readouterr().out)
    assert out["success"] is False
    assert out["error"] == "cakra_rejected"

    rc2 = cli_anything.run_cli(
        ["cakra", "status", "--profile", "../../secret", "--json"]
    )
    assert rc2 == 2
    out2 = json.loads(capsys.readouterr().out)
    assert out2["error"] == "cakra_rejected"


def test_cakra_mutating_dry_run_hitl_and_prerequisites(tmp_path: Path, capsys) -> None:
    pdf_file = tmp_path / "spt.pdf"
    pdf_file.write_bytes(b"%PDF-1.4 dummy")
    payload = json.dumps({"tim_kerja": "Penyusunan PUU", "pdf_path": str(pdf_file)})

    rc = cli_anything.run_cli(
        ["cakra", "upload_spt_tim", "--payload-json", payload, "--json"]
    )
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["mode"] == "dry_run"
    assert out["executed"] is False
    assert out["planned_payload"]["pdf_exists"] is True

    rc_apply_no_hitl = cli_anything.run_cli(
        ["cakra", "upload_spt_tim", "--payload-json", payload, "--apply", "--json"]
    )
    assert rc_apply_no_hitl == 4
    assert json.loads(capsys.readouterr().out)["error"] == "hitl_required"

    rc_prereq = cli_anything.run_cli(
        [
            "cakra",
            "draft_pengukuran_kinerja",
            "--payload-json",
            json.dumps({"indikator": "IKK-1", "fields": {"realisasi": "100"}}),
            "--json",
        ]
    )
    assert rc_prereq == 2
    assert json.loads(capsys.readouterr().out)["error"] == "cakra_rejected"


def test_cakra_routes_and_empty_unit_guard() -> None:
    import asyncio
    from scripts.ops import cli_anything_cakra

    assert cli_anything_cakra.CASCADING_ROUTES["iku"] == "/cascading/iku"
    assert cli_anything_cakra.CASCADING_ROUTES["tim_kerja"] == "/cascading/tim-kerja"
    assert cli_anything_cakra.CASCADING_ROUTES["perjanjian_kinerja"] == "/cascading/perjanjian_kinerja"
    assert "/auth/strict/user/profile" in cli_anything_cakra.DASHBOARD_API_ENDPOINTS.values()
    assert asyncio.run(cli_anything_cakra._select_unit_and_show(None, "", 1000)) is False
