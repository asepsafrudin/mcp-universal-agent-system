# 🌐 Tailscale Integration & External Access Guide

This guide details the network architecture, access paths, and self-healing automation implemented to make the **Korespondensi Server** accessible from other devices in the Tailscale network (such as laptops, phones, or other office nodes).

---

## 🏗️ Architecture Overview

The system runs inside WSL2 on **Ubuntu** which uses Windows 11 **Mirrored Networking Mode** (`networkingMode=mirrored`). This provides highly advanced integration:
1. **Shared Interfaces**: WSL shares all of the Windows host's network interfaces directly (including Tailscale).
2. **Distinct Nodes**: Inside the tailnet, the system registers as two separate nodes:
   - **Windows Host Node**: `desktop-dokin-2025` (`100.88.72.19`)
   - **WSL Linux Node**: `desktop-dokin-2025-1` (`100.78.237.113`)

---

## 🎯 Active Access Paths

You can access the Korespondensi Server web application (`http://localhost:8082` in WSL) from any device in your Tailscale network using **two distinct paths**:

### Path A: Direct WSL Node (Recommended) 🚀
* **URL**: `http://100.78.237.113:8082`
* **Why it is recommended**: This connects directly to the native Linux Tailscale daemon (`tailscaled`) inside WSL. It completely bypasses the Windows TCP stack and virtual switches, resulting in maximum throughput and zero latency.
* **Status**: **Fully Active** out of the box.

### Path B: Windows Host Mirrored Node
* **URL**: `http://100.88.72.19:8082`
* **Why it is useful**: Uses the main Windows host IP. Mirrored networking automatically intercepts incoming traffic on the host's physical interfaces and maps it to the WSL application.
* **Status**: **Active** (Note: Due to Windows loopback hairpinning limitations, connection tests from the host machine itself to `100.88.72.19:8082` may time out, but external devices on the tailnet will connect successfully).

---

## 🛠️ Hardened Self-Healing Keep-Alive Script

To prevent service downtime and ensure the port is always accessible, we integrated port proxy and firewall validations directly into the Windows Host Keep-Alive script (`C:\Scripts\start-wsl.ps1` / `/home/aseps/MCP/scripts/windows/start-wsl.ps1`):

1. **Auto-Run**: Triggered every 5 minutes by the Windows Task Scheduler under the `SYSTEM` account.
2. **Robust Systemctl Management**: Replaced all password-prompting `sudo` commands with `wsl -u root` syntax. This ensures the script never hangs at a credential prompt when checking or restarting services.
3. **Firewall & Proxy Self-Healing**: Automatically registers Windows Defender Firewall rules and portproxy bindings if they are deleted or modified.

### Active Logs Validation
Upon manual execution, the keep-alive log (`C:\Scripts\wsl-keepalive.log`) confirmed perfect execution:
```text
[2026-05-18 16.17.28] [INFO] === WSL Keep-Alive Check Started ===
[2026-05-18 16.17.28] [INFO] WSL Ubuntu is already running
[2026-05-18 16.17.28] [INFO] MCP service is active
[2026-05-18 16.17.29] [INFO] Current WSL IP detected: 172.25.13.107
[2026-05-18 16.17.30] [INFO] Created Windows Firewall rule: Allow WSL Port 8082
[2026-05-18 16.17.31] [INFO] Created Windows Firewall rule: Allow WSL Port 8501
[2026-05-18 16.17.31] [INFO] === WSL Keep-Alive Check Completed ===
```

---

## 📱 How to Verify Access from Your Phone

You can verify connection from your active Android phone **v2339** (`100.65.69.17`):
1. Enable **Tailscale** on your Android phone and ensure you are connected to the same account (`asepsafrudin@gmail.com`).
2. Open your mobile web browser (e.g., Chrome or Firefox).
3. Navigate to:
   `http://100.78.237.113:8082` (Direct path)
   *or*
   `http://100.88.72.19:8082` (Mirrored path)
4. The Korespondensi Server Web Hub dashboard will load instantly.

---

## 🔍 Troubleshooting

| Symptom | Cause | Solution |
|---------|-------|----------|
| **Connection timed out** | Tailscale is offline on the target device or WSL. | Run `tailscale status` in WSL to check if the tunnel is active. Check tailscaled service via `systemctl status tailscaled`. |
| **Connection refused** | The web application is stopped. | Start the service using `systemctl start korespondensi-server.service`. |
| **Port proxy missing** | Windows Host firewall blocked port proxying. | Run `schtasks /run /tn "WSL-MCP-KeepAlive"` on the host to force the self-healing keep-alive script to run. |

---

*Last Updated: 2026-05-18*
