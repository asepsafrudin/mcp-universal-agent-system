#!/usr/bin/env python3
"""Runner batch untuk meregenerasi seluruh pointers, pagemodel-v2, dan triage."""
import glob
import os
import subprocess
import sys

def main():
    root = "/home/aseps/MCP/workspace/paparan-uu23-2026"
    py = "/home/aseps/MCP/.venv/bin/python"

    print("=== 1. BUILD POINTERS ===")
    files = sorted(glob.glob(os.path.join(root, "storage/semantic/*.json")))
    for p in files:
        slug = os.path.splitext(os.path.basename(p))[0]
        cmd = [py, "scripts/build_pointers.py", "--only", slug, "--apply"]
        res = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
        if res.returncode == 0:
            print(res.stdout.strip())
        else:
            print(f"ERR {slug}: {res.stderr.strip()[:140]}")

    print("\n=== 2. BUILD PAGEMODEL V2 ===")
    cmd_pm = [py, "scripts/build_pagemodel_v2.py", "--all", "--apply"]
    res_pm = subprocess.run(cmd_pm, cwd=root, capture_output=True, text=True)
    print(res_pm.stdout.strip())
    if res_pm.returncode != 0:
        print("ERR PM:", res_pm.stderr.strip()[:200])

    print("\n=== 3. BUILD DIFF TRIAGE ===")
    cmd_tr = [py, "scripts/build_diff_triage.py", "--apply"]
    res_tr = subprocess.run(cmd_tr, cwd=root, capture_output=True, text=True)
    print(res_tr.stdout.strip())
    if res_tr.returncode != 0:
        print("ERR TR:", res_tr.stderr.strip()[:200])

if __name__ == "__main__":
    main()
