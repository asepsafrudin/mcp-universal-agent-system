#!/usr/bin/env python3
"""
Task Health Module - Core utilities for agentic task management
Handles task parsing, health checks, and action determination
"""

import os
import re
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

# TASK-349 Fase F: root repo diturunkan dari lokasi berkas (portabel di runner CI).
# `scripts/maintenance/task_health.py` -> parents[2] = root repo. Env MCP_ROOT menang.
BASE_DIR = Path(os.environ.get("MCP_ROOT") or Path(__file__).resolve().parents[2])
TASKS_DIR = BASE_DIR / "tasks"
STATUS_DIR = TASKS_DIR / "05_status_reports"
DOCS_DIR = BASE_DIR / "docs"

# Task status constants
STATUS_BACKLOG = "BACKLOG"
STATUS_ACTIVE = "ACTIVE"
STATUS_BLOCKED = "BLOCKED"
STATUS_COMPLETED = "COMPLETED"
STATUS_ARCHIVED = "ARCHIVED"

# Action severity levels
SEVERITY_INFO = "info"
SEVERITY_WARNING = "warning"
SEVERITY_CRITICAL = "critical"

# Time thresholds (in days)
STALE_ACTIVE_DAYS = 30
STALE_COMPLETED_DAYS = 30
REVIEW_DAYS_THRESHOLD = 7


def normalize_status(raw_status: str) -> str:
    """Map various status values to standard ones"""
    if not raw_status:
        return "UNKNOWN"
    s = raw_status.upper().strip()
    # Strip emoji and parenthetical notes
    s = re.sub(r'[\U0001F000-\U0001FFFF]', '', s).strip()
    s = re.sub(r'\s*\(.*?\)\s*', '', s).strip()
    
    if 'BACKLOG' in s or 'NOT STARTED' in s or 'PENDING' in s:
        return STATUS_BACKLOG
    elif 'ACTIVE' in s or 'IN PROGRESS' in s or 'IN-PROGRESS' in s or 'ONGOING' in s or 'RUNNING' in s:
        return STATUS_ACTIVE
    elif 'BLOCKED' in s:
        return STATUS_BLOCKED
    elif 'COMPLETED' in s or 'DONE' in s or 'COMPLETE' in s or 'FINISH' in s or 'FINISHED' in s or 'SELESAI' in s:
        return STATUS_COMPLETED
    elif 'ARCHIVED' in s:
        return STATUS_ARCHIVED
    elif 'CRITICAL' in s or 'HIGH' in s or 'MEDIUM' in s or 'LOW' in s:
        # This is a priority, not a status
        return "UNKNOWN"
    return s.split()[0] if s else "UNKNOWN"


class Task:
    """Represents a task with metadata and health status"""
    
    def __init__(self, file_path: Path):
        self.file_path = file_path
        self.task_num: Optional[int] = None
        self.title: Optional[str] = None
        self.status: Optional[str] = None
        self.priority: Optional[str] = None
        self.assignee: Optional[str] = None
        self.created_date: Optional[str] = None
        self.acceptance_criteria: List[str] = []
        self.subtasks: List[Dict[str, Any]] = []
        self.dependencies: List[str] = []
        self.blocks: List[str] = []
        self.notes: Optional[str] = None
        self.progress_log: List[Dict[str, str]] = []
        self.content: str = ""
        self.relative_folder: Optional[str] = None
        self.is_valid: bool = False
        self.parse_errors: List[str] = []
        
        # Health indicators
        self.status_file_exists: bool = False
        self.status_file_content: str = ""
        self.workspace_exists: bool = False
        self.status_file_status: str = "MISSING"
        self.review_exists: bool = False
        self.last_updated: Optional[datetime] = None
        
        self._parse_task_file()
        
    def _parse_task_file(self):
        """Parse the markdown task file and extract metadata"""
        try:
            self.content = self.file_path.read_text(encoding='utf-8')
            
            match = re.match(r"TASK-(\d+)-.+\.md", self.file_path.name)
            if match:
                self.task_num = int(match.group(1))
            else:
                self.parse_errors.append("Invalid filename format")
                
            created_match = re.search(r"\*\*Dibuat:\*\*\s*(\d{4}-\d{2}-\d{2})", self.content)
            if created_match:
                self.created_date = created_match.group(1)
                try:
                    self.last_updated = datetime.strptime(self.created_date, "%Y-%m-%d")
                except Exception:
                    pass
                    
            # Try multiple status formats
            # Format 1: **Status:** VALUE
            status_match = re.search(r"\*\*Status:\*\*\s*(.+)", self.content)
            if not status_match:
                # Format 2: ## Status\n VALUE
                status_section_match = re.search(r"## Status\s*\n\s*([^\n]+)", self.content)
                if status_section_match:
                    raw_status = status_section_match.group(1).strip()
                    self.status = normalize_status(raw_status)
                    self.raw_status = raw_status
                    status_match = True
            if status_match and self.task_num is not None:
                if not hasattr(self, 'status') or self.status is None:
                    raw_status = status_match.group(1).strip() if hasattr(status_match, 'group') else ""
                    self.status = normalize_status(raw_status)
                    self.raw_status = raw_status
                    
            title_match = re.search(r"^#\s+(.+)$", self.content, re.MULTILINE)
            if title_match:
                # Strip emoji from title
                title_text = re.sub(r'[\U0001F000-\U0001FFFF]', '', title_match.group(1)).strip()
                self.title = title_text
                
            priority_match = re.search(r"\*\*Priority:\*\*\s*(CRITICAL|HIGH|MEDIUM|LOW)", self.content)
            if priority_match:
                self.priority = priority_match.group(1)
                
            assignee_match = re.search(r"\*\*Assignee:\*\*\s*(.+)", self.content)
            if assignee_match:
                self.assignee = assignee_match.group(1).strip()
                
            ac_matches = re.findall(r"^- \[[ x]\] (.+)", self.content, re.MULTILINE)
            if ac_matches:
                self.acceptance_criteria = [ac.strip() for ac in ac_matches]
                
            lines = self.content.split('\n')
            in_subtasks = False
            for line in lines:
                if re.search(r"## Subtasks", line, re.IGNORECASE):
                    in_subtasks = True
                    continue
                elif re.search(r"^## ", line) and in_subtasks:
                    break
                elif in_subtasks and re.match(r"^- \[[ x]\]", line):
                    subtask_text = re.sub(r"^- \[[ x]\]\s*", "", line).strip()
                    subtask_match = re.match(r"(TASK-\d+-[A-Z]):?\s*(.+)", subtask_text)
                    if subtask_match:
                        self.subtasks.append({
                            "id": subtask_match.group(1),
                            "description": subtask_match.group(2).strip(),
                            "done": "[x]" in line
                        })
                    else:
                        self.subtasks.append({
                            "id": None,
                            "description": subtask_text,
                            "done": "[x]" in line
                        })
                        
            deps_section = False
            for line in lines:
                if re.search(r"## Dependensi", line, re.IGNORECASE):
                    deps_section = True
                    continue
                elif re.search(r"^## ", line) and deps_section:
                    break
                elif deps_section and re.match(r"^- Depends on:", line):
                    dep_match = re.search(r"TASK-(\d+)", line)
                    if dep_match:
                        self.dependencies.append(f"TASK-{dep_match.group(1)}")
                elif deps_section and re.match(r"^- Blocks:", line):
                    block_match = re.search(r"TASK-(\d+)", line)
                    if block_match:
                        self.blocks.append(f"TASK-{block_match.group(1)}")
                        
            log_matches = re.findall(r"\| (\d{4}-\d{2}-\d{2}) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|", self.content)
            for date, status, oleh, catatan in log_matches:
                self.progress_log.append({
                    "date": date,
                    "status": status.strip(),
                    "oleh": oleh.strip(),
                    "catatan": catatan.strip()
                })
                
            for folder in ["01_active", "02_completed", "03_archive", "04_backlog"]:
                if folder in str(self.file_path):
                    self.relative_folder = folder
                    break
                    
            if self.task_num and self.title and self.status:
                self.is_valid = True
            else:
                if not self.task_num:
                    self.parse_errors.append("Missing task number")
                if not self.title:
                    self.parse_errors.append("Missing title")
                if not self.status:
                    self.parse_errors.append("Missing status")
                    
        except Exception as e:
            self.parse_errors.append(f"Failed to parse file: {str(e)}")
            
    def _check_status_file(self):
        """Check if status file exists"""
        status_file = STATUS_DIR / f"TASK-{self.task_num:03d}-status.md"
        self.status_file_exists = status_file.exists()
        if self.status_file_exists:
            try:
                self.status_file_content = status_file.read_text(encoding='utf-8')
                # Try multiple patterns
                # Status file status must stay on one line: [ \t] never crosses newline.
                status_match = re.search(r"## Current Status:[ \t]*(.+)", self.status_file_content)
                if not status_match:
                    status_match = re.search(r"## Status[ \t]*\n[ \t]*(.+)", self.status_file_content)
                if not status_match:
                    status_match = re.search(r"\*\*Status:\*\*[ \t]*(.+)", self.status_file_content)
                self.status_file_status = status_match.group(1).strip() if status_match else "UNKNOWN"
            except Exception:
                self.status_file_status = "ERROR_READING"
        else:
            self.status_file_status = "MISSING"
            
    def _check_workspace(self):
        """Check if workspace directory exists"""
        # Check multiple possible workspace locations (termasuk storage/archive/tasks_scratch)
        workspace_dir_v1 = BASE_DIR / "tasks" / "workspace" / f"TASK-{self.task_num:03d}"
        workspace_dir_v2 = BASE_DIR / "tasks" / "workspace" / f"TASK-{self.task_num:03d}-{self.title.replace(' ', '-').lower()[:50]}" if self.title else None
        workspace_dir_v3 = BASE_DIR / "storage" / "archive" / "tasks_scratch" / f"TASK-{self.task_num:03d}"
        self.workspace_exists = (workspace_dir_v1.exists() and workspace_dir_v1.is_dir()) or \
                                (workspace_dir_v2 and workspace_dir_v2.exists() and workspace_dir_v2.is_dir()) or \
                                (workspace_dir_v3.exists() and workspace_dir_v3.is_dir())
        
    def _check_review(self):
        """Check if review document exists"""
        if self.task_num:
            # Check in docs/reviews/YYYY-MM-DD/task-{nnn}-review.md
            review_files = list(DOCS_DIR.glob(f"reviews/**/task-{self.task_num:03d}-review.md"))
            self.review_exists = len(review_files) > 0
            
    def get_health_issues(self) -> List[Dict[str, Any]]:
        """Return list of health issues found"""
        issues = []
        
        if not self.is_valid:
            issues.append({
                "type": "parse_error",
                "severity": SEVERITY_CRITICAL,
                "message": f"Task file parsing failed: {', '.join(self.parse_errors)}",
                "task_id": f"TASK-{self.task_num:03d}" if self.task_num else "UNKNOWN"
            })
            return issues
            
        self._check_status_file()
        if not self.status_file_exists:
            issues.append({
                "type": "missing_status_file",
                "severity": SEVERITY_WARNING,
                "message": "Status file missing",
                "task_id": f"TASK-{self.task_num:03d}"
            })
        elif hasattr(self, 'status_file_status'):
            declared_norm = normalize_status(self.status)
            current_norm = normalize_status(self.status_file_status)
            
            if declared_norm != current_norm:
                issues.append({
                    "type": "status_mismatch",
                    "severity": SEVERITY_WARNING,
                    "message": f"Status mismatch: task file says '{self.status}', status file says '{self.status_file_status}'",
                    "task_id": f"TASK-{self.task_num:03d}",
                    "details": {"declared": self.status, "status_file": self.status_file_status}
                })
                
        self._check_workspace()
        if not self.workspace_exists:
            issues.append({
                "type": "missing_workspace",
                "severity": SEVERITY_INFO,
                "message": "Workspace directory missing",
                "task_id": f"TASK-{self.task_num:03d}"
            })
            
        if self.status == STATUS_ACTIVE and self.last_updated:
            days_stale = (datetime.now() - self.last_updated).days
            if days_stale > STALE_ACTIVE_DAYS:
                issues.append({
                    "type": "stale_active_task",
                    "severity": SEVERITY_WARNING,
                    "message": f"Task has been ACTIVE for {days_stale} days (>{STALE_ACTIVE_DAYS} days threshold)",
                    "task_id": f"TASK-{self.task_num:03d}",
                    "details": {"days_stale": days_stale}
                })
                
        if self.status == STATUS_COMPLETED and self.last_updated:
            days_completed = (datetime.now() - self.last_updated).days
            if days_completed > STALE_COMPLETED_DAYS:
                issues.append({
                    "type": "stale_completed_task",
                    "severity": SEVERITY_INFO,
                    "message": f"Task completed {days_completed} days ago - consider archiving",
                    "task_id": f"TASK-{self.task_num:03d}",
                    "details": {"days_completed": days_completed}
                })
                
        self._check_review()
        if self.status == STATUS_COMPLETED and not self.review_exists and self.last_updated:
            days_since_completion = (datetime.now() - self.last_updated).days
            if days_since_completion > REVIEW_DAYS_THRESHOLD:
                issues.append({
                    "type": "missing_review",
                    "severity": SEVERITY_WARNING,
                    "message": f"Completed task missing review document for {days_since_completion} days",
                    "task_id": f"TASK-{self.task_num:03d}",
                    "details": {"days_since_completion": days_since_completion}
                })
                
        if not self.acceptance_criteria:
            issues.append({
                "type": "missing_acceptance_criteria",
                "severity": SEVERITY_WARNING,
                "message": "No acceptance criteria defined",
                "task_id": f"TASK-{self.task_num:03d}"
            })
            
        if self.task_num and f"TASK-{self.task_num:03d}" in self.dependencies:
            issues.append({
                "type": "self_dependency",
                "severity": SEVERITY_CRITICAL,
                "message": "Task depends on itself",
                "task_id": f"TASK-{self.task_num:03d}"
            })
            
        return issues
        
    def get_recommended_actions(self) -> List[Dict[str, Any]]:
        """Return list of recommended actions to fix issues"""
        actions = []
        issues = self.get_health_issues()
        
        for issue in issues:
            issue_type = issue["type"]
            task_id = issue.get("task_id", f"TASK-{self.task_num:03d}" if self.task_num else "UNKNOWN")
            
            if issue_type == "missing_status_file":
                actions.append({
                    "action": "create_status_file",
                    "task_id": task_id,
                    "command": f"python3 scripts/task-manager.py create-status {self.task_num}",
                    "description": f"Create missing status file for {task_id}",
                    "auto_executable": True,
                    "severity": issue["severity"]
                })
                
            elif issue_type == "status_mismatch":
                if self.status != STATUS_ACTIVE:
                    actions.append({
                        "action": "sync_status_from_task",
                        "task_id": task_id,
                        "command": f"python3 scripts/task-manager.py update-status {self.task_num} --status {self.status}",
                        "description": f"Sync status file to match task file ({self.status})",
                        "auto_executable": True,
                        "severity": issue["severity"]
                    })
                else:
                    actions.append({
                        "action": "alert_status_mismatch",
                        "task_id": task_id,
                        "description": f"Alert user about status mismatch in ACTIVE task {task_id}",
                        "auto_executable": False,
                        "severity": issue["severity"]
                    })
                    
            elif issue_type == "missing_workspace":
                actions.append({
                    "action": "create_workspace",
                    "task_id": task_id,
                    "command": f"mkdir -p '{BASE_DIR}/tasks/workspace/TASK-{self.task_num:03d}'",
                    "description": f"Create missing workspace directory for {task_id}",
                    "auto_executable": True,
                    "severity": issue["severity"]
                })
                
            elif issue_type == "stale_completed_task":
                if self.status == STATUS_COMPLETED:
                    actions.append({
                        "action": "suggest_archive",
                        "task_id": task_id,
                        "description": f"Move stale completed task {task_id} to archive (>{STALE_COMPLETED_DAYS} days)",
                        "auto_executable": True,
                        "severity": issue["severity"]
                    })
                    
            elif issue_type == "missing_acceptance_criteria":
                actions.append({
                    "action": "alert_missing_ac",
                    "task_id": task_id,
                    "description": f"Alert user that {task_id} missing acceptance criteria",
                    "auto_executable": False,
                    "severity": issue["severity"]
                })
                
            elif issue_type == "missing_review":
                actions.append({
                    "action": "alert_missing_review",
                    "task_id": task_id,
                    "description": f"Alert user that completed task {task_id} missing review",
                    "auto_executable": False,
                    "severity": issue["severity"]
                })
                
        if self.status == STATUS_COMPLETED and self.last_updated:
            days_completed = (datetime.now() - self.last_updated).days
            if days_completed > STALE_COMPLETED_DAYS * 2:
                actions.append({
                    "action": "suggest_archive",
                    "task_id": f"TASK-{self.task_num:03d}",
                    "description": f"Task completed {days_completed} days ago - strongly recommend archiving",
                    "auto_executable": False,
                    "severity": SEVERITY_INFO
                })
                
        return actions
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert task to dictionary"""
        return {
            "task_num": self.task_num,
            "title": self.title,
            "status": self.status,
            "priority": self.priority,
            "assignee": self.assignee,
            "created_date": self.created_date,
            "relative_folder": self.relative_folder,
            "is_valid": self.is_valid,
            "parse_errors": self.parse_errors,
            "acceptance_criteria_count": len(self.acceptance_criteria),
            "subtasks_count": len(self.subtasks),
            "subtasks_done_count": sum(1 for st in self.subtasks if st.get("done", False)),
            "dependencies": self.dependencies,
            "blocks": self.blocks,
            "health_issues": self.get_health_issues(),
            "recommended_actions": self.get_recommended_actions(),
            "file_path": str(self.file_path.relative_to(BASE_DIR)) if self.file_path else None,
            "status_file_exists": self.status_file_exists,
            "workspace_exists": self.workspace_exists,
            "review_exists": self.review_exists,
            "days_in_status": (datetime.now() - self.last_updated).days if self.last_updated else None
        }


def scan_all_tasks() -> List[Task]:
    """Scan all task directories and return list of Task objects"""
    tasks = []
    
    for folder in ["01_active", "02_completed", "03_archive", "04_backlog"]:
        folder_path = TASKS_DIR / folder
        if not folder_path.exists():
            continue
            
        for task_file in folder_path.glob("TASK-*.md"):
            if task_file.name in ["template.md", "README.md"]:
                continue
            if not re.match(r"TASK-\d+-", task_file.name):
                continue
                
            task = Task(task_file)
            tasks.append(task)
            
    return tasks


def get_task_summary(tasks: List[Task]) -> Dict[str, Any]:
    """Get summary statistics of all tasks"""
    summary = {
        "total": len(tasks),
        "by_folder": {},
        "by_status": {},
        "health": {
            "valid": 0,
            "invalid": 0,
            "issues_total": 0,
            "critical_issues": 0,
            "warning_issues": 0,
            "info_issues": 0
        },
        "stale_tasks": {
            "active": 0,
            "completed": 0
        },
        "missing_items": {
            "status_files": 0,
            "workspaces": 0,
            "reviews": 0,
            "acceptance_criteria": 0
        }
    }
    
    for task in tasks:
        folder = task.relative_folder or "unknown"
        summary["by_folder"][folder] = summary["by_folder"].get(folder, 0) + 1
        
        status = task.status or "unknown"
        summary["by_status"][status] = summary["by_status"].get(status, 0) + 1
        
        if task.is_valid:
            summary["health"]["valid"] += 1
        else:
            summary["health"]["invalid"] += 1
            
        issues = task.get_health_issues()
        summary["health"]["issues_total"] += len(issues)
        
        for issue in issues:
            severity = issue.get("severity", SEVERITY_INFO)
            if severity == SEVERITY_CRITICAL:
                summary["health"]["critical_issues"] += 1
            elif severity == SEVERITY_WARNING:
                summary["health"]["warning_issues"] += 1
            else:
                summary["health"]["info_issues"] += 1
                
        if task.status == STATUS_ACTIVE and task.last_updated:
            days = (datetime.now() - task.last_updated).days
            if days > STALE_ACTIVE_DAYS:
                summary["stale_tasks"]["active"] += 1
                
        if task.status == STATUS_COMPLETED and task.last_updated:
            days = (datetime.now() - task.last_updated).days
            if days > STALE_COMPLETED_DAYS:
                summary["stale_tasks"]["completed"] += 1
                
        if not task.status_file_exists:
            summary["missing_items"]["status_files"] += 1
        if not task.workspace_exists:
            summary["missing_items"]["workspaces"] += 1
        if not task.review_exists and task.status == STATUS_COMPLETED:
            summary["missing_items"]["reviews"] += 1
        if len(task.acceptance_criteria) == 0:
            summary["missing_items"]["acceptance_criteria"] += 1
            
    return summary


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        print("Testing task health module...")
        tasks = scan_all_tasks()
        print(f"Found {len(tasks)} tasks")
        
        summary = get_task_summary(tasks)
        print(json.dumps(summary, indent=2))
        
        print("\nFirst 5 tasks with issues:")
        for task in tasks[:10]:
            if task.get_health_issues():
                print(f"\nTASK-{task.task_num:03d}: {task.title}")
                for issue in task.get_health_issues()[:3]:
                    print(f"  - [{issue['severity'].upper()}] {issue['message']}")
    else:
        print("Usage: python3 task_health.py test")