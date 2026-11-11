import json
import shutil
from pathlib import Path

import pytest

import audit_regression as ar

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "audit-golden" / "minimal"


def _write(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _minimal_project(tmp_path: Path) -> Path:
    """Bangun struktur proyek minimal: audit, triage, fidelity, numeric, pointer."""
    project = tmp_path / "project"
    reports = project / "storage" / "reports"
    pointers = project / "storage" / "pointers"
    reports.mkdir(parents=True)
    pointers.mkdir(parents=True)
    shutil.copy(FIXTURE / "manual-visual-audit.json",
                reports / "manual-visual-audit.json")
    _write(reports / "diff-triage.json", {
        "items": [
            {"doc": "dok-a", "page": 1, "code": "NO_DEFECT", "subcode": None},
            {"doc": "dok-b", "page": 2, "code": "EXTRACTION_LOSS", "subcode": None},
            {"doc": "dok-c", "page": 3, "code": "CARD_MISMATCH", "subcode": None},
        ]
    })
    _write(reports / "fidelity.json", {
        "documents": [
            {"slug": "dok-a", "pages": 1, "chars": 100, "coverage": {"ratio": 0.9, "covered": 1, "counted": 1}},
            {"slug": "dok-b", "pages": 1, "chars": 50, "coverage": {"ratio": 0.6, "covered": 1, "counted": 1}},
            {"slug": "dok-c", "pages": 1, "chars": 80, "coverage": {"ratio": 0.8, "covered": 1, "counted": 1}},
        ]
    })
    _write(reports / "numeric-gate.json", {"documents": []})
    (pointers / "dok-a.jsonl").write_text(
        json.dumps({"doc": "dok-a", "page": 1, "status": "OK"}) + "\n", encoding="utf-8")
    return project


def _golden(project: Path) -> dict:
    return ar.build_golden(project / "storage" / "reports" / "manual-visual-audit.json")


def _baseline(project: Path, golden: dict) -> dict:
    return ar.build_baseline(project, golden,
                             project / "storage" / "reports" / "audit-golden.json")


def _page_metrics(triage_pages: dict, fidelity: dict | None = None, actions: int = 0) -> dict:
    return {
        "manual_audit": {"pages": 3, "by_disposition": {}, "action_pages": actions},
        "triage": {"per_page": triage_pages},
        "fidelity": {"by_doc": fidelity or {}},
    }


def test_build_golden_menormalisasi_dan_mempertahankan_disposisi_sekunder(tmp_path):
    project = _minimal_project(tmp_path)
    golden = _golden(project)
    assert golden["total_pages"] == 3
    assert golden["documents"] == ["dok-a", "dok-b", "dok-c"]
    assert golden["summary_by_disposition"] == {
        "ACTION_CARD_ERRATA": 1, "VERIFIED_INTENDED": 1, "WAIVER_JUSTIFIED": 1}
    page = next(item for item in golden["pages"] if item["key"] == "dok-c:3")
    assert page["dispositions"] == ["ACTION_CARD_ERRATA", "WAIVER_JUSTIFIED"]
    assert page["expected"] == {"must_not_promote_to_ok": False, "must_have_provenance": True}
    assert page["verbatim_transcription"] == ["Teks transkripsi terverifikasi manusia."]


def test_build_golden_menolak_halaman_duplikat(tmp_path):
    project = _minimal_project(tmp_path)
    path = project / "storage" / "reports" / "manual-visual-audit.json"
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["audits"].append(dict(payload["audits"][0]))
    _write(path, payload)
    with pytest.raises(SystemExit):
        ar.build_golden(path)


def test_snapshot_deterministik(tmp_path):
    project = _minimal_project(tmp_path)
    golden = _golden(project)
    ar.write_json(project / "storage" / "reports" / "audit-golden.json", golden)
    first = _baseline(project, golden)
    second = _baseline(project, golden)
    assert first["snapshot_sha256"] == second["snapshot_sha256"]


def test_new_defect_on_intended_terdeteksi(tmp_path):
    project = _minimal_project(tmp_path)
    golden = _golden(project)
    baseline = _baseline(project, golden)
    baseline["metrics"]["triage"]["per_page"] = {
        "dok-a:1": {"doc": "dok-a", "page": 1, "codes": {"NO_DEFECT": 1}}}
    current = {"metrics": _page_metrics({
        "dok-a:1": {"doc": "dok-a", "page": 1,
                    "codes": {"NO_DEFECT": 1, "CARD_MISMATCH": 1}}}),
        "source_hashes": baseline["source_hashes"]}
    findings = ar.compare(baseline, current, golden)
    assert any(item["code"] == "NEW_DEFECT_ON_INTENDED"
               and item["defect"] == "CARD_MISMATCH" for item in findings)


def test_waiver_tidak_boleh_promosi_senyap(tmp_path):
    project = _minimal_project(tmp_path)
    golden = _golden(project)
    baseline = _baseline(project, golden)
    baseline["metrics"]["triage"]["per_page"] = {
        "dok-b:2": {"doc": "dok-b", "page": 2, "codes": {"EXTRACTION_LOSS": 1}}}
    current = {"metrics": _page_metrics({
        "dok-b:2": {"doc": "dok-b", "page": 2, "codes": {}}}),
        "source_hashes": baseline["source_hashes"]}
    findings = ar.compare(baseline, current, golden)
    assert any(item["code"] == "WAIVER_SILENTLY_PROMOTED" for item in findings)


def test_metric_drift_terdeteksi(tmp_path):
    project = _minimal_project(tmp_path)
    golden = _golden(project)
    baseline = _baseline(project, golden)
    current = {"metrics": _page_metrics({}),
               "source_hashes": dict(baseline["source_hashes"], diff_triage="BERUBAH")}
    findings = ar.compare(baseline, current, golden)
    assert any(item["code"] == "METRIC_DRIFT" and item["severity"] == "DRIFT"
               for item in findings)


def test_coverage_inflation_terdeteksi(tmp_path):
    project = _minimal_project(tmp_path)
    golden = _golden(project)
    baseline = _baseline(project, golden)
    baseline["metrics"]["fidelity"]["by_doc"]["dok-a"] = {"chars": 100, "ratio": 0.5}
    current = {"metrics": _page_metrics({}, {"dok-a": {"chars": 100, "ratio": 0.9}}),
               "source_hashes": baseline["source_hashes"]}
    findings = ar.compare(baseline, current, golden)
    assert any(item["code"] == "COVERAGE_INFLATION" for item in findings)


def test_action_backslide_terdeteksi(tmp_path):
    project = _minimal_project(tmp_path)
    golden = _golden(project)
    baseline = _baseline(project, golden)
    baseline["metrics"]["manual_audit"]["action_pages"] = 1
    current = {"metrics": _page_metrics({}, actions=2),
               "source_hashes": baseline["source_hashes"]}
    findings = ar.compare(baseline, current, golden)
    assert any(item["code"] == "ACTION_BACKSLIDE" for item in findings)


def test_allowlist_menekan_regresi(tmp_path):
    project = _minimal_project(tmp_path)
    golden = _golden(project)
    baseline = _baseline(project, golden)
    baseline["metrics"]["triage"]["per_page"] = {
        "dok-a:1": {"doc": "dok-a", "page": 1, "codes": {"NO_DEFECT": 1}}}
    baseline["policy"]["allowlist"] = ["dok-a:1:CARD_MISMATCH"]
    current = {"metrics": _page_metrics({
        "dok-a:1": {"doc": "dok-a", "page": 1,
                    "codes": {"NO_DEFECT": 1, "CARD_MISMATCH": 1}}}),
        "source_hashes": baseline["source_hashes"]}
    findings = ar.compare(baseline, current, golden)
    assert not any(item["code"] == "NEW_DEFECT_ON_INTENDED" for item in findings)


def test_check_exit_code_dan_laporan(tmp_path):
    project = _minimal_project(tmp_path)
    golden = _golden(project)
    golden_path = project / "storage" / "reports" / "audit-golden.json"
    ar.write_json(golden_path, golden)
    baseline_path = project / "storage" / "reports" / "audit-baseline.json"
    ar.write_json(baseline_path, _baseline(project, golden))

    ok = ar.run_check(project, golden_path, baseline_path,
                      project / "storage" / "reports" / "r1.json",
                      project / "storage" / "reports" / "r1.md")
    assert ok == ar.EXIT_OK

    triage_path = project / "storage" / "reports" / "diff-triage.json"
    payload = json.loads(triage_path.read_text(encoding="utf-8"))
    payload["items"].append({"doc": "dok-a", "page": 1, "code": "READING_ORDER", "subcode": None})
    _write(triage_path, payload)

    regressed = ar.run_check(project, golden_path, baseline_path,
                             project / "storage" / "reports" / "r2.json",
                             project / "storage" / "reports" / "r2.md")
    assert regressed in (ar.EXIT_REGRESSION, ar.EXIT_DRIFT)
    report = json.loads((project / "storage" / "reports" / "r2.json").read_text(encoding="utf-8"))
    assert report["exit_code"] == regressed
    assert (project / "storage" / "reports" / "r2.md").exists()
