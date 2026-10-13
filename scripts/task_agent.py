#!/usr/bin/env python3
"""
Task Agent - Agentic Task Management System
Autonomously monitors, detects issues, and manages tasks
"""

import argparse
import json
import sys
import os
import time
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

# Import our health module
sys.path.insert(0, '/home/aseps/MCP/scripts')
from task_health import (
    scan_all_tasks, get_task_summary, Task,
    STATUS_ACTIVE, STATUS_COMPLETED, STATUS_BACKLOG,
    SEVERITY_CRITICAL, SEVERITY_WARNING, SEVERITY_INFO
)

BASE_DIR = Path("/home/aseps/MCP")
TASKS_DIR = BASE_DIR / "tasks"
LOGS_DIR = BASE_DIR / "logs"
LOGS_DIR.mkdir(exist_ok=True)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOGS_DIR / f"task_agent_{datetime.now().strftime('%Y%m%d')}.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class TaskAgent:
    """Main agentic task manager"""
    
    def __init__(self, auto_fix: bool = False, dry_run: bool = False):
        self.auto_fix = auto_fix
        self.dry_run = dry_run
        self.tasks: List[Task] = []
        self.summary: Dict[str, Any] = {}
        self.actions_taken: List[Dict] = []
        self.alerts: List[Dict] = []
        
    def run_scan(self) -> Dict[str, Any]:
        """Run full task scan and health check"""
        logger.info("Starting task scan...")
        self.tasks = scan_all_tasks()
        self.summary = get_task_summary(self.tasks)
        logger.info(f"Scan complete: {self.summary['total']} tasks found")
        logger.info(f"Health: {self.summary['health']['valid']} valid, {self.summary['health']['invalid']} invalid")
        logger.info(f"Issues: {self.summary['health']['critical_issues']} critical, {self.summary['health']['warning_issues']} warning, {self.summary['health']['info_issues']} info")
        return self.summary
    
    def run_auto_fix(self) -> List[Dict]:
        """Automatically execute safe fixes"""
        if not self.auto_fix:
            logger.info("Auto-fix disabled, skipping...")
            return []
            
        logger.info("Running auto-fix for safe actions...")
        actions = []
        
        for task in self.tasks:
            if not task.is_valid:
                continue
                
            for action in task.get_recommended_actions():
                if action.get("auto_executable", False) and not self.dry_run:
                    try:
                        logger.info(f"Executing: {action['description']}")
                        result = self._execute_command(action.get("command", ""))
                        actions.append({
                            "action": action["action"],
                            "task_id": action["task_id"],
                            "description": action["description"],
                            "executed": True,
                            "result": result,
                            "timestamp": datetime.now().isoformat()
                        })
                        logger.info(f"  -> Success: {action['description']}")
                    except Exception as e:
                        logger.error(f"  -> Failed: {action['description']}: {e}")
                        actions.append({
                            "action": action["action"],
                            "task_id": action["task_id"],
                            "description": action["description"],
                            "executed": True,
                            "result": f"ERROR: {str(e)}",
                            "timestamp": datetime.now().isoformat()
                        })
                elif self.dry_run:
                    logger.info(f"[DRY RUN] Would execute: {action['description']}")
                    actions.append({
                        "action": action["action"],
                        "task_id": action["task_id"],
                        "description": action["description"],
                        "executed": False,
                        "dry_run": True,
                        "timestamp": datetime.now().isoformat()
                    })
        
        self.actions_taken.extend(actions)
        return actions
    
    def _execute_command(self, command: str) -> str:
        """Execute a shell command and return output"""
        import subprocess
        result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=30)
        if result.returncode != 0:
            return f"Exit code {result.returncode}: {result.stderr.strip()}"
        return result.stdout.strip() or "OK"
    
    def generate_alerts(self) -> List[Dict]:
        """Generate alerts for issues requiring human attention"""
        self.alerts = []
        
        for task in self.tasks:
            if not task.is_valid:
                continue
                
            for action in task.get_recommended_actions():
                if not action.get("auto_executable", False):
                    self.alerts.append({
                        "task_id": action["task_id"],
                        "action": action["action"],
                        "description": action["description"],
                        "severity": action.get("severity", SEVERITY_WARNING),
                        "timestamp": datetime.now().isoformat()
                    })
        
        logger.info(f"Generated {len(self.alerts)} alerts for human review")
        return self.alerts
    
    def generate_report(self) -> str:
        """Generate comprehensive markdown report"""
        report = []
        report.append(f"# Task Agent Report - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("")
        
        # Summary
        report.append("## Summary")
        report.append(f"- **Total Tasks**: {self.summary.get('total', 0)}")
        report.append(f"- **Valid Tasks**: {self.summary.get('health', {}).get('valid', 0)}")
        report.append(f"- **Health**: {self.summary.get('health', {}).get('critical_issues', 0)} critical, {self.summary.get('health', {}).get('warning_issues', 0)} warning, {self.summary.get('health', {}).get('info_issues', 0)} info")
        report.append(f"- **Stale Active**: {self.summary.get('stale_tasks', {}).get('active', 0)}")
        report.append(f"- **Stale Completed**: {self.summary.get('stale_tasks', {}).get('completed', 0)}")
        report.append("")
        
        # By status
        report.append("## By Status")
        for status, count in self.summary.get('by_status', {}).items():
            report.append(f"- {status}: {count}")
        report.append("")
        
        # Tasks with critical issues
        critical_tasks = [t for t in self.tasks if any(i['severity'] == SEVERITY_CRITICAL for i in t.get_health_issues())]
        if critical_tasks:
            report.append("## Critical Issues")
            for task in critical_tasks:
                report.append(f"### TASK-{task.task_num:03d}: {task.title}")
                for issue in task.get_health_issues():
                    if issue['severity'] == SEVERITY_CRITICAL:
                        report.append(f"- [CRITICAL] {issue['message']}")
            report.append("")
        
        # Tasks with stale status
        stale_tasks = [t for t in self.tasks if t.last_updated and (datetime.now() - t.last_updated).days > 30]
        if stale_tasks:
            report.append("## Stale Tasks (>30 days in current status)")
            for task in stale_tasks[:20]:
                days = (datetime.now() - task.last_updated).days
                report.append(f"- TASK-{task.task_num:03d}: {task.title} - {task.status} for {days} days")
            report.append("")
        
        # Recommended actions
        all_actions = []
        for task in self.tasks:
            all_actions.extend(task.get_recommended_actions())
        
        if all_actions:
            report.append("## Recommended Actions")
            auto_actions = [a for a in all_actions if a.get('auto_executable')]
            manual_actions = [a for a in all_actions if not a.get('auto_executable')]
            
            report.append("### Auto-executable Actions")
            for action in auto_actions[:20]:
                report.append(f"- [ ] {action['action']} - {action['description']}")
            
            report.append("### Manual Actions Required")
            for action in manual_actions[:20]:
                report.append(f"- [ ] {action['action']} - {action['description']}")
            report.append("")
        
        # Executed actions (if auto-fix was run)
        if self.actions_taken:
            report.append("## Executed Actions")
            for action in self.actions_taken:
                report.append(f"- **{action['action']}** ({action['task_id']}): {action['description']} -> {action.get('result', 'OK')}")
            report.append("")
        
        # Full task health table
        report.append("## Full Task Health")
        report.append("| Task ID | Title | Status | Days | Issues | Actions |")
        report.append("|---------|-------|--------|------|--------|---------|")
        for task in self.tasks:
            issues = len(task.get_health_issues())
            actions = len(task.get_recommended_actions())
            days = (datetime.now() - task.last_updated).days if task.last_updated else "-"
            report.append(f"| TASK-{task.task_num:03d} | {task.title} | {task.status} | {days} | {issues} | {actions} |")
        report.append("")
        
        return "\n".join(report)
    
    def save_report(self, output_path: Optional[str] = None) -> str:
        """Save the report to a file"""
        report = self.generate_report()
        if output_path is None:
            report_file = LOGS_DIR / f"task_agent_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        else:
            report_file = Path(output_path)
        
        report_file.write_text(report, encoding='utf-8')
        return str(report_file)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert agent state to dictionary"""
        return {
            "timestamp": datetime.now().isoformat(),
            "auto_fix": self.auto_fix,
            "dry_run": self.dry_run,
            "summary": self.summary,
            "alerts_count": len(self.alerts),
            "actions_taken_count": len(self.actions_taken),
            "actions_taken": self.actions_taken,
            "alerts": self.alerts,
            "tasks_with_issues": [t.to_dict() for t in self.tasks if t.get_health_issues()]
        }
    
    def run(self, output: Optional[str] = None) -> Dict[str, Any]:
        """Run the full agent cycle: scan -> analyze -> auto-fix -> report"""
        self.run_scan()
        if self.auto_fix:
            self.run_auto_fix()
        self.generate_alerts()
        report_path = self.save_report(output)
        
        logger.info(f"Report saved to: {report_path}")
        logger.info(f"Done. Issues found: {self.summary['health']['issues_total']}")
        
        return self.to_dict()


def main():
    parser = argparse.ArgumentParser(description="Agentic Task Management System")
    parser.add_argument("--auto-fix", action="store_true", help="Auto-fix safe actions")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be done without executing")
    parser.add_argument("--json", action="store_true", help="Output in JSON format")
    parser.add_argument("--report", help="Path to save the markdown report")
    parser.add_argument("--compact", action="store_true", help="Show compact summary only")
    parser.add_argument("--alert-phone", help="Phone number to send alerts via WhatsApp (optional)")
    
    args = parser.parse_args()
    
    agent = TaskAgent(auto_fix=args.auto_fix, dry_run=args.dry_run)
    result = agent.run(output=args.report)
    
    if args.compact:
        print(f"Tasks: {result['summary']['total']} | "
              f"Health: {result['summary']['health']['critical_issues']} critical, "
              f"{result['summary']['health']['warning_issues']} warning, "
              f"{result['summary']['health']['info_issues']} info | "
              f"Alerts: {len(result['alerts'])}")
    elif args.json:
        print(json.dumps(result, indent=2))
    else:
        print(agent.generate_report())
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
