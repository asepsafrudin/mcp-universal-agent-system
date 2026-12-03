"""Suite uji fungsional, batas keamanan, audit, dan RBAC tool dev Fase 2 (TASK-345).

Menguji ``run_tests`` dan ``run_lint`` pada ``servers/core/tools/dev_tasks.py`` serta
penegakan ``TOOL_REQUIRED_CAPABILITY`` di ``servers/core/main.py``.
"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from servers import capability_guard, identity_rbac, security_primitives
from servers.base import ToolResult, discover_tools, tool_registry
from servers.core import main as core_main


@pytest.fixture
def dev_env(tmp_path, monkeypatch):
    """Workspace uji sementara dengan audit log terisolasi dan pemulihan registry."""
    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "config" / "env").mkdir(parents=True)
    (ws / "config" / "env" / ".env.core").write_text("POSTGRES_PASSWORD=rahasia\n", encoding="utf-8")
    (ws / ".env").write_text("API_KEY=rahasia\n", encoding="utf-8")

    audit_log = ws / "logs" / "devtools-audit.log"
    monkeypatch.setattr(security_primitives, "WORKSPACE_ROOT", ws)

    saved = dict(tool_registry._tools)
    try:
        yield {"ws": ws, "audit_log": audit_log, "registry": tool_registry}
    finally:
        tool_registry._tools = saved


class TestRunTestsExecutionAndGuards:
    @pytest.mark.asyncio
    async def test_pytest_hijau_dan_merah_serta_filter_keyword_dan_redaksi(self, dev_env) -> None:
        await discover_tools(["servers.core.tools.dev_tasks"])
        ws: Path = dev_env["ws"]
        fake_pat = "ghp_" + "A" * 36
        test_file = ws / "test_contoh.py"
        test_file.write_text(
            f"def test_ok():\n    assert 1 + 1 == 2\n\n"
            f"def test_bocor():\n    print('{fake_pat}')\n    assert False\n",
            encoding="utf-8",
        )

        ok_res = await dev_env["registry"].execute_tool(
            "run_tests", {"targets": ["test_contoh.py"], "keyword": "test_ok"}
        )
        assert ok_res.success is True
        assert ok_res.data["passed_run"] is True
        assert ok_res.data["returncode"] == 0

        fail_res = await dev_env["registry"].execute_tool(
            "run_tests", {"targets": ["test_contoh.py::test_bocor"]}
        )
        assert fail_res.success is True
        assert fail_res.data["passed_run"] is False
        assert fail_res.data["returncode"] != 0
        assert fake_pat not in fail_res.data["stdout"]
        assert "<REDACTED>" in fail_res.data["stdout"]

        lines = dev_env["audit_log"].read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 2
        records = [json.loads(ln) for ln in lines]
        assert [r["returncode"] for r in records] == [0, fail_res.data["returncode"]]
        assert all(r["tool"] == "run_tests" and r["success"] is True for r in records)

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "payload,expected_code",
        [
            ({"runner": "sh"}, "TESTS_NOT_CONFIGURED"),
            ({"runner": "npm_test"}, "TESTS_NOT_CONFIGURED"),
            ({"targets": ["-o", "console_output_style=classic"]}, "ARGUMENT_NOT_ALLOWED"),
            ({"targets": ["--rootdir=/etc"]}, "ARGUMENT_NOT_ALLOWED"),
            ({"targets": ["test_contoh.py::bad;rm"]}, "ARGUMENT_NOT_ALLOWED"),
            ({"keyword": "-c /etc/passwd"}, "ARGUMENT_NOT_ALLOWED"),
            ({"timeout_sec": 0}, "ARGUMENT_NOT_ALLOWED"),
            ({"timeout_sec": 301}, "ARGUMENT_NOT_ALLOWED"),
            ({"timeout_sec": True}, "ARGUMENT_NOT_ALLOWED"),
            ({"targets": [".env"]}, "SECRET_PATH"),
            ({"targets": ["config/env/.env.core"]}, "SECRET_PATH"),
            ({"cwd": "config/env"}, "SECRET_PATH"),
            ({"targets": ["/etc/passwd"]}, "PATH_NOT_ALLOWED"),
            ({"targets": ["tidak_ada.py"]}, "PATH_NOT_ALLOWED"),
        ],
    )
    async def test_guard_menolak_input_berbahaya_secara_fail_closed(
        self, dev_env, payload: dict, expected_code: str
    ) -> None:
        await discover_tools(["servers.core.tools.dev_tasks"])
        (dev_env["ws"] / "test_contoh.py").write_text("def test_x(): pass\n", encoding="utf-8")
        res = await dev_env["registry"].execute_tool("run_tests", payload)
        assert res.success is False
        assert res.error_code == expected_code

    @pytest.mark.asyncio
    async def test_prefix_collision_direktori_ditolak(self, dev_env, tmp_path) -> None:
        await discover_tools(["servers.core.tools.dev_tasks"])
        # Buat direktori di luar ws & di luar /tmp? tmp_path berada di /tmp, jadi uji lewat
        # monkeypatch _TMP_ROOT ke subfolder terpisah untuk membuktikan anti prefix-collision.
        evil_sibling = Path(str(dev_env["ws"]) + "_evil")
        evil_sibling.mkdir()
        evil_file = evil_sibling / "test_evil.py"
        evil_file.write_text("def test_evil(): pass\n", encoding="utf-8")
        isolated_tmp = tmp_path / "allowed_tmp"
        isolated_tmp.mkdir()
        old_tmp = security_primitives._TMP_ROOT
        security_primitives._TMP_ROOT = isolated_tmp
        try:
            res = await dev_env["registry"].execute_tool("run_tests", {"targets": [str(evil_file)]})
        finally:
            security_primitives._TMP_ROOT = old_tmp
        assert res.success is False
        assert res.error_code == "PATH_NOT_ALLOWED"

    @pytest.mark.asyncio
    async def test_timeout_mengembalikan_sandbox_timeout_dan_audit(self, dev_env) -> None:
        await discover_tools(["servers.core.tools.dev_tasks"])
        slow = dev_env["ws"] / "test_lambat.py"
        slow.write_text("import time\ndef test_tidur():\n    time.sleep(5)\n", encoding="utf-8")
        res = await dev_env["registry"].execute_tool(
            "run_tests", {"targets": ["test_lambat.py"], "timeout_sec": 1}
        )
        assert res.success is False
        assert res.error_code == "SANDBOX_TIMEOUT"
        rec = json.loads(dev_env["audit_log"].read_text(encoding="utf-8").splitlines()[-1])
        assert rec["error_code"] == "SANDBOX_TIMEOUT" and rec["success"] is False


class TestRunLintExecutionAndGuards:
    @pytest.mark.asyncio
    async def test_ruff_bersih_dan_kotor_tanpa_mengubah_berkas(self, dev_env) -> None:
        await discover_tools(["servers.core.tools.dev_tasks"])
        ws: Path = dev_env["ws"]
        clean_py = ws / "bersih.py"
        clean_py.write_text("def tambah(a: int, b: int) -> int:\n    return a + b\n", encoding="utf-8")
        dirty_src = "import os\nimport sys\n\nx = 1\n"
        dirty_py = ws / "kotor.py"
        dirty_py.write_text(dirty_src, encoding="utf-8")

        ok_res = await dev_env["registry"].execute_tool("run_lint", {"targets": ["bersih.py"]})
        assert ok_res.success is True and ok_res.data["clean"] is True

        bad_res = await dev_env["registry"].execute_tool("run_lint", {"targets": ["kotor.py"]})
        assert bad_res.success is True and bad_res.data["clean"] is False
        assert "F401" in bad_res.data["stdout"]
        # Pastikan read-only (tidak menjalankan --fix)
        assert dirty_py.read_text(encoding="utf-8") == dirty_src

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "payload,expected_code",
        [
            ({"linter": "flake8"}, "TESTS_NOT_CONFIGURED"),
            ({"targets": ["--fix"]}, "ARGUMENT_NOT_ALLOWED"),
            ({"targets": ["bersih.py::fungsi"]}, "ARGUMENT_NOT_ALLOWED"),
            ({"targets": [".env"]}, "SECRET_PATH"),
        ],
    )
    async def test_run_lint_menolak_input_terlarang(
        self, dev_env, payload: dict, expected_code: str
    ) -> None:
        await discover_tools(["servers.core.tools.dev_tasks"])
        (dev_env["ws"] / "bersih.py").write_text("x = 1\n", encoding="utf-8")
        res = await dev_env["registry"].execute_tool("run_lint", payload)
        assert res.success is False and res.error_code == expected_code


class TestCoreHttpRbacEnforcement:
    @pytest.mark.parametrize(
        "email,role",
        [
            (None, identity_rbac.FunctionalRole.PUBLIC_RETAIL),
            ("{{LIBRECHAT_USER_EMAIL}}", identity_rbac.FunctionalRole.SUPERADMIN),
            ("publik@example.com", identity_rbac.FunctionalRole.PUBLIC_RETAIL),
            ("staf@satria.local", identity_rbac.FunctionalRole.STAF_UNIT),
        ],
    )
    def test_non_superadmin_ditolak_403_sebelum_eksekusi(self, monkeypatch, email, role) -> None:
        called = {"n": 0}

        async def _fake_exec(_name, _payload):
            called["n"] += 1
            return ToolResult.success({"ok": True})

        monkeypatch.delenv("MCP_API_TOKEN", raising=False)
        monkeypatch.setattr(core_main.tool_registry, "execute_tool", _fake_exec)
        monkeypatch.setattr(
            capability_guard,
            "capabilities_for_email",
            lambda em, **_kw: (
                frozenset()
                if not em or em.startswith("{{")
                else identity_rbac.ROLE_CAPABILITIES[role]
            ),
        )
        headers = {"X-User-Email": email} if email else {}
        client = TestClient(core_main.app, base_url="http://127.0.0.1")
        r1 = client.post("/tools/call", json={"tool": "run_tests", "payload": {}}, headers=headers)
        r2 = client.post(
            "/messages/",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "run_lint", "arguments": {}}},
            headers=headers,
        )
        assert r1.status_code == 403 and r2.status_code == 403
        assert called["n"] == 0

    def test_superadmin_diizinkan_pada_endpoint_http(self, monkeypatch) -> None:
        called = {"n": 0}

        async def _fake_exec(_name, _payload):
            called["n"] += 1
            return ToolResult.success({"clean": True})

        monkeypatch.delenv("MCP_API_TOKEN", raising=False)
        monkeypatch.setattr(core_main.tool_registry, "execute_tool", _fake_exec)
        monkeypatch.setattr(
            capability_guard,
            "capabilities_for_email",
            lambda _em, **_kw: identity_rbac.ROLE_CAPABILITIES[identity_rbac.FunctionalRole.SUPERADMIN],
        )
        client = TestClient(core_main.app, base_url="http://127.0.0.1")
        resp = client.post(
            "/tools/call",
            json={"tool": "run_lint", "payload": {}},
            headers={"X-User-Email": "admin@satria.local"},
        )
        assert resp.status_code == 200 and resp.json()["success"] is True
        assert called["n"] == 1


class TestApplyPatchExecutionAndGuards:
    @pytest.mark.asyncio
    async def test_dry_run_default_lalu_apply_atomik_dan_berkas_baru(self, dev_env) -> None:
        await discover_tools(["servers.core.tools.dev_tasks"])
        ws: Path = dev_env["ws"]
        target = ws / "app.py"
        awal = "# -- catatan lama\nx = 1\n"
        target.write_text(awal, encoding="utf-8")

        diff = (
            "--- a/app.py\n+++ b/app.py\n"
            "@@ -1,2 +1,2 @@\n"
            "-# -- catatan lama\n+# ++ catatan baru\n"
            " x = 1\n"
            "--- /dev/null\n+++ b/sub/baru.py\n"
            "@@ -0,0 +1,1 @@\n+y = 42\n"
        )
        # Default dry_run=True tidak menyentuh disk
        dry = await dev_env["registry"].execute_tool("apply_patch", {"patch": diff})
        assert dry.success is True
        assert dry.data == {
            "dry_run": True, "applied": False,
            "files_changed": ["app.py", "sub/baru.py"], "hunks": 2,
        }
        assert target.read_text(encoding="utf-8") == awal
        assert not (ws / "sub" / "baru.py").exists()

        # Eksekusi nyata dry_run=False
        applied = await dev_env["registry"].execute_tool("apply_patch", {"patch": diff, "dry_run": False})
        assert applied.success is True and applied.data["applied"] is True
        assert target.read_text(encoding="utf-8") == "# ++ catatan baru\nx = 1\n"
        assert (ws / "sub" / "baru.py").read_text(encoding="utf-8") == "y = 42\n"

        recs = [json.loads(ln) for ln in dev_env["audit_log"].read_text(encoding="utf-8").splitlines()]
        assert [r["dry_run"] for r in recs[-2:]] == [True, False]

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "patch_text,extra,expected_code",
        [
            ("", {}, "PATCH_CONTEXT_MISMATCH"),
            ("GIT binary patch\nliteral 4\n", {}, "PATCH_CONTEXT_MISMATCH"),
            ("--- a/app.py\n+++ b/app.py\n@@ -1,1 +1,1 @@\n-salah\n+x = 9\n", {"dry_run": False}, "PATCH_CONTEXT_MISMATCH"),
            ("--- a/.env\n+++ b/.env\n@@ -1,1 +1,1 @@\n-API_KEY=rahasia\n+API_KEY=baru\n", {}, "SECRET_PATH"),
            ("--- a/config/env/.env.core\n+++ b/config/env/.env.core\n@@ -1,1 +1,1 @@\n-a\n+b\n", {}, "SECRET_PATH"),
            ("--- a/../luar.py\n+++ b/../luar.py\n@@ -0,0 +1,1 @@\n+x=1\n", {}, "PATH_NOT_ALLOWED"),
            ('--- "a/\\056env"\n+++ "b/\\056env"\n@@ -1,1 +1,1 @@\n-a\n+b\n', {}, "PATH_NOT_ALLOWED"),
            ("--- /dev/null\n+++ b/.git/hooks/pre-commit\n@@ -0,0 +1,1 @@\n+id\n", {}, "PATH_NOT_ALLOWED"),
            ("new file mode 120000\n--- /dev/null\n+++ b/tautan\n@@ -0,0 +1,1 @@\n+/etc/passwd\n", {}, "PATH_NOT_ALLOWED"),
            ("--- a/app.py\n+++ b/app.py\n@@ -1,1 +1,1 @@\n-" + ("a" * 270_000) + "\n+b\n", {}, "ARGUMENT_NOT_ALLOWED"),
            ("--- a/app.py\n+++ b/app.py\n@@ -1,1 +1,1 @@\n-x = 1\n+x = 2\n", {"dry_run": "bukan_bool"}, "ARGUMENT_NOT_ALLOWED"),
        ],
    )
    async def test_apply_patch_fail_closed_tanpa_menulis_saat_ditolak(
        self, dev_env, patch_text: str, extra: dict, expected_code: str
    ) -> None:
        await discover_tools(["servers.core.tools.dev_tasks"])
        app_py = dev_env["ws"] / "app.py"
        app_py.write_text("x = 1\n", encoding="utf-8")
        res = await dev_env["registry"].execute_tool("apply_patch", {"patch": patch_text, **extra})
        assert res.success is False
        assert res.error_code == expected_code
        assert app_py.read_text(encoding="utf-8") == "x = 1\n"

    @pytest.mark.asyncio
    async def test_apply_patch_menolak_symlink_keluar_workspace(self, dev_env) -> None:
        await discover_tools(["servers.core.tools.dev_tasks"])
        link = dev_env["ws"] / "pintasan.py"
        link.symlink_to("/etc/hosts")
        diff = "--- a/pintasan.py\n+++ b/pintasan.py\n@@ -1,1 +1,1 @@\n-127.0.0.1\n+evil\n"
        res = await dev_env["registry"].execute_tool("apply_patch", {"patch": diff, "dry_run": False})
        assert res.success is False and res.error_code == "PATH_NOT_ALLOWED"


def _init_git_repo(repo_dir: Path) -> None:
    import subprocess

    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo_dir, check=True)
    subprocess.run(["git", "config", "user.email", "uji@satria.local"], cwd=repo_dir, check=True)
    subprocess.run(["git", "config", "user.name", "Penguji MCP"], cwd=repo_dir, check=True)


class TestGitToolsExecutionAndGuards:
    @pytest.mark.asyncio
    async def test_git_status_dan_git_commit_hanya_menyentuh_paths_eksplisit(self, dev_env) -> None:
        import subprocess

        await discover_tools(["servers.core.tools.dev_tasks"])
        ws: Path = dev_env["ws"]
        _init_git_repo(ws)
        (ws / "fitur.py").write_text("x = 10\n", encoding="utf-8")
        (ws / "sampingan.py").write_text("y = 20\n", encoding="utf-8")

        st_awal = await dev_env["registry"].execute_tool("git_status", {})
        assert st_awal.success is True
        assert st_awal.data["branch"] == "main"
        assert "fitur.py" in st_awal.data["untracked"]

        st_no_u = await dev_env["registry"].execute_tool("git_status", {"include_untracked": False})
        assert st_no_u.success is True and st_no_u.data["untracked"] == []

        # Stage sampingan.py lebih dulu untuk membuktikan git_commit hanya meng-commit fitur.py
        subprocess.run(["git", "add", "sampingan.py"], cwd=ws, check=True)
        cm = await dev_env["registry"].execute_tool(
            "git_commit", {"paths": ["fitur.py"], "message": "feat(core): tambah modul fitur uji"}
        )
        assert cm.success is True
        assert cm.data["branch"] == "main" and cm.data["files_committed"] == ["fitur.py"]
        assert len(cm.data["commit_sha"]) >= 7

        subj = subprocess.check_output(["git", "log", "-1", "--pretty=%s"], cwd=ws, text=True).strip()
        files = subprocess.check_output(["git", "show", "--name-only", "--format=", "HEAD"], cwd=ws, text=True).split()
        assert subj == "feat(core): tambah modul fitur uji"
        assert files == ["fitur.py"]

        st_akhir = await dev_env["registry"].execute_tool("git_status", {"include_untracked": False})
        assert st_akhir.data["staged"] == ["sampingan.py"]

    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "payload,expected_code",
        [
            ({"paths": ["fitur.py"], "message": "update cepat tanpa tipe"}, "ARGUMENT_NOT_ALLOWED"),
            ({"paths": ["fitur.py"], "message": "feat(core): selipkan --no-verify"}, "ARGUMENT_NOT_ALLOWED"),
            ({"paths": ["."], "message": "feat(core): larang titik"}, "ARGUMENT_NOT_ALLOWED"),
            ({"paths": ["-A"], "message": "feat(core): larang flag"}, "ARGUMENT_NOT_ALLOWED"),
            ({"paths": ["*.py"], "message": "feat(core): larang wildcard"}, "ARGUMENT_NOT_ALLOWED"),
            ({"paths": [".env"], "message": "feat(core): larang env"}, "SECRET_PATH"),
            ({"paths": ["config/env/.env.core"], "message": "feat(core): larang env core"}, "SECRET_PATH"),
            ({"paths": [".git/config"], "message": "feat(core): larang git config"}, "SECRET_PATH"),
            ({"paths": ["/etc/passwd"], "message": "feat(core): larang sistem"}, "PATH_NOT_ALLOWED"),
        ],
    )
    async def test_git_commit_menolak_input_terlarang(self, dev_env, payload: dict, expected_code: str) -> None:
        await discover_tools(["servers.core.tools.dev_tasks"])
        ws: Path = dev_env["ws"]
        _init_git_repo(ws)
        (ws / "fitur.py").write_text("x = 1\n", encoding="utf-8")
        res = await dev_env["registry"].execute_tool("git_commit", payload)
        assert res.success is False and res.error_code == expected_code

    @pytest.mark.asyncio
    async def test_git_commit_tetap_menjalankan_pre_commit_hook(self, dev_env) -> None:
        await discover_tools(["servers.core.tools.dev_tasks"])
        ws: Path = dev_env["ws"]
        _init_git_repo(ws)
        (ws / "fitur.py").write_text("x = 1\n", encoding="utf-8")
        hook = ws / ".git" / "hooks" / "pre-commit"
        hook.write_text("#!/bin/sh\necho 'hook menolak commit' >&2\nexit 1\n", encoding="utf-8")
        hook.chmod(0o755)

        res = await dev_env["registry"].execute_tool(
            "git_commit", {"paths": ["fitur.py"], "message": "feat(core): uji penolakan hook"}
        )
        assert res.success is False
        assert res.error_code == "ARGUMENT_NOT_ALLOWED"
        assert "hook menolak commit" in (res.error or "")
