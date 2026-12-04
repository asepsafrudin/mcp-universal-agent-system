"""Regresi susulan TASK-345: binding ``WORKSPACE_ROOT`` pada ``servers.core.tools.shell``.

Bug yang dijaga: ``shell.py`` dulu menyalin ``WORKSPACE_ROOT`` *by value* saat import
(``from servers.security_primitives import WORKSPACE_ROOT``). Modul yang pertama kali
ter-import di dalam jendela patch (mis. fixture ``test_dev_tools.dev_env``) mengunci root
sementara secara permanen, sehingga tes berikutnya melihat ``/tmp/pytest-*`` dan gate
menjadi bergantung urutan berkas:

    pytest servers/tests/test_dev_tools.py servers/tests/test_agent_framework_registry.py
    → 1 failed (assert _REPO + '' in '/tmp/pytest-of-aseps/.../ws')

Kontrak yang ditegakkan di sini:
1. Tidak ada salinan statis ``WORKSPACE_ROOT`` di namespace modul (anti-snapshot).
2. ``shell._workspace_root()`` dan atribut kompatibilitas ``shell.WORKSPACE_ROOT``
   selalu mengikuti ``security_primitives.WORKSPACE_ROOT``.
3. ``pwd`` benar-benar dieksekusi pada root terkini dan kembali normal setelah patch
   dipulihkan (simulasi kebocoran lintas-berkas tes).
"""
from __future__ import annotations

from pathlib import Path

import asyncio

from servers import security_primitives as sp
from servers.core.tools import shell

# Root repo diturunkan dari lokasi berkas agar tes portabel
# (CI memakai /home/runner/work/...). TASK-347 Fase E.
_REPO = str(Path(__file__).resolve().parents[2])


def test_tidak_menyimpan_snapshot_workspace_root() -> None:
    assert "WORKSPACE_ROOT" not in vars(shell), (
        "shell.py kembali menyimpan snapshot WORKSPACE_ROOT saat import; "
        "baca security_primitives.WORKSPACE_ROOT secara dinamis"
    )


def test_root_mengikuti_patch_dinamis(tmp_path, monkeypatch) -> None:
    root = tmp_path / "ws"
    root.mkdir()
    monkeypatch.setattr(sp, "WORKSPACE_ROOT", root)

    assert shell._workspace_root() == root
    # Atribut kompatibilitas (dipakai servers/tests/security/test_phase1_core_boundary.py)
    # tetap hidup, tetapi harus mengikuti nilai terbaru.
    assert shell.WORKSPACE_ROOT == root


def test_pwd_mengikuti_root_dan_pulih_setelah_patch(tmp_path, monkeypatch) -> None:
    root = tmp_path / "ws"
    root.mkdir()

    with monkeypatch.context() as mp:
        mp.setattr(sp, "WORKSPACE_ROOT", root)
        res = asyncio.run(shell._run_shell_impl("pwd", user_context="test_binding"))
        assert res["success"] is True, res
        assert res["stdout"].strip() == str(root)

    res = asyncio.run(shell._run_shell_impl("pwd", user_context="test_binding"))
    assert res["success"] is True, res
    assert res["stdout"].strip() == str(sp.WORKSPACE_ROOT)
