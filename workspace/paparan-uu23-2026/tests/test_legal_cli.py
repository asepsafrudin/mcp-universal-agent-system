import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

import common

SKILL = common.ROOT / ".commandcode" / "skills" / "legal-source-registry"
SKILL_SCRIPTS = SKILL / "scripts"
SPEC_DIR = SKILL / "references" / "laws"
SOURCES = common.PROJECT / "storage" / "legal" / "sources.json"
REGISTRY = common.PROJECT / "storage" / "legal" / "registry.json"

if str(SKILL_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SKILL_SCRIPTS))

import legal_source


def test_add_dry_run_tidak_menulis(tmp_path):
    sources = tmp_path / "sources.json"
    rc = legal_source.main([
        "add", "--spec", str(SPEC_DIR / "uu-1-2022.json"),
        "--sources", str(sources),
        "--dry-run",
        "--project-root", str(common.PROJECT),
        "--repo-root", str(common.ROOT),
    ])
    assert rc == 0
    assert not sources.exists()


def test_add_menolak_berkas_hilang_tanpa_dry_run(tmp_path, capsys):
    spec = json.loads((SPEC_DIR / "uud-1945.json").read_text(encoding="utf-8"))
    spec["source"]["local_path"] = "storage/raw_documents/legal/tidak-ada.pdf"
    spec_path = tmp_path / "hilang.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")

    rc = legal_source.main([
        "add", "--spec", str(spec_path),
        "--sources", str(tmp_path / "sources.json"),
        "--project-root", str(tmp_path),
        "--repo-root", str(tmp_path),
    ])
    assert rc == 1
    assert "--dry-run" in capsys.readouterr().out


def test_registry_build_menerima_uu_baru_hanya_lewat_spec(tmp_path):
    project = tmp_path
    law_text = "# Uji\n\nPasal 1\nIsi satu.\n\nPasal 2\nIsi dua.\n"
    law_path = project / "law.md"
    law_path.write_text(law_text, encoding="utf-8")
    digest = hashlib.sha256(law_path.read_bytes()).hexdigest()

    spec = {
        "law_id": "UU-9-2020",
        "jenis": "UU",
        "nomor": "9",
        "tahun": "2020",
        "judul": "Undang-Undang Uji",
        "status": "berlaku",
        "source": {
            "penerbit": "Uji",
            "detail_url": "https://example.test/uu-9-2020",
            "local_path": "law.md",
            "path_root": "project",
        },
        "parsing": {
            "format": "markdown-law",
            "heading_pattern": "^(?:pasal|pasa[1li\\]])\\s+(.+)$",
            "stop_markers": ["PENJELASAN"],
            "body_cap": 6000,
        },
        "expectations": {
            "pasal_count": 2,
            "required_pasal": ["1", "2"],
            "require_contiguous": True,
        },
    }
    specs_dir = project / "specs"
    specs_dir.mkdir()
    (specs_dir / "uu-9-2020.json").write_text(json.dumps(spec), encoding="utf-8")

    sources = {
        "schema_version": 1,
        "generated_at": "2026-10-24T00:00:00",
        "kebijakan": "uji minimal untuk build registry",
        "sources": [{
            "law_id": "UU-9-2020",
            "path": "law.md",
            "sha256": digest,
            "markdown": "law.md",
            "markdown_sha256": digest,
        }],
    }
    sources_path = project / "sources.json"
    sources_path.write_text(json.dumps(sources), encoding="utf-8")

    out = project / "registry.json"
    rc = legal_source.main([
        "registry", "build",
        "--specs-dir", str(specs_dir),
        "--sources", str(sources_path),
        "--out", str(out),
        "--project-root", str(project),
        "--repo-root", str(project),
    ])
    assert rc == 0
    registry = json.loads(out.read_text(encoding="utf-8"))
    assert registry["laws"]["UU-9-2020"]["pasal_count"] == 2
    assert registry["coverage"]["pasal_level_laws"] == ["UU-9-2020"]


def test_skill_package_valid():
    result = subprocess.run(
        [sys.executable, str(SKILL_SCRIPTS / "check_skill_package.py")],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "valid" in result.stdout


@pytest.mark.skipif(not SOURCES.exists(), reason="sources.json belum ada")
def test_verify_sumber_semua_spec():
    rc = legal_source.main([
        "verify", "--all", "--sources", str(SOURCES),
        "--project-root", str(common.PROJECT),
        "--repo-root", str(common.ROOT),
    ])
    assert rc == 0


@pytest.mark.skipif(not REGISTRY.exists(), reason="registry belum dibangun")
def test_registry_verify():
    rc = legal_source.main([
        "registry", "verify",
        "--registry", str(REGISTRY),
        "--sources", str(SOURCES),
        "--project-root", str(common.PROJECT),
        "--repo-root", str(common.ROOT),
    ])
    assert rc == 0
