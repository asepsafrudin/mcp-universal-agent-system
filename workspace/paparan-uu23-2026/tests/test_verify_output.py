"""Tes gerbang verify_output: verdict FAIL wajib waiver sah (TASK-282 B5) +
konsistensi PageModel v2 (TASK-283 F6)."""

import hashlib
import json
from datetime import date, timedelta

import pytest

import verify_output as vo

GEOMETRY_PAGE = {
    "page": 1, "width": 960.0, "height": 540.0,
    "blocks": [{"id": 1, "type": "text", "bbox": [10.0, 10.0, 400.0, 60.0],
                "lines": [{"bbox": [10.0, 10.0, 400.0, 40.0], "text": "Halo dunia"}]}],
}
LAYOUT_PAGE = {"page": 1, "regions": [{"role": "body", "block_ids": [1],
                                       "bbox": [10.0, 10.0, 400.0, 60.0]}],
               "bands": [[1]], "drawings": {"card_groups": []}}
ELEMENTS_PAGE = {"page": 1, "images": [], "pairs": []}


@pytest.fixture
def proyek(tmp_path, monkeypatch):
    """Proyek mini satu dokumen bersih di tmp_path; atribut common di-monkeypatch."""
    real_schema = vo.common.PAGEMODEL_DIR / "schema.json"
    project = tmp_path / "proyek"
    extract = project / "storage" / "extracted"
    meta_dir = extract / "_meta"
    index_dir = project / "storage" / "indexes"
    report = project / "storage" / "reports"
    geometry_dir = project / "storage" / "geometry"
    pagemodel_dir = project / "storage" / "pagemodel-v2"
    source = tmp_path / "sumber"
    for folder in (meta_dir, index_dir, report, geometry_dir, pagemodel_dir, source,
                   project / "manifests"):
        folder.mkdir(parents=True, exist_ok=True)

    pdf = source / "uji.pdf"
    pdf.write_bytes(b"%PDF-uji")
    meta = {"slug": "uji", "file": "uji.pdf", "source": {"sha256": "a" * 64}}
    (meta_dir / "uji.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    (extract / "uji.md").write_text("isi", encoding="utf-8")
    (index_dir / "uji.md").write_text("indeks", encoding="utf-8")
    (project / "INDEX.md").write_text("| 1 | uji |\n", encoding="utf-8")
    manifest = project / "manifests" / "sumber.json"
    manifest.write_text(
        json.dumps({"count": 1, "documents": [{"file": "uji.pdf", "sha256": vo.common.sha256_file(pdf)}]}),
        encoding="utf-8",
    )
    (geometry_dir / "uji.json").write_text(
        json.dumps({"slug": "uji", "pages": [GEOMETRY_PAGE]}), encoding="utf-8")
    (pagemodel_dir / "schema.json").write_bytes(real_schema.read_bytes())

    monkeypatch.setattr(vo.common, "PROJECT", project)
    monkeypatch.setattr(vo.common, "EXTRACT_DIR", extract)
    monkeypatch.setattr(vo.common, "META_DIR", meta_dir)
    monkeypatch.setattr(vo.common, "INDEX_DIR", index_dir)
    monkeypatch.setattr(vo.common, "REPORT_DIR", report)
    monkeypatch.setattr(vo.common, "GEOMETRY_DIR", geometry_dir)
    monkeypatch.setattr(vo.common, "PAGEMODEL_DIR", pagemodel_dir)
    monkeypatch.setattr(vo.common, "MANIFEST", manifest)
    # Registry hukum di luar cakupan tes ini (diuji terpisah oleh tes legal).
    monkeypatch.setattr(vo, "check_legal_registry", lambda: [])
    proyek = {"report": report, "source": source, "pagemodel": pagemodel_dir}
    tulis_pagemodel(proyek, pagemodel_payload(meta))
    return proyek


def pagemodel_payload(meta):
    fingerprint = vo.identity.source_fingerprint(meta)
    page, _, _ = vo.pagemodel_v2.build_page("uji", 1, GEOMETRY_PAGE, LAYOUT_PAGE, ELEMENTS_PAGE,
                                            fingerprint)
    return vo.pagemodel_v2.build_document("uji", fingerprint, None, [page])


def tulis_pagemodel(proyek, payload, sinkron_manifest=True):
    text = json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    (proyek["pagemodel"] / "uji.json").write_text(text, encoding="utf-8")
    if sinkron_manifest:
        manifest = {"schema_version": vo.pagemodel_v2.SCHEMA_VERSION,
                    "docs": [{"slug": "uji", "pages": 1,
                              "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}]}
        (proyek["report"] / "pagemodel-v2.json").write_text(json.dumps(manifest), encoding="utf-8")


def _tulis_fidelity(report, verdict):
    (report / "fidelity.json").write_text(
        json.dumps({"documents": [{"slug": "uji", "verdict": verdict}]}), encoding="utf-8"
    )


def _tulis_waiver(report, expires_at, reason="ditunda menunggu OCR"):
    payload = {"waivers": [{"slug": "uji", "reason": reason, "owner": "aseps", "expires_at": expires_at}]}
    (report / "fidelity-waivers.json").write_text(json.dumps(payload), encoding="utf-8")


def test_fail_tanpa_waiver_menjadi_problem(proyek):
    _tulis_fidelity(proyek["report"], "FAIL")
    assert vo.check_fidelity([{"slug": "uji"}]) == ["verdict FAIL tanpa waiver sah: uji"]


def test_fail_dengan_waiver_sah_lolos(proyek):
    _tulis_fidelity(proyek["report"], "FAIL")
    _tulis_waiver(proyek["report"], (date.today() + timedelta(days=30)).isoformat())
    assert vo.check_fidelity([{"slug": "uji"}]) == []


def test_fail_dengan_waiver_kedaluwarsa_menjadi_problem(proyek):
    _tulis_fidelity(proyek["report"], "FAIL")
    _tulis_waiver(proyek["report"], (date.today() - timedelta(days=1)).isoformat())
    assert vo.check_fidelity([{"slug": "uji"}]) == ["verdict FAIL tanpa waiver sah: uji"]


def test_fail_dengan_waiver_reason_kosong_menjadi_problem(proyek):
    _tulis_fidelity(proyek["report"], "FAIL")
    _tulis_waiver(proyek["report"], (date.today() + timedelta(days=30)).isoformat(), reason="  ")
    assert vo.check_fidelity([{"slug": "uji"}]) == ["verdict FAIL tanpa waiver sah: uji"]


def test_warn_lolos_tanpa_waiver(proyek):
    _tulis_fidelity(proyek["report"], "WARN")
    assert vo.check_fidelity([{"slug": "uji"}]) == []


def test_slug_hilang_tetap_problem(proyek):
    (proyek["report"] / "fidelity.json").write_text(json.dumps({"documents": []}), encoding="utf-8")
    assert vo.check_fidelity([{"slug": "uji"}]) == ["verdict belum ada: uji"]


def test_run_checks_bersih_mengembalikan_list_kosong(proyek):
    _tulis_fidelity(proyek["report"], "PASS")
    assert vo.run_checks(proyek["source"]) == []


# --------------------------------------------------------------- PageModel v2

def test_pagemodel_tanpa_manifest_menjadi_problem(proyek):
    (proyek["report"] / "pagemodel-v2.json").unlink()
    assert vo.check_pagemodel([{"slug": "uji"}]) == [
        "pagemodel v2 belum dibangun (scripts/build_pagemodel_v2.py --all --apply)"]


def test_pagemodel_hilang_menjadi_problem(proyek):
    (proyek["pagemodel"] / "uji.json").unlink()
    assert vo.check_pagemodel([{"slug": "uji"}]) == [
        "pagemodel hilang: uji (jalankan scripts/build_pagemodel_v2.py --all --apply)"]


def test_pagemodel_reading_order_bukan_leaf_menjadi_problem(proyek):
    meta = {"slug": "uji", "source": {"sha256": "a" * 64}}
    payload = pagemodel_payload(meta)
    payload["pages"][0]["reading_order"] = []
    tulis_pagemodel(proyek, payload)
    assert vo.check_pagemodel([meta]) == ["reading_order bukan urutan leaf: uji hlm 1"]


def test_pagemodel_tidak_sesuai_skema_menjadi_problem(proyek):
    meta = {"slug": "uji", "source": {"sha256": "a" * 64}}
    payload = pagemodel_payload(meta)
    del payload["pages"][0]["regions"][0]["children"][0]["bbox"]
    tulis_pagemodel(proyek, payload)
    problems = vo.check_pagemodel([meta])
    assert len(problems) == 1
    assert problems[0].startswith("pagemodel tidak sesuai skema: uji — ")


def test_pagemodel_sha_tidak_cocok_manifest_menjadi_problem(proyek):
    meta = {"slug": "uji", "source": {"sha256": "a" * 64}}
    payload = pagemodel_payload(meta)
    payload["pages"][0]["width"] = 1000.0
    tulis_pagemodel(proyek, payload, sinkron_manifest=False)
    assert vo.check_pagemodel([meta]) == ["sha256 pagemodel tidak cocok manifest: uji"]


def test_pagemodel_node_id_tidak_konsisten_menjadi_problem(proyek):
    meta = {"slug": "uji", "source": {"sha256": "a" * 64}}
    payload = pagemodel_payload(meta)
    payload["pages"][0]["regions"][0]["node_id"] = "0" * 64
    tulis_pagemodel(proyek, payload)
    problems = vo.check_pagemodel([meta])
    assert problems[0].startswith("node_id tidak konsisten: uji hlm 1 page/body/0")
