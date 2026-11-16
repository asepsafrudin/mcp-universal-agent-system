#!/usr/bin/env python3
"""
MCP Unified Self-Healing System - Tier 1
Otomatis memperbaiki service MCP kritis yang down berdasarkan hasil health check.

Author: Cline IDE Agent
Versi: 1.0
Terakhir Diperbarui: 2026-10-05
"""

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

# Configuration
MCP_ROOT = Path("/home/aseps/MCP")
LOG_DIR = MCP_ROOT / "logs"
HEALTH_STATUS_FILE = LOG_DIR / "health_status.json"
HEAL_LOG = LOG_DIR / "heal_log.log"

# Services that can be auto-restarted
AUTO_HEAL_SERVICES = {
    "mcp-unified-sse": {
        "check_cmd": ["systemctl", "is-active", "mcp-unified"],
        "restart_cmd": ["systemctl", "restart", "mcp-unified"],
        "service_name": "mcp-unified",
        "max_attempts": 3,
        "cooldown": 30  # seconds between attempts
    },
    "postgresql-main": {
        "check_cmd": ["docker", "inspect", "-f", "{{.State.Running}}", "mcp-postgres"],
        "restart_cmd": ["docker", "start", "mcp-postgres"],
        "container_name": "mcp-postgres",
        "max_attempts": 3,
        "cooldown": 30
    },
    "postgresql-secondary": {
        "check_cmd": ["systemctl", "is-active", "postgresql@5433.service"], 
        "restart_cmd": ["systemctl", "restart", "postgresql@5433.service"],
        "service_name": "postgresql@5433.service",
        "max_attempts": 3,
        "cooldown": 30
    },
    "redis": {
        "check_cmd": ["docker", "inspect", "-f", "{{.State.Running}}", "mcp-redis"],
        "restart_cmd": ["docker", "start", "mcp-redis"],
        "container_name": "mcp-redis",
        "max_attempts": 3,
        "cooldown": 30
    },
    "korespondensi-vite": {
        "check_cmd": ["systemctl", "is-active", "korespondensi-vite.service"],
        "restart_cmd": ["systemctl", "restart", "korespondensi-vite.service"],
        "service_name": "korespondensi-vite.service",
        "max_attempts": 3,
        "cooldown": 30
    },
    "whatsapp-bot-ai": {
        "check_cmd": ["systemctl", "is-active", "whatsapp-bot-ai.service"],
        "restart_cmd": ["systemctl", "restart", "whatsapp-bot-ai.service"],
        "service_name": "whatsapp-bot-ai.service",
        "max_attempts": 3,
        "cooldown": 30
    }
}


def log_heal(message, level="INFO"):
    """Write to heal log."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] [{level}] {message}"
    print(log_entry)
    
    with open(HEAL_LOG, "a") as f:
        f.write(log_entry + "\n")


def run_command(cmd, timeout=10):
    """Run a shell command and return result."""
    try:
        result = subprocess.run(
            cmd, 
            capture_output=True, 
            text=True, 
            timeout=timeout
        )
        return result.returncode == 0, result.stdout.strip(), result.stderr.strip()
    except subprocess.TimeoutExpired:
        return False, "", "Command timeout"
    except Exception as e:
        return False, "", str(e)


def is_service_healthy(service_name, config):
    """Check if a service is healthy based on its check command."""
    if "check_cmd" not in config:
        return False
    
    success, stdout, stderr = run_command(config["check_cmd"], timeout=5)
    if success:
        # For systemctl, check if output contains "active"
        if "systemctl" in config["check_cmd"][0]:
            return "active" in stdout.lower()
        # For docker inspect, check if output is "true"
        elif "docker" in config["check_cmd"][0]:
            return stdout.strip() == "true"
        # Default: any success means healthy
        return True
    return False


def attempt_heal(service_name, config):
    """Attempt to heal a service."""
    log_heal(f"Attempting to heal {service_name}...", "WARN")
    
    success, stdout, stderr = run_command(config["restart_cmd"], timeout=15)
    
    if success:
        log_heal(f"✅ Successfully restarted {service_name}", "INFO")
        return True
    else:
        log_heal(f"❌ Failed to restart {service_name}: {stderr}", "ERROR")
        return False


def heal_service(service_name, config):
    """Heal a service with retry logic."""
    max_attempts = config.get("max_attempts", 3)
    cooldown = config.get("cooldown", 30)
    
    log_heal(f"Starting heal process for {service_name} (max {max_attempts} attempts)", "INFO")
    
    for attempt in range(1, max_attempts + 1):
        log_heal(f"Heal attempt {attempt}/{max_attempts} for {service_name}", "INFO")
        
        if is_service_healthy(service_name, config):
            log_heal(f"✅ {service_name} is already healthy!", "INFO")
            return True
        
        if attempt_heal(service_name, config):
            # Wait a bit then check if it stayed healthy
            time.sleep(5)
            if is_service_healthy(service_name, config):
                log_heal(f"✅ {service_name} healed and stable after attempt {attempt}", "INFO")
                return True
            else:
                log_heal(f"⚠️ {service_name} restarted but not healthy yet", "WARN")
        
        if attempt < max_attempts:
            log_heal(f"Waiting {cooldown}s before next attempt...", "INFO")
            time.sleep(cooldown)
    
    log_heal(f"❌ Failed to heal {service_name} after {max_attempts} attempts", "ERROR")
    return False


def load_health_status():
    """Load the latest health status."""
    if not HEALTH_STATUS_FILE.exists():
        log_heal("Health status file not found", "ERROR")
        return None
    
    try:
        with open(HEALTH_STATUS_FILE, "r") as f:
            return json.load(f)
    except Exception as e:
        log_heal(f"Failed to load health status: {e}", "ERROR")
        return None


def main():
    """Main self-healing process."""
    log_heal("=" * 60)
    log_heal("MCP Self-Healing System - Tier 1 Starting")
    log_heal("=" * 60)
    
    # Load health status
    health_data = load_health_status()
    if not health_data:
        log_heal("Cannot proceed without health status", "ERROR")
        sys.exit(1)
    
    # Track healing results
    heal_results = {"attempted": 0, "success": 0, "failed": 0}
    healed_services = []
    
    # Check critical services that need healing
    for service_name, service_data in health_data.get("critical", {}).items():
        if service_name in AUTO_HEAL_SERVICES and service_data.get("status") == "critical":
            heal_results["attempted"] += 1
            config = AUTO_HEAL_SERVICES[service_name]
            
            log_heal(f"🔧 Initiating self-heal for {service_name}", "WARN")
            
            if heal_service(service_name, config):
                heal_results["success"] += 1
                healed_services.append(service_name)
            else:
                heal_results["failed"] += 1
    
    # Summary
    log_heal("=" * 60)
    log_heal("SELF-HEALING SUMMARY")
    log_heal(f"Attempted: {heal_results['attempted']}")
    log_heal(f"Success: {heal_results['success']}")
    log_heal(f"Failed: {heal_results['failed']}")
    
    if healed_services:
        log_heal(f"Healed services: {', '.join(healed_services)}", "INFO")
    
    log_heal("=" * 60)
    
    # Exit with appropriate code
    if heal_results["failed"] > 0:
        sys.exit(1)  # Some failures
    elif heal_results["success"] > 0:
        sys.exit(0)  # Success
    else:
        sys.exit(0)  # Nothing to heal


if __name__ == "__main__":
    main()