"""Orkestrasi pipeline laporan SIKERJA — satu jalur produksi.

Alur: load (strict + guard) -> login -> scrape -> diff -> inject (fail-closed
pemetaan SKP) -> verifikasi ulang -> laporan rekonsiliasi ke ``storage/``.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

from core import portal
from core.guard import WIB
from core.loader import Record, SkippedRow, load_records
from core.matcher import DEFAULT_THRESHOLD, diff, find_duplicate_slots
from core.skp import DEFAULT_MIN_SCORE, SKIP_UNMAPPED, UnmappedTaskError, choose_option
from core.state import StateCorruptError, SyncState
from core.verify import verify_injection
from sikerja_credentials import SikerjaCredentialError, load_sikerja_credentials

DEFAULT_STATE_PATH = Path("/home/aseps/MCP/workspace/sikerja_kemendagri/sikerja_sync_state.json")
DEFAULT_REPORT_DIR = Path("/home/aseps/MCP/storage/sikerja/reports")
DEFAULT_QUARANTINE_DIR = Path("/home/aseps/MCP/storage/sikerja/quarantine")
DEFAULT_PAUSE_SECONDS = 3.0
DEFAULT_SETTLE_SECONDS = 5.0

STATUS_INJECTED = "INJECTED"  # status internal: terkirim, belum terbukti
STATUS_VERIFIED = "VERIFIED"
STATUS_UNVERIFIED = "UNVERIFIED"
STATUS_ALREADY = "ALREADY_PRESENT"
STATUS_DRY_RUN = "DRY_RUN"
STATUS_UNMAPPED = SKIP_UNMAPPED
STATUS_FAILED = "FAILED"

RUN_OK = "OK"
RUN_PARTIAL = "PARTIAL"
RUN_NO_DATA = "NO_DATA"
RUN_ABORTED = "ABORTED"


@dataclass
class RecordOutcome:
    row: int
    hash_id: str
    tanggal: str
    uraian_tugas: str
    status: str
    detail: str = ""
    score: float | None = None


@dataclass
class RunReport:
    started_at: str
    source_path: str
    mode: str
    status: str = RUN_NO_DATA
    total_rows: int = 0
    valid_records: int = 0
    skipped: list[SkippedRow] = field(default_factory=list)
    remote_before: int = 0
    missing_before: int = 0
    tabs: list[dict] = field(default_factory=list)
    duplicates: list[dict] = field(default_factory=list)
    outcomes: list[RecordOutcome] = field(default_factory=list)
    remote_after: int | None = None
    still_missing_after: int | None = None
    verification: dict = field(default_factory=dict)
    quarantine: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    report_paths: list[str] = field(default_factory=list)

    def counts(self) -> dict[str, int]:
        result: dict[str, int] = {}
        for outcome in self.outcomes:
            result[outcome.status] = result.get(outcome.status, 0) + 1
        return result

    def problems(self) -> list[RecordOutcome]:
        bad = {STATUS_UNMAPPED, STATUS_FAILED, STATUS_UNVERIFIED}
        return [outcome for outcome in self.outcomes if outcome.status in bad]

    def skip_reasons(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for item in self.skipped:
            counts[item.reason] = counts.get(item.reason, 0) + 1
        return counts


def _timestamp() -> str:
    return datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S WIB")

def _render_markdown(report: RunReport) -> str:
    lines = [
        "# Laporan Rekonsiliasi SIKERJA",
        "",
        f"- **Waktu jalan:** {report.started_at}",
        f"- **Mode:** {report.mode}",
        f"- **Status akhir:** {report.status}",
        f"- **Sumber data:** `{report.source_path}`",
        f"- **Baris sumber:** {report.total_rows} (valid: {report.valid_records})",
        f"- **Rekaman portal (sebelum):** {report.remote_before}",
        f"- **Belum ada di portal (sebelum):** {report.missing_before}",
    ]
    if report.remote_after is not None:
        lines.append(f"- **Rekaman portal (sesudah):** {report.remote_after}")
    if report.still_missing_after is not None:
        lines.append(f"- **Masih belum terverifikasi (sesudah):** {report.still_missing_after}")

    if report.tabs:
        lines += [
            "",
            "## Cakupan Tab Status",
            "",
            "| Tab | Label | Tabel | Baris |",
            "|---|---|---|---|",
        ]
        for tab in report.tabs:
            lines.append(f"| {tab['tab']} | {tab['label']} | {tab['tabel']} | {tab['baris']} |")

    if report.duplicates:
        lines += ["", f"## Duplikat Terdeteksi di Portal ({len(report.duplicates)})", ""]
        for dup in report.duplicates:
            lines.append(
                f"- slot `{dup['slot']}` ×{dup['jumlah']} ({dup['sumber']}): {dup['contoh']}"
            )

    if report.verification:
        ringkas = report.verification
        lines += ["", "## Hasil Verifikasi", "", "| Metrik | Nilai |", "|---|---|"]
        lines.append(f"| Rekaman portal saat verifikasi | {ringkas.get('remote_total', 0)} |")
        lines.append(f"| Terverifikasi | {ringkas.get('verified', 0)} |")
        lines.append(f"| Belum terverifikasi | {ringkas.get('unverified', 0)} |")
        for method, total in sorted((ringkas.get("metode") or {}).items()):
            lines.append(f"| Metode `{method}` | {total} |")

    if report.quarantine:
        lines += ["", "## Karantina", ""]
        lines += [f"- `{path}`" for path in report.quarantine]

    counts = report.counts()
    if counts:
        lines += ["", "## Ringkasan Status Record", "", "| Status | Jumlah |", "|---|---|"]
        for status, total in sorted(counts.items()):
            lines.append(f"| {status} | {total} |")

    if report.skipped:
        reasons: dict[str, int] = {}
        for item in report.skipped:
            reasons[item.reason] = reasons.get(item.reason, 0) + 1
        lines += ["", "## Baris Dilewati (Strict Ingestion & Guard)", "", "| Alasan | Jumlah |", "|---|---|"]
        for reason, total in sorted(reasons.items()):
            lines.append(f"| {reason} | {total} |")
        lines += ["", "| Baris | Alasan | Detail |", "|---|---|---|"]
        for item in report.skipped:
            lines.append(f"| {item.row} | {item.reason} | {item.detail} |")

    if report.outcomes:
        lines += ["", "## Detail Record", "", "| Baris | Tanggal | Status | Skor | Detail |", "|---|---|---|---|---|"]
        for outcome in report.outcomes:
            score = "-" if outcome.score is None else f"{outcome.score:.2f}"
            detail = outcome.detail.replace("|", "/")[:120]
            lines.append(
                f"| {outcome.row} | {outcome.tanggal} | {outcome.status} | {score} | {detail} |"
            )

    problems = report.problems()
    if problems:
        lines += ["", "## Perlu Tindakan Manual", ""]
        for outcome in problems:
            lines.append(
                f"- baris {outcome.row} ({outcome.tanggal}) — **{outcome.status}**: "
                f"{outcome.detail} :: {outcome.uraian_tugas[:90]}"
            )

    if report.notes:
        lines += ["", "## Catatan", ""]
        lines += [f"- {note}" for note in report.notes]

    lines += ["", "---", "*Dihasilkan oleh core/runner.py (Fase 2 — satu sumber logika).*"]
    return "\n".join(lines) + "\n"


def write_reports(report: RunReport, report_dir: Path | str = DEFAULT_REPORT_DIR) -> list[Path]:
    """Tulis laporan Markdown + JSON ke direktori storage."""

    target = Path(report_dir)
    target.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(WIB).strftime("%Y%m%d-%H%M%S")
    base = f"laporan-sikerja-{stamp}"
    md_path = target / f"{base}.md"
    json_path = target / f"{base}.json"
    counter = 2
    while md_path.exists() or json_path.exists():
        md_path = target / f"{base}-{counter}.md"
        json_path = target / f"{base}-{counter}.json"
        counter += 1
    md_path.write_text(_render_markdown(report), encoding="utf-8")
    json_path.write_text(
        json.dumps(asdict(report), indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    report.report_paths = [str(md_path), str(json_path)]
    return [md_path, json_path]

class _Aborted(RuntimeError):
    """Pipeline dihentikan sebelum/selama injeksi; alasan masuk laporan."""


def _outcome(record: Record, status: str, detail: str = "", score: float | None = None) -> RecordOutcome:
    return RecordOutcome(
        row=record.row,
        hash_id=record.hash_id,
        tanggal=record.tanggal,
        uraian_tugas=record.uraian_tugas,
        status=status,
        detail=detail,
        score=score,
    )


def _inject_one(
    page,
    record: Record,
    state: SyncState,
    min_score: float,
) -> RecordOutcome:
    """Injeksi satu record dengan pemetaan SKP fail-closed."""

    try:
        portal.open_add_form(page)
        options = portal.read_uraian_options(page)
    except Exception as exc:
        return _outcome(record, STATUS_FAILED, f"gagal membuka form: {exc}")

    try:
        match = choose_option(record.uraian_tugas, options, min_score)
    except UnmappedTaskError as exc:
        state.mark_failure(record.hash_id, record.keterangan, STATUS_UNMAPPED)
        return _outcome(record, STATUS_UNMAPPED, str(exc))

    try:
        portal.apply_uraian_option(page, match.value)
        portal.wait_overlay_hidden(page)
        portal.fill_record(page, record)
        portal.wait_overlay_hidden(page)
        submit = portal.submit_record(page)
    except Exception as exc:
        state.mark_failure(record.hash_id, record.keterangan, STATUS_FAILED)
        return _outcome(record, STATUS_FAILED, f"error UI: {exc}", match.score)

    detail = f"opsi SKP: {match.text[:60]} | respons: {submit.schema} ({submit.detail})"
    if not submit.ok:
        state.mark_failure(record.hash_id, record.keterangan, f"submit ditolak: {submit.detail}")
        return _outcome(record, STATUS_FAILED, f"ditolak portal: {submit.detail}", match.score)

    # Jangan tandai SUCCESS di sini: status akhir ditentukan oleh verifikasi.
    return _outcome(record, STATUS_INJECTED, detail, match.score)

def _scrape_all(page, report: RunReport) -> list:
    """Sapu semua tab status dan catat cakupan + duplikat ke laporan."""

    scrape = portal.scrape_all_status(page)
    report.tabs = [
        {
            "tab": tab.tab_id or "-",
            "label": tab.label,
            "tabel": tab.table_id,
            "baris": scrape.counts.get(tab.label, 0),
        }
        for tab in scrape.tabs
    ]
    report.duplicates = [
        {
            "slot": slot,
            "jumlah": len(items),
            "sumber": items[0].sumber,
            "contoh": items[0].keterangan[:80],
        }
        for slot, items in find_duplicate_slots(scrape.records)
    ]
    return scrape.records


def _execute(
    report: RunReport,
    records: list[Record],
    *,
    dry_run: bool,
    headless: bool,
    threshold: float,
    skp_min_score: float,
    account: str,
    state_path: Path,
    pause_seconds: float,
    settle_seconds: float,
    retry_unverified: int,
    quarantine_dir: Path,
) -> None:
    try:
        credentials = load_sikerja_credentials(account)
    except SikerjaCredentialError as exc:
        raise _Aborted(str(exc)) from exc

    state = SyncState(state_path)
    try:
        state.success_hashes()
    except StateCorruptError as exc:
        raise _Aborted(str(exc)) from exc

    outcomes: dict[str, RecordOutcome] = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        context = browser.new_context(ignore_https_errors=True)
        page = context.new_page()
        try:
            if not portal.server_ready(page):
                raise _Aborted("portal SIKERJA tidak merespons HTTP 200 (pre-flight check)")
            try:
                portal.login(page, credentials.username, credentials.password)
            except portal.LoginError as exc:
                raise _Aborted(str(exc)) from exc

            remote_before = _scrape_all(page, report)
            report.remote_before = len(remote_before)
            initial = diff(records, remote_before, threshold)
            report.missing_before = len(initial.missing)

            for record, _remote, score in initial.matched:
                outcomes[record.hash_id] = _outcome(
                    record, STATUS_ALREADY, "sudah ada di tab Tahap Belum diperiksa", score
                )

            if dry_run:
                for record in initial.missing:
                    outcomes[record.hash_id] = _outcome(record, STATUS_DRY_RUN, "dry-run: tidak diinjeksi")
                report.notes.append("Dry-run: tidak ada data yang dikirim ke portal.")
            else:
                for index, record in enumerate(initial.missing, start=1):
                    outcome = _inject_one(page, record, state, skp_min_score)
                    outcomes[record.hash_id] = outcome
                    report.notes.append(
                        f"[{index}/{len(initial.missing)}] baris {record.row} -> {outcome.status}"
                    )
                    if index < len(initial.missing):
                        time.sleep(max(pause_seconds, 0))

                records_by_hash = {record.hash_id: record for record in records}
                remote_after = _finalize_injection(
                    page,
                    report,
                    outcomes,
                    records_by_hash,
                    state,
                    threshold=threshold,
                    min_score=skp_min_score,
                    settle_seconds=settle_seconds,
                    retry_unverified=retry_unverified,
                    pause_seconds=pause_seconds,
                    quarantine_dir=quarantine_dir,
                )
                report.remote_after = len(remote_after)
                after = diff(records, remote_after, threshold)
                report.still_missing_after = len(after.missing)
        finally:
            browser.close()

    report.outcomes = [outcomes[record.hash_id] for record in records if record.hash_id in outcomes]


def run(
    json_path: str | Path,
    *,
    dry_run: bool = False,
    offline: bool = False,
    headless: bool = True,
    threshold: float = DEFAULT_THRESHOLD,
    skp_min_score: float = DEFAULT_MIN_SCORE,
    account: str = "ASEP",
    state_path: str | Path = DEFAULT_STATE_PATH,
    report_dir: str | Path = DEFAULT_REPORT_DIR,
    now=None,
    pause_seconds: float = DEFAULT_PAUSE_SECONDS,
    settle_seconds: float = DEFAULT_SETTLE_SECONDS,
    retry_unverified: int = 0,
    quarantine_dir: str | Path = DEFAULT_QUARANTINE_DIR,
) -> RunReport:
    """Jalankan pipeline lengkap dan hasilkan :class:`RunReport`.

    Mode:
        - ``live``: injeksi ke portal + verifikasi ulang.
        - ``dry_run``: hitung diff terhadap portal tanpa mengirim data.
        - ``offline``: hanya validasi berkas sumber (tanpa browser).
    """

    loaded = load_records(json_path, now=now)
    mode = "offline" if offline else ("dry-run" if dry_run else "live")
    report = RunReport(
        started_at=_timestamp(),
        source_path=loaded.source_path,
        mode=mode,
        total_rows=loaded.total_rows,
        valid_records=len(loaded.records),
        skipped=list(loaded.skipped),
    )
    report.notes.append(
        f"ambang pencocokan={threshold:.2f}; ambang SKP={skp_min_score:.2f}; state={state_path}"
    )
    report.notes.append(
        f"verifikasi: settle={settle_seconds:.1f}s; retry_unverified={max(retry_unverified, 0)}"
    )

    if not loaded.records:
        report.status = RUN_NO_DATA
        report.notes.append(
            "Tidak ada record valid setelah Strict Ingestion + Future-Date Guard; "
            "portal tidak dihubungi."
        )
        write_reports(report, report_dir)
        return report

    if offline:
        report.outcomes = [
            _outcome(record, STATUS_DRY_RUN, "mode offline: hanya validasi data")
            for record in loaded.records
        ]
        report.status = RUN_OK
        report.notes.append("Mode offline: browser tidak dijalankan.")
        write_reports(report, report_dir)
        return report

    try:
        _execute(
            report,
            loaded.records,
            dry_run=dry_run,
            headless=headless,
            threshold=threshold,
            skp_min_score=skp_min_score,
            account=account,
            state_path=Path(state_path),
            pause_seconds=pause_seconds,
            settle_seconds=settle_seconds,
            retry_unverified=max(retry_unverified, 0),
            quarantine_dir=Path(quarantine_dir),
        )
    except _Aborted as exc:
        report.status = RUN_ABORTED
        report.notes.append(f"pipeline dihentikan: {exc}")
    except Exception as exc:  # error tak terduga tetap dilaporkan
        report.status = RUN_ABORTED
        report.notes.append(f"error tak terduga: {type(exc).__name__}: {exc}")
        write_reports(report, report_dir)
        raise
    else:
        report.status = RUN_OK if not report.problems() else RUN_PARTIAL

    write_reports(report, report_dir)
    return report

def _mark_verification(verification, outcomes, state, records_by_hash) -> None:
    """Promosikan INJECTED → VERIFIED dan catat SUCCESS setelah terbukti."""

    for record, method, _remote in verification.verified:
        outcome = outcomes.get(record.hash_id)
        if outcome is None or outcome.status != STATUS_INJECTED:
            continue
        outcome.status = STATUS_VERIFIED
        outcome.detail = (outcome.detail + f" | terverifikasi via {method}").strip(" |")
        state.mark_success(
            record.hash_id,
            record.keterangan,
            slot=record.slot,
            tanggal=record.tanggal,
            jam_mulai=record.jam_mulai,
            verifikasi=method,
        )


def _write_quarantine(records, quarantine_dir, report) -> None:
    """Simpan record terkirim yang tidak terbukti (bahan tindak lanjut manual)."""

    if not records:
        return
    target = Path(quarantine_dir)
    target.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(WIB).strftime("%Y%m%d-%H%M%S")
    path = target / f"unverified-{stamp}.json"
    payload = {
        "dibuat": _timestamp(),
        "jumlah": len(records),
        "records": [
            {
                "row": record.row,
                "hash_id": record.hash_id,
                "slot": record.slot,
                "tanggal": record.tanggal,
                "jam_mulai": record.jam_mulai,
                "jam_selesai": record.jam_selesai,
                "uraian_tugas": record.uraian_tugas,
                "keterangan": record.keterangan,
            }
            for record in records
        ],
    }
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    report.quarantine.append(str(path))
    report.notes.append(f"karantina: {path} ({len(records)} record)")

def _finalize_injection(
    page,
    report: RunReport,
    outcomes: dict[str, RecordOutcome],
    records_by_hash: dict[str, Record],
    state: SyncState,
    *,
    threshold: float,
    min_score: float,
    settle_seconds: float,
    retry_unverified: int,
    pause_seconds: float,
    quarantine_dir: Path | str,
) -> list:
    """Buktikan hasil injeksi, (opsional) retry terbatas, lalu karantina sisanya."""

    attempt = 0
    remote: list = []
    while True:
        pending = [item for item in outcomes.values() if item.status == STATUS_INJECTED]
        if pending and settle_seconds > 0:
            time.sleep(settle_seconds)
        remote = _scrape_all(page, report)
        verification = verify_injection(
            [records_by_hash[item.hash_id] for item in pending], remote, threshold
        )
        report.verification = verification.ringkas()
        _mark_verification(verification, outcomes, state, records_by_hash)

        pending = [item for item in outcomes.values() if item.status == STATUS_INJECTED]
        if not pending or attempt >= retry_unverified:
            break
        attempt += 1
        report.notes.append(f"retry verifikasi ronde {attempt}: {len(pending)} record")
        for item in list(pending):
            record = records_by_hash[item.hash_id]
            outcomes[item.hash_id] = _inject_one(page, record, state, min_score)
            if pause_seconds > 0:
                time.sleep(pause_seconds)

    _finalize_leftover(outcomes, records_by_hash, state, quarantine_dir, report)
    return remote


def _finalize_leftover(outcomes, records_by_hash, state, quarantine_dir, report) -> int:
    """Tandai sisa INJECTED sebagai UNVERIFIED + karantina (dapat diuji langsung)."""

    leftover = [item for item in outcomes.values() if item.status == STATUS_INJECTED]
    for item in leftover:
        item.status = STATUS_UNVERIFIED
        item.detail = (item.detail + " | tidak terbukti pada verifikasi").strip(" |")
        state.mark_failure(
            item.hash_id, records_by_hash[item.hash_id].keterangan, STATUS_UNVERIFIED
        )
    report.verification["unverified_final"] = len(leftover)
    _write_quarantine([records_by_hash[item.hash_id] for item in leftover], quarantine_dir, report)
    return len(leftover)
