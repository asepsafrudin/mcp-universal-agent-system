"""Tes pemindai kredensial hardcoded + mekanisme baseline (gerbang `make lint`)."""

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts" / "ops"))

import scan_secrets  # noqa: E402


def _scan(tmp_path: Path, content: str, name: str = "sample.py"):
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    return scan_secrets.scan_file(path, root=tmp_path)


def test_detects_env_fallback_literal(tmp_path):
    findings = _scan(tmp_path, 'A = os.environ.get("APP_PASSWORD", "Sup3rS3cret!")\n')  # pragma: allowlist secret
    assert [(item.rule, item.name) for item in findings] == [("ENV_FALLBACK", "APP_PASSWORD")]


def test_ignores_interpolation_numbers_and_dummies(tmp_path):
    content = (
        'A = os.environ.get("DB_PASSWORD", "${DB_PASSWORD}")\n'
        'B = os.environ.get("AI_MAX_TOKENS", "4096")\n'
        'C = os.environ.get("CREDENTIALS_PATH", "/tmp/creds.json")\n'
        'D = os.environ.get("SESSION_SECRET", "dev-insecure-change-me")\n'
    )
    assert _scan(tmp_path, content) == []


def test_ignores_comment_and_allowlist(tmp_path):
    content = (
        '# A = os.environ.get("APP_PASSWORD", "Sup3rS3cret!")\n'  # pragma: allowlist secret
        'B = os.environ.get("APP_PASSWORD", "Sup3rS3cret!")  # pragma: allowlist secret\n'
    )
    assert _scan(tmp_path, content) == []


def test_detects_secret_literal_assignment(tmp_path):
    findings = _scan(tmp_path, 'WEBHOOK_SECRET = "abc123def456"\n')
    assert [(item.rule, item.name) for item in findings] == [("SECRET_LITERAL", "WEBHOOK_SECRET")]


def test_detects_nip_literal(tmp_path):
    findings = _scan(tmp_path, 'USER_NIP = "123456789012345678"\n')
    assert [item.rule for item in findings] == ["LONG_NUMERIC_ID"]


def test_baseline_suppresses_known_finding(tmp_path):
    path = tmp_path / "sample.py"
    path.write_text('WEBHOOK_SECRET = "abc123def456"\n', encoding="utf-8")
    baseline = tmp_path / "baseline.json"
    baseline.write_text(
        json.dumps(
            {
                "entries": [
                    {
                        "path": "sample.py",
                        "rule": "SECRET_LITERAL",
                        "name": "WEBHOOK_SECRET",
                        "reason": "uji",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    assert scan_secrets.main(["--paths", str(path), "--baseline", str(baseline)]) == 0
    assert (
        scan_secrets.main(
            ["--paths", str(path), "--baseline", str(baseline), "--no-baseline"]
        )
        == 1
    )


def test_repository_baseline_is_consistent():
    """Baseline harus bisa dibaca dan tidak memuat entri ganda."""

    baseline_path = REPO_ROOT / "config" / "secret-scan-baseline.json"
    payload = json.loads(baseline_path.read_text(encoding="utf-8"))
    entries = payload["entries"]
    keys = [f"{item['path']}::{item['rule']}::{item['name']}" for item in entries]
    assert len(keys) == len(set(keys))
    for item in entries:
        assert item.get("reason"), f"entri baseline {item['path']} tanpa alasan"
