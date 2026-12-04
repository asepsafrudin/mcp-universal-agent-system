"""Uji kontrak namespace korpus knowledge (Fase 1, 2026-12-03).

Manifest: `config/knowledge-namespaces.json` (SSOT mesin).
Doktrin: `docs/04-operations/12-namespace-korpus-knowledge.md`.
"""
import json
import re

import pytest

from servers.knowledge import namespace


def _manifest() -> dict:
    return json.loads(namespace.REGISTRY_PATH.read_text(encoding="utf-8"))


def test_manifest_terbaca_dan_berisi_korpora():
    corpora = namespace.registry(force=True)

    assert len(corpora) >= 15, "manifest harus memuat korpora platform + domain"
    assert "shared_docs_platform" in corpora
    assert "puu:dashtu:app" in corpora


def test_setiap_entri_punya_field_wajib_dan_status_sah():
    data = _manifest()
    vocabulary = set(data["status_vocabulary"])
    required = {"namespace", "root", "scope", "status", "owner", "description"}

    for name, item in namespace.registry(force=True).items():
        missing = required - set(item)
        assert not missing, f"{name} kurang field: {sorted(missing)}"
        assert item["status"] in vocabulary, f"{name} status tak dikenal: {item['status']}"
        assert item["scope"] in {"platform", "domain", "archive"}, name


def test_semua_namespace_korpora_mengikuti_grammar_kanonik():
    pattern = re.compile(_manifest()["pattern"])

    for name in namespace.registry(force=True):
        assert namespace.is_canonical(name), name
        assert pattern.fullmatch(name), name


def test_tidak_ada_namespace_ganda():
    names = [item["namespace"] for item in _manifest()["corpora"]]

    assert len(names) == len(set(names))


@pytest.mark.skipif(
    not (namespace.REPO_ROOT / "workspace" / "DASHTU-SUPD-II").is_dir(),
    reason="butuh korpus workspace/DASHTU-SUPD-II (tidak di-checkout di runner) — TASK-349 Fase E",
)
def test_root_korpora_harus_ada_di_disk():
    for name, item in namespace.registry(force=True).items():
        target = namespace.REPO_ROOT / item["root"]
        assert target.is_dir(), f"{name} -> {target} tidak ada"


def test_validate_project_menerima_terdaftar_dan_test():
    assert namespace.validate_project(" shared_docs_platform ") == "shared_docs_platform"
    assert namespace.validate_project("puu:dashtu:app") == "puu:dashtu:app"
    assert namespace.validate_project("test_probe_fase1") == "test_probe_fase1"


@pytest.mark.parametrize("project", ["", "default", "Default", "a/b", "../etc", "spasi nama"])
def test_validate_project_menolak_tidak_valid(project):
    with pytest.raises(namespace.NamespaceError) as exc:
        namespace.validate_project(project)
    assert exc.value.code == "INVALID_PROJECT"


def test_validate_project_menolak_namespace_kanonik_tak_terdaftar(monkeypatch):
    monkeypatch.delenv("KNOWLEDGE_ALLOW_UNREGISTERED_PROJECT", raising=False)

    with pytest.raises(namespace.NamespaceError) as exc:
        namespace.validate_project("shared_belum_terdaftar")
    assert exc.value.code == "UNREGISTERED_PROJECT"


def test_escape_hatch_env_mengizinkan_namespace_tak_terdaftar(monkeypatch):
    monkeypatch.setenv("KNOWLEDGE_ALLOW_UNREGISTERED_PROJECT", "1")

    assert namespace.validate_project("shared_belum_terdaftar") == "shared_belum_terdaftar"


def test_validate_root_di_dalam_batas():
    base = namespace.registered_root("shared_docs_platform")

    assert base is not None
    assert namespace.validate_root("shared_docs_platform", base) is None
    assert namespace.validate_root("shared_docs_platform", base / "09-proposals") is None


def test_validate_root_menolak_keluar_batas():
    outside = namespace.REPO_ROOT / "servers"

    assert namespace.validate_root("shared_docs_platform", outside) == "ROOT_OUTSIDE_NAMESPACE"


def test_validate_root_namespace_test_tidak_dibatasi():
    assert namespace.validate_root("test_probe", namespace.REPO_ROOT / "servers") is None


def test_entry_dan_registered_root_untuk_namespace_tak_terdaftar():
    assert namespace.entry("test_probe") is None
    assert namespace.registered_root("test_probe") is None
