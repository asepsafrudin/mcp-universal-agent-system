#!/usr/bin/env python3
"""scripts/ops/verify_wa_notification_policy.py — Verifikasi kebijakan notifikasi WA.

Membuktikan bahwa siklus `cron_monitor_peraturan_{bpk,goid}` mematuhi kebijakan
anti-bloat: TIDAK ada alert per-regulasi dan TEPAT satu laporan penyelesaian.

Sinyal yang dipakai (dari log skrip, termasuk berkas rotasi .log.N / .gz):
- `MEMULAI FULL INDEXING UPDATE PERATURAN`  -> siklus dimulai
- `LAPORAN PERFORMA FULL INDEXING`          -> siklus selesai
- `WhatsApp alert sent for:`                -> alert per-regulasi (harus 0)
- `[Notify] Laporan penyelesaian terkirim`  -> laporan FINISH terkirim (harus 1)
- `[Notify] Laporan penyelesaian sudah terkirim` -> FINISH idempoten dilewati

Jadwal: harian 23:30 (`30 23 * * *`) — keluar cepat bila tidak ada siklus hari itu.
Exit code: 0 = PASS/NO_CYCLE, 1 = ada FAIL (terdeteksi pelanggaran/regresi).
"""
from __future__ import annotations

import argparse
import gzip
import json
import logging
import sys
from datetime import date, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
LOG_DIR = REPO_ROOT / "logs"
REPORT_DIR = REPO_ROOT / "storage" / "reports"
STATE_FILE = REPO_ROOT / "storage" / "admin_data" / "wa_notify_verify_state.json"
JOBS = {"bpk": "cron_monitor_peraturan_bpk", "goid": "cron_monitor_peraturan_goid"}
AUX_WA_CRON_LOGS = (
    "knowledge-index-nightly",
    "storage_maintenance",
    "cron_polling_mingguan",
    "cron_ucapan_ulang_tahun",
    "cron_pengingat_ronda",
    "cron_pengingat_kerja_bakti",
    "wa_ack_reconcile",
)

log = logging.getLogger("verify_wa_notification_policy")
log.setLevel(logging.INFO)
if not log.handlers:
    _handler = logging.FileHandler(LOG_DIR / "verify_wa_notification.log", encoding="utf-8")
    _handler.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
    log.addHandler(_handler)
    if sys.stdout.isatty():
        log.addHandler(logging.StreamHandler(sys.stdout))


def iter_log_lines(stem: str):
    """Hasilkan baris dari log aktif + berkas rotasi (.1 .. .N[.gz])."""
    for path in sorted(LOG_DIR.glob(f"{stem}.log*")):
        try:
            if path.suffix == ".gz":
                with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
                    yield from fh
            else:
                with open(path, "r", encoding="utf-8", errors="replace") as fh:
                    yield from fh
        except OSError as exc:  # pragma: no cover - IO defensif
            log.warning("Gagal membaca %s: %s", path, exc)


def audit_job(stem: str, target: str) -> dict:
    prefix = f"[{target}"
    started = finished = alerts = sent = skipped = 0
    for line in iter_log_lines(stem):
        if not line.startswith(prefix):
            continue
        if "MEMULAI FULL INDEXING UPDATE PERATURAN" in line:
            started += 1
        elif "LAPORAN PERFORMA FULL INDEXING" in line:
            finished += 1
        elif "WhatsApp alert sent for:" in line:
            alerts += 1
        elif "[Notify] Laporan penyelesaian terkirim" in line:
            sent += 1
        elif "[Notify] Laporan penyelesaian sudah terkirim" in line:
            skipped += 1

    if started == 0 and finished == 0:
        status = "NO_CYCLE"
    elif alerts > 0:
        status = "FAIL_BLOAT"
    elif sent > 1:
        status = "FAIL_MULTI_REPORT"
    elif sent + skipped == 0:
        status = "WARN_NO_MARKER"  # siklus sebelum instrumentasi [Notify]
    elif sent == 0:
        status = "PASS_IDEMPOTENT_SKIP"
    else:
        status = "PASS"
    return {
        "job": stem,
        "cycle_started": started,
        "cycle_finished": finished,
        "per_regulation_alerts": alerts,
        "finish_sent": sent,
        "finish_skipped": skipped,
        "status": status,
    }


def _line_matches_date(line: str, target: str) -> bool:
    return (
        line.startswith(target)
        or f"[{target}" in line
        or f"{target} " in line
        or f"{target}T" in line
    )


def audit_aux_wa_cron(stem: str, target: str) -> dict:
    """Ringkas aktivitas & anomali harian cron WA lain tanpa mematahkan audit bpk/goid."""
    matched_lines = 0
    sent_markers = 0
    issue_markers = 0
    issue_tokens = (
        "[error]",
        "[warning]",
        "traceback",
        "root_not_found",
        "tidak terkirim",
        "no_poll_active",
        "send_satria_message=false",
    )
    for line in iter_log_lines(stem):
        if not _line_matches_date(line, target):
            continue
        matched_lines += 1
        low = line.lower()
        if any(tok in low for tok in issue_tokens):
            issue_markers += 1
        elif (
            "terkirim" in low
            or "dikirim" in low
            or "berhasil" in low
            or '"status": "pass"' in low
        ):
            sent_markers += 1

    if matched_lines == 0:
        status = "NO_ACTIVITY"
    elif issue_markers > 0:
        status = "WARN"
    else:
        status = "OK"

    return {
        "job": stem,
        "matched_lines": matched_lines,
        "sent_markers": sent_markers,
        "issue_markers": issue_markers,
        "status": status,
    }


def _already_reported(key: str) -> bool:
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return key in state


def _mark_reported(key: str) -> None:
    try:
        state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        state = {}
    state[key] = datetime.now().isoformat(timespec="seconds")
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verifikasi kebijakan notifikasi WhatsApp cron regulasi")
    parser.add_argument("--date", default=date.today().isoformat(), help="Tanggal siklus (YYYY-MM-DD), default hari ini")
    parser.add_argument("--no-notify", action="store_true", help="Jangan kirim ringkasan WhatsApp")
    parser.add_argument("--json", action="store_true", help="Cetak JSON saja")
    args = parser.parse_args()

    results = [audit_job(stem, args.date) for stem in JOBS.values()]
    aux_results = [audit_aux_wa_cron(stem, args.date) for stem in AUX_WA_CRON_LOGS]
    failures = [r for r in results if r["status"].startswith("FAIL")]
    cycles = [r for r in results if r["status"] != "NO_CYCLE"]
    overall = "FAIL" if failures else ("PASS" if cycles else "NO_CYCLE")

    payload = {
        "date": args.date,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "overall": overall,
        "results": results,
        "aux_wa_crons": aux_results,
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = REPORT_DIR / f"wa-notification-verify-{args.date}.json"
    md_path = REPORT_DIR / f"wa-notification-verify-{args.date}.md"
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lines = [f"# Verifikasi Notifikasi WhatsApp — {args.date}", "", f"**Hasil: {overall}**", "",
             "| Job | Siklus mulai | Selesai | Alert per-regulasi | FINISH terkirim | FINISH dilewati | Status |",
             "|---|---|---|---|---|---|---|"]
    for r in results:
        lines.append(
            f"| {r['job']} | {r['cycle_started']} | {r['cycle_finished']} | {r['per_regulation_alerts']} "
            f"| {r['finish_sent']} | {r['finish_skipped']} | {r['status']} |"
        )
    lines += [
        "",
        "## Ringkasan Log Cron WhatsApp Lainnya",
        "",
        "| Job | Baris log | Penanda terkirim | Peringatan/error | Status |",
        "|---|---|---|---|---|",
    ]
    for a in aux_results:
        lines.append(
            f"| {a['job']} | {a['matched_lines']} | {a['sent_markers']} | {a['issue_markers']} | {a['status']} |"
        )
    lines += ["", f"Log sumber: `logs/cron_monitor_peraturan_*.log*` & `logs/<job>.log*` — filter `{args.date}`."]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    log.info("Verifikasi %s: %s (%s)", args.date, overall, ", ".join(f"{r['job']}={r['status']}" for r in results))
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Verifikasi {args.date}: {overall}")
        for r in results:
            print(f"  {r['job']}: {r['status']} (alerts={r['per_regulation_alerts']}, "
                  f"finish_sent={r['finish_sent']}, finish_skipped={r['finish_skipped']})")
        for a in aux_results:
            print(
                f"  [aux] {a['job']}: {a['status']} "
                f"(lines={a['matched_lines']}, sent={a['sent_markers']}, issues={a['issue_markers']})"
            )
        print(f"  laporan: {md_path.relative_to(REPO_ROOT)}")

    # Kirim SATU ringkasan hanya bila memang ada siklus dan belum pernah dilaporkan.
    key = f"{args.date}:{overall}"
    if cycles and not args.no_notify and not _already_reported(key):
        try:
            sys.path.insert(0, str(REPO_ROOT))
            from scripts.satria_notifier import send_satria_message
            send_satria_message(
                f"🔎 *VERIFIKASI NOTIFIKASI WA — {overall}*\n\n"
                f"• Tanggal: {args.date}\n"
                + "".join(
                    f"• {r['job'].upper()}: {r['status']} (alert/reg={r['per_regulation_alerts']}, "
                    f"FINISH={r['finish_sent']})\n" for r in results
                )
                + f"• Laporan: `{md_path.relative_to(REPO_ROOT)}`\n"
            )
            _mark_reported(key)
        except Exception as exc:  # noqa: BLE001 - notifikasi tidak boleh menggagalkan verifikasi
            log.warning("Notifikasi WhatsApp gagal: %s", exc)

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
