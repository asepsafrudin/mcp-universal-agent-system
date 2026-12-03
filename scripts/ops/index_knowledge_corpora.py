#!/usr/bin/env python3
"""Indeksasi korpus knowledge sesuai manifest namespace (Fase 1 TASK-344).

SSOT namespace: ``config/knowledge-namespaces.json``.
Doktrin: ``docs/04-operations/12-namespace-korpus-knowledge.md``.

Pemakaian:
    python3 scripts/ops/index_knowledge_corpora.py --dry-run
    python3 scripts/ops/index_knowledge_corpora.py shared_infra_platform
    python3 scripts/ops/index_knowledge_corpora.py shared_docs_platform shared_tech_servers
    python3 scripts/ops/index_knowledge_corpora.py --all-platform

Gate per korpus (fail-closed):
    files_errors == 0  AND  verification.complete (chunk_count == embedded_chunks)

Laporan JSON ditulis ke ``storage/reports/`` (storage isolation, bukan folder source).
Exit code 0 hanya bila seluruh korpus lulus gate.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from servers.knowledge import namespace as kb_namespace  # noqa: E402
from servers.knowledge.tools import knowledge_index  # noqa: E402
from servers.knowledge.tools.database import (  # noqa: E402
    DB_PATH,
    discover_files,
    get_stats,
    index_file,
)

REPORT_DIR = BASE / "storage" / "reports"
PROGRESS_EVERY = 10


def _now_wib() -> datetime:
    return datetime.now(timezone(timedelta(hours=7)))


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


def plan_corpus(name: str) -> dict:
    resolved, error = knowledge_index.resolve_root(name, None)
    if resolved is None:
        return {"namespace": name, "error": error}

    files = discover_files(str(resolved))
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
        "_files": files,
    }


def index_corpus(name: str, force: bool, use_embeddings: bool, max_files: int | None) -> dict:
    plan = plan_corpus(name)
    if "error" in plan:
        return {**plan, "gate": "FAIL", "reason": plan["error"]}

    files = plan.pop("_files")
    if max_files is not None:
        files = files[:max_files]

    backend = knowledge_index._make_embedding_backend() if use_embeddings else None

    indexed = skipped = errors = chunks = missing = 0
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
        elif status == "skipped":
            skipped += 1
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
    stats = get_stats(name)
    complete = (
        stats["chunk_count"] > 0 and stats["chunk_count"] == stats["embedded_chunks"]
    )
    gate_ok = errors == 0 and (complete or not use_embeddings)

    return {
        **plan,
        "files_scanned": len(files),
        "files_indexed": indexed,
        "files_skipped": skipped,
        "files_errors": errors,
        "chunks_added": chunks,
        "chunks_without_embedding": missing,
        "seconds": round(elapsed, 1),
        "chunk_count": stats["chunk_count"],
        "embedded_chunks": stats["embedded_chunks"],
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
    args = parser.parse_args()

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
    results = []
    for name in namespaces:
        print(f"[{_now_wib():%H:%M:%S}] mulai {name}", flush=True)
        result = index_corpus(
            name,
            force=args.force,
            use_embeddings=not args.no_embeddings,
            max_files=args.max_files,
        )
        results.append(result)
        print(
            f"[{_now_wib():%H:%M:%S}] selesai {name}: gate={result.get('gate')} "
            f"berkas={result.get('files_indexed')} chunk={result.get('chunk_count')} "
            f"embedded={result.get('embedded_chunks')} error={result.get('files_errors')} "
            f"({result.get('seconds')}s)",
            flush=True,
        )

    failed = [r["namespace"] for r in results if r.get("gate") != "PASS"]
    report = {
        "phase": "Fase 1 — indeksasi korpus knowledge",
        "task": "TASK-344",
        "started_at": started.isoformat(),
        "finished_at": _now_wib().isoformat(),
        "database": DB_PATH,
        "totals": {
            "corpora": len(results),
            "files_indexed": sum(r.get("files_indexed") or 0 for r in results),
            "files_errors": sum(r.get("files_errors") or 0 for r in results),
            "chunks": sum(r.get("chunk_count") or 0 for r in results),
            "embedded_chunks": sum(r.get("embedded_chunks") or 0 for r in results),
            "seconds": round(sum(r.get("seconds") or 0 for r in results), 1),
        },
        "failed": failed,
        "results": results,
    }

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORT_DIR / f"knowledge-index-fase1-{started:%Y%m%d-%H%M%S}.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nLaporan: {report_path}")
    print(f"Gate   : {'PASS semua' if not failed else 'GAGAL -> ' + ', '.join(failed)}")
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
