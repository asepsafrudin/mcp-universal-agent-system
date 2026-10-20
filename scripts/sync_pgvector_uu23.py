#!/usr/bin/env python3
"""
scripts/sync_pgvector_uu23.py
-----------------------------
Sinkronisasi pgvector UU 23/2014 dengan sumber kanonik terbaru.

Grup yang dikelola:
- baseline : uu_23_2014_pasal_*, uu_23_2014_penjelasan_umum_*, uu_23_2014_lampiran_*
             (sumber: storage/reports/uu23_2014_naskah_asli.json + matriks_komparasi_lampiran_uu23.json)
- daerah   : daerah_sarmak_* (sumber: storage/reports/saran_masukan_daerah_extracted/*.md)
- kl       : kl_sarmak_* (sumber: storage/reports/saran_masukan_kl_extracted/*.md)

Mode:
- Default `--dry-run`: hanya membaca DB dan menulis laporan; tidak ada tulis DB / embedding.
- `--backup`: menyimpan snapshot baris terdampak ke JSONL.gz + manifest sha256.
- `--apply`: backup otomatis lalu hapus orphan, embed, dan upsert perubahan.

Catatan: berkas 28 Perumahan versi lama dikecualikan karena sudah digantikan
`..._reextract.md` (TASK-217).
"""

import argparse
import glob
import gzip
import hashlib
import importlib.util
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import psycopg
from dotenv import load_dotenv

BASE = Path("/home/aseps/MCP")
SCRIPTS = BASE / "scripts"
DAERAH_DIR = BASE / "storage/reports/saran_masukan_daerah_extracted"
KL_DIR = BASE / "storage/reports/saran_masukan_kl_extracted"
DEFAULT_BACKUP_ROOT = BASE / "storage/backups"
DEFAULT_REPORT_DIR = BASE / "storage/reports"

SUPERSEDED_KL = {
    "28_Kementerian_Perumahan_Bagi_HK0102-Sj_632_-_Penyamp.md":
        "Digantikan 28_Kementerian_Perumahan_Bagi_HK0102-Sj_632_-_Penyamp_reextract.md (TASK-217)",
}

GROUP_PREFIXES = {
    "baseline": (
        "uu_23_2014_pasal_%",
        "uu_23_2014_penjelasan_umum_%",
        "uu_23_2014_lampiran_%",
    ),
    "daerah": ("daerah_sarmak_%",),
    "kl": ("kl_sarmak_%",),
}

GROUP_NAMESPACE = {
    "baseline": "legal_regulations",
    "daerah": "puu:regulasi:pencari",
    "kl": "puu:regulasi:pencari",
}


def load_module(filename, name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def db_conn():
    load_dotenv(BASE / "config/env/.env.core")
    load_dotenv(BASE / "config/env/.env.workspace")
    url = os.getenv("DATABASE_URL")
    if url:
        return psycopg.connect(url)
    return psycopg.connect(
        host=os.getenv("PG_HOST", "localhost"),
        port=int(os.getenv("PG_PORT", "5433")),
        dbname=os.getenv("PG_DATABASE", "mcp_knowledge"),
        user=os.getenv("PG_USER", "mcp_user"),
        password=os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD", ""),
    )


def content_hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def iter_md(directory, extra_exclude=None):
    extra_exclude = extra_exclude or set()
    files = sorted(glob.glob(str(directory / "*.md")))
    for path in files:
        name = os.path.basename(path)
        if name.startswith(("INDEX", "AUDIT", "manifest")) or name in extra_exclude:
            continue
        yield Path(path)


def build_desired():
    baseline_mod = load_module("ingest_uu23_to_pgvector.py", "ingest_uu23_baseline")
    daerah_mod = load_module("ingest_daerah_proposals_to_pgvector.py", "ingest_uu23_daerah")
    kl_mod = load_module("ingest_kl_proposals_to_pgvector.py", "ingest_uu23_kl")

    desired = {"baseline": {}, "daerah": {}, "kl": {}}

    for doc in baseline_mod.prepare_documents():
        desired["baseline"][doc["id"]] = {
            "content": doc["content"],
            "metadata": doc["metadata"],
            "namespace": doc["namespace"],
            "source": doc["id"],
        }

    for path in iter_md(DAERAH_DIR):
        for chunk in daerah_mod.parse_daerah_markdown(str(path)):
            desired["daerah"][chunk["id"]] = {
                "content": chunk["content"],
                "metadata": chunk["metadata"],
                "namespace": GROUP_NAMESPACE["daerah"],
                "source": path.name,
            }

    for path in iter_md(KL_DIR, extra_exclude=set(SUPERSEDED_KL)):
        for chunk in kl_mod.parse_kl_markdown(str(path)):
            desired["kl"][chunk["id"]] = {
                "content": chunk["content"],
                "metadata": chunk["metadata"],
                "namespace": GROUP_NAMESPACE["kl"],
                "source": path.name,
            }

    return {
        "docs": desired,
        "embedders": {
            "baseline": baseline_mod.get_embedding,
            "daerah": daerah_mod.get_embedding,
            "kl": kl_mod.get_embedding,
        },
    }


def db_rows(cur, group):
    prefixes = GROUP_PREFIXES[group]
    clauses = " OR ".join("id LIKE %s" for _ in prefixes)
    cur.execute(
        f"SELECT id, content, namespace, metadata, created_at, embedding::text "
        f"FROM knowledge_documents WHERE {clauses}",
        prefixes,
    )
    rows = {}
    for rid, content, namespace, metadata, created_at, embedding in cur.fetchall():
        rows[rid] = {
            "content": content,
            "namespace": namespace,
            "metadata": metadata,
            "created_at": created_at,
            "embedding": embedding,
        }
    return rows


def plan_group(cur, group, desired_docs):
    rows = db_rows(cur, group)
    created = []
    changed = []
    unchanged = []
    for rid, doc in sorted(desired_docs.items()):
        if rid not in rows:
            created.append(rid)
        elif content_hash(rows[rid]["content"].strip()) != content_hash(doc["content"].strip()):
            changed.append(rid)
        else:
            unchanged.append(rid)
    orphan = sorted(set(rows) - set(desired_docs))
    return {
        "group": group,
        "db_rows": len(rows),
        "desired_rows": len(desired_docs),
        "created": created,
        "changed": changed,
        "unchanged": unchanged,
        "orphan": orphan,
        "embed_required": len(created) + len(changed),
    }


def write_backup(cur, out_dir, desired_docs):
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = out_dir / "knowledge_documents_uu23.jsonl.gz"
    if jsonl_path.exists():
        jsonl_path.unlink()
    manifest = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "scope": {g: list(p) for g, p in GROUP_PREFIXES.items()},
        "files": {},
        "rows": {},
    }
    for group in ("baseline", "daerah", "kl"):
        rows = db_rows(cur, group)
        manifest["rows"][group] = len(rows)
        with gzip.open(jsonl_path, "at", encoding="utf-8") as fh:
            for rid, row in sorted(rows.items()):
                fh.write(json.dumps({
                    "id": rid,
                    "group": group,
                    "content": row["content"],
                    "namespace": row["namespace"],
                    "metadata": row["metadata"],
                    "created_at": row["created_at"].isoformat() if row["created_at"] else None,
                    "embedding": row["embedding"],
                }, ensure_ascii=False) + "\n")
    digest = hashlib.sha256()
    with open(jsonl_path, "rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(block)
    manifest["files"][jsonl_path.name] = {
        "sha256": digest.hexdigest(),
        "bytes": jsonl_path.stat().st_size,
    }
    manifest["desired_rows"] = {g: len(v) for g, v in desired_docs.items()}
    (out_dir / "backup_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def restore_script():
    return '''#!/usr/bin/env python3
"""Restore snapshot pgvector UU23 ke knowledge_documents (dry-run default)."""
import argparse, gzip, json, os, sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

BASE = Path("/home/aseps/MCP")


def conn():
    load_dotenv(BASE / "config/env/.env.core")
    load_dotenv(BASE / "config/env/.env.workspace")
    url = os.getenv("DATABASE_URL")
    if url:
        return psycopg.connect(url)
    return psycopg.connect(
        host=os.getenv("PG_HOST", "localhost"),
        port=int(os.getenv("PG_PORT", "5433")),
        dbname=os.getenv("PG_DATABASE", "mcp_knowledge"),
        user=os.getenv("PG_USER", "mcp_user"),
        password=os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD", ""),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("snapshot", help="*.jsonl.gz")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    rows = []
    with gzip.open(args.snapshot, "rt", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                rows.append(json.loads(line))
    print(f"Snapshot rows: {len(rows)}")
    if not args.apply:
        print("Dry-run: tidak ada perubahan. Tambahkan --apply untuk restore.")
        return 0

    with conn() as c, c.cursor() as cur:
        for row in rows:
            cur.execute(
                """
                INSERT INTO knowledge_documents (id, content, embedding, metadata, namespace, created_at)
                VALUES (%s, %s, %s::vector, %s::jsonb, %s, %s)
                ON CONFLICT (id) DO UPDATE SET
                    content = EXCLUDED.content,
                    embedding = EXCLUDED.embedding,
                    metadata = EXCLUDED.metadata,
                    namespace = EXCLUDED.namespace,
                    created_at = EXCLUDED.created_at
                """,
                (
                    row["id"],
                    row["content"],
                    row["embedding"],
                    json.dumps(row["metadata"]),
                    row["namespace"],
                    row["created_at"],
                ),
            )
        c.commit()
    print(f"Restore selesai: {len(rows)} baris.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
'''


def action_manifest(plans, desired_docs, db_rows_by_group):
    entries = []
    for plan in plans:
        group = plan["group"]
        for rid in plan["orphan"]:
            entries.append({
                "id": rid,
                "group": group,
                "action": "DELETE_ORPHAN",
                "old_sha256": content_hash(db_rows_by_group[group][rid]["content"].strip()),
                "new_sha256": None,
                "source": db_rows_by_group[group][rid]["metadata"].get("source_file") if isinstance(db_rows_by_group[group][rid]["metadata"], dict) else None,
            })
        for rid in plan["changed"]:
            entries.append({
                "id": rid,
                "group": group,
                "action": "UPDATE",
                "old_sha256": content_hash(db_rows_by_group[group][rid]["content"].strip()),
                "new_sha256": content_hash(desired_docs[group][rid]["content"].strip()),
                "source": desired_docs[group][rid]["source"],
            })
        for rid in plan["created"]:
            entries.append({
                "id": rid,
                "group": group,
                "action": "INSERT",
                "old_sha256": None,
                "new_sha256": content_hash(desired_docs[group][rid]["content"].strip()),
                "source": desired_docs[group][rid]["source"],
            })
    return entries


def render_md(report):
    lines = [
        "# Dry-run Sinkronisasi pgvector UU 23/2014",
        "",
        f"- Waktu: `{report['generated_at']}`",
        "- Mode: `dry-run` (tidak ada tulis DB, tidak ada embedding)",
        f"- Backup: `{report['backup']['dir']}`",
        "",
        "## Ringkasan per Grup",
        "",
        "| Grup | Baris DB | Dokumen Baru | Berubah | Tetap | Orphan | Perlu Embedding |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for p in report["plans"]:
        lines.append(
            f"| {p['group']} | {p['db_rows']} | {len(p['created'])} | {len(p['changed'])} | "
            f"{len(p['unchanged'])} | {len(p['orphan'])} | {p['embed_required']} |"
        )
    lines.extend([
        "",
        "## Catatan Keputusan",
        "",
    ])
    for note in report["notes"]:
        lines.append(f"- {note}")
    lines.extend([
        "",
        "## Manifest Aksi (per record)",
        "",
        "| Grup | ID | Aksi | SHA Lama | SHA Baru | Sumber |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for e in report["actions"]:
        old = (e["old_sha256"] or "-")[:12]
        new = (e["new_sha256"] or "-")[:12]
        lines.append(
            f"| {e['group']} | `{e['id']}` | {e['action']} | {old} | {new} | {e['source'] or '-'} |"
        )
    lines.extend([
        "",
        f"Total aksi: **{len(report['actions'])}** "
        f"(DELETE {sum(1 for e in report['actions'] if e['action']=='DELETE_ORPHAN')}, "
        f"UPDATE {sum(1 for e in report['actions'] if e['action']=='UPDATE')}, "
        f"INSERT {sum(1 for e in report['actions'] if e['action']=='INSERT')}).",
        "",
        "## Perintah Apply (menunggu persetujuan eksplisit)",
        "",
        "```bash",
        f"/home/aseps/MCP/.venv/bin/python scripts/sync_pgvector_uu23.py --apply --backup-dir {report['backup']['dir']} --report-dir {report['report_dir']}",
        "```",
        "",
        f"Restore: `{report['backup']['dir']}/restore_backup.py {report['backup']['file']} --apply`",
        "",
    ])
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true", help="Eksekusi perubahan (default dry-run).")
    ap.add_argument("--dry-run", action="store_true", help="Mode aman eksplisit (default).")
    ap.add_argument("--backup", action="store_true", help="Tulis snapshot backup saat dry-run.")
    ap.add_argument("--backup-dir", type=Path, default=None)
    ap.add_argument("--report-dir", type=Path, default=DEFAULT_REPORT_DIR)
    ap.add_argument("--only", choices=("baseline", "daerah", "kl"), action="append")
    args = ap.parse_args()
    if args.apply and args.dry_run:
        ap.error("--apply dan --dry-run tidak bisa digabung")

    groups = args.only or ["baseline", "daerah", "kl"]
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = args.backup_dir or (DEFAULT_BACKUP_ROOT / f"pgvector-uu23-sync-{stamp}")
    args.report_dir.mkdir(parents=True, exist_ok=True)

    built = build_desired()
    desired_docs = built["docs"]

    with db_conn() as conn, conn.cursor() as cur:
        plans = [plan_group(cur, g, desired_docs[g]) for g in groups]
        db_rows_by_group = {g: db_rows(cur, g) for g in groups}

        do_backup = args.backup or args.apply
        backup_info = {"dir": str(backup_dir), "file": None}
        if do_backup:
            manifest = write_backup(cur, backup_dir, {g: desired_docs[g] for g in groups})
            backup_info["file"] = f"{backup_dir}/{next(iter(manifest['files']))}"
            restore_path = backup_dir / "restore_backup.py"
            restore_path.write_text(restore_script(), encoding="utf-8")
            restore_path.chmod(0o755)
            backup_info["manifest"] = str(backup_dir / "backup_manifest.json")

        actions = action_manifest(plans, desired_docs, db_rows_by_group)

        if args.apply:
            embedders = built["embedders"]
            t0 = time.time()

            embeddings = {}
            for p in plans:
                g = p["group"]
                for rid in p["created"] + p["changed"]:
                    emb = embedders[g](desired_docs[g][rid]["content"])
                    if not emb:
                        raise RuntimeError(f"Gagal embedding: {rid} (tidak ada tulis DB)")
                    embeddings[(g, rid)] = "[" + ",".join(str(x) for x in emb) + "]"
            print(f"Embedding siap: {len(embeddings)} vektor dalam {time.time()-t0:.1f}s", flush=True)

            done = 0
            for p in plans:
                g = p["group"]
                if p["orphan"]:
                    cur.execute(
                        "DELETE FROM knowledge_documents WHERE id = ANY(%s)",
                        (p["orphan"],),
                    )
                    conn.commit()
                for rid in p["created"] + p["changed"]:
                    doc = desired_docs[g][rid]
                    cur.execute(
                        """
                        INSERT INTO knowledge_documents (id, content, embedding, metadata, namespace, created_at)
                        VALUES (%s, %s, %s::vector, %s::jsonb, %s, NOW())
                        ON CONFLICT (id) DO UPDATE SET
                            content = EXCLUDED.content,
                            embedding = EXCLUDED.embedding,
                            metadata = EXCLUDED.metadata,
                            namespace = EXCLUDED.namespace,
                            created_at = NOW()
                        """,
                        (rid, doc["content"], embeddings[(g, rid)], json.dumps(doc["metadata"]), doc["namespace"]),
                    )
                    done += 1
                    if done % 20 == 0:
                        conn.commit()
                        print(f"  progress: {done} embedding di-upsert", flush=True)
                conn.commit()
            print(f"Apply selesai: {done} embedding dalam {time.time()-t0:.1f}s")

        report = {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "apply": bool(args.apply),
            "backup": backup_info,
            "report_dir": str(args.report_dir),
            "plans": plans,
            "actions": actions,
            "notes": [
                f"KL dikecualikan: {name} — {reason}" for name, reason in SUPERSEDED_KL.items()
            ] + [
                "Baseline orphan ber-ID uu_23_2014_kementerian_lembaga_* tidak disentuh "
                "(skema ID pipeline lain, bukan milik sync ini).",
                "Dry-run tidak memanggil Ollama; jumlah embedding dihitung dari baris baru+berubah.",
            ],
        }

        json_path = args.report_dir / f"pgvector-uu23-sync-{stamp}.json"
        md_path = args.report_dir / f"pgvector-uu23-sync-{stamp}.md"
        json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        md_path.write_text(render_md(report) + "\n", encoding="utf-8")

        print(json.dumps({
            "mode": "apply" if args.apply else "dry-run",
            "backup": backup_info,
            "report_json": str(json_path),
            "report_md": str(md_path),
            "plans": [
                {k: (len(v) if isinstance(v, list) else v) for k, v in p.items() if k != "group"}
                | {"group": p["group"]}
                for p in plans
            ],
            "actions_total": len(actions),
        }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
