#!/usr/bin/env python3
"""
Port Registry Audit — Protokol Alokasi Port
Memastikan kepatuhan alokasi port jaringan lokal.
"""

import os
import re
import sys
import json
import pwd
import socket
import struct
from pathlib import Path

# Dynamic Path Resolution
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = Path(os.path.dirname(SCRIPT_DIR))
PORT_REGISTRY_PATH = ROOT / "config" / "port-registry.json"

TCP_STATES = {
    "01": "ESTABLISHED",
    "02": "SYN_SENT",
    "03": "SYN_RECV",
    "04": "FIN_WAIT1",
    "05": "FIN_WAIT2",
    "06": "TIME_WAIT",
    "07": "CLOSE",
    "08": "CLOSE_WAIT",
    "09": "LAST_ACK",
    "0A": "LISTEN",
    "0B": "CLOSING"
}

# Port milik editor/IDE (VS Code Server remote, Cursor, dsb.) bersifat ephemeral:
# nomornya ditentukan OS/sesi dan berganti tiap koneksi, sehingga tidak bisa
# "dialokasikan" di port registry. Diabaikan dari temuan, tetap dilaporkan.
EPHEMERAL_EDITOR_COMM_PREFIXES = ("vscode-server", "code-server", "cursor-server")
EPHEMERAL_EDITOR_CMD_MARKERS = (
    ".vscode-server/", ".vscode-server\\",
    ".cursor-server/", ".cursor-server\\",
)


def is_ephemeral_editor_port(active):
    """True bila port aktif milik sesi editor/IDE, bukan layanan yang bisa didaftarkan."""
    comm = str(active.get("comm") or "").strip()
    cmd = str(active.get("cmd") or "").strip()
    if comm.startswith(EPHEMERAL_EDITOR_COMM_PREFIXES):
        return True
    return any(marker in cmd for marker in EPHEMERAL_EDITOR_CMD_MARKERS)


def parse_ip(hex_addr):
    if len(hex_addr) == 8:
        b = bytes.fromhex(hex_addr)
        return f"{b[3]}.{b[2]}.{b[1]}.{b[0]}"
    else:
        b = bytes.fromhex(hex_addr)
        parts = struct.unpack("<IIII", b)
        b_big = struct.pack(">IIII", *parts)
        return socket.inet_ntop(socket.AF_INET6, b_big)

def get_username(uid):
    try:
        return pwd.getpwuid(uid).pw_name
    except Exception:
        return str(uid)

def parse_proc_net(path, proto):
    res = []
    if not os.path.exists(path):
        return res
    try:
        with open(path) as f:
            f.readline()
            for line in f:
                p = line.strip().split()
                if len(p) < 10:
                    continue
                ip_hex, port_hex = p[1].split(":")
                port = int(port_hex, 16)
                ip = parse_ip(ip_hex)
                state = TCP_STATES.get(p[3], p[3])
                uid = int(p[7])
                inode = p[9]
                
                # We only audit listening ports
                if proto.startswith("tcp") and state != "LISTEN":
                    continue
                res.append({
                    "proto": proto,
                    "ip": ip,
                    "port": port,
                    "uid": uid,
                    "user": get_username(uid),
                    "inode": inode
                })
    except Exception:
        pass
    return res

def get_proc_map():
    proc_map = {}
    my_uid = os.getuid()
    try:
        pids = [d for d in os.listdir("/proc") if d.isdigit()]
    except Exception:
        return proc_map
        
    for pid in pids:
        # Check owner to avoid blocking/perm issues
        try:
            st = os.stat(f"/proc/{pid}")
            if st.st_uid != my_uid:
                continue
        except Exception:
            continue
            
        # Check state to avoid hanging on D-state processes
        try:
            with open(f"/proc/{pid}/stat", "r") as f:
                stat_content = f.read()
            last_paren = stat_content.rfind(')')
            if last_paren == -1:
                continue
            state = stat_content[last_paren + 2]
            if state not in ('R', 'S'):
                continue
        except Exception:
            continue
            
        try:
            with open(f"/proc/{pid}/comm", "r") as f:
                comm = f.read().strip()
            with open(f"/proc/{pid}/cmdline", "r") as f:
                cmd = f.read().replace("\x00", " ").strip()
            
            fd_dir = f"/proc/{pid}/fd"
            for fd in os.listdir(fd_dir):
                try:
                    link = os.readlink(f"{fd_dir}/{fd}")
                    m = re.match(r"socket:\[(\d+)\]", link)
                    if m:
                        inode = m.group(1)
                        proc_map[inode] = {
                            "pid": pid,
                            "comm": comm,
                            "cmd": cmd
                        }
                except Exception:
                    continue
        except Exception:
            continue
    return proc_map

def load_port_registry():
    if not PORT_REGISTRY_PATH.exists():
        return {}
    try:
        with open(PORT_REGISTRY_PATH, 'r') as f:
            data = json.load(f)
        return {item["port"]: item for item in data.get("allocations", [])}
    except Exception as e:
        print(f"ERROR: Gagal membaca port registry JSON: {e}")
        return {}

def main():
    print("=" * 70)
    print("Port Registry Audit — Network Allocation Compliance")
    print("=" * 70)
    
    # 1. Load registry
    registry = load_port_registry()
    if not registry:
        print("PERINGATAN: Registry kosong atau gagal di-load!")
        sys.exit(1)
        
    # 2. Scan active ports
    active_sockets = []
    active_sockets.extend(parse_proc_net("/proc/net/tcp", "tcp4"))
    active_sockets.extend(parse_proc_net("/proc/net/tcp6", "tcp6"))
    
    proc_map = get_proc_map()
    
    # Unique active ports (we list by port number)
    active_ports = {}
    for s in active_sockets:
        port = s["port"]
        if port not in active_ports:
            proc = proc_map.get(s["inode"], {})
            active_ports[port] = {
                "proto": s["proto"],
                "ip": s["ip"],
                "user": s["user"],
                "pid": proc.get("pid", "-"),
                "comm": proc.get("comm", "-"),
                "cmd": proc.get("cmd", "-")
            }
            
    # 3. Categorize
    registered_and_active = []
    unregistered_active = []
    stale_registrations = []
    
    for port, reg in registry.items():
        if port in active_ports:
            registered_and_active.append((port, reg, active_ports[port]))
        else:
            stale_registrations.append((port, reg))
            
    ignored_ephemeral = []
    for port, act in active_ports.items():
        # Exclude dynamic/ephemeral range (44000-47000) from being flagged as
        # unregistered — port OS-assigned (VS Code server dkk) berganti tiap sesi
        if port >= 44000 and port <= 47000:
            continue
        # Exclude port sesi editor/IDE: kadang keluar dari rentang 44000-47000
        # (mis. vscode-server 50238) dan tetap tidak layak didaftarkan.
        if is_ephemeral_editor_port(act):
            ignored_ephemeral.append((port, act))
            continue
        # Exclude loopback temporary connections if not registered
        if port not in registry:
            unregistered_active.append((port, act))
            
    # 4. Report
    print(f"\n[+] PORT TERDAFTAR & AKTIF ({len(registered_and_active)}):")
    print(f"  %-6s %-15s %-8s %-15s %s" % ("PORT", "LAYANAN", "PID", "PROSES", "DESCRIPTION"))
    print("  " + "-" * 78)
    for port, reg, act in sorted(registered_and_active, key=lambda x: x[0]):
        print(f"  %-6d %-15s %-8s %-15s %s" % (
            port, 
            reg.get("service", "-"), 
            act.get("pid", "-"), 
            act.get("comm", "-"),
            reg.get("description", "-")
        ))
        
    if unregistered_active:
        print(f"\n[!] PORT AKTIF TAPI TIDAK TERDAFTAR ({len(unregistered_active)}):")
        print("    (Tindakan: Silakan daftarkan di config/port-registry.json atau hentikan jika tidak terpakai)")
        print(f"  %-6s %-12s %-8s %-15s %s" % ("PORT", "USER", "PID", "PROSES", "COMMAND"))
        print("  " + "-" * 78)
        for port, act in sorted(unregistered_active, key=lambda x: x[0]):
            cmd = act.get("cmd", "-")
            if len(cmd) > 30: cmd = cmd[:27] + "..."
            print(f"  %-6d %-12s %-8s %-15s %s" % (
                port, 
                act.get("user", "-"), 
                act.get("pid", "-"), 
                act.get("comm", "-"), 
                cmd
            ))
    else:
        print("\n[✓] Tidak ada port aktif yang tidak terdaftar (100% patuh).")

    if ignored_ephemeral:
        print(f"\n[i] PORT EPHEMERAL EDITOR DIABAIKAN ({len(ignored_ephemeral)}) — "
              "port sesi editor/IDE, berganti tiap sesi dan tidak dialokasikan:")
        for port, act in sorted(ignored_ephemeral):
            cmd = str(act.get("cmd", ""))[:58]
            print(f"  {port:<6d} {str(act.get('comm', '-')):<15} {cmd}")
        
    if stale_registrations:
        print(f"\n[-] PORT TERDAFTAR TAPI TIDAK AKTIF ({len(stale_registrations)}):")
        print(f"  %-6s %-15s %-12s %s" % ("PORT", "LAYANAN", "OWNER", "PATH"))
        print("  " + "-" * 78)
        for port, reg in sorted(stale_registrations, key=lambda x: x[0]):
            print(f"  %-6d %-15s %-12s %s" % (
                port, 
                reg.get("service", "-"), 
                reg.get("owner", "-"), 
                reg.get("path", "-")
            ))
            
    # 5. Suggestions for next ports
    # Find next available port in 8000-8999
    suggested_ports = []
    for p in range(8000, 9000):
        if p not in registry and p not in active_ports:
            suggested_ports.append(p)
            if len(suggested_ports) >= 5:
                break
    print(f"\n[i] Port Kosong yang Tersedia untuk Alokasi Baru: {suggested_ports}")
    print("=" * 70)
    
    # Return exit code based on compliance (warning on unregistered)
    if unregistered_active:
        sys.exit(1)
    sys.exit(0)

if __name__ == "__main__":
    main()
