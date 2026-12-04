---
name: ssh-connection-manager
description: Manage and troubleshoot SSH connections (standard port 22 and custom port 8022) for remote clients connecting via Tailscale.
disableModelInvocation: true
---

# SSH Connection Manager Skill

This skill outlines the standard operating procedures (SOP) for managing, monitoring, and troubleshooting secure remote SSH connections to the WSL server.

## 1. When to Use This Skill
Use this skill when:
- The user requests to start, stop, or check SSH connection services.
- A remote client laptop (e.g. `AsepEnvy`) cannot connect to the server.
- Managing authorized public keys for remote access.
- Port allocations or conflicts for SSH (port 22 and port 8022) are reported.

## 2. Using the MCP Tool
The `ssh_connection_manager` tool supports the following actions:
- `status`: Check if ports 22 and 8022 are active, check systemd services, and list active established connections.
- `activate-port-8022`: Sets up systemd socket configuration override to bind port 8022, enabling it for remote connection.
- `deactivate-port-8022`: Reverts to default system ports by removing socket overrides.
- `troubleshoot`: Performs syntax validation of `sshd_config`, checks permissions of `~/.ssh` directories, and parses systemd journal logs.
- `authorize-key`: Adds a public key string to `/home/aseps/.ssh/authorized_keys`.

## 3. Diagnostic & Troubleshooting Workflow

If a remote client cannot connect, follow these diagnostic steps sequentially:

### Step 1: Check VPN / Interface Connectivity
Verify that Tailscale VPN is active and listening on the server:
- Check that the server Tailscale IP (`100.78.237.113`) is active.
- Verify if the client laptop (`100.79.132.114`) is on the same Tailnet and can route packets.

### Step 2: Check SSH Port Status
Verify if SSH is active on the correct ports:
- Port 22 must be `🟢 LISTEN` for general system access.
- Port 8022 must be `🟢 LISTEN` if the client connects through the custom Antigravity port.
- If port 8022 is down, run the `activate-port-8022` action to restore binding.

### Step 3: Verify Folder & File Permissions
In SSH daemon architecture, secure key exchange will fail silently if files are too permissive:
- `~/.ssh/` must have permission `700` (`drwx------`) and be owned by user `aseps`.
- `~/.ssh/authorized_keys` must have permission `600` (`-rw-------`) and be owned by user `aseps`.
- Run the `troubleshoot` action to automatically verify these permissions and ownership.

### Step 4: Parse Authentication Logs
Inspect system logs to identify why a login failed:
- Scan `journalctl -u ssh -n 50 --no-pager` for messages like:
  - `Connection reset by authenticating user` (frequently a mismatch in key signature).
  - `Failed password` or `Permission denied (publickey)`.
  - `Authentication refused: bad ownership or modes for file` (indicates permissions issues).

## 4. Key Management Best Practices
- **Do not generate keys on behalf of the user** unless explicitly asked.
- **Never append arbitrary keys** without validating the format (ssh-rsa, ssh-ed25519, etc.).
- **Verify key existence** before appending to prevent duplicate entries in `authorized_keys`.
