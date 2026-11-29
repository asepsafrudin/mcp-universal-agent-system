#!/usr/bin/env python3
"""Pembersih rekaman uji SIKERJA — fail-closed (Fase 5).

Alur: login -> inventaris tab -> pilih kandidat (penanda/id) -> tulis manifest
-> (dry-run berhenti) -> hapus satu per satu dengan navigasi ulang -> verifikasi.

Contoh::

    # lihat kandidat saja (bawaan; tidak menghapus)
    python clean_sikerja_test_records.py --marker "[TEST UJI INJEKSI]"
    # benar-benar menghapus
    python clean_sikerja_test_records.py --marker "[TEST UJI INJEKSI]" --apply
    # hanya id tertentu
    python clean_sikerja_test_records.py --id 11593535 --apply

Manifest ditulis ke ``storage/sikerja/cleanup/`` **sebelum** penghapusan.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

PROJECT_DIR = "/home/aseps/MCP/workspace/sikerja_kemendagri"
sys.path.insert(0, PROJECT_DIR)

from playwright.sync_api import sync_playwright  # noqa: E402

from core import cleanup, portal  # noqa: E402
from core.cleanup import CleanupError  # noqa: E402
from core.guard import WIB  # noqa: E402
from sikerja_credentials import (  # noqa: E402
    SikerjaCredentialError,
    load_sikerja_credentials,
)

DEFAULT_REPORT_DIR = Path("/home/aseps/MCP/storage/sikerja/cleanup")


def _stamp() -> str:
    return datetime.now(WIB).strftime("%Y%m%d-%H%M%S")


def _open_status_page(page) -> None:
    page.goto(
        portal.TRANSAKSI_URL, wait_until="domcontentloaded", timeout=portal.DEFAULT_TIMEOUT_MS
    )


def _inventory(page) -> list:
    return portal.build_tab_plan(page.evaluate(portal.JS_TAB_INVENTORY) or {})


def _rows_all(page, plan: list) -> list[dict]:
    rows: list[dict] = []
    for tab in plan:
        if tab.tab_id:
            try:
                page.click(f"#{tab.tab_id} a", timeout=5_000)
                page.wait_for_timeout(portal.OVERLAY_PAUSE_MS)
            except Exception:
                pass
        rows.extend(portal.scrape_deletable_rows(page, tab.table_id))
    return rows


def _write_manifest(report_dir: Path, manifest: dict, stamp: str) -> Path:
    report_dir.mkdir(parents=True, exist_ok=True)
    json_path = report_dir / f"manifest-{stamp}.json"
    md_path = report_dir / f"manifest-{stamp}.md"
    payload = json.dumps(manifest, indent=2, ensure_ascii=False)
    json_path.write_text(payload, encoding="utf-8")
    md_path.write_text(cleanup.render_markdown(manifest), encoding="utf-8")
    return json_path

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Pembersih rekaman uji SIKERJA (fail-closed)")
    parser.add_argument("--marker", default=None, help="Penanda teks baris yang akan dihapus")
    parser.add_argument(
        "--id", dest="ids", action="append", default=[], help="ID rekaman eksplisit (boleh berulang)"
    )
    parser.add_argument("--apply", action="store_true", help="Benar-benar menghapus (bawaan: dry-run)")
    parser.add_argument("--headed", action="store_true", help="Tampilkan browser")
    parser.add_argument("--account", default="ASEP", help="Sufiks akun kredensial (default: ASEP)")
    parser.add_argument(
        "--report-dir", default=str(DEFAULT_REPORT_DIR), help="Direktori manifest & tangkapan layar"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.marker and not args.ids:
        parser.error("isi minimal satu dari --marker atau --id")

    mode = "apply" if args.apply else "dry-run"
    try:
        credentials = load_sikerja_credentials(args.account)
    except SikerjaCredentialError as exc:
        print(f"[FATAL] {exc}")
        return 3

    report_dir = Path(args.report_dir)
    stamp = _stamp()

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

            _open_status_page(page)
            plan = _inventory(page)
            if not plan:
                print("[FATAL] tidak ada tabel status terdeteksi; operasi dibatalkan")
                return 3

            rows = _rows_all(page, plan)
            print(f"Baris terbaca: {len(rows)} pada {len(plan)} tabel")
            candidates = cleanup.select_candidates(rows, marker=args.marker, ids=args.ids)
            try:
                cleanup.assert_safe(candidates, mode)
            except CleanupError as exc:
                print(f"[FATAL] {exc}")
                return 2

            manifest = cleanup.build_manifest(
                candidates,
                marker=args.marker,
                ids=args.ids,
                mode=mode,
                source=portal.TRANSAKSI_URL,
            )
            manifest_path = _write_manifest(report_dir, manifest, stamp)
            print(f"Manifest: {manifest_path} ({len(candidates)} kandidat)")
            for item in candidates:
                print(f"  - {item['id']} [{item['tabel']}] {item['teks'][:90]}")

            if mode == "dry-run":
                print("Mode dry-run: tidak ada yang dihapus. Tambahkan --apply untuk menghapus.")
                return 0

            deleted: list[str] = []
            failed: list[dict] = []
            for item in candidates:
                # README: portal me-redirect ke form setelah hapus -> DOM harus di-reset.
                _open_status_page(page)
                try:
                    portal.delete_record(page, item["id"])
                    deleted.append(item["id"])
                    print(f"  dihapus: {item['id']}")
                except Exception as exc:  # noqa: BLE001 - dilaporkan per item
                    failed.append({"id": item["id"], "alasan": str(exc)})
                    print(f"  GAGAL {item['id']}: {exc}")

            _open_status_page(page)
            remaining_rows = _rows_all(page, _inventory(page))
            remaining = [
                item["id"]
                for item in cleanup.select_candidates(remaining_rows, marker=args.marker, ids=args.ids)
            ]
            cleanup.apply_results(
                manifest, deleted=deleted, failed=failed, remaining_ids=remaining
            )
            _write_manifest(report_dir, manifest, stamp)

            shot = report_dir / f"setelah-bersih-{stamp}.png"
            try:
                page.screenshot(path=str(shot))
            except Exception:
                shot = None

            print(
                f"Selesai: dihapus={len(deleted)} gagal={len(failed)} "
                f"masih_ada={len(remaining)} bersih={manifest['verifikasi']['bersih']}"
            )
            if shot:
                print(f"Tangkapan layar: {shot}")
            return 0 if not remaining and not failed else 1
        finally:
            browser.close()


if __name__ == "__main__":
    raise SystemExit(main())
