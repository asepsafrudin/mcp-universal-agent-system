#!/usr/bin/env python3
import sys
import subprocess
import argparse

# Mapping of keywords to frequent commands from audit 2026-05-05
SHORTCUTS = {
    "db-sync": "python3 /home/aseps/MCP/workspace/korespondensi-server/src/scripts/finalize_to_unified_db.py",
    "server-restart": "sudo systemctl restart korespondensi-server.service",
    "port-check": "lsof -i :8082",
    "ocr-process": "/home/aseps/MCP/.venv/bin/python /home/aseps/MCP/scripts/etl/process_gdrive_to_vision.py --folder_id '1nOSdCYDqn2YD3D3tuMbgAtrE6f0_E064'",
    "health": "curl -i http://localhost:8082/api/health",
    "status": "/home/aseps/MCP/core/mcp-unified/run_mcp_with_services.sh status",
    "cron-list": "crontab -l",
    "service-audit": "cat /etc/systemd/system/living-archive.service",
    "mem-report": "/usr/bin/python3 /home/aseps/MCP/scripts/maintenance/report_memory_status.py",
    "serena-audit": "/home/aseps/MCP/scripts/serena_manager.sh audit",
    "serena-status": "/home/aseps/MCP/scripts/serena_manager.sh status",
    "serena-start": "/home/aseps/MCP/scripts/serena_manager.sh start",
    "serena-stop": "/home/aseps/MCP/scripts/serena_manager.sh stop",
    "serena-log": "/home/aseps/MCP/scripts/serena_manager.sh log",
    "audit-tools": "python3 /home/aseps/MCP/scripts/audit_tool_frequency.py",
    "db-etl": "python3 /home/aseps/MCP/scripts/etl/etl_surat_luar_2026.py"
}

def run_shortcut(keyword, args):
    if keyword not in SHORTCUTS:
        print(f"Error: Shortcut '{keyword}' not found.")
        print("Available shortcuts:", ", ".join(SHORTCUTS.keys()))
        return
    
    cmd = SHORTCUTS[keyword]
    if args:
        cmd += " " + " ".join(args)
    
    print(f"🚀 Executing Fast-Track: {cmd}")
    try:
        # Using shell=True for complex piping or sudo commands
        subprocess.run(cmd, shell=True, check=True)
    except subprocess.CalledProcessError as e:
        print(f"❌ Command failed with exit code {e.returncode}")

def main():
    parser = argparse.ArgumentParser(description="MCP Fast-Track: Shortcut for frequent commands.")
    parser.add_argument("keyword", nargs="?", help="The shortcut keyword to execute.")
    parser.add_argument("extra_args", nargs="*", help="Additional arguments for the command.")
    parser.add_argument("--list", "-l", action="store_true", help="List all available shortcuts.")

    args = parser.parse_args()

    if args.list or not args.keyword:
        print("=== MCP FAST-TRACK SHORTCUTS ===")
        for k, v in SHORTCUTS.items():
            print(f"- {k.ljust(15)} : {v}")
        return

    run_shortcut(args.keyword, args.extra_args)

if __name__ == "__main__":
    main()
