"""
Unit tests for TASK-166: honest `generate_app` / `deploy_app` behavior.

- `deploy_app` must fail loudly (no fake success string).
- `generate_app` must produce a runnable, storage-isolated scaffold and must
  never claim a deployment.
"""
import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "mcp-unified"))

import pytest

from integrations.development.tools import deploy_app, generate_app


def test_deploy_app_raises_not_implemented():
    """TASK-166: deploy_app must NOT return a fake '🚀 ... deployed ...' string."""
    with pytest.raises(NotImplementedError):
        deploy_app("demo-app", platform="local")


def test_generate_app_creates_runnable_scaffold(tmp_path):
    result = generate_app("demo-app", port=5099, output_dir=tmp_path)

    assert result["status"] == "scaffolded"
    assert result["experimental"] is True

    app_dir = Path(result["app_dir"])
    assert (app_dir / "app.py").exists()
    assert (app_dir / "requirements.txt").exists()

    # The returned payload must never claim a deployment.
    for value in result.values():
        assert "deployed" not in str(value).lower()

    # The generated scaffold must be valid Python.
    ast.parse((app_dir / "app.py").read_text(encoding="utf-8"))


def test_generate_app_default_output_is_storage_isolated():
    from integrations.development.tools import DEFAULT_OUTPUT_DIR

    assert "storage" in str(DEFAULT_OUTPUT_DIR)
