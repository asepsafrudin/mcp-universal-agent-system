#!/usr/bin/env python3
"""Utilitas state idempotensi laporan SIKERJA (Fase 3).

Perintah::

    python state_tool.py stats
    python state_tool.py archive-legacy [--apply]
    python state_tool.py verify [--headed]

``archive-legacy`` berjalan **dry-run** secara bawaan; penulisan hanya terjadi
dengan ``--apply`` (operasi fail-closed).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from playwright.sync_api import sync_playwright

from core import portal  # noqa: E402
from core.guard import WIB  # noqa: E402
from core.matcher import RemoteRecord  # noqa: E402
from core.runner import DEFAULT_REPORT_DIR, DEFAULT_STATE_PATH  # noqa: E402
from core.state import StateCorruptError, SyncState  # noqa: E402
from core.verify import verify_state  # noqa: E402
from sikerja_credentials import (  # noqa: E402
    SikerjaCredentialError,
    load_sikerja_credentials,
)


def _stamp() -> str:
    return datetime.now(WIB).strftime("%Y%m%d-%H%M%S")


def cmd_stats(args: argparse.Namespace) -> int:
    state = SyncState(args.state)
    try:
        stats = state.stats()
    except StateCorruptError as exc:
        print(f"[FATAL] {exc}")
        return 3
    print(json.dumps(stats, indent=2, ensure_ascii=False))
    if stats["legacy"]:
        print(
            f"\nInfo: {stats['legacy']} entri hash lama tidak dapat diverifikasi ulang; "
            "jalankan `archive-legacy --apply` untuk memisahkannya."
        )
    return 0


def cmd_archive(args: argparse.Namespace) -> int:
    state = SyncState(args.state)
    try:
        moved, preview = state.archive_legacy(apply=args.apply)
    except StateCorruptError as exc:
        print(f"[FATAL] {exc}")
        return 3

    if moved == 0:
        print("Tidak ada entri hash lama; state sudah bersih.")
        return 0

    mode = "DITERAPKAN" if args.apply else "DRY-RUN (tambahkan --apply untuk menulis)"
    print(f"{mode}: {moved} entri lama dipindah ke kunci '_legacy'.")
    if not args.apply:
        print(f"Pratinjau kunci akhir: {sorted(preview)[:8]}")
    return 0

def _write_verify_report(result, report_dir: str | Path, state_path: str | Path) -> list[Path]:
    target = Path(report_dir)
    target.mkdir(parents=True, exist_ok=True)
    stamp = _stamp()
    md_path = target / f"state-verify-{stamp}.md"
    json_path = target / f"state-verify-{stamp}.json"

    ringkas = result.ringkas()
    status = "OK" if not result.orphan_state and not result.duplicates else "PERLU TELAAH"
    labels = {
        "state_total": "Entri state",
        "state_success": "Entri SUCCESS",
        "state_legacy": "Entri hash lama",
        "state_with_slot": "Entri dengan slot",
        "remote_total": "Rekaman portal",
        "matched": "Cocok",
        "orphan_state": "State tanpa rekaman",
        "untracked_remote": "Rekaman tanpa state",
        "duplicates": "Duplikat portal",
    }
    lines = [
        "# Verifikasi State SIKERJA",
        "",
        f"- **Waktu:** {datetime.now(WIB).strftime('%Y-%m-%d %H:%M:%S WIB')}",
        f"- **State:** `{state_path}`",
        f"- **Status:** {status}",
        "",
        "## Ringkasan",
        "",
        "| Metrik | Nilai |",
        "|---|---|",
    ]
    for key, label in labels.items():
        lines.append(f"| {label} | {ringkas[key]} |")

    if result.per_tab:
        lines += ["", "## Cakupan Tab", "", "| Tab | Baris |", "|---|---|"]
        for label, total in sorted(result.per_tab.items()):
            lines.append(f"| {label} | {total} |")

    if result.orphan_state:
        lines += ["", f"## State Tanpa Rekaman ({len(result.orphan_state)})", ""]
        for key in result.orphan_state[:50]:
            lines.append(f"- `{key}`")

    if result.duplicates:
        lines += ["", f"## Duplikat Portal ({len(result.duplicates)})", ""]
        for slot, items in result.duplicates:
            lines.append(
                f"- slot `{slot}` ×{len(items)} ({items[0].sumber}): {items[0].keterangan[:80]}"
            )

    if result.untracked_remote:
        lines += [
            "",
            f"## Rekaman Portal Tanpa State (contoh 20 dari {len(result.untracked_remote)})",
            "",
        ]
        for item in result.untracked_remote[:20]:
            lines.append(
                f"- {item.tanggal} {item.jam_mulai} ({item.sumber}): {item.keterangan[:70]}"
            )

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    json_path.write_text(
        json.dumps(
            {
                "ringkas": ringkas,
                "orphan_state": result.orphan_state,
                "untracked_remote": [item.__dict__ for item in result.untracked_remote],
                "duplicates": [[slot, len(items)] for slot, items in result.duplicates],
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return [md_path, json_path]

def cmd_verify(args: argparse.Namespace) -> int:
    try:
        credentials = load_sikerja_credentials(args.account)
    except SikerjaCredentialError as exc:
        print(f"[FATAL] {exc}")
        return 3

    state = SyncState(args.state)
    try:
        entries = state.entries()
    except StateCorruptError as exc:
        print(f"[FATAL] {exc}")
        return 3

    remote: list[RemoteRecord] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not args.headed)
        page = browser.new_context(ignore_https_errors=True).new_page()
        try:
            if not portal.server_ready(page):
                print("[FATAL] portal SIKERJA tidak merespons HTTP 200 (pre-flight)")
                return 3
            try:
                portal.login(page, credentials.username, credentials.password)
            except portal.LoginError as exc:
                print(f"[FATAL] {exc}")
                return 3
            remote = portal.scrape_all_status(page).records
        finally:
            browser.close()

    result = verify_state(entries, remote)
    paths = _write_verify_report(result, args.report_dir, args.state)

    ringkas = result.ringkas()
    print("Ringkasan verifikasi state:")
    for key, value in ringkas.items():
        if key != "per_tab":
            print(f"  {key}: {value}")
    for label, total in sorted(ringkas["per_tab"].items()):
        print(f"  tab {label}: {total} baris")
    for path in paths:
        print(f"Laporan: {path}")

    return 1 if (result.orphan_state or result.duplicates) else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Utilitas state idempotensi SIKERJA")
    parser.add_argument("--state", default=str(DEFAULT_STATE_PATH), help="Path berkas state")
    subs = parser.add_subparsers(dest="command", required=True)

    subs.add_parser("stats", help="Ringkasan isi state").set_defaults(func=cmd_stats)

    archive = subs.add_parser("archive-legacy", help="Pisahkan entri hash lama ke '_legacy'")
    archive.add_argument("--apply", action="store_true", help="Tulis perubahan (bawaan: dry-run)")
    archive.set_defaults(func=cmd_archive)

    verify = subs.add_parser("verify", help="Bandingkan state dengan portal (butuh login)")
    verify.add_argument("--headed", action="store_true", help="Tampilkan browser")
    verify.add_argument("--account", default="ASEP", help="Sufiks akun kredensial (default: ASEP)")
    verify.add_argument(
        "--report-dir", default=str(DEFAULT_REPORT_DIR), help="Direktori laporan verifikasi"
    )
    verify.set_defaults(func=cmd_verify)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
