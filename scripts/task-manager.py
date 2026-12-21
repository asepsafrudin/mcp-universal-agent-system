#!/usr/bin/env python3
"""
Task Manager — Utility untuk mengelola task lifecycle

Usage:
    task-manager.py list
    task-manager.py status <task-num>
    task-manager.py verify <task-num>
    task-manager.py audit
    task-manager.py create-status <task-num>
    task-manager.py update-status <task-num> --status <STATUS>
"""

import argparse
import sys
import os
import re
import json
from pathlib import Path
from datetime import datetime

BASE_DIR = Path(os.environ.get("MCP_ROOT") or Path(__file__).resolve().parents[1])
TASKS_DIR = BASE_DIR / "tasks"
STATUS_DIR = TASKS_DIR / "05_status_reports"
DOCS_DIR = BASE_DIR / "docs"

# Parser status multi-format (selaras dengan scripts/maintenance/task_health.py)
_SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(_SCRIPTS_DIR / "maintenance"))
sys.path.insert(0, str(_SCRIPTS_DIR))
try:
    from task_health import normalize_status  # type: ignore
except ImportError:  # fallback bila scripts/ tak ada di path
    def normalize_status(raw_status: str) -> str:
        return (raw_status or "").strip().upper() or "UNKNOWN"


def _extract_declared_status(text: str) -> str:
    """Ambil status dari task file (format '**Status:** X' atau '## Status\\n X')."""
    m = re.search(r"\*\*Status:\*\*\s*(.+)", text)
    if m:
        return m.group(1).strip()
    m = re.search(r"## Status\s*\n\s*([^\n]+)", text)
    return m.group(1).strip() if m else ""


def _extract_status_file_status(text: str) -> str:
    """Ambil status dari status report ('## Current Status: X', '## Status\\n X', atau '**Status:** X')."""
    m = re.search(r"## Current Status:\s*(.+)", text)
    if m:
        return m.group(1).strip()
    m = re.search(r"## Status\s*\n\s*([^\n]+)", text)
    if m:
        return m.group(1).strip()
    m = re.search(r"\*\*Status:\*\*\s*(.+)", text)
    return m.group(1).strip() if m else ""


def get_task_file(task_num: int) -> Path:
    """Find task file by number."""
    pattern = f"TASK-{task_num:03d}-*.md"
    
    # Search in active, backlog, completed
    for subdir in ["01_active", "04_backlog", "02_completed"]:
        dir_path = TASKS_DIR / subdir
        if dir_path.exists():
            matches = list(dir_path.glob(pattern))
            if matches:
                return matches[0]
    return None


def get_status_file(task_num: int) -> Path:
    """Get status file path."""
    return STATUS_DIR / f"TASK-{task_num:03d}-status.md"


def list_tasks(json_output: bool = False):
    """List all tasks with their status."""
    if not json_output:
        print("=" * 60)
        print("TASK LIST")
        print("=" * 60)
    
    result = {"BACKLOG": [], "ACTIVE": [], "COMPLETED": []}
    
    for subdir, label, key in [("04_backlog", "📋 BACKLOG", "BACKLOG"), 
                          ("01_active", "🔨 ACTIVE", "ACTIVE"), 
                          ("02_completed", "✅ COMPLETED", "COMPLETED")]:
        dir_path = TASKS_DIR / subdir
        if not dir_path.exists():
            continue
            
        files = sorted(dir_path.glob("TASK-*.md"))
        if files:
            if not json_output:
                print(f"\n{label}:")
            for f in files:
                # Extract task number and name
                match = re.match(r"TASK-(\d+)-(.+)\.md", f.name)
                if match:
                    num, name = match.groups()
                    name = name.replace("-", " ")
                    if not json_output:
                        print(f"  TASK-{num}: {name}")
                    result[key].append({"id": f"TASK-{num}", "name": name, "file": str(f.name)})

    if json_output:
        print(json.dumps(result, indent=2))


def show_status(task_num: int):
    """Show detailed status of a task."""
    task_file = get_task_file(task_num)
    status_file = get_status_file(task_num)
    
    print("=" * 60)
    print(f"TASK-{task_num:03d} STATUS")
    print("=" * 60)
    
    if task_file:
        print(f"\n📄 Task File: {task_file.relative_to(BASE_DIR)}")
        
        # Read and display key info
        content = task_file.read_text()
        
        # Extract title
        title_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
        if title_match:
            print(f"   Title: {title_match.group(1)}")
        
        # Extract status from task file (multi-format)
        declared_status = _extract_declared_status(content)
        if declared_status:
            print(f"   Declared Status: {declared_status}")
    else:
        print("\n❌ Task file not found")
    
    if status_file.exists():
        print(f"\n📊 Status File: {status_file.relative_to(BASE_DIR)}")
        content = status_file.read_text()
        
        # Extract current status (multi-format)
        current_status = _extract_status_file_status(content)
        if current_status:
            print(f"   Current Status: {current_status}")
        
        # Extract last updated
        updated_match = re.search(r"\*\*Last Updated:\*\*\s*(.+)", content)
        if updated_match:
            print(f"   Last Updated: {updated_match.group(1).strip()}")
    else:
        print(f"\n⚠️  Status file not found (run: task-manager.py create-status {task_num})")


def create_status_file(task_num: int):
    """Create a new status file for a task."""
    task_file = get_task_file(task_num)
    if not task_file:
        print(f"❌ Task file TASK-{task_num:03d} not found")
        return
    
    status_file = get_status_file(task_num)
    status_file.parent.mkdir(parents=True, exist_ok=True)
    
    # Extract info from task file
    content = task_file.read_text()
    title_match = re.search(r"^#\s+(.+)$", content, re.MULTILINE)
    title = title_match.group(1) if title_match else f"TASK-{task_num:03d}"
    
    # Get current date
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    
    task_dir = task_file.parent.name  # 01_active | 04_backlog | 02_completed
    status_content = f"""# TASK-{task_num:03d} Status

**Task:** [{title}](../{task_dir}/{task_file.name})  
**Last Updated:** {now}  
**Updated By:** agent

---

## Current Status: BACKLOG

## Progress Checklist
- [ ] Subtask A
- [ ] Subtask B
- [ ] Subtask C

## Verification
| Aspek | Status | Detail |
|-------|--------|--------|
| Code | ⏳ | Belum dimulai |
| Tests | ⏳ | Belum dimulai |
| Docs | ⏳ | Belum dimulai |

## Blockers
None.

## Next Steps
1. Pindahkan task ke folder `01_active/`
2. Update status ke ACTIVE
3. Mulai implementasi
"""
    
    status_file.write_text(status_content)
    print(f"✅ Created status file: {status_file.relative_to(BASE_DIR)}")


def update_status(task_num: int, new_status: str, sync_ltm: bool = True):
    """Update task status dengan optional LTM sync."""
    status_file = get_status_file(task_num)
    
    if not status_file.exists():
        print(f"❌ Status file not found. Run: task-manager.py create-status {task_num}")
        return
    
    content = status_file.read_text()
    
    # Update status line
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    content = re.sub(
        r"## Current Status: .+",
        f"## Current Status: {new_status.upper()}",
        content
    )
    content = re.sub(
        r"\*\*Last Updated:\*\* .+",
        f"**Last Updated:** {now}",
        content
    )
    
    status_file.write_text(content)
    print(f"✅ Updated TASK-{task_num:03d} status to: {new_status.upper()}")
    
    # Auto-sync LTM setelah status update
    if sync_ltm:
        print("\n🔄 Syncing LTM...")
        sync_result = os.system("cd /home/aseps/MCP && python3 scripts/sync_ltm_tasks.py --quick-sync > /dev/null 2>&1")
        if sync_result == 0:
            print("✅ LTM synced successfully")
        else:
            print("⚠️  LTM sync failed (non-critical)")


def sync_ltm(full_sync: bool = False):
    """Sync tasks to LTM database."""
    print("=" * 60)
    print("LTM SYNC")
    print("=" * 60)
    
    cmd = "cd /home/aseps/MCP && python3 scripts/sync_ltm_tasks.py"
    if full_sync:
        cmd += " --full-sync --verify"
    else:
        cmd += " --quick-sync"
    
    result = os.system(cmd)
    
    if result == 0:
        print("\n✅ LTM sync completed")
    else:
        print("\n❌ LTM sync failed")


def audit_tasks(json_output: bool = False):
    """Audit all tasks for inconsistencies."""
    if not json_output:
        print("=" * 60)
        print("TASK AUDIT REPORT")
        print("=" * 60)
    
    issues = []
    
    # Check all task files
    for subdir in ["04_backlog", "01_active", "02_completed"]:
        dir_path = TASKS_DIR / subdir
        if not dir_path.exists():
            continue
            
        for task_file in dir_path.glob("TASK-*.md"):
            match = re.match(r"TASK-(\d+)-.+\.md", task_file.name)
            if not match:
                continue
                
            task_num = int(match.group(1))
            content = task_file.read_text()
            
            # Check declared status (dukung '**Status:** X' dan '## Status\\n X')
            declared_status = _extract_declared_status(content)

            # Check if status file exists
            status_file = get_status_file(task_num)
            if not status_file.exists():
                issues.append({"task": f"TASK-{task_num:03d}", "issue": "Missing status file"})
                continue

            # Check status file content (dukung '## Current Status: X' dan '## Status\\n X')
            status_content = status_file.read_text()
            current_status = _extract_status_file_status(status_content)

            declared_norm = normalize_status(declared_status) if declared_status else "UNKNOWN"
            current_norm = normalize_status(current_status) if current_status else "UNKNOWN"

            if declared_norm == "UNKNOWN" or current_norm == "UNKNOWN":
                issues.append({
                    "task": f"TASK-{task_num:03d}",
                    "issue": "Status tidak terbaca (format tak dikenali)",
                    "declared": declared_status or "(kosong)",
                    "current": current_status or "(kosong)",
                })
            elif declared_norm != current_norm:
                issues.append({
                    "task": f"TASK-{task_num:03d}",
                    "issue": "Status mismatch",
                    "declared": declared_status,
                    "current": current_status,
                })
    
    if json_output:
        print(json.dumps({"issues": issues, "count": len(issues)}, indent=2))
    else:
        if issues:
            print("\n⚠️  Issues found:")
            for issue in issues:
                if "declared" in issue:
                    print(f"  - {issue['task']}: {issue['issue']} (task: {issue['declared']}, status: {issue['current']})")
                else:
                    print(f"  - {issue['task']}: {issue['issue']}")
        else:
            print("\n✅ No issues found. All tasks are consistent.")


def main():
    parser = argparse.ArgumentParser(description="Task Manager Utility")
    subparsers = parser.add_subparsers(dest="command", help="Commands")
    
    # list command
    list_parser = subparsers.add_parser("list", help="List all tasks")
    list_parser.add_argument("--json", action="store_true", help="Output in JSON format")
    
    # status command
    status_parser = subparsers.add_parser("status", help="Show task status")
    status_parser.add_argument("task_num", type=int, help="Task number")
    
    # create-status command
    create_parser = subparsers.add_parser("create-status", help="Create status file")
    create_parser.add_argument("task_num", type=int, help="Task number")
    
    # update-status command
    update_parser = subparsers.add_parser("update-status", help="Update task status")
    update_parser.add_argument("task_num", type=int, help="Task number")
    update_parser.add_argument("--status", required=True, 
                              choices=["BACKLOG", "ACTIVE", "BLOCKED", "COMPLETED"],
                              help="New status")
    
    # audit command
    audit_parser = subparsers.add_parser("audit", help="Audit tasks for inconsistencies")
    audit_parser.add_argument("--json", action="store_true", help="Output in JSON format")
    
    # sync-ltm command
    sync_parser = subparsers.add_parser("sync-ltm", help="Sync tasks to LTM database")
    sync_parser.add_argument("--full", action="store_true", help="Run full sync with verification")
    
    args = parser.parse_args()
    
    if args.command == "list":
        list_tasks(json_output=args.json)
    elif args.command == "status":
        show_status(args.task_num)
    elif args.command == "create-status":
        create_status_file(args.task_num)
    elif args.command == "update-status":
        update_status(args.task_num, args.status)
    elif args.command == "audit":
        audit_tasks(json_output=args.json)
    elif args.command == "sync-ltm":
        sync_ltm(full_sync=args.full)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
