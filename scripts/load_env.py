#!/usr/bin/env python3
"""
load_env.py — Hierarchical Environment Loader for MCP Unified

Memuat variabel environment dari beberapa file .env di config/env/ secara
berurutan. File yang dimuat lebih awal memiliki prioritas lebih rendah;
file .env di root (jika ada) akan override semuanya.

Usage:
    from scripts.load_env import load_env
    load_env()  # Otomatis load semua file di config/env/

    # Atau manual:
    load_env(extra_files=["/path/to/extra.env"])

CLI:
    python3 scripts/load_env.py
    python3 scripts/load_env.py --print  # Tampilkan variabel yang di-load
    python3 scripts/load_env.py --check  # Verifikasi load berhasil

Environment Variables:
    MCP_ENV_DIR: Override default env directory (default: <repo>/config/env)
    MCP_ENV_FILES: Daftar file (comma-separated) untuk di-load, urut prioritas
    MCP_ENV_NO_ROOT: Set "1" untuk skip load dari .env root

Author: Cline Agent (Automated Consolidation Task)
Date: 2026-07-07
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Iterable, List, Optional

# Lazy import dotenv (avoid hard dependency)
try:
    from dotenv import load_dotenv as _load_dotenv
except ImportError:
    _load_dotenv = None  # type: ignore[assignment]


# ============================================
# Default Configuration
# ============================================

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_ENV_DIR = REPO_ROOT / "config" / "env"

# Urutan load: semakin bawah = semakin tinggi prioritas
# File yang dimuat belakangan akan override file sebelumnya
DEFAULT_ENV_FILES: List[str] = [
    ".env.core",
    ".env.ai",
    ".env.workspace",
    ".env.cloud",
    ".env.messaging",
    ".env.integrations",
    ".env.openhands",
]


def _resolve_env_dir(env_dir: Optional[Path] = None) -> Path:
***REMOVED***Tentukan direktori env yang digunakan."""
    if env_dir is not None:
        return env_dir
    override = os.getenv("MCP_ENV_DIR")
    if override:
        return Path(override)
    return DEFAULT_ENV_DIR


def _resolve_file_list(env_dir: Path) -> List[Path]:
***REMOVED***Tentukan daftar file env yang akan di-load."""
    custom = os.getenv("MCP_ENV_FILES")
    if custom:
        names = [n.strip() for n in custom.split(",") if n.strip()]
    else:
        names = list(DEFAULT_ENV_FILES)

    files: List[Path] = []
    for name in names:
        candidate = Path(name)
        if not candidate.is_absolute():
            candidate = env_dir / name
        files.append(candidate)
    return files


def _try_load_with_dotenv(path: Path) -> bool:
***REMOVED***Load file dengan python-dotenv jika tersedia."""
    if _load_dotenv is None:
        return False
    if not path.exists():
        return False
    # override=False: file lebih awal tidak override variabel existing
    _load_dotenv(dotenv_path=path, override=False)
    return True


def _try_load_with_builtin(path: Path) -> int:
***REMOVED***Fallback loader minimal tanpa python-dotenv.

    Hanya mendukung format KEY=VALUE (tanpa export, tanpa multiline).
    Mengembalikan jumlah variabel yang berhasil di-load.
***REMOVED***
    if not path.exists():
        return 0

    loaded = 0
    with path.open("r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip()
            # Strip surrounding quotes
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
                value = value[1:-1]
            # Hanya set jika belum ada (preserve priority)
            if key and key not in os.environ:
                os.environ[key] = value
                loaded += 1
    return loaded


def load_env(
    env_dir: Optional[Path] = None,
    extra_files: Optional[Iterable[Path]] = None,
    load_root_dotenv: bool = True,
    verbose: bool = False,
) -> List[Path]:
***REMOVED***Load environment files secara hierarkis.

***REMOVED***
        env_dir: Direktori berisi file .env.* (default: <repo>/config/env)
        extra_files: File tambahan untuk di-load (prioritas paling tinggi)
        load_root_dotenv: Jika True, load juga <repo>/.env di akhir (override)
        verbose: Print informasi loading

    Returns:
        List file yang berhasil di-load (exists & readable)
***REMOVED***
    env_dir = _resolve_env_dir(env_dir)
    files = _resolve_file_list(env_dir)

    loaded_paths: List[Path] = []

    for path in files:
        if not path.exists():
            if verbose:
                print(f"  [skip] {path} (not found)")
            continue
        if _load_dotenv is not None:
            _try_load_with_dotenv(path)
        else:
            _try_load_with_builtin(path)
        loaded_paths.append(path)
        if verbose:
            print(f"  [load] {path}")

    # Optional: load root .env (highest priority override)
    if load_root_dotenv and os.getenv("MCP_ENV_NO_ROOT") != "1":
        root_dotenv = REPO_ROOT / ".env"
        if root_dotenv.exists():
            if _load_dotenv is not None:
                _try_load_with_dotenv(root_dotenv)
            else:
                _try_load_with_builtin(root_dotenv)
            loaded_paths.append(root_dotenv)
            if verbose:
                print(f"  [load] {root_dotenv} (root override)")

    # Extra files (highest priority)
    if extra_files:
        for path in extra_files:
            if not path.exists():
                if verbose:
                    print(f"  [skip] {path} (not found)")
                continue
            if _load_dotenv is not None:
                _try_load_with_dotenv(path)
            else:
                _try_load_with_builtin(path)
            loaded_paths.append(path)
            if verbose:
                print(f"  [load] {path}")

    return loaded_paths


def check_loaded(required: Optional[List[str]] = None) -> bool:
***REMOVED***Verifikasi bahwa variabel penting sudah ter-load.

***REMOVED***
        required: Daftar nama variabel yang WAJIB ada. Default: subset core.

    Returns:
        True jika semua required tersedia, False jika ada yang missing.
***REMOVED***
    if required is None:
        required = [
            "POSTGRES_HOST",
            "POSTGRES_DB",
            "REDIS_URL",
            "TG_BOT_TOKEN",
        ]
    missing = [v for v in required if not os.getenv(v)]
    if missing:
        print(f"[load_env] MISSING required variables: {missing}", file=sys.stderr)
        return False
    return True


# ============================================
# CLI
# ============================================

def _main() -> int:
    import argparse

    parser = argparse.ArgumentParser(
        description="MCP Unified hierarchical .env loader",
    )
    parser.add_argument(
        "--print", action="store_true",
        help="Print semua variabel MCP_ yang ter-load",
    )
    parser.add_argument(
        "--check", action="store_true",
        help="Verifikasi variabel required tersedia",
    )
    parser.add_argument(
        "--dir", type=Path, default=None,
        help="Direktori env (override MCP_ENV_DIR)",
    )
    parser.add_argument(
        "--no-root", action="store_true",
        help="Skip load dari <repo>/.env",
    )
    parser.add_argument(
        "--quiet", action="store_true",
        help="Suppress output",
    )
    args = parser.parse_args()

    if _load_dotenv is None:
        print(
            "[load_env] WARNING: python-dotenv not installed. "
            "Using built-in fallback loader (limited features).",
            file=sys.stderr,
        )

    loaded = load_env(
        env_dir=args.dir,
        load_root_dotenv=not args.no_root,
        verbose=not args.quiet,
    )

    if not args.quiet:
        print(f"[load_env] Loaded {len(loaded)} env file(s).")

    if args.print:
        mcp_vars = {
            k: v for k, v in sorted(os.environ.items())
            if k.startswith(("MCP_", "POSTGRES_", "REDIS_", "TG_", "WAHA_",
                              "CF_", "SB_", "OH_", "GROQ_", "OPENAI_",
                              "GEMINI_", "GOOGLE_", "GDRIVE_", "GITHUB_",
                              "ANTHROPIC_", "OLLAMA_", "OCR_"))
        }
        for k, v in mcp_vars.items():
            # Mask secret values
            if any(s in k for s in ("KEY", "SECRET", "PASSWORD", "TOKEN", "PAT")):
                v = v[:4] + "***" + v[-4:] if len(v) > 8 else "***"
            print(f"  {k}={v}")

    if args.check:
        ok = check_loaded()
        return 0 if ok else 1

    return 0


if __name__ == "__main__":
    sys.exit(_main())
