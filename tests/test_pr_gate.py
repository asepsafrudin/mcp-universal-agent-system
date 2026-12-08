"""Gerbang wajib CI (TASK-350): uji murni `scripts/ops/pr_gate.py` tanpa jaringan.

`scripts/ops` bukan paket (tanpa `__init__.py`), jadi modul dimuat lewat
`importlib.util` — pola yang sama dengan `tests/test_generate_systemd_units.py`.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location("pr_gate", ROOT / "scripts" / "ops" / "pr_gate.py")
assert _spec and _spec.loader
pr_gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pr_gate)

WAJIB = ["lint + tests (py3.12)", "actionlint (image resmi)"]


def _check(nama: str, bucket: str) -> dict:
    return {"name": nama, "bucket": bucket, "state": bucket.upper(), "link": ""}


def test_semua_wajib_lulus():
    checks = [_check(WAJIB[0], "pass"), _check(WAJIB[1], "pass"), _check("full suite (manual)", "skipping")]
    status, pesan = pr_gate.evaluate(WAJIB, checks)
    assert status == pr_gate.LULUS
    assert all(p.startswith("LULUS") for p in pesan)


def test_check_hilang_dianggap_gagal():
    checks = [_check(WAJIB[0], "pass")]
    status, pesan = pr_gate.evaluate(WAJIB, checks)
    assert status == pr_gate.GAGAL
    assert any("tidak ditemukan" in p for p in pesan)


def test_kegagalan_salah_satu_kemunculan_menggagalkan():
    """Dua run (push & pull_request) untuk nama yang sama: satu gagal = gerbang gagal."""
    checks = [
        _check(WAJIB[0], "pass"),
        _check(WAJIB[0], "fail"),
        _check(WAJIB[1], "pass"),
    ]
    status, _ = pr_gate.evaluate(WAJIB, checks)
    assert status == pr_gate.GAGAL


def test_pending_dan_skipping_bukan_lulus():
    assert pr_gate.evaluate(WAJIB, [_check(WAJIB[0], "pending"), _check(WAJIB[1], "pass")])[0] == (
        pr_gate.BELUM_SIAP
    )
    assert pr_gate.evaluate(
        WAJIB, [_check(WAJIB[0], "skipping"), _check(WAJIB[1], "pass")]
    )[0] == pr_gate.BELUM_SIAP


def test_bucket_fallback_ke_state():
    checks = [
        {"name": WAJIB[0], "state": "SUCCESS"},
        {"name": WAJIB[1], "state": "success"},
    ]
    assert pr_gate.evaluate(WAJIB, checks)[0] == pr_gate.LULUS


def test_manifest_wajib_berisi_tiga_check_dan_status_server_tercatat():
    manifest = pr_gate.load_manifest()
    nama = pr_gate.required_names(manifest)

    assert nama == [
        "lint + tests (py3.12)",
        "actionlint (image resmi)",
        "validasi workflow (validator lokal)",
    ]
    penegakan = manifest["server_side_enforcement"]
    assert penegakan["status"] in {"blocked", "active"}
    if penegakan["status"] == "blocked":
        assert "403" in penegakan["blocked_reason"]
        assert penegakan["evidence"]


def test_kode_exit_konsisten():
    assert pr_gate._KODE_EXIT[pr_gate.LULUS] == 0
    assert pr_gate._KODE_EXIT[pr_gate.GAGAL] == 1
    assert pr_gate._KODE_EXIT[pr_gate.BELUM_SIAP] == 2


def test_normalisasi_rollup_checkrun_dan_statuscontext():
    """`statusCheckRollup` adalah sumber data (gh pr checks tidak punya --json)."""
    rollup = [
        {
            "__typename": "CheckRun",
            "name": "lint + tests (py3.12)",
            "status": "COMPLETED",
            "conclusion": "SUCCESS",
        },
        {
            "__typename": "CheckRun",
            "name": "actionlint (image resmi)",
            "status": "COMPLETED",
            "conclusion": "FAILURE",
        },
        {
            "__typename": "CheckRun",
            "name": "validasi workflow (validator lokal)",
            "status": "IN_PROGRESS",
            "conclusion": None,
        },
        {"__typename": "StatusContext", "context": "ci/legacy", "state": "PENDING"},
    ]
    bucket = {c["name"]: c["bucket"] for c in pr_gate.normalisasi_rollup(rollup)}

    assert bucket["lint + tests (py3.12)"] == "pass"
    assert bucket["actionlint (image resmi)"] == "fail"
    assert bucket["validasi workflow (validator lokal)"] == "pending"
    assert bucket["ci/legacy"] == "pending"
    assert pr_gate.normalisasi_rollup(None) == []

