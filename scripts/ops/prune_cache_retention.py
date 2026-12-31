#!/usr/bin/env python3
"""scripts/ops/prune_cache_retention.py — Retensi cache disk secara fail-closed.

Menjalankan pembersihan berkas cache kedaluwarsa di `storage/` dengan pola:
- **Dry-run default**: hanya menulis manifest laporan ke `storage/reports/`;
  penghapusan fisik hanya terjadi dengan `--apply`.
- **Fail-closed**: menolak berjalan bila daftar proteksi kosong atau target
  berada di luar direktori `storage/` yang diizinkan.
- **WebSyncCache GC**: membersihkan berkas `.md` yatim di `storage/web_cache/`.

Contoh:
    python3 scripts/ops/prune_cache_retention.py          # dry-run
    python3 scripts/ops/prune_cache_retention.py --apply  # eksekusi hapus
"""
from __future__ import annotations

import argparse
import sys
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from servers.knowledge.web_sync_cache import WebSyncCache  # noqa: E402

PROTECTED_NAMES: frozenset[str] = frozenset(
    {
        "web_sync_index.db",
        "web_sync_index.db-wal",
        "web_sync_index.db-shm",
        ".gitkeep",
    }
)
PROTECTED_SEGMENTS: frozenset[str] = frozenset({"gdrive_index", "ltm_snapshots"})


@dataclass(frozen=True)
class CacheTarget:
    """Definisi target direktori cache beserta batas umur retensi (hari)."""

    rel_path: str
    ttl_days: float


DEFAULT_TARGETS: tuple[CacheTarget, ...] = (
    CacheTarget("storage/cache/browser_sessions", 7.0),
    CacheTarget("storage/cache/correspondence_pdfs", 30.0),
    CacheTarget("storage/cache/ocr", 30.0),
    CacheTarget("storage/admin_data/ocr_cache", 30.0),
    CacheTarget("storage/admin_data/gdrive_kk_cache", 30.0),
)


@dataclass(frozen=True)
class PruneCandidate:
    """Berkas kandidat retensi."""

    path: Path
    target_rel: str
    age_days: float
    size_bytes: int


def _is_protected(path: Path) -> bool:
    if path.name in PROTECTED_NAMES:
        return True
    return any(part in PROTECTED_SEGMENTS for part in path.parts)


def collect_candidates(
    repo_root: Path,
    targets: tuple[CacheTarget, ...] = DEFAULT_TARGETS,
    now: float | None = None,
) -> list[PruneCandidate]:
    """Kumpulkan kandidat berkas cache yang melampaui TTL (fail-closed)."""
    if not PROTECTED_NAMES or not PROTECTED_SEGMENTS:
        raise RuntimeError("Daftar proteksi kosong — operasi dibatalkan (fail-closed).")

    storage_root = (repo_root / "storage").resolve()
    ref_now = time.time() if now is None else now
    candidates: list[PruneCandidate] = []

    for target in targets:
        target_dir = (repo_root / target.rel_path).resolve()
        try:
            target_dir.relative_to(storage_root)
        except ValueError as exc:
            raise RuntimeError(
                f"Target di luar storage/ ditolak (fail-closed): {target.rel_path}"
            ) from exc

        if not target_dir.is_dir():
            continue

        for item in sorted(target_dir.rglob("*")):
            if not item.is_file() or _is_protected(item):
                continue
            stat = item.stat()
            age_days = (ref_now - stat.st_mtime) / 86400.0
            if age_days >= target.ttl_days:
                candidates.append(
                    PruneCandidate(
                        path=item,
                        target_rel=target.rel_path,
                        age_days=round(age_days, 2),
                        size_bytes=stat.st_size,
                    )
                )
    return candidates


def _count_web_cache_orphans(web_cache_dir: Path) -> int:
    if not (web_cache_dir / "web_sync_index.db").is_file():
        return 0
    cache = WebSyncCache(cache_dir=web_cache_dir)
    with cache._connect() as conn:  # noqa: SLF001
        active = {
            str(Path(row["local_file"]).resolve())
            for row in conn.execute("SELECT local_file FROM web_cache_entries").fetchall()
        }
    return sum(
        1 for md in web_cache_dir.rglob("*.md") if str(md.resolve()) not in active
    )


def _prune_empty_subdirs(target_dir: Path) -> int:
    removed = 0
    if not target_dir.is_dir():
        return 0
    for sub in sorted(target_dir.rglob("*"), key=lambda p: len(p.parts), reverse=True):
        if sub.is_dir() and not any(sub.iterdir()):
            sub.rmdir()
            removed += 1
    return removed


def run_retention(
    *,
    repo_root: Path = REPO_ROOT,
    targets: tuple[CacheTarget, ...] = DEFAULT_TARGETS,
    apply: bool = False,
    now: float | None = None,
) -> dict[str, int | str]:
    """Jalankan evaluasi atau eksekusi retensi cache dan tulis laporan ke `storage/reports/`."""
    candidates = collect_candidates(repo_root=repo_root, targets=targets, now=now)
    web_cache_dir = (repo_root / "storage" / "web_cache").resolve()

    deleted_files = 0
    freed_bytes = 0
    empty_dirs_removed = 0
    if apply:
        for cand in candidates:
            if cand.path.is_file() and not _is_protected(cand.path):
                cand.path.unlink()
                deleted_files += 1
                freed_bytes += cand.size_bytes
        for target in targets:
            empty_dirs_removed += _prune_empty_subdirs((repo_root / target.rel_path).resolve())
        web_orphans = (
            WebSyncCache(cache_dir=web_cache_dir).prune_orphans()
            if (web_cache_dir / "web_sync_index.db").is_file()
            else 0
        )
    else:
        web_orphans = _count_web_cache_orphans(web_cache_dir)

    report_dir = repo_root / "storage" / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d")
    report_path = report_dir / f"cache-retention-{stamp}.md"

    mode_label = "APPLY" if apply else "DRY-RUN"
    total_cand_bytes = sum(c.size_bytes for c in candidates)
    lines = [
        f"# Laporan Retensi Cache Disk ({mode_label}) — {stamp}",
        "",
        f"- Kandidat berkas kedaluwarsa: **{len(candidates)}** ({total_cand_bytes / (1024 * 1024):.2f} MB)",
        f"- Berkas terhapus: **{deleted_files}** ({freed_bytes / (1024 * 1024):.2f} MB)",
        f"- Subdirektori kosong terhapus: **{empty_dirs_removed}**",
        f"- Berkas yatim `storage/web_cache/`: **{web_orphans}**",
        "",
        "## Rincian Target",
        "",
        "| Target | TTL (hari) |",
        "|---|---:|",
    ]
    for target in targets:
        lines.append(f"| `{target.rel_path}` | {int(target.ttl_days)} |")

    if candidates:
        lines.extend(["", "## Sampel Kandidat (maks 30)", ""])
        for cand in candidates[:30]:
            rel = cand.path.relative_to(repo_root)
            lines.append(f"- `{rel}` ({cand.age_days} hari, {cand.size_bytes} B)")

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {
        "mode": mode_label,
        "candidates": len(candidates),
        "deleted_files": deleted_files,
        "freed_bytes": freed_bytes,
        "web_orphans": web_orphans,
        "report_path": str(report_path),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Retensi cache disk fail-closed.")
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Hapus berkas kandidat secara fisik (default: dry-run).",
    )
    args = parser.parse_args()
    summary = run_retention(apply=args.apply)
    print(
        f"[cache-retention] mode={summary['mode']} candidates={summary['candidates']} "
        f"deleted={summary['deleted_files']} web_orphans={summary['web_orphans']} "
        f"report={summary['report_path']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
