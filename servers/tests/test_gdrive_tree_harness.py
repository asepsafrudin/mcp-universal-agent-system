"""Tes dry-run, updater fail-closed, dan orkestrasi pohon GDrive."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from servers import security_primitives
from servers.base import tool_registry
from servers.core import main as core_main
from servers.core.tools import gdrive_tree

ROOT = Path(__file__).resolve().parents[2]
PROJECT_RELATIVE = Path("workspace/Gdrive-sync/dokumentasi-produk-hukum-kebijakan")


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


generate_tree = _load_module(
    "gdrive_generate_tree_test",
    ROOT / PROJECT_RELATIVE / "generate_tree.py",
)
update_readme_tree = _load_module(
    "gdrive_update_readme_tree_test",
    ROOT / PROJECT_RELATIVE / "update_readme_tree.py",
)


class FakeDriveFiles:
    def __init__(self, tree: dict[str, list[dict]]):
        self.tree = tree
        self.parent_id = ""

    def list(self, **kwargs):
        self.parent_id = kwargs["q"].split("'")[1]
        return self

    def execute(self):
        return {"files": self.tree.get(self.parent_id, [])}


class FakeDriveService:
    def __init__(self, tree: dict[str, list[dict]]):
        self._files = FakeDriveFiles(tree)

    def files(self):
        return self._files


class FakeWorkspaceOps:
    def __init__(self, tree: dict[str, list[dict]]):
        self.drive_service = FakeDriveService(tree)


def test_render_tree_sorts_folders_before_files_and_recurses():
    ops = FakeWorkspaceOps(
        {
            "root": [
                {"id": "z-file", "name": "z.pdf", "mimeType": "application/pdf"},
                {
                    "id": "folder-b",
                    "name": "B",
                    "mimeType": "application/vnd.google-apps.folder",
                },
                {
                    "id": "folder-a",
                    "name": "A",
                    "mimeType": "application/vnd.google-apps.folder",
                },
                {"id": "a-file", "name": "a.pdf", "mimeType": "application/pdf"},
            ],
            "folder-a": [
                {"id": "nested", "name": "nested.pdf", "mimeType": "application/pdf"}
            ],
        }
    )

    rendered = generate_tree.render_tree(ops, "root")

    assert rendered.splitlines() == [
        "Dokumentasi Produk Hukum dan Kebijakan",
        "├── A",
        "│   └── nested.pdf",
        "├── B",
        "├── a.pdf",
        "└── z.pdf",
    ]


def test_generate_tree_dry_run_does_not_write_output(tmp_path, monkeypatch, capsys):
    output = tmp_path / "tree_output.txt"
    monkeypatch.setattr(generate_tree, "OUTPUT_FILE", output)
    monkeypatch.setattr(generate_tree, "load_dotenv", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        generate_tree,
        "GoogleWorkspaceOps",
        lambda: FakeWorkspaceOps({"root": []}),
    )

    assert generate_tree.main(["--dry-run"]) == 0

    captured = capsys.readouterr()
    assert (captured.out or captured.err).strip() == "Dokumentasi Produk Hukum dan Kebijakan"
    assert not output.exists()


def test_generate_tree_apply_replaces_output_atomically(tmp_path, monkeypatch):
    output = tmp_path / "tree_output.txt"
    output.write_text("old tree", encoding="utf-8")
    monkeypatch.setattr(generate_tree, "OUTPUT_FILE", output)
    monkeypatch.setattr(generate_tree, "load_dotenv", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(
        generate_tree,
        "GoogleWorkspaceOps",
        lambda: FakeWorkspaceOps({"root": []}),
    )

    assert generate_tree.main([]) == 0

    assert output.read_text(encoding="utf-8") == "Dokumentasi Produk Hukum dan Kebijakan"
    assert sorted(path.name for path in tmp_path.iterdir()) == ["tree_output.txt"]


def _readme_with_tree(tree: str = "old tree") -> str:
    return (
        "# Header\n<details>\n"
        "<summary><b>Klik untuk melihat Struktur Lengkap</b></summary>\n"
        "\n```text\n"
        f"{tree}\n"
        "```\n</details>\n"
    )


def test_tree_readme_replacement_requires_exactly_one_valid_target():
    result = update_readme_tree.render_updated_readme(_readme_with_tree(), "new tree\n")
    assert "new tree" in result
    assert "old tree" not in result

    with pytest.raises(ValueError, match="ditemukan 0 target"):
        update_readme_tree.render_updated_readme("# no tree block", "new tree")
    with pytest.raises(ValueError, match="ditemukan 2 target"):
        update_readme_tree.render_updated_readme(
            _readme_with_tree() + _readme_with_tree(), "new tree"
        )
    with pytest.raises(ValueError, match="kosong"):
        update_readme_tree.render_updated_readme(_readme_with_tree(), " \n")


def test_tree_readme_check_and_dry_run_never_write(tmp_path, capsys):
    readme = tmp_path / "README.md"
    tree = tmp_path / "tree_output.txt"
    original = _readme_with_tree()
    readme.write_text(original, encoding="utf-8")
    tree.write_text("new tree", encoding="utf-8")

    assert update_readme_tree.update_readme(readme, tree, check_only=True) is False
    assert update_readme_tree.update_readme(readme, tree, dry_run=True) is False
    assert readme.read_text(encoding="utf-8") == original
    captured = capsys.readouterr()
    assert "Target blok struktur README valid." in (captured.out + captured.err)


def test_tree_readme_verification_detects_drift():
    assert update_readme_tree.verify_readme_tree(
        _readme_with_tree("new tree"), "new tree"
    )
    with pytest.raises(ValueError, match="tidak identik"):
        update_readme_tree.verify_readme_tree(_readme_with_tree("old tree"), "new tree")


def test_tree_readme_apply_is_idempotent(tmp_path):
    readme = tmp_path / "README.md"
    tree = tmp_path / "tree_output.txt"
    readme.write_text(_readme_with_tree(), encoding="utf-8")
    tree.write_text("new tree", encoding="utf-8")

    assert update_readme_tree.update_readme(readme, tree) is True
    updated = readme.read_text(encoding="utf-8")
    assert update_readme_tree.update_readme(readme, tree) is False
    assert readme.read_text(encoding="utf-8") == updated
    assert sorted(path.name for path in tmp_path.iterdir()) == ["README.md", "tree_output.txt"]


@pytest.fixture
def tree_tool_env(tmp_path, monkeypatch):
    project = tmp_path / PROJECT_RELATIVE
    project.mkdir(parents=True)
    generator = project / "generate_tree.py"
    updater = project / "update_readme_tree.py"
    generator.write_text("# generator\n", encoding="utf-8")
    updater.write_text("# updater\n", encoding="utf-8")
    monkeypatch.setattr(security_primitives, "WORKSPACE_ROOT", tmp_path)

    calls = []
    responses = []

    async def fake_run_exec_guarded(argv, *, cwd, timeout, max_output_bytes):
        calls.append(
            {
                "argv": list(argv),
                "cwd": cwd,
                "timeout": timeout,
                "max_output_bytes": max_output_bytes,
            }
        )
        return responses.pop(0) if responses else {
            "returncode": 0,
            "stdout": "stage ok",
            "stderr": "",
            "timed_out": False,
            "truncated": False,
            "elapsed_ms": 10,
        }

    monkeypatch.setattr(gdrive_tree, "run_exec_guarded", fake_run_exec_guarded)
    saved_tools = dict(tool_registry._tools)
    try:
        yield {
            "root": tmp_path,
            "project": project,
            "generator": generator,
            "updater": updater,
            "calls": calls,
            "responses": responses,
        }
    finally:
        tool_registry._tools = saved_tools


@pytest.mark.asyncio
async def test_tree_tool_dry_run_executes_only_fixed_generator(tree_tool_env):
    assert "servers.core.tools.gdrive_tree" in core_main.TOOL_MODULES
    assert core_main.TOOL_REQUIRED_CAPABILITY["gdrive_tree_refresh"] == "admin_system"

    result = await tool_registry.execute_tool("gdrive_tree_refresh", {})

    assert result.success is True
    assert result.data["mode"] == "dry-run"
    assert result.data["completed_stages"] == ["preview_tree"]
    assert result.data["_security_context"]["untrusted_external_data"] is True
    assert [call["argv"] for call in tree_tool_env["calls"]] == [
        [sys.executable, str(tree_tool_env["generator"]), "--dry-run"]
    ]


@pytest.mark.asyncio
async def test_tree_tool_apply_runs_preflight_generation_and_update(tree_tool_env):
    result = await tool_registry.execute_tool(
        "gdrive_tree_refresh",
        {"dry_run": False, "timeout_sec": 120},
    )

    assert result.success is True
    assert result.data["mode"] == "apply"
    assert result.data["completed_stages"] == [
        "preflight_readme",
        "generate_tree",
        "update_readme_tree",
        "verify_readme",
    ]
    assert [call["argv"] for call in tree_tool_env["calls"]] == [
        [sys.executable, str(tree_tool_env["updater"]), "--check"],
        [sys.executable, str(tree_tool_env["generator"])],
        [sys.executable, str(tree_tool_env["updater"])],
        [sys.executable, str(tree_tool_env["updater"]), "--verify"],
    ]
    assert all(call["cwd"] == tree_tool_env["project"] for call in tree_tool_env["calls"])


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "payload",
    [
        {"dry_run": "false"},
        {"timeout_sec": True},
        {"timeout_sec": 0},
        {"script_path": "/tmp/other.py"},
        {"args": ["--anything"]},
    ],
)
async def test_tree_tool_rejects_arbitrary_or_invalid_inputs(tree_tool_env, payload):
    result = await tool_registry.execute_tool("gdrive_tree_refresh", payload)

    assert result.success is False
    assert result.error_code == "ARGUMENT_NOT_ALLOWED"
    assert tree_tool_env["calls"] == []


@pytest.mark.asyncio
async def test_tree_tool_stops_on_preflight_failure_and_reports_partial_update(
    tree_tool_env,
):
    tree_tool_env["responses"].append(
        {
            "returncode": 1,
            "stdout": "",
            "stderr": "README anchor missing",
            "timed_out": False,
            "truncated": False,
            "elapsed_ms": 10,
        }
    )
    preflight = await tool_registry.execute_tool(
        "gdrive_tree_refresh",
        {"dry_run": False},
    )
    assert preflight.success is False
    assert preflight.error_code == "TREE_PREFLIGHT_FAILED"
    assert tree_tool_env["calls"][-1]["argv"][-1] == "--check"
    assert preflight.context["partial_changes"] == []

    tree_tool_env["responses"].extend(
        [
            {
                "returncode": 0,
                "stdout": "",
                "stderr": "",
                "timed_out": False,
                "truncated": False,
                "elapsed_ms": 10,
            },
            {
                "returncode": 0,
                "stdout": "",
                "stderr": "",
                "timed_out": False,
                "truncated": False,
                "elapsed_ms": 10,
            },
            {
                "returncode": 1,
                "stdout": "",
                "stderr": "README write failed",
                "timed_out": False,
                "truncated": False,
                "elapsed_ms": 10,
            },
        ]
    )
    partial = await tool_registry.execute_tool(
        "gdrive_tree_refresh",
        {"dry_run": False},
    )
    assert partial.success is False
    assert partial.error_code == "PARTIAL_TREE_UPDATE"
    assert partial.context["partial_changes"] == ["tree_output.txt"]


@pytest.mark.asyncio
async def test_tree_tool_reports_uncertain_file_when_update_times_out(tree_tool_env):
    tree_tool_env["responses"].extend(
        [
            {
                "returncode": 0,
                "stdout": "",
                "stderr": "",
                "timed_out": False,
                "truncated": False,
                "elapsed_ms": 10,
            },
            {
                "returncode": 0,
                "stdout": "",
                "stderr": "",
                "timed_out": False,
                "truncated": False,
                "elapsed_ms": 10,
            },
            {
                "returncode": -9,
                "stdout": "",
                "stderr": "",
                "timed_out": True,
                "truncated": False,
                "elapsed_ms": 610_000,
            },
        ]
    )

    result = await tool_registry.execute_tool(
        "gdrive_tree_refresh",
        {"dry_run": False},
    )

    assert result.success is False
    assert result.error_code == "SANDBOX_TIMEOUT"
    assert result.context["partial_changes"] == [
        "tree_output.txt",
        "README.md (status uncertain)",
    ]
