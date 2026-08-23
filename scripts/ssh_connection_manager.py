#!/usr/bin/env python3
"""
WSL SSH Connection Manager
Manages SSH daemon port binding, status checking, troubleshooting, and public key authorization.
Supports both standard stdout output and JSON output via the --json flag.
"""
import sys
import os
import subprocess
import json
import argparse
from typing import Dict, Any, List, Optional

# Constants
AUTHORIZED_KEYS_PATH = os.path.expanduser("~/.ssh/authorized_keys")
SSH_DIR = os.path.expanduser("~/.ssh")
SYSTEMD_OVERRIDE_DIR = "/etc/systemd/system/ssh.socket.d"
SYSTEMD_OVERRIDE_FILE = os.path.join(SYSTEMD_OVERRIDE_DIR, "override.conf")

def run_command(cmd: List[str], require_sudo: bool = False) -> Dict[str, Any]:
    """Execute a shell command and return stdout, stderr, and success."""
    if require_sudo:
        cmd = ["sudo"] + cmd
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=10)
        return {
            "success": res.returncode == 0,
            "stdout": res.stdout.strip(),
            "stderr": res.stderr.strip(),
            "returncode": res.returncode
        }
    except Exception as e:
        return {
            "success": False,
            "stdout": "",
            "stderr": str(e),
            "returncode": -1
        }

def is_port_listening(port: int) -> bool:
    """Check if a port is in LISTEN state using ss."""
    res = run_command(["ss", "-tuln"])
    if not res["success"]:
        return False
    return f":{port}" in res["stdout"]

def get_tailscale_ip() -> str:
    """Retrieve Tailscale IPv4 address if active."""
    res = run_command(["tailscale", "ip", "-4"])
    if res["success"] and res["stdout"]:
        return res["stdout"]
    return "N/A"

def get_active_ssh_sessions() -> List[str]:
    """Retrieve currently established SSH connections."""
    res = run_command(["ss", "-ta"])
    if not res["success"]:
        return []
    
    sessions = []
    for line in res["stdout"].splitlines():
        if "ESTAB" in line and (":22" in line or ":8022" in line):
            sessions.append(line.strip())
    return sessions

def check_status() -> Dict[str, Any]:
    """Check states of SSH ports, systemd sockets/services, Tailscale, and active connections."""
    port_22 = is_port_listening(22)
    port_8022 = is_port_listening(8022)
    
    # Check systemd socket status
    socket_status = run_command(["systemctl", "is-active", "ssh.socket"])
    service_status = run_command(["systemctl", "is-active", "ssh.service"])
    
    ts_ip = get_tailscale_ip()
    active_sessions = get_active_ssh_sessions()
    
    return {
        "ports": {
            "port_22_system": {"active": port_22, "description": "System SSH (Port 22)"},
            "port_8022_antigravity": {"active": port_8022, "description": "Antigravity SSH (Port 8022)"}
        },
        "systemd": {
            "ssh_socket": socket_status["stdout"] if socket_status["success"] else "unknown",
            "ssh_service": service_status["stdout"] if service_status["success"] else "unknown"
        },
        "tailscale": {
            "active": ts_ip != "N/A",
            "ip": ts_ip
        },
        "established_sessions": active_sessions
    }

def activate_port_8022() -> Dict[str, Any]:
    """Apply systemd override to add Port 8022 to ssh.socket."""
    # 1. Create override directory
    dir_res = run_command(["mkdir", "-p", SYSTEMD_OVERRIDE_DIR], require_sudo=True)
    if not dir_res["success"]:
        return {"success": False, "error": f"Failed to create override directory: {dir_res['stderr']}"}
    
    # 2. Write override config
    override_content = "[Socket]\nListenStream=0.0.0.0:8022\nListenStream=[::]:8022\n"
    write_cmd = ["bash", "-c", f"echo -e '{override_content}' > {SYSTEMD_OVERRIDE_FILE}"]
    write_res = run_command(write_cmd, require_sudo=True)
    if not write_res["success"]:
        return {"success": False, "error": f"Failed to write override file: {write_res['stderr']}"}
        
    # 3. Reload systemd and restart ssh.socket
    reload_res = run_command(["systemctl", "daemon-reload"], require_sudo=True)
    restart_res = run_command(["systemctl", "restart", "ssh.socket"], require_sudo=True)
    
    if not reload_res["success"] or not restart_res["success"]:
        return {
            "success": False,
            "error": "Failed to restart systemd socket service",
            "details": f"Reload: {reload_res['stderr']}, Restart: {restart_res['stderr']}"
        }
        
    return {
        "success": True,
        "message": "Successfully activated Port 8022 override for ssh.socket."
    }

def deactivate_port_8022() -> Dict[str, Any]:
    """Remove systemd override to disable Port 8022 binding."""
    if os.path.exists(SYSTEMD_OVERRIDE_FILE) or run_command(["test", "-f", SYSTEMD_OVERRIDE_FILE])["success"]:
        rm_res = run_command(["rm", "-f", SYSTEMD_OVERRIDE_FILE], require_sudo=True)
        if not rm_res["success"]:
            return {"success": False, "error": f"Failed to remove override file: {rm_res['stderr']}"}
            
    # Reload and restart socket
    reload_res = run_command(["systemctl", "daemon-reload"], require_sudo=True)
    restart_res = run_command(["systemctl", "restart", "ssh.socket"], require_sudo=True)
    
    if not reload_res["success"] or not restart_res["success"]:
        return {
            "success": False,
            "error": "Failed to reload/restart systemd ssh.socket",
            "details": f"Reload: {reload_res['stderr']}, Restart: {restart_res['stderr']}"
        }
        
    return {
        "success": True,
        "message": "Successfully deactivated Port 8022 override. SSH socket reverted to default ports."
    }

def troubleshoot() -> Dict[str, Any]:
    """Perform connection and authorization diagnostics."""
    issues = []
    checks = {}
    
    # 1. Check SSH daemon configuration syntax
    config_check = run_command(["sshd", "-t"], require_sudo=True)
    checks["ssh_config_syntax_ok"] = config_check["success"]
    if not config_check["success"]:
        issues.append(f"SSH Config syntax error: {config_check['stderr']}")
        
    # 2. Check directory permissions
    if os.path.exists(SSH_DIR):
        stat = os.stat(SSH_DIR)
        perms = oct(stat.st_mode)[-3:]
        owner_uid = stat.st_uid
        checks["ssh_dir_permissions"] = perms
        checks["ssh_dir_owner_uid"] = owner_uid
        
        if perms != "700":
            issues.append(f"~/.ssh directory permissions are '{perms}' instead of '700'. SSH key auth may fail.")
        if owner_uid != os.getuid():
            issues.append("~/.ssh directory is not owned by the current user. SSH key auth may fail.")
    else:
        issues.append("~/.ssh directory does not exist.")
        checks["ssh_dir_permissions"] = "missing"

    # 3. Check authorized_keys permissions
    if os.path.exists(AUTHORIZED_KEYS_PATH):
        stat = os.stat(AUTHORIZED_KEYS_PATH)
        perms = oct(stat.st_mode)[-3:]
        owner_uid = stat.st_uid
        checks["authorized_keys_permissions"] = perms
        checks["authorized_keys_owner_uid"] = owner_uid
        
        if perms not in ("600", "644"):
            issues.append(f"~/.ssh/authorized_keys permissions are '{perms}' instead of '600' or '644'.")
        if owner_uid != os.getuid():
            issues.append("~/.ssh/authorized_keys is not owned by the current user.")
    else:
        issues.append("~/.ssh/authorized_keys file does not exist.")
        checks["authorized_keys_permissions"] = "missing"

    # 4. Check auth logs for failed public key attempts
    log_check = run_command(["journalctl", "-u", "ssh", "-n", "20", "--no-pager"])
    checks["recent_ssh_logs"] = log_check["stdout"] if log_check["success"] else "Unavailable"
    
    # Extract failed attempts if any
    failed_attempts = []
    if log_check["success"]:
        for line in log_check["stdout"].splitlines():
            if "Failed" in line or "Connection refused" in line or "Connection reset" in line:
                failed_attempts.append(line.strip())
    checks["failed_connection_attempts"] = failed_attempts
    
    return {
        "success": len(issues) == 0,
        "diagnostics": checks,
        "detected_issues": issues
    }

def authorize_key(key_string: str) -> Dict[str, Any]:
    """Safely authorize a new SSH public key."""
    # Sanitize key string
    key_string = key_string.strip()
    valid_prefixes = ("ssh-rsa", "ssh-ed25519", "ecdsa-sha2-nistp256", "ssh-dss")
    if not any(key_string.startswith(p) for p in valid_prefixes):
        return {
            "success": False,
            "error": "Invalid public key format. Key must start with a valid prefix (ssh-rsa, ssh-ed25519, etc.)."
        }
        
    # Ensure ~/.ssh exists with correct permissions
    if not os.path.exists(SSH_DIR):
        os.makedirs(SSH_DIR, mode=0o700)
    else:
        os.chmod(SSH_DIR, 0o700)
        
    # Check if key already exists
    already_authorized = False
    if os.path.exists(AUTHORIZED_KEYS_PATH):
        with open(AUTHORIZED_KEYS_PATH, "r") as f:
            content = f.read()
            # Check key content without comments (first two parts: prefix and key body)
            key_parts = key_string.split()
            if len(key_parts) >= 2:
                key_body = key_parts[1]
                if key_body in content:
                    already_authorized = True
                    
    if already_authorized:
        return {
            "success": True,
            "message": "Key is already authorized."
        }
        
    # Append the key
    try:
        with open(AUTHORIZED_KEYS_PATH, "a") as f:
            f.write(f"\n{key_string}\n")
        os.chmod(AUTHORIZED_KEYS_PATH, 0o600)
        return {
            "success": True,
            "message": "Key successfully authorized."
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Failed to write to authorized_keys: {str(e)}"
        }

def print_readable_status(status: Dict[str, Any]):
    """Print status in human-readable format."""
    print("=" * 60)
    print("             SSH CONNECTION MANAGER STATUS REPORT             ")
    print("=" * 60)
    
    # Port States
    print("\n[+] Ports:")
    for k, v in status["ports"].items():
        state = "🟢 LISTEN" if v["active"] else "🔴 DOWN"
        print(f"    - {v['description']:<32} : {state}")
        
    # Systemd services
    print("\n[+] Services (systemd):")
    print(f"    - ssh.socket                     : {status['systemd']['ssh_socket']}")
    print(f"    - ssh.service                    : {status['systemd']['ssh_service']}")
    
    # Tailscale VPN
    ts = status["tailscale"]
    ts_state = "🟢 ACTIVE" if ts["active"] else "🔴 INACTIVE"
    print(f"\n[+] Tailscale VPN: {ts_state}")
    print(f"    - IP Address                     : {ts['ip']}")
    
    # Established Connections
    print("\n[+] Active Connections:")
    if status["established_sessions"]:
        for session in status["established_sessions"]:
            print(f"    - {session}")
    else:
        print("    - None active")
    print("=" * 60)

def main():
    parser = argparse.ArgumentParser(description="SSH Connection and Port Manager")
    parser.add_argument("action", choices=["status", "activate-port-8022", "deactivate-port-8022", "troubleshoot", "authorize-key"],
                        help="Action to perform")
    parser.add_argument("--key", type=str, help="Public key string for authorize-key action")
    parser.add_argument("--json", action="store_true", help="Output in raw JSON format")
    
    args = parser.parse_args()
    
    if args.action == "authorize-key" and not args.key:
        parser.error("The --key argument is required when action is 'authorize-key'")
        
    result = {}
    if args.action == "status":
        result = check_status()
        if not args.json:
            print_readable_status(result)
            return
            
    elif args.action == "activate-port-8022":
        result = activate_port_8022()
        
    elif args.action == "deactivate-port-8022":
        result = deactivate_port_8022()
        
    elif args.action == "troubleshoot":
        result = troubleshoot()
        if not args.json:
            print("=" * 60)
            print("           SSH DIAGNOSTICS & TROUBLESHOOTING REPORT           ")
            print("=" * 60)
            print(f"Diagnostics Pass: {'🟢 YES' if result['success'] else '🔴 NO'}")
            print("\n[+] System Config Syntax:")
            print(f"    - sshd -t syntax check           : {'🟢 OK' if result['diagnostics']['ssh_config_syntax_ok'] else '🔴 FAILED'}")
            print("\n[+] File & Folder Permissions:")
            print(f"    - ~/.ssh directory permissions  : {result['diagnostics']['ssh_dir_permissions']} (Expected: 700)")
            print(f"    - ~/.ssh/authorized_keys perms  : {result['diagnostics']['authorized_keys_permissions']} (Expected: 600)")
            
            print("\n[+] Detected Connection Issues:")
            if result["detected_issues"]:
                for issue in result["detected_issues"]:
                    print(f"    - ⚠ {issue}")
            else:
                print("    - 🟢 No directory or permission anomalies detected.")
                
            print("\n[+] Recent Connection Failures (from logs):")
            failed = result["diagnostics"]["failed_connection_attempts"]
            if failed:
                for line in failed[-5:]:
                    print(f"    - {line}")
            else:
                print("    - None found in recent logs.")
            print("=" * 60)
            return
            
    elif args.action == "authorize-key":
        result = authorize_key(args.key)
        
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        if "success" in result:
            status_symbol = "🟢" if result["success"] else "🔴"
            msg = result.get("message") or result.get("error") or ""
            print(f"{status_symbol} {msg}")

if __name__ == "__main__":
    main()
