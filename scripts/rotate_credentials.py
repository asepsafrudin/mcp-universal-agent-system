"""
rotate_credentials.py - Credential rotation and LTM purging utility.

This script provides functions to:
- rotate_credentials(): Rotate sensitive credentials in config/env/ files
- purge_ltm(): Purge (redact) sensitive credentials from LTM stores
- verify_connection(): Verify DB connection with current credentials

Usage:
    python scripts/rotate_credentials.py rotate
    python scripts/rotate_credentials.py purge            # dry-run (impact report)
    python scripts/rotate_credentials.py purge --confirm  # eksekusi redaksi
    python scripts/rotate_credentials.py verify
"""

import json
import os
import re
import sys
import secrets
import string
from pathlib import Path

PROJECT_ROOT = Path("/home/aseps/MCP")
CONFIG_ENV = PROJECT_ROOT / "config" / "env"

# Pola kredensial yang harus di-redaksi dari LTM (TASK-136).
SECRET_PATTERNS = [
    r"(?<![A-Za-z0-9_-])ghp_[A-Za-z0-9]{20,}",
    r"(?<![A-Za-z0-9_-])github_pat_[A-Za-z0-9_]{20,}",
    r"(?<![A-Za-z0-9_-])gh[pousr]_[A-Za-z0-9]{20,}",
    r"(?<![A-Za-z0-9_-])sk-[A-Za-z0-9]{20,}",
    r"(POSTGRES_PASSWORD|PG_PASSWORD|GITHUB_PAT|GITHUB_TOKEN|WIN_ADMIN_PASS)\s*=\s*[^\s\"']+",
    r"postgres(ql)?://[^\s\"'<>]*@[^\s\"'<>]+",
]
SECRET_RX = re.compile("|".join(SECRET_PATTERNS))
# Placeholder/dokumentasi (bukan kredensial nyata) — JANGAN di-redaksi.
PLACEHOLDER_RX = re.compile(r"your_|<|>|CHANGE_THIS|example|user:pass|REDACTED|placeholder|x{6,}", re.IGNORECASE)
REDACT_TAG = "[REDACTED-TASK136]"

# (table, key_col | None, col, kind)  kind: "text" | "jsonb"
PURGE_TARGETS = [
    ("memories", "id", "content", "text"),
    ("knowledge_documents", "id", "content", "text"),
    ("ltm_memory", "id", "data", "jsonb"),
    ("project_memories", None, "content", "text"),
]


def generate_strong_password(length: int = 32) -> str:
    """Generate a strong random password."""
    alphabet = string.ascii_letters + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


def rotate_credentials() -> dict:
    """
    Rotate sensitive credentials in config/env/ files.
    Returns dict with old/new values (passwords redacted for logging).
    """
    result = {
        "status": "success",
        "rotated": [],
    }

    new_pg_password = generate_strong_password()
    new_github_pat = generate_strong_password()

    env_core = CONFIG_ENV / ".env.core"
    if env_core.exists():
        content = env_core.read_text()
        for old_key in ["POSTGRES_PASSWORD", "PG_PASSWORD"]:
            for line in content.splitlines():
                if line.startswith(f"{old_key}="):
                    old_value = line.split("=", 1)[1]
                    content = content.replace(f"{old_key}={old_value}", f"{old_key}={new_pg_password}")
                    break
        env_core.write_text(content)
        result["rotated"].append(".env.core")

    env_workspace = CONFIG_ENV / ".env.workspace"
    if env_workspace.exists():
        content = env_workspace.read_text()
        for old_key, new_val in [("GITHUB_PAT", new_github_pat)]:
            for line in content.splitlines():
                if line.startswith(f"{old_key}="):
                    old_value = line.split("=", 1)[1]
                    content = content.replace(f"{old_key}={old_value}", f"{old_key}={new_val}")
                    break
        env_workspace.write_text(content)
        result["rotated"].append(".env.workspace")

    return result


def _redact(text: str) -> str:
    """Ganti pola kredensial dengan tag redaksi; placeholder dibiarkan apa adanya."""
    def _repl(m):
        frag = m.group(0)
        return frag if PLACEHOLDER_RX.search(frag) else REDACT_TAG
    return SECRET_RX.sub(_repl, text)


def _redact_jsonb(data: str) -> str | None:
    """Redaksi nilai string di dalam JSON (agar JSON tetap valid). Return None bila tak valid."""
    try:
        obj = json.loads(data)
    except Exception:
        return None

    def walk(o):
        if isinstance(o, str):
            return _redact(o)
        if isinstance(o, list):
            return [walk(x) for x in o]
        if isinstance(o, dict):
            return {k: walk(v) for k, v in o.items()}
        return o

    return json.dumps(walk(obj))


def _mask_for_report(text: str, span: int = 70) -> str:
    """Potongan teks untuk laporan: REDAKSI dulu (match penuh), baru dipotong — agar tak bocor."""
    red = _redact(text)
    match = SECRET_RX.search(text)
    start = max(0, (match.start() if match else 0) - 30)
    return red[start:start + span].replace("\n", " ")


def _connect_ltm():
    """Koneksi ke DB LTM (mcp_knowledge) memakai kredensial config/env/.env.core."""
    try:
        from dotenv import load_dotenv
        load_dotenv(CONFIG_ENV / ".env.core")
    except Exception:
        pass
    import psycopg2
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5433")),
        dbname=os.getenv("POSTGRES_DB", "mcp_knowledge"),
        user=os.getenv("POSTGRES_USER", "mcp_user"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
    )


def purge_ltm(dry_run: bool = True, confirm: bool = False) -> dict:
    """
    Redaksi kredensial sensitif dari penyimpanan LTM (memories, knowledge_documents,
    ltm_memory, project_memories).

    Aman secara default: `dry_run=True` hanya MELAPORKAN dampak (tanpa mengubah data).
    Eksekusi destruktif butuh `dry_run=False, confirm=True` secara eksplisit.
    Perubahan dilakukan per-baris (autocommit) agar satu kegagalan tidak menggagalkan semua.
    """
    if not dry_run and not confirm:
        return {"status": "rejected", "error": "Purge destruktif butuh confirm=True (dry_run=False, confirm=True)."}

    report = {"status": "success", "dry_run": dry_run, "confirm": confirm,
              "tables": {}, "total_matches": 0, "total_redacted": 0, "samples": [], "errors": []}
    try:
        conn = _connect_ltm()
    except Exception as e:
        return {"status": "error", "error": f"Koneksi LTM gagal: {e}"}

    conn.autocommit = True  # per-row commit -> kegagalan satu baris tidak meng-abort sisanya
    try:
        cur = conn.cursor()
        for table, key_col, col, kind in PURGE_TARGETS:
            col_expr = f"{col}::text" if kind == "jsonb" else col
            key_select = key_col if key_col else "NULL"
            try:
                cur.execute(
                    f"SELECT {key_select}, {col_expr} FROM {table} WHERE {col_expr} ~ %s",
                    (SECRET_RX.pattern,),
                )
                rows = cur.fetchall()
            except Exception as e:
                report["tables"][table] = {"error": str(e)}
                continue

            redacted = 0
            for key_val, raw in rows:
                raw = raw if isinstance(raw, str) else str(raw)
                if kind == "jsonb":
                    new = _redact_jsonb(raw)
                    changed = new is not None and new != raw
                else:
                    new = _redact(raw)
                    changed = new != raw
                if not changed:
                    continue  # placeholder / tak berubah -> lewati

                if dry_run:
                    redacted += 1
                    if len(report["samples"]) < 8:
                        report["samples"].append({"table": table, "preview": _mask_for_report(raw)})
                else:
                    try:
                        if key_col and key_val is not None:
                            if kind == "jsonb":
                                cur.execute(f"UPDATE {table} SET {col}=%s::jsonb WHERE {key_col}=%s", (new, key_val))
                            else:
                                cur.execute(f"UPDATE {table} SET {col}=%s WHERE {key_col}=%s", (new, key_val))
                        else:  # project_memories: tak ada PK tunggal -> cocokkan konten lama
                            cur.execute(f"UPDATE {table} SET {col}=%s WHERE {col}=%s", (new, raw))
                        redacted += 1
                    except Exception as e:
                        report["errors"].append({"table": table, "error": str(e)})

            report["tables"][table] = {"matches": len(rows), "redacted": redacted}
            report["total_matches"] += len(rows)
            report["total_redacted"] += redacted
        cur.close()
    finally:
        conn.close()

    report["action"] = "dry-run (tidak ada perubahan)" if dry_run else "redaksi diterapkan (per-baris)"
    return report


def verify_connection() -> dict:
    """Verify database connection with current credentials."""
    try:
        conn = _connect_ltm()
        cur = conn.cursor()
        cur.execute("SELECT current_database()")
        db_name = cur.fetchone()[0]
        cur.close()
        conn.close()
        return {"status": "success", "database": db_name}
    except Exception as e:
        return {"status": "error", "error": str(e)}


def main():
    if len(sys.argv) < 2:
        print("Usage: python rotate_credentials.py {rotate|purge [--confirm]|verify}")
        sys.exit(1)

    command = sys.argv[1]
    if command == "rotate":
        result = rotate_credentials()
        print(f"Rotation result: {result}")
    elif command == "purge":
        confirm = "--confirm" in sys.argv[2:]
        result = purge_ltm(dry_run=not confirm, confirm=confirm)
        print(f"Purge result: {result}")
    elif command == "verify":
        result = verify_connection()
        print(f"Verification result: {result}")
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()
