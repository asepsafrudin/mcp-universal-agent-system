#!/usr/bin/env python3
"""Indeksasi korpus knowledge sesuai manifest namespace (Fase 1 TASK-344).

SSOT namespace: ``config/knowledge-namespaces.json``.
Doktrin: ``docs/04-operations/12-namespace-korpus-knowledge.md``.

TASK-352: report JSON v2 (``report_version: 2``) menambah ``run_id``,
``scan_mode``, ``source_commit``, ``changed/skipped/deleted_files``,
``chunk_delta``/``embedding_delta``, ``chunk_config_hash``,
``duration_breakdown``, dan ``idempotency_check`` **tanpa menghapus field lama**
(kontrak ``nightly_knowledge_index_wa.build_message()`` tetap utuh).

Pemakaian:
    python3 scripts/ops/index_knowledge_corpora.py --dry-run
    python3 scripts/ops/index_knowledge_corpora.py shared_infra_platform
    python3 scripts/ops/index_knowledge_corpora.py --all-platform
    python3 scripts/ops/index_knowledge_corpora.py puu:sipdades:app --prune-deleted
    python3 scripts/ops/index_knowledge_corpora.py puu:sipdades:app --prune-deleted --apply-prune

Gate per korpus (fail-closed):
    files_errors == 0  AND  verification.complete (chunk_count == embedded_chunks)

Laporan JSON ditulis ke ``storage/reports/`` (storage isolation, bukan folder source).
Exit code 0 hanya bila seluruh korpus lulus gate.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from servers.knowledge import namespace as kb_namespace  # noqa: E402
from servers.knowledge.tools import knowledge_index  # noqa: E402
from servers.knowledge.tools.database import (  # noqa: E402
    CHUNK_CONFIG_VERSION,
    DB_PATH,
    DEFAULT_CHUNK_OVERLAP,
    DEFAULT_CHUNK_SIZE,
    TEXT_EXTENSIONS,
    chunk_config_hash,
    discover_files,
    find_deleted_files,
    get_stats,
    index_file,
    init_database,
    prune_deleted_files,
)

REPORT_DIR = BASE / "storage" / "reports"
PROGRESS_EVERY = 10
REPORT_VERSION = 2
TIMING_KEYS = ("hash", "read", "chunk", "embed", "write")


def _now_wib() -> datetime:
    return datetime.now(timezone(timedelta(hours=7)))


def _new_run_id(started: datetime) -> str:
    """Identitas run unik dan terurut waktu (aman untuk nama berkas)."""
    return f"{started:%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:8]}"


def _git(root: str, *args: str, timeout: float = 2.0) -> Optional[str]:
    """Baca metadata git secara read-only (fail-soft, tanpa jaringan)."""
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0"}
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def source_metadata(root: str) -> dict[str, Any]:
    """Commit + status kotor repo korpus (``None`` bila bukan repo git)."""
    commit = _git(root, "rev-parse", "--short", "HEAD")
    status = _git(root, "status", "--porcelain", "--untracked-files=no")
    return {
        "source_commit": commit,
        "dirty": None if status is None else bool(status),
    }


def chunk_config() -> dict[str, Any]:
    """Konfigurasi chunking efektif yang dipakai run ini."""
    return {
        "version": CHUNK_CONFIG_VERSION,
        "chunk_size": DEFAULT_CHUNK_SIZE,
        "overlap": DEFAULT_CHUNK_OVERLAP,
        "extensions": sorted(TEXT_EXTENSIONS),
    }


def idempotency_status(
    files_indexed: int,
    chunk_delta: int,
    use_embeddings: bool,
    previous_chunk_count: int,
) -> str:
    """``pass`` bila delta nol tanpa berkas berubah; ``fail`` bila sebaliknya.

    ``not_applicable`` ketika run ini memang memproses berkas baru/berubah,
    atau ketika embedding dimatikan (delta chunk tetap bermakna, tetapi
    embedding tidak diverifikasi).
    """
    if not use_embeddings or previous_chunk_count <= 0:
        return "not_applicable"
    if files_indexed > 0:
        return "not_applicable"
    return "pass" if chunk_delta == 0 else "fail"


def select_corpora(args) -> list[str]:

    registered = kb_namespace.registry(force=True)

    if args.all_platform:
        return sorted(
            name for name, item in registered.items() if item.get("scope") == "platform"
        )

    selected: list[str] = []
    for name in args.namespaces:
        clean = kb_namespace.validate_project(name)
        if not kb_namespace.is_registered(clean):
            raise SystemExit(f"namespace '{clean}' tidak terdaftar di manifest")
        selected.append(clean)
    return selected


def plan_corpus(name: str, root: Optional[str] = None) -> dict:
    resolved, error = knowledge_index.resolve_root(name, root)
    if resolved is None:
        return {"namespace": name, "error": error}

    scan_started = time.perf_counter()
    files = discover_files(str(resolved))
    scan_seconds = time.perf_counter() - scan_started

    total_bytes = sum(Path(f).stat().st_size for f in files if Path(f).exists())
    entry = kb_namespace.entry(name) or {}
    return {
        "namespace": name,
        "root": str(resolved),
        "scope": entry.get("scope"),
        "status": entry.get("status"),
        "files": len(files),
        "bytes": total_bytes,
        "estimated_chunks": int(total_bytes / 1000) if total_bytes else 0,
        "scan_seconds": round(scan_seconds, 2),
        "_files": files,
    }


def index_corpus(
    name: str,
    force: bool,
    use_embeddings: bool,
    max_files: int | None,
    root: Optional[str] = None,
    run_id: Optional[str] = None,
    scan_mode: str = "incremental",
) -> dict:
    """Indeksasi satu korpus + metrik report v2 (TASK-352 Fase A).

    ``root`` eksplisit dipakai unit test (korpus sementara) dan audit; produksi
    memakai root manifest namespace.
    """
    plan = plan_corpus(name, root)
    if "error" in plan:
        return {**plan, "gate": "FAIL", "reason": plan["error"]}

    # Idempoten: pastikan skema siap (DB baru/berpindah lewat KNOWLEDGE_DB_PATH).
    init_database()

    files = plan.pop("_files")
    if max_files is not None:
        files = files[:max_files]

    config = chunk_config()
    config_hash = chunk_config_hash()
    metadata = source_metadata(plan["root"])
    before = get_stats(name)

    backend = knowledge_index._make_embedding_backend() if use_embeddings else None

    indexed = skipped = errors = chunks = missing = 0
    new_files = changed_files = unchanged_files = other_skips = 0
    timings = {key: 0.0 for key in TIMING_KEYS}
    started = time.time()
    for position, file_path in enumerate(files, start=1):
        result = index_file(
            project=name,
            file_path=file_path,
            embedding_backend=backend,
            force=force,
        )
        status = result.get("status")
        if status == "indexed":
            indexed += 1
            chunks += result.get("chunks", 0)
            missing += result.get("embeddings_missing", 0)
            change = result.get("change")
            if change == "new":
                new_files += 1
            elif change in ("changed", "forced"):
                changed_files += 1
            for key, value in (result.get("timings") or {}).items():
                if key in timings:
                    timings[key] += float(value or 0)
        elif status == "skipped":
            skipped += 1
            if result.get("reason") == "unchanged":
                unchanged_files += 1
            else:
                other_skips += 1
        else:
            errors += 1

        if position % PROGRESS_EVERY == 0:
            elapsed = time.time() - started
            rate = position / elapsed if elapsed else 0
            print(
                f"  [{name}] {position}/{len(files)} berkas · {chunks} chunk · "
                f"{elapsed:.0f}s · {rate:.2f} berkas/s",
                flush=True,
            )

    elapsed = time.time() - started
    after = get_stats(name)
    deleted = find_deleted_files(name, plan["root"], files)
    chunk_delta = int(after["chunk_count"]) - int(before["chunk_count"])
    embedding_delta = int(after["embedded_chunks"]) - int(before["embedded_chunks"])
    complete = (
        after["chunk_count"] > 0 and after["chunk_count"] == after["embedded_chunks"]
    )
    gate_ok = errors == 0 and (complete or not use_embeddings)

    scan_seconds = float(plan.get("scan_seconds") or 0)
    duration = {"scan": round(scan_seconds, 2)}
    duration.update({key: round(value, 2) for key, value in timings.items()})
    duration["total"] = round(scan_seconds + sum(timings.values()), 2)

    anomaly, anomaly_reason = kb_namespace.is_anomaly(
        name, chunk_delta, int(before["chunk_count"])
    )

    return {
        **plan,
        "run_id": run_id,
        "scan_mode": scan_mode,
        "source_commit": metadata["source_commit"],
        "dirty": metadata["dirty"],
        "files_scanned": len(files),
        "files_indexed": indexed,
        "files_skipped": skipped,
        "files_errors": errors,
        "files_new": new_files,
        "files_changed": changed_files,
        "files_unchanged": unchanged_files,
        "files_skipped_other": other_skips,
        "deleted_files_count": len(deleted),
        "deleted_files": deleted[:50],
        "chunks_added": chunks,
        "chunks_without_embedding": missing,
        "previous_chunk_count": before["chunk_count"],
        "chunk_count": after["chunk_count"],
        "chunk_delta": chunk_delta,
        "embedding_delta": embedding_delta,
        "chunk_config": config,
        "chunk_config_hash": config_hash,
        "duration_breakdown": duration,
        "idempotency_check": idempotency_status(
            indexed, chunk_delta, use_embeddings, int(before["chunk_count"])
        ),
        "anomaly": anomaly,
        "anomaly_reason": anomaly_reason,
        "seconds": round(elapsed, 1),
        "embedded_chunks": after["embedded_chunks"],
        "embedding_model": knowledge_index._embedding_model_name() if use_embeddings else None,
        "gate": "PASS" if gate_ok else "FAIL",
        "complete": complete,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("namespaces", nargs="*", help="namespace korpus terdaftar")
    parser.add_argument("--all-platform", action="store_true", help="semua korpus scope=platform")
    parser.add_argument("--dry-run", action="store_true", help="hanya tampilkan rencana")
    parser.add_argument("--force", action="store_true", help="reindex walau berkas tidak berubah")
    parser.add_argument("--no-embeddings", action="store_true", help="lewati embedding (uji cepat)")
    parser.add_argument("--max-files", type=int, default=None, help="batasi berkas per korpus")
    parser.add_argument(
        "--prune-deleted",
        action="store_true",
        help="deteksi berkas terhapus dan tulis manifest prune (dry-run, tanpa hapus)",
    )
    parser.add_argument(
        "--apply-prune",
        action="store_true",
        help="eksekusi prune sesuai manifest (butuh --prune-deleted; hapus data index!)",
    )
    args = parser.parse_args()

    if args.apply_prune and not args.prune_deleted:
        raise SystemExit("--apply-prune wajib disertai --prune-deleted (fail-closed).")

    try:
        namespaces = select_corpora(args)
    except ValueError as exc:
        raise SystemExit(str(exc))
    if not namespaces:
        raise SystemExit("Tidak ada namespace dipilih (isi argumen atau pakai --all-platform).")

    print(f"DB knowledge : {DB_PATH}")
    print(f"Model        : {knowledge_index._embedding_model_name() or 'n/a'}")
    print(f"Korpus       : {len(namespaces)} -> {', '.join(namespaces)}\n")

    if args.dry_run:
        total_files = total_chunks = 0
        for name in namespaces:
            plan = plan_corpus(name)
            if "error" in plan:
                print(f"  [DRY-RUN] {name}: DITOLAK {plan['error']}")
                continue
            total_files += plan["files"]
            total_chunks += plan["estimated_chunks"]
            print(
                f"  [DRY-RUN] {plan['namespace']} ({plan['scope']}/{plan['status']}) "
                f"{plan['files']} berkas, {plan['bytes'] / 1024 / 1024:.1f} MB, "
                f"~{plan['estimated_chunks']} chunk"
            )
        print(f"\n  Total: {total_files} berkas, ~{total_chunks} chunk")
        return 0

    started = _now_wib()
    run_id = _new_run_id(started)
    scan_mode = "full" if args.force else "incremental"
    print(f"Run          : {run_id} ({scan_mode})\n")

    results = []
    for name in namespaces:
        print(f"[{_now_wib():%H:%M:%S}] mulai {name}", flush=True)
        result = index_corpus(
            name,
            force=args.force,
            use_embeddings=not args.no_embeddings,
            max_files=args.max_files,
            run_id=run_id,
            scan_mode=scan_mode,
        )
        results.append(result)
        print(
            f"[{_now_wib():%H:%M:%S}] selesai {name}: gate={result.get('gate')} "
            f"berkas={result.get('files_indexed')} chunk={result.get('chunk_count')} "
            f"delta={result.get('chunk_delta')} embedded={result.get('embedded_chunks')} "
            f"error={result.get('files_errors')} ({result.get('seconds')}s)",
            flush=True,
        )

    prune_results: list[dict] = []
    if args.prune_deleted:
        for result in results:
            deleted = result.get("deleted_files") or []
            if not deleted:
                continue
            prune_results.append(
                prune_deleted_files(
                    result["namespace"],
                    deleted,
                    apply=args.apply_prune,
                    run_id=run_id,
                )
            )
        if prune_results:
            print(
                f"Prune        : {len(prune_results)} korpus "
                f"({'APPLY' if args.apply_prune else 'dry-run'})",
                flush=True,
            )

    failed = [r["namespace"] for r in results if r.get("gate") != "PASS"]
    prune_failed = [p.get("project") for p in prune_results if not p.get("success")]
    anomalies = [
        {
            "namespace": r.get("namespace"),
            "chunk_delta": r.get("chunk_delta"),
            "reason": r.get("anomaly_reason"),
        }
        for r in results
        if r.get("anomaly")
    ]
    totals = {
        # Kontrak lama (dibaca build_message()): Σ chunk_count korpus terpilih.
        "corpora": len(results),
        "files_indexed": sum(r.get("files_indexed") or 0 for r in results),
        "files_errors": sum(r.get("files_errors") or 0 for r in results),
        "chunks": sum(r.get("chunk_count") or 0 for r in results),
        "embedded_chunks": sum(r.get("embedded_chunks") or 0 for r in results),
        "seconds": round(sum(r.get("seconds") or 0 for r in results), 1),
        # Metrik v2 (aditif, TASK-352 Fase A).
        "files_scanned": sum(r.get("files_scanned") or 0 for r in results),
        "files_skipped": sum(r.get("files_skipped") or 0 for r in results),
        "files_new": sum(r.get("files_new") or 0 for r in results),
        "files_changed": sum(r.get("files_changed") or 0 for r in results),
        "files_unchanged": sum(r.get("files_unchanged") or 0 for r in results),
        "files_deleted": sum(r.get("deleted_files_count") or 0 for r in results),
        "chunk_delta": sum(r.get("chunk_delta") or 0 for r in results),
        "embedding_delta": sum(r.get("embedding_delta") or 0 for r in results),
        "corpora_with_changes": sum(1 for r in results if (r.get("files_indexed") or 0) > 0),
        "anomalies": len(anomalies),
        # Total index nyata (semua korpus di DB), bukan hanya korpus terpilih.
        "db_total_chunks": int(get_stats().get("chunk_count") or 0),
    }

    report = {
        "phase": "Fase 1 — indeksasi korpus knowledge",
        "task": "TASK-344",
        "task_ref": "TASK-352",
        "report_version": REPORT_VERSION,
        "run_id": run_id,
        "scan_mode": scan_mode,
        "chunk_config": chunk_config(),
        "chunk_config_hash": chunk_config_hash(),
        "source_commit": source_metadata(str(BASE))["source_commit"],
        "started_at": started.isoformat(),
        "finished_at": _now_wib().isoformat(),
        "database": DB_PATH,
        "totals": totals,
        "failed": failed,
        "anomalies": anomalies,
        "results": results,
    }
    if args.prune_deleted:
        report["prune"] = prune_results

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORT_DIR / f"knowledge-index-fase1-{started:%Y%m%d-%H%M%S}.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nLaporan: {report_path}")
    print(f"Gate   : {'PASS semua' if not failed else 'GAGAL -> ' + ', '.join(failed)}")
    if anomalies:
        print(
            "Anomali: " + ", ".join(
                f"{item['namespace']} ({item['chunk_delta']:+d})" for item in anomalies
            )
        )
    if prune_failed:
        print(f"Prune  : GAGAL -> {', '.join(str(name) for name in prune_failed)}")
    return 0 if not failed and not prune_failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
