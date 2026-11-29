#!/usr/bin/env python3
"""Pemindai kredensial hardcoded (gerbang `make lint`).

Memindai berkas yang terlacak Git untuk tiga pola yang terbukti menyebabkan
insiden P0-1 (kredensial portal SIKERJA tertanam di source):

1. ``ENV_FALLBACK`` — ``os.environ.get("<KUNCI_RAHASIA>", "<literal>")`` atau
   ``os.getenv(...)`` dengan nilai default yang tampak seperti rahasia nyata.
2. ``SECRET_LITERAL`` — assignment literal ke variabel bernama rahasia
   (``PASSWORD = "..."``).
3. ``LONG_NUMERIC_ID`` — literal 18 digit (format NIP) pada variabel USER/NIP.

Nilai rahasia tidak pernah dicetak: keluaran hanya path, nomor baris, aturan,
dan nama variabel. Baris yang memang aman dapat diberi komentar
``# pragma: allowlist secret``.

Utang lama yang sudah ditriase dicatat di ``config/secret-scan-baseline.json``;
temuan yang ada di baseline dilaporkan sebagai ``[BASELINE]`` dan tidak
memblokir gate, sedangkan temuan baru (fail-closed) mengembalikan kode 1.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE_PATH = REPO_ROOT / "config" / "secret-scan-baseline.json"

SECRET_NAME = (
    r"(?:PASSWORD|PASSWD|SECRET|TOKEN|API_KEY|APIKEY|ACCESS_KEY|"
    r"PRIVATE_KEY|CREDENTIAL|CREDENTIALS)"
)
SECRET_KEY = rf"[A-Za-z0-9_]*{SECRET_NAME}[A-Za-z0-9_]*"
NON_SECRET_SUFFIX = re.compile(
    r"(?:URL|URI|PATH|FILE|DIR|FOLDER|FIELD|SELECTOR|HEADER|ENV|VAR|NAME|"
    r"PREFIX|SUFFIX|REGEX|PATTERN|PARAM|LABEL|HELPER|MODULE|IMPORT|TTL|"
    r"TIMEOUT|LIMIT|COUNT|LENGTH|SIZE)$",
    re.IGNORECASE,
)
ALLOWLIST_MARKER = "pragma: allowlist secret"

# Penanda nilai yang jelas bukan kredensial nyata.
DUMMY_MARKERS = (
    "changeme",
    "change-me",
    "change_me",
    "placeholder",
    "replace_me",
    "replace-me",
    "removed",
    "dev-insecure",
    "insecure-",
    "test-key",
    "invalid-token",
    "your_",
    "your-",
    "xxxx",
    "todo",
    "tbd",
    "example",
    "sample",
    "dummy",
    "fake",
)

SKIP_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico",
    ".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".zip", ".gz",
    ".pyc", ".so", ".db", ".sqlite", ".sqlite3", ".woff", ".woff2", ".ttf",
}
SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", "storage", "logs"}
MAX_BYTES = 1_000_000

@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    rule: str
    name: str

    @property
    def key(self) -> str:
        return f"{self.path}::{self.rule}::{self.name}"

    def render(self) -> str:
        return f"{self.path}:{self.line}  [{self.rule}]  {self.name}"


ENV_FALLBACK_RE = re.compile(
    rf"os\.(?:environ\.get|getenv)\(\s*['\"](?P<key>{SECRET_KEY})['\"]\s*,\s*"
    r"(?P<quote>['\"])(?P<value>[^'\"]+)(?P=quote)"
)
SECRET_LITERAL_RE = re.compile(
    rf"^\s*(?P<name>{SECRET_KEY})\s*(?::\s*str\s*)?=\s*"
    r"(?P<quote>['\"])(?P<value>[^'\"]{4,})(?P=quote)"
)
NIP_LITERAL_RE = re.compile(
    r"^\s*(?P<name>[A-Za-z0-9_]*(?:USER|NIP)[A-Za-z0-9_]*)\s*"
    r"(?::\s*(?:str|int)\s*)?=\s*['\"]?(?P<value>\d{18})['\"]?"
)


def is_non_secret_value(value: str) -> bool:
    """True bila nilai literal jelas bukan kredensial (interpolasi, angka, dummy)."""

    candidate = value.strip()
    if not candidate:
        return True
    lowered = candidate.lower()
    if candidate[0] in "$<{%":
        return True
    if candidate.startswith(("http://", "https://", "...")):
        return True
    if candidate[0] in "/~.":
        return True
    if lowered in {"true", "false", "yes", "no", "null", "none", "0", "1"}:
        return True
    if re.fullmatch(r"\d+(?:\.\d+)?", candidate):
        return True
    return any(marker in lowered for marker in DUMMY_MARKERS)

def git_tracked_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        print(f"[secret-scan] GAGAL: git ls-files error: {result.stderr.strip()}", file=sys.stderr)
        raise SystemExit(2)
    return [REPO_ROOT / item for item in result.stdout.split("\0") if item]


def is_skipped(path: Path) -> bool:
    try:
        relative = path.relative_to(REPO_ROOT)
    except ValueError:
        return True
    if any(part in SKIP_DIRS for part in relative.parts):
        return True
    if path.suffix.lower() in SKIP_SUFFIXES:
        return True
    if path.name.startswith(".env"):
        return True
    try:
        return path.stat().st_size > MAX_BYTES
    except OSError:
        return True


def scan_file(path: Path, root: Path | None = None) -> list[Finding]:
    base = root or REPO_ROOT
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    try:
        relative = str(path.relative_to(base))
    except ValueError:
        relative = str(path)
    findings: list[Finding] = []
    for number, line in enumerate(text.splitlines(), start=1):
        if ALLOWLIST_MARKER in line or line.lstrip().startswith("#"):
            continue
        for match in ENV_FALLBACK_RE.finditer(line):
            key = match.group("key")
            if NON_SECRET_SUFFIX.search(key) or is_non_secret_value(match.group("value")):
                continue
            findings.append(Finding(relative, number, "ENV_FALLBACK", key))
        literal = SECRET_LITERAL_RE.match(line)
        if literal and not NON_SECRET_SUFFIX.search(literal.group("name")):
            if not is_non_secret_value(literal.group("value")):
                findings.append(Finding(relative, number, "SECRET_LITERAL", literal.group("name")))
        nip = NIP_LITERAL_RE.match(line)
        if nip:
            findings.append(Finding(relative, number, "LONG_NUMERIC_ID", nip.group("name")))
    return findings

def load_baseline(path: Path) -> dict[str, dict]:
    if not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[secret-scan] GAGAL membaca baseline {path}: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc
    entries: dict[str, dict] = {}
    for entry in payload.get("entries", []):
        key = f"{entry.get('path')}::{entry.get('rule')}::{entry.get('name')}"
        entries[key] = entry
    return entries


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pemindai kredensial hardcoded")
    parser.add_argument("--json", metavar="PATH", help="Tulis hasil ke berkas JSON")
    parser.add_argument("--paths", nargs="*", help="Batasi pemindaian ke path tertentu")
    parser.add_argument("--baseline", default=str(BASELINE_PATH), help="Path baseline JSON")
    parser.add_argument("--no-baseline", action="store_true", help="Abaikan baseline (audit ketat)")
    args = parser.parse_args(argv)

    targets = (
        [Path(item).resolve() for item in args.paths]
        if args.paths
        else [path for path in git_tracked_files() if not is_skipped(path)]
    )

    findings: list[Finding] = []
    for path in targets:
        if path.is_file():
            findings.extend(scan_file(path, root=path.parent if args.paths else REPO_ROOT))

    baseline = {} if args.no_baseline else load_baseline(Path(args.baseline))
    known = [finding for finding in findings if finding.key in baseline]
    new = [finding for finding in findings if finding.key not in baseline]

    for finding in known:
        print(f"[BASELINE] {finding.render()}  -> {baseline[finding.key].get('reason', '-')}")
    for finding in new:
        print(finding.render())

    if args.json:
        payload = {
            "status": "FAIL" if new else "PASS",
            "scanned": len(targets),
            "new": [finding.__dict__ for finding in new],
            "baselined": [finding.__dict__ for finding in known],
        }
        Path(args.json).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    if new:
        print(
            f"\n[secret-scan] GAGAL: {len(new)} temuan baru. Pindahkan nilai ke "
            "config/env/*.env dan baca lewat loader "
            "(lihat workspace/sikerja_kemendagri/sikerja_credentials.py).",
            file=sys.stderr,
        )
        return 1

    print(
        f"[secret-scan] OK: {len(targets)} berkas dipindai, "
        f"{len(known)} utang lama (baseline), 0 temuan baru."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
