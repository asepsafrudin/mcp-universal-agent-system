#!/usr/bin/env python3
"""
Cron Registry Audit — Protokol Penjadwalan
Memastikan kepatuhan tugas berkala (cron jobs) di sistem.
"""

import os
import sys
import json
import subprocess
from pathlib import Path

# Dynamic Path Resolution
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = Path(os.path.dirname(SCRIPT_DIR))
CRON_REGISTRY_PATH = ROOT / "config" / "cron-registry.json"

def get_system_crontab():
    try:
        res = subprocess.run(["crontab", "-l"], capture_output=True, text=True, check=True)
        lines = res.stdout.strip().splitlines()
        # Filter comments and empty lines
        active_jobs = []
        for line in lines:
            line_strip = line.strip()
            if not line_strip or line_strip.startswith("#"):
                continue
            active_jobs.append(line_strip)
        return active_jobs
    except subprocess.CalledProcessError as e:
        # If no crontab exists, crontab -l exits with error
        return []
    except Exception as e:
        print(f"ERROR: Gagal membaca crontab sistem: {e}")
        return []

def load_cron_registry():
    if not CRON_REGISTRY_PATH.exists():
        return []
    try:
        with open(CRON_REGISTRY_PATH, 'r') as f:
            data = json.load(f)
        return data.get("cron_jobs", [])
    except Exception as e:
        print(f"ERROR: Gagal membaca cron registry JSON: {e}")
        return []

def normalize_job_string(job_str):
    # Split by whitespace, rebuild to normalize spaces
    return " ".join(job_str.strip().split())

def match_job(sys_job, reg_job):
    # Check if command is in the system job string
    # To handle redirects like '>> /path/to/log 2>&1' and 'cd /path/to/dir &&'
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

def main():
    print("=" * 75)
    print("Cron Job Registry Audit — Background Scheduling Compliance")
    print("=" * 75)
    
    # 1. Load data
    registry = load_cron_registry()
    system_jobs = get_system_crontab()
    
    # 2. Match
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
            registered_and_active.append((reg_job, matched_sys))
            unregistered_active.remove(matched_sys)
            stale_registrations.remove(reg_job)
            
    # 3. Report
    print(f"\n[+] CRON JOB TERDAFTAR & AKTIF ({len(registered_and_active)}):")
    print(f"  %-15s %-30s %s" % ("JADWAL", "LAYANAN/COMMAND", "DESCRIPTION"))
    print("  " + "-" * 83)
    for reg, _ in sorted(registered_and_active, key=lambda x: x[0].get("schedule", "")):
        cmd = reg.get("command", "")
        if len(cmd) > 28: cmd = cmd[:25] + "..."
        desc = reg.get("description", "")
        if len(desc) > 35: desc = desc[:32] + "..."
        print(f"  %-15s %-30s %s" % (reg.get("schedule", ""), cmd, desc))
        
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
        print(f"  %-15s %-30s %s" % ("JADWAL", "COMMAND", "TARGET CWD"))
        print("  " + "-" * 83)
        for reg in sorted(stale_registrations, key=lambda x: x.get("schedule", "")):
            cmd = reg.get("command", "")
            if len(cmd) > 28: cmd = cmd[:25] + "..."
            print(f"  %-15s %-30s %s" % (reg.get("schedule", ""), cmd, reg.get("cwd", "-")))
            
    print("=" * 75)
    
    if unregistered_active:
        sys.exit(1)
    sys.exit(0)

if __name__ == "__main__":
    main()
