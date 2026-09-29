#!/usr/bin/env python3
"""
validate_env_migration.py — Audit dependency `.env` di seluruh codebase.

Memindai file `.service`, `.py`, `.sh` untuk referensi ke `/home/aseps/MCP/.env`
atau path `.env` root lainnya. Menghasilkan:
  - JSON report ke storage/reports/env_migration_audit.json
  - Markdown summary ke docs/04-operations/reports/env-migration-audit-<date>.md

Exit code:
  0 = Tidak ada referensi `.env` root (migrasi selesai)
  1 = Ada referensi `.env` root (perlu migrasi)
  2 = Error saat eksekusi

Usage:
    python3 scripts/validate_env_migration.py
    python3 scripts/validate_env_migration.py --json-only
    python3 scripts/validate_env_migration.py --md-only
    python3 scripts/validate_env_migration.py --strict
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# ============================================
# Configuration
# ============================================

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REPORT_DIR_JSON = REPO_ROOT / "storage" / "reports"
DEFAULT_REPORT_DIR_MD = REPO_ROOT / "docs" / "04-operations" / "reports"

# Patterns yang menunjukkan referensi ke root .env
# Catatan: `EnvironmentFile=-/home/aseps/MCP/.env` (prefix `-`) adalah
# LEGACY FALLBACK yang sah (systemd ignore jika file tidak ada).
# TIDAK dihitung sebagai referensi aktif.
ROOT_ENV_PATTERNS = [
    # Active reference (tanpa prefix `-`)
    re.compile(r'EnvironmentFile\s*=\s*/home/aseps/MCP/\.env\b'),
    re.compile(r'EnvironmentFile\s*=\s*\$\{?(MCP_REPO_ROOT|MCP_ROOT|REPO_ROOT)\}?/\.env\b'),
    re.compile(r'load_dotenv\s*\(\s*["\'](?:[\.\./]+)?/?\.env["\']?\s*\)'),
    re.compile(r'load_dotenv\s*\(\s*["\']/home/aseps/MCP/\.env["\']\s*\)'),
    re.compile(r'ROOT_ENV\s*=\s*["\']/home/aseps/MCP/\.env["\']'),
    re.compile(r'ENV_FILE\s*=\s*["\']\$\{?(PROJECT_ROOT|MCP_ROOT|MCP_REPO_ROOT)\}?/\.env["\']'),
    re.compile(r'source\s+\.env\b'),
    re.compile(r'source\s+\$\{?PROJECT_ROOT\}?/\.env\b'),
    # Quoted absolute literal anywhere on a code line. Covers the shapes the
    # patterns above miss: list literals / for-loops such as
    #   for env_f in ['...config/env/.env.workspace', '/home/aseps/MCP/.env']:
    # and assignments such as ENV_FILE="/home/aseps/MCP/.env".
    # The trailing quote stops it matching ".env.deprecated.YYYYMMDD".
    # Added 2026-09-29 (TASK-154) after four real references slipped past the
    # narrower patterns above and only surfaced once the root .env was renamed.
    re.compile(r'["\']/home/aseps/MCP/\.env["\']'),
]

# Pattern untuk legacy fallback (acceptable, tidak dihitung sebagai dependency aktif)
LEGACY_FALLBACK_PATTERNS = [
    re.compile(r'EnvironmentFile\s*=\s*\-/home/aseps/MCP/\.env\b'),
    re.compile(r'#\s*Legacy:.*\.env'),
]

# Pattern untuk environment loader yang sudah benar (config/env/.env.*)
GOOD_LOADER_PATTERNS = [
    re.compile(r'config/env/\.env\.[\w]+'),
    re.compile(r'from\s+scripts\.load_env\s+import'),
    re.compile(r'scripts\.load_env'),
]

# File extensions yang di-scan
SCAN_EXTENSIONS = {".service", ".py", ".sh", ".timer"}

# Direktori yang di-skip
SKIP_DIRS = {
    ".git", ".venv", "node_modules", "__pycache__", "storage/backups",
    "scratch", ".agents", ".downloads", ".gemini", ".cursor", ".vscode",
    ".serena", "mcp-unified/=1.0.0", "mcp-unified/=3.0",
}

# Path components that are never runtime dependencies, wherever they appear.
ALWAYS_SKIP_PARTS = {
    "scratch",
    "archive",
    "__pycache__",
    "node_modules",
    "backups",
    ".venv",
}

# Service-specific .env.example yang tidak perlu dimigrasi (template, bukan runtime)
TEMPLATE_FILES = {
    "services/whatsapp-bot-ai/.env.example",
    "workspace/DASHTU-SUPD-II/.env.example",
    "workspace/korespondensi-server/.env.example",
    ".env.example",  # master template
}

# Script ini sendiri berisi self-reference di docstring/Markdown template.
# TIDAK boleh dihitung sebagai dependency aktif.
SELF_REF_FILES = {
    "scripts/migrate_env_dependencies.py",
    "scripts/validate_env_migration.py",
}


# ============================================
# Scanner
# ============================================

def should_skip(path: Path) -> bool:
    """Tentukan apakah path harus di-skip."""
    rel = str(path.relative_to(REPO_ROOT))
    for skip in SKIP_DIRS:
        if rel.startswith(skip):
            return True
    # Also skip by path component, not just prefix: SKIP_DIRS entries like
    # "scratch" and "archive" never matched nested copies such as
    # core/mcp-unified/scratch/... because the relative path does not start
    # with them. Added 2026-09-29 (TASK-154) after those files were wrongly
    # reported as active runtime dependencies.
    if any(part in ALWAYS_SKIP_PARTS for part in Path(rel).parts):
        return True
    if rel in TEMPLATE_FILES:
        return True
    if rel in SELF_REF_FILES:
        return True  # script migrasi/validator, self-reference di docstring
    return False


def scan_file(path: Path) -> List[Dict]:
    """Scan satu file untuk referensi .env root."""
    matches: List[Dict] = []
    try:
        content = path.read_text(encoding="utf-8", errors="ignore")
    except Exception as e:
        return [{"error": str(e), "line": 0, "match": "READ_ERROR"}]

    for line_no, line in enumerate(content.splitlines(), start=1):
        # Skip pure comments
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        # Skip legacy fallback lines (e.g., `EnvironmentFile=-/home/aseps/MCP/.env`)
        is_legacy = any(p.search(line) for p in LEGACY_FALLBACK_PATTERNS)
        if is_legacy:
            continue
        for pattern in ROOT_ENV_PATTERNS:
            if pattern.search(line):
                matches.append({
                    "line": line_no,
                    "content": line.strip()[:200],
                    "pattern": pattern.pattern,
                })
                break
    return matches


def determine_domain(path: Path) -> str:
    """Tentukan domain .env yang relevan berdasarkan path service."""
    rel = str(path.relative_to(REPO_ROOT))

    if "ai-orchestrator" in rel or "/mcp-unified" in rel or "mcp-unified" in rel:
        return "core,ai,workspace,cloud,messaging,integrations,openhands"
    if "telegram-bot" in rel or "whatsapp-bot-ai" in rel or "whatsapp-briefing" in rel:
        return "core,ai,messaging"
    if "xlsx-gdrive-workflow" in rel:
        return "core,workspace,ai"
    if "korespondensi-server" in rel:
        return "core,workspace,messaging"
    if "mcp-scheduler" in rel or "scheduler" in rel:
        return "core,openhands"
    return "core"


def scan_all() -> Tuple[List[Dict], int]:
    """Scan semua file di repo, kembalikan (findings, total_files_scanned)."""
    findings: List[Dict] = []
    total_files = 0

    for path in REPO_ROOT.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix not in SCAN_EXTENSIONS:
            continue
        if should_skip(path):
            continue
        total_files += 1
        matches = scan_file(path)
        if matches:
            findings.append({
                "file": str(path.relative_to(REPO_ROOT)),
                "abs_path": str(path),
                "type": path.suffix,
                "matches": matches,
                "suggested_domain": determine_domain(path),
            })
    return findings, total_files


# ============================================
# Report Generation
# ============================================

def generate_markdown(findings: List[Dict], total_files: int) -> str:
    """Generate Markdown report."""
    md_lines: List[str] = []
    md_lines.append("# Environment Migration Audit Report")
    md_lines.append("")
    md_lines.append(f"**Tanggal**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} (Asia/Jakarta)")
    md_lines.append(f"**Status migrasi**: {'❌ BELUM SELESAI' if findings else '✅ SELESAI'}")
    md_lines.append(f"**Total file di-scan**: {total_files}")
    md_lines.append(f"**File dengan referensi `.env` root**: {len(findings)}")
    md_lines.append("")

    if not findings:
        md_lines.append("## ✅ Tidak ada referensi `.env` root")
        md_lines.append("")
        md_lines.append("Semua script & service sudah bermigrasi ke `config/env/.env.*`.")
        md_lines.append("File `.env` root aman untuk dihapus/rename ke `.env.deprecated`.")
        return "\n".join(md_lines)

    # Group by type
    by_type: Dict[str, List[Dict]] = {}
    for f in findings:
        by_type.setdefault(f["type"], []).append(f)

    md_lines.append("## Ringkasan per Tipe File")
    md_lines.append("")
    md_lines.append("| Tipe | Jumlah File |")
    md_lines.append("|------|-------------|")
    for t in sorted(by_type.keys()):
        md_lines.append(f"| `{t}` | {len(by_type[t])} |")
    md_lines.append("")

    # Detail per file
    for ftype in sorted(by_type.keys()):
        md_lines.append(f"## {ftype} Files ({len(by_type[ftype])} file)")
        md_lines.append("")
        for f in by_type[ftype]:
            md_lines.append(f"### `{f['file']}`")
            md_lines.append(f"**Suggested domain**: `{f['suggested_domain']}`")
            md_lines.append("")
            md_lines.append("| Line | Content |")
            md_lines.append("|------|---------|")
            for m in f["matches"][:10]:  # Limit per file
                if "error" in m:
                    md_lines.append(f"| {m['line']} | ERROR: {m['match']} |")
                else:
                    md_lines.append(f"| {m['line']} | `{m['content']}` |")
            if len(f["matches"]) > 10:
                md_lines.append(f"| ... | ... ({len(f['matches']) - 10} more) |")
            md_lines.append("")

    # Rekomendasi
    md_lines.append("## Rekomendasi Tindakan")
    md_lines.append("")
    md_lines.append("1. **Systemd services** (`.service`): Ganti `EnvironmentFile=/home/aseps/MCP/.env` dengan multiple `EnvironmentFile` ke `config/env/.env.*`.")
    md_lines.append("2. **Python scripts** (`.py`): Ganti `load_env()` dengan `from scripts.load_env import load_env; load_env()`.")
    md_lines.append("3. **Shell scripts** (`.sh`): Ganti `source .env` atau path root dengan `source config/env/.env.<domain>`.")
    md_lines.append("4. **Setelah semua dimigrasi**: Rename `/home/aseps/MCP/.env` → `.env.deprecated.YYYYMMDD` (jangan hapus, untuk rollback).")
    md_lines.append("")
    md_lines.append("Lihat: `docs/04-operations/07-environment-configuration.md` untuk struktur domain.")
    md_lines.append("")

    return "\n".join(md_lines)


def generate_json(findings: List[Dict], total_files: int) -> str:
    """Generate JSON report."""
    return json.dumps({
        "timestamp": datetime.now().isoformat(),
        "total_files_scanned": total_files,
        "files_with_root_env_refs": len(findings),
        "migration_status": "incomplete" if findings else "complete",
        "findings": findings,
    }, indent=2, ensure_ascii=False)


# ============================================
# CLI
# ============================================

def _main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit dependency .env root di seluruh codebase MCP Unified",
    )
    parser.add_argument("--json-only", action="store_true", help="Hanya output JSON")
    parser.add_argument("--md-only", action="store_true", help="Hanya output Markdown")
    parser.add_argument("--strict", action="store_true", help="Exit 1 jika ada referensi .env root")
    parser.add_argument("--json-output", type=Path, default=None, help="Path output JSON (default: storage/reports/)")
    parser.add_argument("--md-output", type=Path, default=None, help="Path output Markdown (default: docs/04-operations/reports/)")
    args = parser.parse_args()

    print("[validate_env_migration] Scanning repository...", file=sys.stderr)
    findings, total_files = scan_all()
    print(f"[validate_env_migration] Scanned {total_files} files, found {len(findings)} with root .env refs", file=sys.stderr)

    # Output JSON
    if not args.md_only:
        json_path = args.json_output or (DEFAULT_REPORT_DIR_JSON / "env_migration_audit.json")
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(generate_json(findings, total_files), encoding="utf-8")
        print(f"[validate_env_migration] JSON report: {json_path}", file=sys.stderr)
        if args.json_only:
            print(generate_json(findings, total_files))

    # Output Markdown
    if not args.json_only:
        md_path = args.md_output or (DEFAULT_REPORT_DIR_MD / f"env-migration-audit-{datetime.now().strftime('%Y-%m-%d')}.md")
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(generate_markdown(findings, total_files), encoding="utf-8")
        print(f"[validate_env_migration] Markdown report: {md_path}", file=sys.stderr)
        if args.md_only:
            print(generate_markdown(findings, total_files))

    # Status
    if findings:
        print(f"\n[validate_env_migration] ❌ Ditemukan {len(findings)} file dengan referensi .env root", file=sys.stderr)
        print("[validate_env_migration] Lihat report untuk detail & rekomendasi.", file=sys.stderr)
        if args.strict:
            return 1
        return 1
    else:
        print(f"\n[validate_env_migration] ✅ Tidak ada referensi .env root. Migrasi selesai!", file=sys.stderr)
        return 0


if __name__ == "__main__":
    sys.exit(_main())
