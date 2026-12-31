#!/usr/bin/env python3
"""Cron job sekali jalan (one-shot) untuk pemetaan akun resmi Instagram K/L, BUMN, dan sumber terpercaya.

Menjalankan `discover_instagram_catalog` untuk tier `kl`, `bumn`, dan `trusted_source`,
mengirim ringkasan hasil via WhatsApp (`scripts.ops.mcp_alert`), menulis marker `.done`,
dan menghapus baris cron dirinya sendiri dari crontab agar hanya berjalan sekali.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.ops.mcp_alert import _resolve_target_phone, send_whatsapp_via_satria  # noqa: E402
from scripts.ops.medsos_search_cli import (  # noqa: E402
    DEFAULT_CDP_URL,
    DEFAULT_EXTRA_SOURCES_PATH,
    DEFAULT_IG_INDEX_PATH,
    CDPClient,
    discover_instagram_catalog,
)

DONE_MARKER = PROJECT_ROOT / "storage/reports/medsos/ig_discovery_oneshot_20261231.done"
TARGET_TIERS: tuple[str, ...] = ("kl", "bumn", "trusted_source")


def _remove_self_from_crontab() -> bool:
    """Hapus baris cron `cron_discover_ig_oneshot.py` dari crontab user aktif."""
    res = subprocess.run(["crontab", "-l"], capture_output=True, text=True, check=False)
    if res.returncode != 0:
        return False
    lines = res.stdout.splitlines()
    filtered = [ln for ln in lines if "cron_discover_ig_oneshot.py" not in ln]
    if len(filtered) == len(lines):
        return True
    new_cron = "\n".join(filtered) + ("\n" if filtered else "")
    upd = subprocess.run(["crontab", "-"], input=new_cron, text=True, capture_output=True, check=False)
    return upd.returncode == 0


def format_whatsapp_summary(
    *,
    tier_stats: dict[str, int],
    total_records: int,
    verified_count: int,
    sample_matches: list[str],
    out_path: Path,
    error_msg: str | None = None,
) -> str:
    """Susun pesan ringkas laporan hasil discovery Instagram untuk WhatsApp."""
    now_str = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M %Z")
    if error_msg:
        return (
            "❌ *Laporan Cron Discovery Instagram (Gagal)*\n"
            f"Waktu: {now_str}\n"
            f"Error: {error_msg[:300]}\n"
            f"Output sementara: `{out_path}`"
        )

    tier_line = ", ".join(f"{k}: +{v}" for k, v in tier_stats.items())
    lines = [
        "✅ *Laporan Discovery Akun Resmi Instagram*",
        f"Waktu selesai: {now_str}",
        f"Diproses sesi ini: {sum(tier_stats.values())} ({tier_line})",
        f"Total di indeks: *{total_records}* entitas | Verified: *{verified_count}*",
    ]
    if sample_matches:
        lines.append("")
        lines.append("📌 *Sampel temuan terbaru:*")
        lines.extend(f"• {s}" for s in sample_matches[:6])
    lines.extend(["", f"📄 Indeks: `{out_path}`"])
    return "\n".join(lines)


async def run_oneshot(
    *,
    cdp_url: str,
    delay: float,
    recipient: str | None,
    dry_run: bool,
) -> int:
    """Eksekusi discovery one-shot dan laporkan via WhatsApp."""
    if DONE_MARKER.exists() and not dry_run:
        print(f"Marker sudah ada ({DONE_MARKER}); lewati eksekusi.")
        return 0

    if dry_run:
        phone = _resolve_target_phone(recipient)
        print(f"[DRY-RUN] Target tiers: {TARGET_TIERS} | CDP: {cdp_url} | Delay: {delay}s | WA: {phone}")
        return 0

    client = CDPClient(cdp_url=cdp_url)
    tier_stats: dict[str, int] = {}
    new_records: list[dict[str, Any]] = []
    error_msg: str | None = None

    try:
        for tier in TARGET_TIERS:
            extra = DEFAULT_EXTRA_SOURCES_PATH if tier in ("bumn", "trusted_source") else None
            summary = await discover_instagram_catalog(
                client,
                out_path=PROJECT_ROOT / DEFAULT_IG_INDEX_PATH,
                tier=tier,
                only_ok=True,
                limit=100,
                per_query_limit=3,
                delay=delay,
                refresh=False,
                extra_file=extra,
            )
            tier_stats[tier] = int(summary.get("processed_now", 0))
            new_records.extend(summary.get("records", []))
    except Exception as exc:  # noqa: BLE001
        error_msg = str(exc)

    out_path = PROJECT_ROOT / DEFAULT_IG_INDEX_PATH
    total_records = 0
    verified_count = 0
    if out_path.exists():
        data = json.loads(out_path.read_text(encoding="utf-8"))
        records = data.get("records", [])
        total_records = len(records)
        verified_count = sum(1 for r in records if (r.get("best_match") or r.get("verified_match") or {}).get("verified"))

    sample_matches: list[str] = []
    for rec in new_records:
        bm = rec.get("best_match") or rec.get("verified_match")
        if bm:
            badge = "✓" if bm.get("verified") else "-"
            sample_matches.append(f"{rec.get('domain') or rec.get('key')} -> @{bm['username']} [{badge}]")

    msg = format_whatsapp_summary(
        tier_stats=tier_stats,
        total_records=total_records,
        verified_count=verified_count,
        sample_matches=sample_matches,
        out_path=DEFAULT_IG_INDEX_PATH,
        error_msg=error_msg,
    )
    print(msg)

    phone = _resolve_target_phone(recipient)
    wa_ok = send_whatsapp_via_satria(msg, phone)
    print(f"WA delivery to {phone}: {'OK' if wa_ok else 'FAILED'}")

    if error_msg is None:
        DONE_MARKER.parent.mkdir(parents=True, exist_ok=True)
        DONE_MARKER.write_text(datetime.now(timezone.utc).isoformat(), encoding="utf-8")
        removed = _remove_self_from_crontab()
        print(f"Crontab self-cleanup: {'OK' if removed else 'SKIPPED'}")
        return 0
    return 1


def main() -> None:
    """Entry point CLI cron one-shot."""
    parser = argparse.ArgumentParser(description="Cron one-shot discovery akun resmi Instagram + laporan WA.")
    parser.add_argument("--cdp-url", default=DEFAULT_CDP_URL)
    parser.add_argument("--delay", type=float, default=3.0)
    parser.add_argument("--recipient", default=None, help="Nomor WA penerima (default dari env/satria_notifier)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    raise SystemExit(
        asyncio.run(
            run_oneshot(
                cdp_url=args.cdp_url,
                delay=args.delay,
                recipient=args.recipient,
                dry_run=args.dry_run,
            )
        )
    )


if __name__ == "__main__":
    main()
