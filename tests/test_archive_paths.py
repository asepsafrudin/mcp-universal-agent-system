"""Uji archive_paths.py (Fase 1 PRD v3.1): dry-run default, fail-closed, mode pemindahan."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "ops"))

import archive_paths as ap  # noqa: E402


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True, check=True).stdout


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.email", "t@localhost")
    _git(repo, "config", "user.name", "t")
    (repo / "src").mkdir()
    (repo / "src" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "keep").mkdir()
    (repo / "keep" / "a.txt").write_text("x", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "init")
    return repo


def _manifest(**over) -> dict:
    base = {
        "protected": ["keep"],
        "max_total_mb": 1,
        "moves": [{"source": "src", "dest": "archive/src", "mode": "archive_tracked"}],
    }
    base.update(over)
    return base


def test_protected_kosong_abort(tmp_path):
    plan, errors, _warnings = ap.validate(_manifest(protected=[]), _repo(tmp_path))
    assert plan == [] and "fail-closed" in errors[0]


def test_sumber_terproteksi_ditolak(tmp_path):
    repo = _repo(tmp_path)
    m = _manifest(moves=[{"source": "keep", "dest": "archive/keep", "mode": "archive_tracked"}])
    plan, errors, _warnings = ap.validate(m, repo)
    assert plan == [] and "terproteksi" in errors[0]


def test_rujukan_aktif_ditolak_dan_allowed_refs(tmp_path):
    repo = _repo(tmp_path)
    (repo / "keep" / "uses.py").write_text("# lihat src/__init__.py\n", encoding="utf-8")
    _git(repo, "add", "-A")
    plan, errors, _warnings = ap.validate(_manifest(), repo)
    assert plan == [] and "rujukan aktif" in errors[0]
    m = _manifest()
    m["moves"][0]["allowed_refs"] = ["keep/uses.py"]
    plan, errors, warnings = ap.validate(m, repo)
    assert errors == [] and len(plan) == 1 and warnings == []


def test_peringatan_subpath_non_eksis(tmp_path):
    repo = _repo(tmp_path)
    (repo / "keep" / "doc.md").write_text("lihat src/sub_hilang/x.py\n", encoding="utf-8")
    _git(repo, "add", "-A")
    plan, errors, warnings = ap.validate(_manifest(), repo)
    assert errors == [] and len(plan) == 1
    assert len(warnings) == 1 and "src/sub_hilang/x.py" in warnings[0]


def test_batas_ukuran_ditolak(tmp_path):
    repo = _repo(tmp_path)
    (repo / "src" / "big.bin").write_bytes(b"0" * (2 * 1024 * 1024))
    _, errors, _ = ap.validate(_manifest(), repo)
    assert any("max_total_mb" in e for e in errors)


def test_archive_tracked_memakai_git_mv(tmp_path):
    repo = _repo(tmp_path)
    plan, errors, _ = ap.validate(_manifest(), repo)
    assert errors == []
    ap.apply_move(plan[0], repo)
    assert (repo / "archive" / "src" / "__init__.py").is_file() and not (repo / "src").exists()
    assert "archive/src/__init__.py" in _git(repo, "ls-files")


def test_relocate_ignored_melepas_indeks(tmp_path):
    repo = _repo(tmp_path)
    (repo / ".gitignore").write_text("workspace/\n", encoding="utf-8")
    m = _manifest(moves=[{"source": "src", "dest": "workspace/src", "mode": "relocate_ignored"}])
    plan, errors, _ = ap.validate(m, repo)
    assert errors == []
    ap.apply_move(plan[0], repo)
    assert (repo / "workspace" / "src" / "__init__.py").is_file()
    assert "src/__init__.py" not in _git(repo, "ls-files")


def test_berkas_tunggal_allow_from_protected(tmp_path):
    repo = _repo(tmp_path)
    (repo / "keep" / "spike.py").write_text("X = 1\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "add spike")
    # Tanpa allow_from_protected ditolak
    m_block = _manifest(moves=[{"source": "keep/spike.py", "dest": "archive/spike.py", "mode": "archive_tracked"}])
    plan_b, err_b, _ = ap.validate(m_block, repo)
    assert plan_b == [] and "terproteksi" in err_b[0]
    # Dengan allow_from_protected + reason sah diterima dan dipindah
    m_ok = _manifest(
        moves=[
            {
                "source": "keep/spike.py",
                "dest": "archive/spike.py",
                "mode": "archive_tracked",
                "allow_from_protected": True,
                "reason": "Keputusan No-Go disetujui pemilik",
            }
        ]
    )
    plan_ok, err_ok, _ = ap.validate(m_ok, repo)
    assert err_ok == [] and len(plan_ok) == 1
    ap.apply_move(plan_ok[0], repo)
    assert (repo / "archive" / "spike.py").is_file() and not (repo / "keep" / "spike.py").exists()


def test_manifest_repo_valid_json_dan_protected_berisi_pengecualian():
    data = json.loads((ROOT / "config" / "archive-manifest.json").read_text(encoding="utf-8"))
    assert "vendor/impeccable" in data["protected"] and "skills/registry" in data["protected"]
    assert all(m["mode"] in ap.MODES for m in data["moves"])
