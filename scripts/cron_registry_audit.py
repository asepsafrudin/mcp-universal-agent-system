#!/usr/bin/env python3
"""
Cron Registry Audit — Protokol Penjadwalan
Memastikan kepatuhan tugas berkala (cron jobs) di sistem.
Mendukung CLI human-readable, flag --json, dan fungsi audit_cron_jobs() untuk Python.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

# Dynamic Path Resolution
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = Path(os.path.dirname(SCRIPT_DIR))
CRON_REGISTRY_PATH = ROOT / "config" / "cron-registry.json"


def get_system_crontab() -> List[str]:
    """Membaca baris crontab aktif milik user saat ini (mengabaikan komentar & baris kosong)."""
    try:
        res = subprocess.run(["crontab", "-l"], capture_output=True, text=True, check=True)
        lines = res.stdout.strip().splitlines()
        active_jobs = []
        for line in lines:
            line_strip = line.strip()
            if not line_strip or line_strip.startswith("#"):
                continue
            active_jobs.append(line_strip)
        return active_jobs
    except subprocess.CalledProcessError:
        # Jika crontab belum pernah dibuat / kosong
        return []
    except Exception as e:
        print(f"ERROR: Gagal membaca crontab sistem: {e}", file=sys.stderr)
        return []


def load_cron_registry() -> List[Dict[str, Any]]:
    """Memuat daftar cron jobs resmi dari config/cron-registry.json."""
    if not CRON_REGISTRY_PATH.exists():
        return []
    try:
        with open(CRON_REGISTRY_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("cron_jobs", [])
    except Exception as e:
        print(f"ERROR: Gagal membaca cron registry JSON: {e}", file=sys.stderr)
        return []


def normalize_job_string(job_str: str) -> str:
    """Normalisasi spasi pada baris cron job."""
    return " ".join(job_str.strip().split())


def match_job(sys_job: str, reg_job: Dict[str, Any]) -> bool:
    """Mencocokkan apakah entri crontab sistem sesuai dengan entri registry."""
    reg_cmd = reg_job.get("command", "")
    reg_sched = reg_job.get("schedule", "")

    sys_norm = normalize_job_string(sys_job)

    # 1. Match schedule
    if reg_sched not in sys_norm:
        return False

    # 2. Match command
    if reg_cmd not in sys_norm:
        return False

    return True


def audit_cron_jobs() -> Dict[str, Any]:
    """
    Fungsi audit programmatic yang mengembalikan hasil audit lengkap dalam format dict.
    Dapat diimpor oleh tool MCP, AI orchestrator, atau dashboard monitoring.
    """
    registry = load_cron_registry()
    system_jobs = get_system_crontab()

    registered_and_active = []
    unregistered_active = list(system_jobs)
    stale_registrations = list(registry)

    for reg_job in registry:
        matched_sys = None
        for sys_job in unregistered_active:
            if match_job(sys_job, reg_job):
                matched_sys = sys_job
                break

        if matched_sys:
            registered_and_active.append({**reg_job, "matched_crontab": matched_sys})
            unregistered_active.remove(matched_sys)
            stale_registrations.remove(reg_job)

    is_compliant = len(unregistered_active) == 0

    return {
        "success": True,
        "is_compliant": is_compliant,
        "total_crontab_active": len(system_jobs),
        "total_registered_active": len(registered_and_active),
        "total_unregistered_active": len(unregistered_active),
        "total_stale_registrations": len(stale_registrations),
        "registered_and_active": registered_and_active,
        "unregistered_active": unregistered_active,
        "stale_registrations": stale_registrations,
        "raw_crontab": system_jobs,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Cron Job Registry Audit — Background Scheduling Compliance")
    parser.add_argument("--json", action="store_true", help="Cetak hasil dalam format JSON terstruktur")
    args = parser.parse_args()

    audit_result = audit_cron_jobs()

    if args.json:
        print(json.dumps(audit_result, indent=2, ensure_ascii=False))
        return 0 if audit_result["is_compliant"] else 1

    registered_and_active = audit_result["registered_and_active"]
    unregistered_active = audit_result["unregistered_active"]
    stale_registrations = audit_result["stale_registrations"]

    print("=" * 75)
    print("Cron Job Registry Audit — Background Scheduling Compliance")
    print("=" * 75)

    print(f"\n[+] CRON JOB TERDAFTAR & AKTIF ({len(registered_and_active)}):")
    print("  %-15s %-30s %s" % ("JADWAL", "LAYANAN/COMMAND", "DESCRIPTION"))
    print("  " + "-" * 83)
    for reg in sorted(registered_and_active, key=lambda x: x.get("schedule", "")):
        cmd = reg.get("command", "")
        if len(cmd) > 28:
            cmd = cmd[:25] + "..."
        desc = reg.get("description", "")
        if len(desc) > 35:
            desc = desc[:32] + "..."
        print("  %-15s %-30s %s" % (reg.get("schedule", ""), cmd, desc))

    if unregistered_active:
        print(f"\n[!] CRON JOB AKTIF TAPI TIDAK TERDAFTAR ({len(unregistered_active)}):")
        print("    (Tindakan: Silakan daftarkan di config/cron-registry.json atau hapus dari crontab)")
        print("  " + "-" * 83)
        for job in sorted(unregistered_active):
            print(f"  * {job}")
    else:
        print("\n[✓] Tidak ada cron job aktif yang tidak terdaftar (100% patuh).")

    if stale_registrations:
        print(f"\n[-] CRON JOB TERDAFTAR TAPI TIDAK AKTIF ({len(stale_registrations)}):")
        print("  %-15s %-30s %s" % ("JADWAL", "COMMAND", "TARGET CWD"))
        print("  " + "-" * 83)
        for reg in sorted(stale_registrations, key=lambda x: x.get("schedule", "")):
            cmd = reg.get("command", "")
            if len(cmd) > 28:
                cmd = cmd[:25] + "..."
            print("  %-15s %-30s %s" % (reg.get("schedule", ""), cmd, reg.get("cwd", "-")))

    print("=" * 75)
    return 0 if audit_result["is_compliant"] else 1


if __name__ == "__main__":
    sys.exit(main())
