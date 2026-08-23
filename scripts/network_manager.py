#!/usr/bin/env python3
"""
Network Manager Utility — WSL + MCP Unified Networking Auditor
Mengaudit status Tailscale, Cloudflare Tunnel, dan akses SSH (Port 8022/22).
"""

import os
import sys
import socket
import struct
import json
import re

# SIOCGIFADDR struct constant for IP extraction on Linux
SIOCGIFADDR = 0x8915

def get_ip_address(ifname):
    """Mendapatkan alamat IP dari interface Linux secara native tanpa subprocess."""
    import fcntl
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Pack interface name into standard struct format
        packed_ifname = struct.pack('256s', bytes(ifname[:15], 'utf-8'))
        info = fcntl.ioctl(s.fileno(), SIOCGIFADDR, packed_ifname)
        return socket.inet_ntoa(info[20:24])
    except IOError:
        return None

def is_process_running(process_name):
    """Mengecek apakah proses dengan nama tertentu sedang berjalan via /proc."""
    try:
        pids = [d for d in os.listdir('/proc') if d.isdigit()]
        for pid in pids:
            try:
                with open(os.path.join('/proc', pid, 'cmdline'), 'rb') as f:
                    cmdline = f.read().decode('utf-8', errors='ignore').replace('\x00', ' ')
                    if process_name in cmdline:
                        return True
            except IOError:
                continue
    except Exception:
        pass
    return False

def get_active_tunnels():
    """Mendapatkan informasi detail proses Cloudflare Tunnel."""
    tunnels = []
    try:
        pids = [d for d in os.listdir('/proc') if d.isdigit()]
        for pid in pids:
            try:
                with open(os.path.join('/proc', pid, 'cmdline'), 'rb') as f:
                    cmdline = f.read().decode('utf-8', errors='ignore').replace('\x00', ' ').strip()
                    if 'cloudflared' in cmdline and 'tunnel' in cmdline:
                        # Cari uuid tunnel (biasanya 36 karakter hexadecimal dengan tanda hubung)
                        uuid_match = re.search(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', cmdline)
                        tunnel_id = uuid_match.group(0) if uuid_match else "unknown"
                        tunnels.append({
                            "pid": int(pid),
                            "tunnel_id": tunnel_id,
                            "cmd": cmdline
                        })
            except IOError:
                continue
    except Exception:
        pass
    return tunnels

def is_port_listening(port):
    """Memeriksa apakah port TCP sedang mendengarkan (LISTEN) via /proc/net/tcp."""
    hex_port = f"{port:04X}"
    for tcp_file in ['/proc/net/tcp', '/proc/net/tcp6']:
        if not os.path.exists(tcp_file):
            continue
        try:
            with open(tcp_file, 'r') as f:
                f.readline()  # Skip header
                for line in f:
                    parts = line.strip().split()
                    if len(parts) < 4:
                        continue
                    local_address = parts[1]
                    state = parts[3]
                    local_port = local_address.split(':')[-1]
                    if local_port == hex_port and state == '0A':  # 0A = LISTEN
                        return True
        except Exception:
            pass
    return False

def get_network_interfaces():
    """Mengambil semua antarmuka jaringan yang aktif dan alamat IP-nya."""
    interfaces = {}
    try:
        with open('/proc/net/dev', 'r') as f:
            f.readline()  # Skip headers
            f.readline()
            for line in f:
                ifname = line.split(':')[0].strip()
                if ifname == 'lo':
                    continue
                ip = get_ip_address(ifname)
                if ip:
                    interfaces[ifname] = ip
    except Exception:
        pass
    return interfaces

def get_status():
    """Mengembalikan status terstruktur untuk VPN, Cloudflare Tunnel, dan SSH."""
    interfaces = get_network_interfaces()
    
    # 1. Tailscale Status
    tailscale_ip = interfaces.get('tailscale0')
    tailscale_active = is_process_running('tailscaled') or tailscale_ip is not None
    
    # 2. Cloudflare Tunnel Status
    cloudflare_tunnels = get_active_tunnels()
    cloudflare_active = len(cloudflare_tunnels) > 0
    
    # 3. SSH Service Status
    ssh_8022_active = is_port_listening(8022)
    ssh_22_active = is_port_listening(22)
    
    status_data = {
        "tailscale": {
            "active": tailscale_active,
            "ip": tailscale_ip if tailscale_ip else "N/A",
            "interface": "tailscale0" if tailscale_ip else "none"
        },
        "cloudflare_tunnel": {
            "active": cloudflare_active,
            "tunnels_count": len(cloudflare_tunnels),
            "tunnels": cloudflare_tunnels
        },
        "ssh_services": {
            "port_8022_antigravity": {
                "active": ssh_8022_active,
                "description": "Remote SSH access via Antigravity"
            },
            "port_22_system": {
                "active": ssh_22_active,
                "description": "System default Secure Shell service"
            }
        },
        "active_interfaces": interfaces
    }
    return status_data

def print_readable_status(status):
    """Mencetak status dalam format ramah manusia."""
    print("=" * 60)
    print("      🌐  WSL + MCP UNIFIED HUB NETWORK STATUS REPORT  🌐      ")
    print("=" * 60)
    
    # Tailscale
    ts = status["tailscale"]
    ts_status = "🟢 ACTIVE" if ts["active"] else "🔴 INACTIVE"
    print(f"\n[+] VPN - Tailscale: {ts_status}")
    print(f"    - IP Address : {ts['ip']}")
    print(f"    - Interface  : {ts['interface']}")
    
    # Cloudflare Tunnel
    cf = status["cloudflare_tunnel"]
    cf_status = "🟢 ACTIVE" if cf["active"] else "🔴 INACTIVE"
    print(f"\n[+] Tunneling - Cloudflare Tunnel: {cf_status}")
    print(f"    - Running Tunnels: {cf['tunnels_count']}")
    for i, t in enumerate(cf["tunnels"]):
        cmd_short = t['cmd'][:40] + "..." if len(t['cmd']) > 40 else t['cmd']
        print(f"      {i+1}. PID: {t['pid']} | Tunnel ID: {t['tunnel_id']}")
        print(f"         Command: {cmd_short}")
        
    # SSH Services
    ssh = status["ssh_services"]
    ssh_8022 = "🟢 LISTEN" if ssh["port_8022_antigravity"]["active"] else "🔴 DOWN"
    ssh_22 = "🟢 LISTEN" if ssh["port_22_system"]["active"] else "🔴 DOWN"
    print(f"\n[+] SSH Services:")
    print(f"    - Port 8022 (Antigravity SSH) : {ssh_8022}")
    print(f"    - Port 22 (System SSH)        : {ssh_22}")
    
    # Interfaces
    print("\n[+] Active Network Interfaces:")
    for ifname, ip in status["active_interfaces"].items():
        print(f"    - {ifname:<12} : {ip}")
    print("=" * 60)

def main():
    status = get_status()
    if len(sys.argv) > 1 and sys.argv[1] == "json":
        print(json.dumps(status, indent=2))
    else:
        print_readable_status(status)

if __name__ == "__main__":
    main()
