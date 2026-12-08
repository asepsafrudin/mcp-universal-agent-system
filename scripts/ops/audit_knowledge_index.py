#!/usr/bin/env python3
"""Audit read-only distribusi chunk knowledge index (TASK-352 Fase E).

Menjawab pertanyaan "kenapa chunk `puu:sipdades:app` melonjak +8.554?" tanpa
menyentuh data produksi:

- koneksi SQLite dibuka **read-only** (``mode=ro``) + ``PRAGMA query_only=1``;
- distribusi chunk per direktori & ekstensi;
- deteksi duplikasi fingerprint ``(project, file_path, chunk_index)`` dan isi
  chunk identik lintas berkas;
- berkas dengan chunk terbanyak (untuk melacak artefak build/vendor).

Pemakaian:
    python3 scripts/ops/audit_knowledge_index.py
    python3 scripts/ops/audit_knowledge_index.py --project puu:sipdades:app
    python3 scripts/ops/audit_knowledge_index.py --top-dirs 10 --json-out storage/reports/x.json

Keluaran default: ``storage/reports/knowledge-index-audit-<YYYYMMDD>.md``
(storage isolation; tidak menulis apa pun ke repo source).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from servers.knowledge import namespace as kb_namespace  # noqa: E402
from servers.knowledge.tools.database import DB_PATH  # noqa: E402

REPORT_DIR = BASE / "storage" / "reports"
DEFAULT_PROJECTS = ("puu:sipdades:app", "ghs:keuangan:app")


def _now_wib() -> datetime:
    return datetime.now(timezone(timedelta(hours=7)))


def connect_readonly(db_path: str) -> sqlite3.Connection:
    """Koneksi read-only; menolak DB yang tidak ada (fail-closed)."""
    if not Path(db_path).exists():
        raise SystemExit(f"DB tidak ditemukan: {db_path}")
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    # Sabuk pengaman: walau URI salah, query_only menolak semua tulis.
    conn.execute("PRAGMA query_only=1")
    return conn


def _relative_dir(file_path: str, root: Optional[Path], depth: int = 2) -> str:
    """Direktori relatif (maks ``depth`` komponen) untuk agregasi."""
    path = Path(file_path)
    if root is not None:
        try:
            path = path.relative_to(root)
        except ValueError:
            pass
    parts = path.parts
    if len(parts) <= 1:
        return "."
    head = parts[:-1][:depth]
    return "/".join(head) if head else "."


def audit_project(
    conn: sqlite3.Connection,
    project: str,
    top_dirs: int,
    top_exts: int,
    top_dups: int,
) -> dict[str, Any]:
    """Kumpulkan metrik audit satu korpus (tanpa mutasi)."""
    registered_root = kb_namespace.registered_root(project)
    rows = conn.execute(
        "SELECT file_path, chunk_index, content, char_count FROM knowledge_chunks "
        "WHERE project = ?",
        (project,),
    ).fetchall()

    total_chunks = len(rows)
    per_dir: Counter = Counter()
    per_dir_files: defaultdict = defaultdict(set)
    per_ext: Counter = Counter()
    per_file: Counter = Counter()
    contents: Counter = Counter()
    content_length: dict[str, int] = {}
    fingerprint: Counter = Counter()

    for row in rows:
        file_path = str(row["file_path"])
        relative = _relative_dir(file_path, registered_root)
        per_dir[relative] += 1
        per_dir_files[relative].add(file_path)
        per_ext[Path(file_path).suffix.lower() or "(tanpa ekstensi)"] += 1
        per_file[file_path] += 1
        # Sidik isi saja: cuplikan mentah tidak boleh masuk laporan (PII).
        digest = hashlib.sha256(
            str(row["content"]).encode("utf-8", "ignore")
        ).hexdigest()
        contents[digest] += 1
        content_length.setdefault(digest, int(row["char_count"] or 0))
        fingerprint[(file_path, int(row["chunk_index"]))] += 1

    duplicate_fingerprints = sum(count - 1 for count in fingerprint.values() if count > 1)
    identical_chunks = sum(count - 1 for count in contents.values() if count > 1)
    identical_ratio = (identical_chunks / total_chunks * 100) if total_chunks else 0.0

    return {
        "project": project,
        "root": str(registered_root) if registered_root else None,
        "total_chunks": total_chunks,
        "total_files": len(per_file),
        "per_directory": [
            {"directory": name, "chunks": count, "files": len(per_dir_files[name])}
            for name, count in per_dir.most_common(top_dirs)
        ],
        "per_extension": [
            {"extension": ext, "chunks": count} for ext, count in per_ext.most_common(top_exts)
        ],
        "top_files": [
            {"file": path, "chunks": count} for path, count in per_file.most_common(10)
        ],
        "duplicate_fingerprints": duplicate_fingerprints,
        "identical_chunks": identical_chunks,
        "identical_ratio_pct": round(identical_ratio, 2),
        "identical_examples": [
            {
                "sha256": digest[:16],
                "chars": content_length.get(digest, 0),
                "occurrences": count,
            }
            for digest, count in contents.most_common(top_dups)
            if count > 1
        ],
    }


def render_markdown(audits: list[dict[str, Any]], meta: dict[str, Any]) -> str:
    """Susun laporan markdown dari hasil audit."""
    lines = [
        "# Audit Distribusi Chunk Knowledge Index",
        "",
        f"**Dibuat:** {meta['created_at']}  ",
        f"**Database (read-only):** `{meta['database']}`  ",
        f"**Korpus diaudit:** {', '.join(a['project'] for a in audits)}  ",
        "**Mode:** `mode=ro` + `PRAGMA query_only=1` (tanpa mutasi data produksi)",
        "",
        "---",
        "",
    ]

    for audit in audits:
        lines += [
            f"## {audit['project']}",
            "",
            f"- Root korpus: `{audit['root']}`",
            f"- Total chunk: **{audit['total_chunks']}** dari {audit['total_files']} berkas",
            f"- Duplikasi fingerprint `(project, file_path, chunk_index)`: "
            f"**{audit['duplicate_fingerprints']}**",
            f"- Chunk identik (isi sama persis): **{audit['identical_chunks']}** "
            f"({audit['identical_ratio_pct']}%)",
            "",
            "### Distribusi per direktori (top)",
            "",
            "| Direktori | Chunk | Berkas |",
            "|---|---:|---:|",
        ]
        for item in audit["per_directory"]:
            lines.append(f"| `{item['directory']}` | {item['chunks']} | {item['files']} |")

        lines += [
            "",
            "### Distribusi per ekstensi (top)",
            "",
            "| Ekstensi | Chunk |",
            "|---|---:|",
        ]
        for item in audit["per_extension"]:
            lines.append(f"| `{item['extension']}` | {item['chunks']} |")

        lines += [
            "",
            "### Berkas dengan chunk terbanyak",
            "",
            "| Berkas | Chunk |",
            "|---|---:|",
        ]
        for item in audit["top_files"]:
            lines.append(f"| `{item['file']}` | {item['chunks']} |")

        if audit["identical_examples"]:
            lines += [
                "",
                "### Contoh chunk identik (sidik isi, tanpa cuplikan mentah)",
                "",
                "| Kemunculan | SHA-256 (16) | Panjang (char) |",
                "|---:|---|---:|",
            ]
            for item in audit["identical_examples"]:
                lines.append(
                    f"| {item['occurrences']} | `{item['sha256']}` | {item['chars']} |"
                )

        lines += ["", "---", ""]

    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project",
        action="append",
        dest="projects",
        help=f"korpus yang diaudit (boleh berulang; default: {', '.join(DEFAULT_PROJECTS)})",
    )
    parser.add_argument("--db", default=DB_PATH, help="path DB knowledge (dibuka read-only)")
    parser.add_argument("--top-dirs", type=int, default=15, help="jumlah direktori teratas")
    parser.add_argument("--top-exts", type=int, default=10, help="jumlah ekstensi teratas")
    parser.add_argument("--top-dups", type=int, default=20, help="jumlah contoh duplikat")
    parser.add_argument("--out", default=None, help="path markdown keluaran")
    parser.add_argument("--json-out", default=None, help="path JSON keluaran (opsional)")
    args = parser.parse_args()

    projects = args.projects or list(DEFAULT_PROJECTS)
    created = _now_wib()
    out_path = Path(
        args.out or REPORT_DIR / f"knowledge-index-audit-{created:%Y%m%d}.md"
    )

    conn = connect_readonly(args.db)
    try:
        audits = [
            audit_project(conn, project, args.top_dirs, args.top_exts, args.top_dups)
            for project in projects
        ]
    finally:
        conn.close()

    meta = {
        "created_at": created.strftime("%d %b %Y %H:%M WIB"),
        "database": args.db,
        "projects": projects,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(render_markdown(audits, meta) + "\n", encoding="utf-8")

    if args.json_out:
        json_path = Path(args.json_out)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(
            json.dumps({"meta": meta, "audits": audits}, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"JSON   : {json_path}")

    for audit in audits:
        print(
            f"{audit['project']}: {audit['total_chunks']} chunk / {audit['total_files']} berkas "
            f"· duplikat fingerprint={audit['duplicate_fingerprints']} "
            f"· identik={audit['identical_ratio_pct']}%"
        )
        for item in audit["per_directory"][:3]:
            print(f"  - {item['directory']}: {item['chunks']} chunk")

    print(f"Laporan: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

