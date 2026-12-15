#!/usr/bin/env python3
"""
Workspace Hygiene Audit — Protokol Blackbox
Memastikan repositori bersih dari residu dan mematuhi standar dokumentasi.
"""

import os
import sys
import json
import time
from pathlib import Path

# ── 1. Dynamic Path Resolution ─────────────────────────────────────
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = Path(os.path.dirname(SCRIPT_DIR))

ALLOWED_ROOT_FILES = {
    "README.md", "TODO.md", "CLAIMED_BY_AGENT.md", "AGENT_RULES.md", "AGENTS.md",
    ".gitignore", ".gitmodules", ".env", ".env.example", ".python-version",
    "manage_repos.sh", "pyrefly.toml", "pyrightconfig.json",
    "blackbox_mcp_settings.json", "cline_config.json", ".qualityrc",
    "mcp-telegram-bot.service", "mcp-unified.service", "zones.json", # Temporarily allowed if version controlled
}

FORBIDDEN_EXTENSIONS = {".log", ".tmp", ".bak", ".swp", ".service"} # .service should be in submodules
FORBIDDEN_FILES = {"gemini_output.log", "debug.log"}

# Penanda penutupan klaim (lihat TASK-315: berkas disimpan sebagai jejak,
# statusnya diubah ke RELEASED — bukan dihapus dan bukan diaktifkan ulang).
RELEASED_CLAIM_MARKERS = ("RELEASED", "DITUTUP")


def claim_is_released(content: str) -> bool:
    """True bila berkas klaim menyatakan dirinya sudah dilepas/ditutup."""
    upper = (content or "").upper()
    return any(marker in upper for marker in RELEASED_CLAIM_MARKERS)

def audit_root_residue():
    issues = []
    for item in ROOT.iterdir():
        if item.is_file():
            # Check for forbidden extensions (unless it's in ALLOWED_ROOT_FILES)
            if item.suffix in FORBIDDEN_EXTENSIONS and item.name not in ALLOWED_ROOT_FILES:
                issues.append(f"Residu: File dengan ekstensi terlarang di root: {item.name}")
            
            # Check for specific forbidden files
            if item.name in FORBIDDEN_FILES:
                issues.append(f"Residu: File terlarang ditemukan di root: {item.name}")
                
            # Check for unknown files (not in allowed list, not hidden)
            if not item.name.startswith(".") and item.name not in ALLOWED_ROOT_FILES:
                # If it's a script or config we don't know, flag it
                if item.suffix in (".py", ".sh", ".json", ".md"):
                    # We might want to be more lenient here, but let's flag unknown MDs or scripts
                    if item.name not in ("AGENT_RULES.md", "README.md", "TODO.md"):
                         issues.append(f"Unknown: File tidak terdaftar di root: {item.name}")
    return issues

def audit_broken_symlinks():
    issues = []
    # Prune heavy folders to optimize search and avoid checking virtual environment internals
    exclude_dirs = {'.git', '.venv', 'node_modules', '.pytest_cache', '__pycache__', '.gemini'}
    
    for root, dirs, files in os.walk(ROOT, followlinks=False):
        # In-place directory pruning for os.walk (termasuk .venv.staging dll.)
        dirs[:] = [d for d in dirs if d not in exclude_dirs and not d.startswith('.venv')]
        
        for name in dirs + files:
            item = Path(root) / name
            if item.is_symlink():
                if not item.exists():
                    try:
                        target = os.readlink(item)
                    except Exception:
                        target = "unknown"
                    issues.append(f"Broken Symlink: {item.relative_to(ROOT)} -> {target}")
    return issues

def audit_task_claim():
    issues = []
    claim_file = ROOT / "CLAIMED_BY_AGENT.md"
    if not claim_file.exists():
        issues.append("Task: CLAIMED_BY_AGENT.md TIDAK DITEMUKAN di root.")
    else:
        # Klaim yang sudah dinyatakan RELEASED/DITUTUP tidak lagi punya pekerjaan
        # aktif, sehingga mtime bukan indikator staleness (aturan TASK-315:
        # berkas tetap disimpan sebagai jejak, bukan dihapus/diaktifkan ulang).
        try:
            content = claim_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            content = ""
        if claim_is_released(content):
            return issues

        # Check freshness (modified in last 24h)
        mtime = claim_file.stat().st_mtime
        if (time.time() - mtime) > 86400 * 3: # 3 days grace period
            issues.append(f"Task: CLAIMED_BY_AGENT.md sudah stale (> 3 hari). Terakhir diupdate: {time.ctime(mtime)}")
    return issues

def audit_service_sync():
    issues = []
    services = ["mcp-unified.service", "mcp-telegram-bot.service"]
    for svc in services:
        root_svc = ROOT / svc
        system_svc = Path(f"/etc/systemd/system/{svc}")
        
        if root_svc.exists() and system_svc.exists():
            try:
                if root_svc.read_text() != system_svc.read_text():
                    issues.append(f"Sync: {svc} di root TIDAK SAMA dengan di /etc/systemd/system/")
            except Exception as e:
                issues.append(f"Sync: Gagal membandingkan {svc}: {e}")
    return issues

def main():
    print("=" * 60)
    print("Workspace Hygiene Audit — Blackbox Compliance")
    print("=" * 60)
    
    all_issues = []
    
    print("[1/4] Memeriksa residu di root...")
    residu = audit_root_residue()
    all_issues.extend(residu)
    if not residu: print("  ✅ Clean")
    else:
        for i in residu: print(f"  ❌ {i}")
        
    print("\n[2/4] Memeriksa broken symlinks...")
    broken = audit_broken_symlinks()
    all_issues.extend(broken)
    if not broken: print("  ✅ Clean")
    else:
        for i in broken: print(f"  ❌ {i}")
        
    print("\n[3/4] Memeriksa status klaim tugas...")
    claims = audit_task_claim()
    all_issues.extend(claims)
    if not claims: print("  ✅ OK (tidak ada klaim aktif yang stale / klaim sudah RELEASED)")
    else:
        for i in claims: print(f"  ❌ {i}")
        
    print("\n[4/4] Memeriksa sinkronisasi service...")
    sync = audit_service_sync()
    all_issues.extend(sync)
    if not sync: print("  ✅ Synced")
    else:
        for i in sync: print(f"  ❌ {i}")
        
    print("\n" + "=" * 60)
    if not all_issues:
        print("✅ WORKSPACE HYGIENE: OK")
        sys.exit(0)
    else:
        print(f"❌ WORKSPACE HYGIENE: {len(all_issues)} ISSUES FOUND")
        sys.exit(1)

if __name__ == "__main__":
    main()
