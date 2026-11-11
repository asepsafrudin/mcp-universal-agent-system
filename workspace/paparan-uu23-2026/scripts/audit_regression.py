#!/usr/bin/env python3
"""Harness regresi audit visual 199 halaman (TASK-291 / F0 epic TASK-290).

Membekukan keputusan audit TASK-288 dan metrik pipeline menjadi baseline yang
dapat direproduksi, lalu mendeteksi regresi saat mesin ekstraksi berubah.

Keluaran:
- storage/reports/audit-golden.json      korpus 199 halaman (skema 1.0.0)
- storage/reports/audit-baseline.json    snapshot metrik + sha256 sumber
- storage/reports/audit-regression.json  hasil gate
- storage/reports/audit-regression.md    ringkasan manusia

Kode keluar `check`:
- 0 tanpa regresi, 2 regresi, 3 artefak sumber berubah, 4 baseline hilang/korup.

Tanpa I/O jaringan dan tanpa model. Semua keputusan deterministik.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import common

WORKSPACE = common.PROJECT
REPORT_DIR = common.REPORT_DIR
POINTER_DIR = WORKSPACE / "storage" / "pointers"

DEFAULT_GOLDEN = REPORT_DIR / "audit-golden.json"
DEFAULT_BASELINE = REPORT_DIR / "audit-baseline.json"
DEFAULT_REGRESSION_JSON = REPORT_DIR / "audit-regression.json"
DEFAULT_REGRESSION_MD = REPORT_DIR / "audit-regression.md"

SCHEMA_VERSION = "1.0.0"
DISPOSITIONS = (
    "VERIFIED_INTENDED",
    "WAIVER_JUSTIFIED",
    "ACTION_CARD_ERRATA",
    "ACTION_EXTRACTION_GAP",
)
EXIT_OK = 0
EXIT_REGRESSION = 2
EXIT_DRIFT = 3
EXIT_BASELINE = 4

DEFECT_CODES = (
    "EXTRACTION_LOSS",
    "READING_ORDER",
    "CARD_MISMATCH",
    "NO_UNIQUE_REGION",
    "POLICY_OR_LEGAL_LABEL",
)


# ----------------------------------------------------------------- utilitas

def canonical_json(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def content_hash(payload: Any) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def file_hash(path: Path) -> str:
    if not path.exists():
        return "MISSING"
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"❌ JSON korup: {path}: {exc}") from exc


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8")


def iso_now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def page_key(doc: str, page: int | str) -> str:
    return f"{doc}:{int(page)}"


# ------------------------------------------------------------ korpus golden

def build_golden(audit_path: Path) -> dict:
    """Normalisasi manual-visual-audit.json menjadi korpus bertipe stabil."""
    raw = read_json(audit_path)
    if not isinstance(raw, dict) or not isinstance(raw.get("audits"), list):
        raise SystemExit(f"❌ audit tidak valid: {audit_path}")

    audits = raw["audits"]
    declared = raw.get("total_reviewed")
    if declared is not None and int(declared) != len(audits):
        raise SystemExit(f"❌ total_reviewed={declared} != jumlah audits={len(audits)}")

    pages: list[dict] = []
    seen: set[str] = set()
    for entry in audits:
        doc = str(entry.get("doc") or "").strip()
        page = entry.get("page")
        disposition = str(entry.get("disposition") or "").strip()
        if not doc or page in (None, "") or disposition not in DISPOSITIONS:
            raise SystemExit(f"❌ entri audit tidak lengkap/valid: {entry!r}")
        key = page_key(doc, page)
        if key in seen:
            raise SystemExit(f"❌ halaman duplikat di audit: {key}")
        seen.add(key)
        secondary = str(entry.get("secondary_disposition") or "").strip()
        dispositions = [disposition]
        if secondary and secondary in DISPOSITIONS and secondary != disposition:
            dispositions.append(secondary)
        pages.append({
            "key": key,
            "doc": doc,
            "page": int(page),
            "primary_disposition": disposition,
            "secondary_disposition": secondary if secondary else None,
            "dispositions": sorted(dispositions),
            "flags": sorted(str(flag) for flag in entry.get("flags") or []),
            "findings": str(entry.get("findings") or ""),
            "action_required": entry.get("action_required"),
            "verbatim_transcription": list(entry.get("verbatim_transcription") or []),
            "expected": {
                "must_not_promote_to_ok": disposition == "WAIVER_JUSTIFIED",
                "must_have_provenance": disposition.startswith("ACTION_"),
            },
        })

    pages.sort(key=lambda item: (item["doc"], item["page"]))
    summary: dict[str, int] = {}
    for item in pages:
        summary[item["primary_disposition"]] = summary.get(item["primary_disposition"], 0) + 1
    body = {
        "schema_version": SCHEMA_VERSION,
        "source": str(audit_path),
        "source_sha256": file_hash(audit_path),
        "generated_at": iso_now(),
        "total_pages": len(pages),
        "documents": sorted({item["doc"] for item in pages}),
        "summary_by_disposition": dict(sorted(summary.items())),
        "pages": pages,
    }
    body["content_sha256"] = content_hash({k: body[k] for k in
                                           ("total_pages", "documents", "summary_by_disposition", "pages")})
    return body


# ------------------------------------------------------------ metrik sumber

def _triage_metrics(path: Path) -> dict:
    data = read_json(path, default={}) or {}
    items = data.get("items") or []
    per_page: dict[str, dict] = {}
    by_code: dict[str, int] = {}
    by_subcode: dict[str, int] = {}
    for item in items:
        doc = str(item.get("doc") or "")
        page = item.get("page")
        code = str(item.get("code") or "")
        if not doc or page in (None, "") or not code:
            continue
        key = page_key(doc, page)
        entry = per_page.setdefault(key, {"doc": doc, "page": int(page),
                                          "codes": {}, "subcodes": {}})
        entry["codes"][code] = entry["codes"].get(code, 0) + 1
        by_code[code] = by_code.get(code, 0) + 1
        subcode = item.get("subcode")
        if subcode:
            entry["subcodes"][subcode] = entry["subcodes"].get(subcode, 0) + 1
            by_subcode[subcode] = by_subcode.get(subcode, 0) + 1
    return {
        "items": len(items),
        "by_code": dict(sorted(by_code.items())),
        "by_subcode": dict(sorted(by_subcode.items())),
        "by_doc": dict(sorted((data.get("totals") or {}).get("by_doc", {}).items())),
        "per_page": dict(sorted(per_page.items())),
    }


def _pointer_metrics(directory: Path) -> dict:
    statuses: dict[str, int] = {}
    per_page: dict[str, dict] = {}
    total = 0
    for path in sorted(directory.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            total += 1
            status = str(record.get("status") or "")
            statuses[status] = statuses.get(status, 0) + 1
            doc = str(record.get("doc") or "")
            page = record.get("page")
            if doc and page not in (None, ""):
                key = page_key(doc, page)
                entry = per_page.setdefault(key, {"doc": doc, "page": int(page), "statuses": {}})
                entry["statuses"][status] = entry["statuses"].get(status, 0) + 1
    return {"total": total, "by_status": dict(sorted(statuses.items())),
            "per_page": dict(sorted(per_page.items()))}


def _numeric_metrics(path: Path) -> dict:
    data = read_json(path, default={}) or {}
    per_doc: dict[str, dict] = {}
    per_page: dict[str, dict] = {}
    for document in data.get("documents") or []:
        slug = str(document.get("slug") or "")
        counts = document.get("counts") or {}
        if slug:
            per_doc[slug] = {
                "findings": int(counts.get("findings") or 0),
                "errors": int(counts.get("errors") or 0),
                "warnings": int(counts.get("warnings") or 0),
            }
        for finding in document.get("findings") or []:
            page = finding.get("page")
            if slug and page not in (None, ""):
                key = page_key(slug, page)
                entry = per_page.setdefault(key, {"doc": slug, "page": int(page), "gates": {}})
                gate = str(finding.get("gate") or "?")
                entry["gates"][gate] = entry["gates"].get(gate, 0) + 1
    return {"by_doc": dict(sorted(per_doc.items())), "per_page": dict(sorted(per_page.items()))}


def _fidelity_metrics(path: Path) -> dict:
    data = read_json(path, default={}) or {}
    per_doc: dict[str, dict] = {}
    for document in data.get("documents") or []:
        slug = str(document.get("slug") or "")
        if not slug:
            continue
        coverage = document.get("coverage") or {}
        per_doc[slug] = {
            "pages": int(document.get("pages") or 0),
            "chars": int(document.get("chars") or 0),
            "ratio": float(coverage.get("ratio") or 0.0),
            "covered": int(coverage.get("covered") or 0),
            "counted": int(coverage.get("counted") or 0),
        }
    return {"by_doc": dict(sorted(per_doc.items()))}


def collect_metrics(project: Path) -> dict:
    report_dir = project / "storage" / "reports"
    pointer_dir = project / "storage" / "pointers"
    audit_path = report_dir / "manual-visual-audit.json"
    audit = read_json(audit_path, default={}) or {}
    dispositions: dict[str, int] = {}
    actions = 0
    for entry in audit.get("audits") or []:
        disposition = str(entry.get("disposition") or "?")
        dispositions[disposition] = dispositions.get(disposition, 0) + 1
        if disposition.startswith("ACTION_"):
            actions += 1
    return {
        "manual_audit": {
            "pages": len(audit.get("audits") or []),
            "by_disposition": dict(sorted(dispositions.items())),
            "action_pages": actions,
        },
        "triage": _triage_metrics(report_dir / "diff-triage.json"),
        "pointers": _pointer_metrics(pointer_dir),
        "numeric_gate": _numeric_metrics(report_dir / "numeric-gate.json"),
        "fidelity": _fidelity_metrics(report_dir / "fidelity.json"),
    }


def collect_source_hashes(project: Path, golden_path: Path, audit_path: Path) -> dict:
    report_dir = project / "storage" / "reports"
    golden_payload = read_json(golden_path, default={}) or {}
    hashes = {
        "audit_golden": golden_payload.get("content_sha256") or file_hash(golden_path),
        "manual_visual_audit": file_hash(audit_path),
        "diff_triage": file_hash(report_dir / "diff-triage.json"),
        "numeric_gate": file_hash(report_dir / "numeric-gate.json"),
        "fidelity": file_hash(report_dir / "fidelity.json"),
    }
    pointers = {path.name: file_hash(path)
                for path in sorted((project / "storage" / "pointers").glob("*.jsonl"))}
    hashes["pointers"] = content_hash(pointers)
    return dict(sorted(hashes.items()))


# ---------------------------------------------------------------- baseline

def build_baseline(project: Path, golden: dict, golden_path: Path) -> dict:
    metrics = collect_metrics(project)
    source_hashes = collect_source_hashes(
        project, golden_path, project / "storage" / "reports" / "manual-visual-audit.json")
    body = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": iso_now(),
        "golden_content_sha256": golden["content_sha256"],
        "source_hashes": source_hashes,
        "metrics": metrics,
        "policy": {
            "defect_codes": list(DEFECT_CODES),
            "coverage_epsilon": 0.001,
            "allowlist": [],
            "declared_changes": [],
        },
    }
    body["snapshot_sha256"] = content_hash({
        "golden_content_sha256": body["golden_content_sha256"],
        "source_hashes": body["source_hashes"],
        "metrics": body["metrics"],
        "policy": body["policy"],
    })
    return body


# ------------------------------------------------------------------- gate

def _allowlisted(code: str, doc: str, page: int, allowlist: list[str]) -> bool:
    key = f"{doc}:{page}:{code}"
    for pattern in allowlist:
        if pattern in (key, f"{doc}:{page}", doc, code):
            return True
    return False


def compare(baseline: dict, current: dict, golden: dict) -> list[dict]:
    """Bandingkan metrik sekarang terhadap baseline. Kembalikan daftar temuan."""
    findings: list[dict] = []
    policy = baseline.get("policy") or {}
    allowlist = list(policy.get("allowlist") or [])
    declared = set(policy.get("declared_changes") or [])
    expected_hashes = baseline.get("source_hashes") or {}

    for name, expected in expected_hashes.items():
        actual = (current.get("source_hashes") or {}).get(name)
        if actual != expected and name not in declared:
            findings.append({"code": "METRIC_DRIFT", "severity": "DRIFT",
                             "detail": f"{name}: {expected} → {actual}"})

    base_pages = (baseline.get("metrics") or {}).get("triage", {}).get("per_page", {})
    cur_pages = (current.get("metrics") or {}).get("triage", {}).get("per_page", {})
    golden_pages = {page["key"]: page for page in golden.get("pages") or []}

    for key, page in golden_pages.items():
        if page["primary_disposition"] != "VERIFIED_INTENDED":
            continue
        before = set((base_pages.get(key) or {}).get("codes", {}))
        now = set((cur_pages.get(key) or {}).get("codes", {}))
        for code in sorted(now - before):
            if _allowlisted(code, page["doc"], page["page"], allowlist):
                continue
            findings.append({
                "code": "NEW_DEFECT_ON_INTENDED", "severity": "REGRESSION",
                "doc": page["doc"], "page": page["page"], "defect": code,
                "detail": f"temuan baru '{code}' pada halaman VERIFIED_INTENDED",
            })

    for key, page in golden_pages.items():
        if not page["expected"].get("must_not_promote_to_ok"):
            continue
        before = set((base_pages.get(key) or {}).get("codes", {}))
        now = set((cur_pages.get(key) or {}).get("codes", {}))
        if before and not now and not _allowlisted("WAIVER_PROMOTED", page["doc"], page["page"], allowlist):
            findings.append({
                "code": "WAIVER_SILENTLY_PROMOTED", "severity": "REGRESSION",
                "doc": page["doc"], "page": page["page"],
                "detail": "halaman WAIVER_JUSTIFIED kehilangan seluruh temuan tanpa bukti baru",
            })

    base_actions = int((baseline.get("metrics") or {}).get("manual_audit", {}).get("action_pages") or 0)
    cur_actions = int((current.get("metrics") or {}).get("manual_audit", {}).get("action_pages") or 0)
    if cur_actions > base_actions:
        findings.append({"code": "ACTION_BACKSLIDE", "severity": "REGRESSION",
                         "detail": f"halaman ACTION_* bertambah: {base_actions} → {cur_actions}"})

    epsilon = float(policy.get("coverage_epsilon", 0.001))
    base_fid = (baseline.get("metrics") or {}).get("fidelity", {}).get("by_doc", {})
    cur_fid = (current.get("metrics") or {}).get("fidelity", {}).get("by_doc", {})
    for doc, before in base_fid.items():
        after = cur_fid.get(doc)
        if not after:
            continue
        ratio_delta = float(after.get("ratio", 0.0)) - float(before.get("ratio", 0.0))
        chars_delta = int(after.get("chars", 0)) - int(before.get("chars", 0))
        if ratio_delta > epsilon and chars_delta <= 0:
            findings.append({"code": "COVERAGE_INFLATION", "severity": "REGRESSION", "doc": doc,
                             "detail": f"rasio cakupan naik {ratio_delta:+.3f} tanpa tambahan teks digital"})

    order = {"DRIFT": 0, "REGRESSION": 1}
    findings.sort(key=lambda item: (order.get(item["severity"], 9), item["code"],
                                    item.get("doc", ""), item.get("page", 0)))
    return findings


# ------------------------------------------------------------------ laporan

def render_markdown(payload: dict) -> str:
    lines = [
        "# Gate Regresi Audit Visual 199 Halaman",
        "",
        f"- **Waktu:** {payload['generated_at']}",
        f"- **Baseline:** `{payload['baseline_snapshot_sha256']}`",
        f"- **Golden:** `{payload['golden_content_sha256']}`",
        f"- **Status:** {'LULUS' if payload['exit_code'] == 0 else 'GAGAL'} (exit {payload['exit_code']})",
        "",
        "## Ringkasan",
        "",
        "| Kode | Severity | Jumlah |",
        "| :--- | :--- | :---: |",
    ]
    counts: dict[tuple[str, str], int] = {}
    for finding in payload["findings"]:
        counts[(finding["code"], finding["severity"])] = counts.get(
            (finding["code"], finding["severity"]), 0) + 1
    if counts:
        for (code, severity), count in sorted(counts.items()):
            lines.append(f"| `{code}` | {severity} | {count} |")
    else:
        lines.append("| — | — | 0 |")
    lines += ["", "## Detail", ""]
    if payload["findings"]:
        lines += ["| Kode | Dokumen | Hlm | Detail |", "| :--- | :--- | :---: | :--- |"]
        for finding in payload["findings"]:
            lines.append(f"| `{finding['code']}` | `{finding.get('doc', '-')}` | "
                         f"{finding.get('page', '-')} | {finding['detail']} |")
    else:
        lines.append("Tidak ada regresi terhadap baseline.")
    lines += ["", "> Jalankan ulang: `python3 scripts/audit_regression.py check`", ""]
    return "\n".join(lines)


def run_check(project: Path, golden_path: Path, baseline_path: Path,
              json_path: Path, md_path: Path) -> int:
    if not baseline_path.exists():
        print(f"❌ baseline tidak ada: {baseline_path}. Jalankan 'snapshot' lebih dulu.")
        return EXIT_BASELINE
    baseline = read_json(baseline_path)
    if not isinstance(baseline, dict) or "snapshot_sha256" not in baseline:
        print(f"❌ baseline korup: {baseline_path}")
        return EXIT_BASELINE

    # Verifikasi integritas kriptografis snapshot baseline (Temuan #1: cegah edit baseline manual)
    expected_snapshot_hash = content_hash({
        "golden_content_sha256": baseline.get("golden_content_sha256"),
        "source_hashes": baseline.get("source_hashes"),
        "metrics": baseline.get("metrics"),
        "policy": baseline.get("policy"),
    })
    recorded_snapshot_hash = baseline.get("snapshot_sha256")
    if recorded_snapshot_hash != expected_snapshot_hash:
        print(f"❌ INTEGRITAS BASELINE RUSAK: snapshot_sha256 tidak cocok dengan konten!")
        print(f"   terekam : {recorded_snapshot_hash}")
        print(f"   kalkulasi: {expected_snapshot_hash}")
        print("   Baseline telah dimodifikasi manual. Jalankan 'snapshot' secara sah melalui CLI.")
        return EXIT_BASELINE

    golden = read_json(golden_path)
    if not isinstance(golden, dict) or "pages" not in golden:
        print(f"❌ korpus golden korup: {golden_path}")
        return EXIT_BASELINE

    current = {
        "metrics": collect_metrics(project),
        "source_hashes": collect_source_hashes(project, golden_path,
                                               project / "storage" / "reports" / "manual-visual-audit.json"),
    }
    findings = compare(baseline, current, golden)

    if any(item["severity"] == "DRIFT" for item in findings):
        exit_code = EXIT_DRIFT
    elif findings:
        exit_code = EXIT_REGRESSION
    else:
        exit_code = EXIT_OK

    payload = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": iso_now(),
        "baseline_snapshot_sha256": baseline["snapshot_sha256"],
        "golden_content_sha256": golden.get("content_sha256"),
        "exit_code": exit_code,
        "findings": findings,
        "metrics": current["metrics"],
    }
    write_json(json_path, payload)
    md_path.write_text(render_markdown(payload), encoding="utf-8")
    print(f"{'✅' if exit_code == EXIT_OK else '❌'} gate: exit {exit_code}, {len(findings)} temuan")
    for finding in findings[:20]:
        location = f" {finding.get('doc', '')}:{finding.get('page', '')}" if finding.get("doc") else ""
        print(f"  - [{finding['code']}]{location} {finding['detail']}")
    return exit_code


# -------------------------------------------------------------------- CLI

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Harness regresi audit visual 199 halaman")
    parser.add_argument("--project", type=Path, default=WORKSPACE,
                        help="akar workspace paparan (default: workspace aktif)")
    subparsers = parser.add_subparsers(dest="command", required=True)

    snapshot = subparsers.add_parser("snapshot", help="bekukan golden + baseline (sekali)")
    snapshot.add_argument("--force", action="store_true", help="timpa baseline yang ada")
    snapshot.add_argument("--golden", type=Path, default=None)
    snapshot.add_argument("--baseline", type=Path, default=None)

    check = subparsers.add_parser("check", help="bandingkan kondisi sekarang vs baseline")
    check.add_argument("--golden", type=Path, default=None)
    check.add_argument("--baseline", type=Path, default=None)
    check.add_argument("--json", type=Path, default=None)
    check.add_argument("--md", type=Path, default=None)

    diff = subparsers.add_parser("diff", help="tampilkan detail temuan terakhir")
    diff.add_argument("--json", type=Path, default=None)

    args = parser.parse_args(argv)
    project = args.project.resolve()
    report_dir = project / "storage" / "reports"

    if args.command == "snapshot":
        golden_path = (args.golden or report_dir / "audit-golden.json").resolve()
        baseline_path = (args.baseline or report_dir / "audit-baseline.json").resolve()
        if baseline_path.exists() and not args.force:
            print(f"❌ baseline sudah ada: {baseline_path}. Gunakan --force untuk menimpa.")
            return EXIT_BASELINE
        golden = build_golden(report_dir / "manual-visual-audit.json")
        write_json(golden_path, golden)
        baseline = build_baseline(project, golden, golden_path)
        write_json(baseline_path, baseline)
        print(f"✅ golden: {golden['total_pages']} halaman, {len(golden['documents'])} dokumen")
        print(f"✅ baseline: {baseline['snapshot_sha256']}")
        return EXIT_OK

    if args.command == "check":
        return run_check(
            project,
            (args.golden or report_dir / "audit-golden.json").resolve(),
            (args.baseline or report_dir / "audit-baseline.json").resolve(),
            (args.json or report_dir / "audit-regression.json").resolve(),
            (args.md or report_dir / "audit-regression.md").resolve(),
        )

    if args.command == "diff":
        path = (args.json or report_dir / "audit-regression.json").resolve()
        payload = read_json(path)
        if not isinstance(payload, dict):
            print(f"❌ belum ada hasil gate: {path}")
            return EXIT_BASELINE
        print(json.dumps(payload.get("findings") or [], ensure_ascii=False, indent=2))
        return EXIT_OK

    return EXIT_BASELINE


if __name__ == "__main__":
    sys.exit(main())
