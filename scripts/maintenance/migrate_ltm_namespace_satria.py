#!/usr/bin/env python3
"""Migrasi namespace LTM Satria ke konvensi kanonik (TASK-333 S2-2).

Pemetaan:
- ``bot:satria:memory`` → ``puu:satria:memory``
- ``default``           → ``puu:arsip:uncategorized`` (karantina, bukan hapus)

Default mode ``--dry-run``. ``--apply`` menulis dalam satu transaksi per sumber,
lalu memverifikasi jumlah baris sebelum = sesudah.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE))

MAPPING = {
    "bot:satria:memory": "puu:satria:memory",
    "default": "puu:arsip:uncategorized",
}
LEGACY_QUARANTINE = "puu:arsip:legacy"

# Pemetaan cerdas untuk namespace legacy yang domainnya jelas. Sisanya masuk
# karantina agar tetap dapat ditelusuri tanpa menghapus data.
SMART_ALIASES: dict[str, str] = {
    "korespondensi": "puu:korespondensi:koordinator",
    "korespondensi-server": "puu:korespondensi:koordinator",
    "korespondensi_server": "puu:korespondensi:koordinator",
    "dashtu_supd_ii": "puu:dashtu:supd_ii",
    "sip_dades_bakeuda": "puu:sipdades:bakeuda",
    "setditjen_bangda": "puu:bangda:setditjen",
    "puu_bangda": "puu:bangda:setditjen",
    "supd_iv": "puu:bangda:supd_iv",
    "evaluasi_uu23": "puu:regulasi:evaluasi",
    "evaluasi_regulasi": "puu:regulasi:evaluasi",
    "saran-masukan-daerah": "puu:sarmak:kurator",
    "saran-masukan-kementerian": "puu:sarmak:kurator",
    "legal_agent": "puu:legal:analyst",
    "satria": "puu:satria:memory",
    "whatsapp-bot-ai": "puu:satria:memory",
    "whatsapp_agent": "puu:satria:memory",
    "whatsapp_bot": "puu:satria:memory",
    "antigravity_brain": "puu:antigravity:brain",
    "antigravity": "puu:antigravity:brain",
}
REPORT_DIR = BASE / "storage" / "reports" / "rbac-ltm"
BACKUP_DIR = BASE / "storage" / "backups" / "rbac-ltm"


def _is_canonical(namespace: str) -> bool:
    from servers.memory.namespace import is_canonical

    return is_canonical(namespace)


def _legacy_plan(counts: Counter[str]) -> dict[str, dict[str, object]]:
    """Namespace non-kanonik (selain yang sudah dipetakan) → karantina."""
    plan: dict[str, dict[str, object]] = {}
    for source, count in counts.items():
        if source in MAPPING or _is_canonical(source):
            continue
        plan[source] = {
            "rows": count,
            "target": SMART_ALIASES.get(source, LEGACY_QUARANTINE),
        }
    return plan


def _load_env() -> None:
    from scripts.load_env import load_env

    load_env(verbose=False)


def _db_path() -> Path:
    return Path(os.environ.get("MEMORY_DB_PATH", BASE / "storage/admin_data/memory_v2.db"))


def _sqlite_counts(conn: sqlite3.Connection) -> Counter[str]:
    rows = conn.execute("SELECT namespace, COUNT(*) FROM memories GROUP BY namespace").fetchall()
    return Counter({ns: count for ns, count in rows})


def _pg_connect():
    import psycopg2

    conn = psycopg2.connect(
        dbname=os.getenv("PG_DB", "mcp_knowledge"),
        user=os.getenv("PG_USER", "mcp_user"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        host=os.getenv("PG_HOST", "127.0.0.1"),
        port=os.getenv("PG_PORT", "5433"),
        connect_timeout=5,
    )
    # Migrasi ini memang lintas-namespace; setelah FORCE RLS (TASK-333 S3-1)
    # koneksi tanpa bypass akan melihat 0 baris dan migrasi diam-diam no-op.
    with conn.cursor() as cur:
        cur.execute("SELECT set_config('app.namespace_all', 'on', false)")
    conn.commit()
    return conn


def _pg_counts() -> Counter[str]:
    conn = _pg_connect()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT namespace, COUNT(*) FROM public.memories GROUP BY namespace")
            return Counter({ns: count for ns, count in cur.fetchall()})
    finally:
        conn.close()


def _plan(counts: Counter[str]) -> dict[str, dict[str, object]]:
    return {
        source: {"rows": counts.get(source, 0), "target": target}
        for source, target in MAPPING.items()
        if counts.get(source, 0)
    }


def _migrate_sqlite(apply: bool, all_legacy: bool = False) -> dict:
    path = _db_path()
    if not path.is_file():
        return {"status": "skipped", "reason": f"tidak ada {path}"}
    conn = sqlite3.connect(path, timeout=10)
    try:
        before = _sqlite_counts(conn)
        plan = _plan(before)
        legacy = _legacy_plan(before) if all_legacy else {}
        plan.update(legacy)
        updates = {**MAPPING, **{s: v["target"] for s, v in legacy.items()}}
        total_before = sum(before.values())
        if apply and plan:
            with conn:
                for source, target in updates.items():
                    conn.execute(
                        "UPDATE memories SET namespace = ? WHERE namespace = ?",
                        (target, source),
                    )
                    try:
                        conn.execute(
                            "UPDATE memory_fts SET namespace = ? WHERE namespace = ?",
                            (target, source),
                        )
                    except sqlite3.OperationalError:
                        pass
        after = _sqlite_counts(conn)
        return {
            "status": "applied" if apply else "dry_run",
            "path": str(path),
            "plan": plan,
            "before": dict(before),
            "after": dict(after),
            "total_before": total_before,
            "total_after": sum(after.values()),
            "total_unchanged": total_before == sum(after.values()),
        }
    finally:
        conn.close()

def _migrate_pg(apply: bool, all_legacy: bool = False) -> dict:
    conn = _pg_connect()
    try:
        before = _pg_counts()
        plan = _plan(before)
        legacy = _legacy_plan(before) if all_legacy else {}
        plan.update(legacy)
        updates = {**MAPPING, **{s: v["target"] for s, v in legacy.items()}}
        total_before = sum(before.values())
        if apply and plan:
            with conn, conn.cursor() as cur:
                for source, target in updates.items():
                    # Pindahkan hanya baris yang tidak bentrok dengan (namespace,key) target.
                    cur.execute(
                        "UPDATE public.memories m SET namespace = %s "
                        "WHERE m.namespace = %s AND NOT EXISTS ("
                        "  SELECT 1 FROM public.memories t "
                        "  WHERE t.namespace = %s AND t.key = m.key)",
                        (target, source, target),
                    )
                    # Sisa baris (bentrok) tetap dipindahkan dengan sufiks unik pada key.
                    cur.execute(
                        "UPDATE public.memories "
                        "SET namespace = %s, key = key || '#legacy-' || left(id::text, 8) "
                        "WHERE namespace = %s",
                        (target, source),
                    )
        after = _pg_counts()
        return {
            "status": "applied" if apply else "dry_run",
            "plan": plan,
            "before": dict(before),
            "after": dict(after),
            "total_before": total_before,
            "total_after": sum(after.values()),
            "total_unchanged": total_before == sum(after.values()),
        }
    finally:
        conn.close()


def _backups_present() -> bool:
    return bool(list(BACKUP_DIR.glob("memory_v2-*.db"))) and bool(
        list(BACKUP_DIR.glob("pg_ltm-*.dump"))
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Tulis perubahan (default dry-run)")
    parser.add_argument("--dry-run", action="store_true", help="Pratinjau saja (default)")
    parser.add_argument("--sqlite-only", action="store_true")
    parser.add_argument("--pg-only", action="store_true")
    parser.add_argument("--force", action="store_true", help="Lewati cek keberadaan backup")
    parser.add_argument(
        "--all-legacy",
        action="store_true",
        help="Karantina seluruh namespace non-kanonik ke puu:arsip:legacy",
    )
    args = parser.parse_args()

    if args.apply and not args.force and not _backups_present():
        print(
            "[ABORT] Backup S0-6 tidak ditemukan di storage/backups/rbac-ltm/. "
            "Jalankan backup dulu atau gunakan --force.",
            file=sys.stderr,
        )
        return 2

    _load_env()
    report: dict = {
        "date": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "mode": "apply" if args.apply else "dry_run",
        "mapping": MAPPING,
    }
    if not args.pg_only:
        report["sqlite"] = _migrate_sqlite(args.apply, args.all_legacy)
    if not args.sqlite_only:
        report["pg"] = _migrate_pg(args.apply, args.all_legacy)

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    out = REPORT_DIR / f"S2-2-migration-{stamp}.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for source in ("sqlite", "pg"):
        section = report.get(source)
        if not section:
            continue
        print(
            f"[{source}] status={section['status']} "
            f"plan={section.get('plan', {})} "
            f"total {section.get('total_before')} -> {section.get('total_after')} "
            f"unchanged={section.get('total_unchanged')}"
        )
    print(f"laporan: {out.relative_to(BASE)}")
    unchanged = all(
        report[source].get("total_unchanged", True)
        for source in ("sqlite", "pg")
        if source in report
    )
    return 0 if unchanged else 1


if __name__ == "__main__":
    raise SystemExit(main())

