#!/usr/bin/env python3
# ==============================================================================
# WAHA WhatsApp Gateway Manager CLI
# ==============================================================================
# Lokasi: /home/aseps/MCP/scripts/waha_manager.py
# Deskripsi: Alat bantu CLI mandiri untuk mengelola, menyelaraskan, dan mendiagnosis
#            status koneksi WhatsApp Gateway (WAHA) secara efisien tanpa token LLM.
# ==============================================================================

import sys
import os
import argparse
import asyncio
import json
import subprocess
from pathlib import Path

# Penyelarasan Path Proyek
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root / "core" / "mcp-unified"))

try:
    from core.secrets import load_runtime_secrets
    load_runtime_secrets()
    from integrations.whatsapp.client import get_whatsapp_client
    HAS_INTEGRATIONS = True
except ImportError:
    HAS_INTEGRATIONS = False

# Colors (disabled dynamically if stdout is not a TTY)
if sys.stdout.isatty():
    GREEN = "\033[0;32m"
    RED = "\033[0;31m"
    YELLOW = "\033[1;33m"
    CYAN = "\033[0;36m"
    NC = "\033[0m"
    BOLD = "\033[1m"
else:
    GREEN = ""
    RED = ""
    YELLOW = ""
    CYAN = ""
    NC = ""
    BOLD = ""

def print_banner():
    banner = f"""
{CYAN}======================================================================
     📩  WAHA WHATSAPP GATEWAY MANAGER CLI (MCP UNIFIED HUB)  📩
======================================================================{NC}
"""
    print(banner)

def get_docker_status():
***REMOVED***Mengecek apakah container waha sedang aktif via Docker CLI."""
    try:
        res = subprocess.run(
            ["docker", "inspect", "-f", "{{.State.Status}}", "waha"],
            capture_output=True, text=True, check=False
        )
        if res.returncode == 0:
            status = res.stdout.strip()
            return status
        return "not_found"
    except Exception:
        return "docker_inactive"

async def show_status():
***REMOVED***Menampilkan status container dan status sesi WAHA API."""
    print(f"{BOLD}🔍 Memeriksa Status WhatsApp Gateway...{NC}\n")
    
    # 1. Cek Docker
    docker_status = get_docker_status()
    print(f"{BOLD}1. Status Docker Container:{NC}")
    if docker_status == "running":
        print(f"   [Container] ➔ {GREEN}● ACTIVE (RUNNING){NC}")
    elif docker_status == "not_found":
        print(f"   [Container] ➔ {RED}● NOT FOUND (Container belum dibuat){NC}")
    else:
        print(f"   [Container] ➔ {RED}● INACTIVE ({docker_status.upper()}){NC}")
    
    if not HAS_INTEGRATIONS:
        print(f"\n{RED}❌ Error: Tidak dapat memuat modul integrasi mcp-unified.{NC}")
        return

    # 2. Cek Sesi WAHA API
    print(f"\n{BOLD}2. Status Sesi API WAHA:{NC}")
    try:
        client = get_whatsapp_client()
        session_info = await client.get_session("default")
        
        status = session_info.get("status", "UNKNOWN")
        me = session_info.get("me")
        engine_info = session_info.get("engine", {})
        engine_name = engine_info.get("engine", "WEBJS")
        engine_state = engine_info.get("state", "DISCONNECTED")
        
        # Format Status
        if status == "WORKING":
            status_color = GREEN
        elif status == "SCAN_QR_CODE":
            status_color = YELLOW
        else:
            status_color = RED
            
        print(f"   [Sesi default]  ➔ {status_color}● {status}{NC}")
        print(f"   [Engine Type]  ➔ {engine_name}")
        
        if me:
            print(f"   [Profil HP]    ➔ {GREEN}{me.get('id', 'N/A')}{NC} ({me.get('pushName', 'N/A')})")
        else:
            print(f"   [Profil HP]    ➔ {YELLOW}Belum tertaut (Belum Login){NC}")
            
    except Exception as e:
        print(f"   {RED}❌ Gagal terhubung ke API WAHA (Port 3000). Apakah container sedang restart?{NC}")
        print(f"   Detail error: {e}")

async def restart_session():
***REMOVED***Menghentikan sesi aktif dan memulainya kembali secara bersih."""
    print(f"{BOLD}🔄 Melakukan Fresh Restart pada Sesi WhatsApp...{NC}\n")
    if not HAS_INTEGRATIONS:
        print(f"{RED}❌ Modul integrasi mcp-unified tidak ditemukan.{NC}")
        return
        
    client = get_whatsapp_client()
    try:
        print("🛑 Menghentikan sesi aktif (default)...")
        await client.stop_session("default")
    except Exception:
        # Ignore empty responses
        pass
        
    print("⏳ Menunggu 5 detik agar port dibersihkan...")
    await asyncio.sleep(5)
    
    try:
        print("🚀 Memulai kembali sesi (default)...")
        res = await client.start_session("default")
        print(f"   Sesi berhasil diinisialisasi: {GREEN}{res.get('status', 'STARTING')}{NC}")
        print("💡 Browser Chromium sedang memuat halaman WhatsApp Web. Silakan tunggu 10-20 detik sebelum meminta Pairing Code/QR.")
    except Exception as e:
        print(f"{RED}❌ Gagal menyalakan sesi: {e}{NC}")

async def request_pairing(phone_number: str):
***REMOVED***Meminta Pairing Code untuk nomor tertentu."""
    print(f"{BOLD}🔑 Meminta Pairing Code untuk Nomor: {phone_number}...{NC}\n")
    if not HAS_INTEGRATIONS:
        print(f"{RED}❌ Modul integrasi mcp-unified tidak ditemukan.{NC}")
        return
        
    client = get_whatsapp_client()
    
    # Clean phone number
    clean_number = "".join(filter(str.isdigit, phone_number))
    if not clean_number.startswith("62") and clean_number.startswith("0"):
        clean_number = "62" + clean_number[1:]
        
    try:
        print("📡 Menghubungi API WAHA...")
        res = await client.request_pairing_code(clean_number, "default")
        code = res.get("code")
        if code:
            print(f"\n🎉 {GREEN}KODE PENYANDINGAN BERHASIL DIDAPATKAN!{NC}")
            print(f"==========================================")
            print(f"          KODE ANDA:  {BOLD}{CYAN}{code}{NC}")
            print(f"==========================================")
            print("\n📋 Cara Memasukkan di HP:")
            print("1. Buka WhatsApp HP ➔ Perangkat Tertaut ➔ Tautkan Perangkat.")
            print("2. Pilih 'Tautkan dengan nomor telepon saja' di bagian bawah.")
            print(f"3. Masukkan kode: {BOLD}{code}{NC}")
        else:
            print(f"{RED}⚠️ Gagal mendapatkan kode dari API. Status Sesi saat ini mungkin bukan SCAN_QR_CODE.{NC}")
    except Exception as e:
        print(f"{RED}❌ Terjadi kesalahan saat meminta Pairing Code: {e}{NC}")
        print("💡 Tip: Pastikan sesi sedang dalam status SCAN_QR_CODE. Jalankan 'python3 waha_manager.py status'")

async def download_qr():
***REMOVED***Mengunduh gambar QR Code aktif."""
    print(f"{BOLD}📷 Mengunduh QR Code WhatsApp...{NC}\n")
    if not HAS_INTEGRATIONS:
        print(f"{RED}❌ Modul integrasi mcp-unified tidak ditemukan.{NC}")
        return
        
    client = get_whatsapp_client()
    try:
        qr_info = await client.get_qr_code("default")
        if qr_info.get("format") == "image" and "raw_base64" in qr_info:
            import base64
            qr_bytes = base64.b64decode(qr_info["raw_base64"])
            
            output_path = project_root / "storage" / "waha_qr.png"
            # Pastikan direktori storage ada
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_path, "wb") as f:
                f.write(qr_bytes)
            print(f"✅ {GREEN}QR Code Aktif berhasil disimpan!{NC}")
            print(f"   Lokasi File: {BOLD}{output_path}{NC}")
            print("💡 Tip: Buka file gambar tersebut di viewer Anda, lalu scan menggunakan kamera WhatsApp HP Anda.")
        else:
            print(f"{YELLOW}⚠️ API tidak mengembalikan gambar QR Code. Sesi mungkin sudah terhubung (WORKING).{NC}")
    except Exception as e:
        print(f"{RED}❌ Terjadi kesalahan saat mengunduh QR Code: {e}{NC}")

async def send_test_message(phone: str, message: str):
***REMOVED***Mengirim pesan uji coba."""
    print(f"{BOLD}📨 Mengirim Pesan Uji Coba...{NC}")
    if not HAS_INTEGRATIONS:
        print(f"{RED}❌ Modul integrasi mcp-unified tidak ditemukan.{NC}")
        return
        
    client = get_whatsapp_client()
    
    # Format target phone
    clean_number = "".join(filter(str.isdigit, phone))
    if not clean_number.startswith("62") and clean_number.startswith("0"):
        clean_number = "62" + clean_number[1:]
    chat_id = f"{clean_number}@c.us"
    
    try:
        print(f"👉 Pengirim ke: {chat_id}")
        print(f"💬 Isi Pesan: \"{message}\"")
        res = await client.send_message(chat_id, message, "default")
        print(f"\n✅ {GREEN}PESAN BERHASIL DIKIRIM!{NC}")
        print(f"   Message ID: {res.get('id', {}).get('id', 'N/A')}")
    except Exception as e:
        print(f"{RED}❌ Gagal mengirim pesan: {e}{NC}")

def main():
    print_banner()
    
    parser = argparse.ArgumentParser(description="WAHA WhatsApp Gateway Manager CLI")
    subparsers = parser.add_subparsers(dest="command", help="Perintah yang tersedia")
    
    # Subcommand status
    subparsers.add_parser("status", help="Memeriksa status container dan sesi WhatsApp")
    
    # Subcommand restart
    subparsers.add_parser("restart", help="Melakukan restart bersih pada sesi browser WhatsApp")
    
    # Subcommand pair
    parser_pair = subparsers.add_parser("pair", help="Meminta Pairing Code untuk nomor handphone Anda")
    parser_pair.add_argument("phone", type=str, help="Nomor handphone target (contoh: 085717223889 atau 6285717223889)")
    
    # Subcommand qr
    subparsers.add_parser("qr", help="Mengunduh QR Code aktif sebagai file waha_qr.png")
    
    # Subcommand send
    parser_send = subparsers.add_parser("send", help="Mengirim pesan tes WhatsApp ke nomor tertentu")
    parser_send.add_argument("phone", type=str, help="Nomor HP penerima")
    parser_send.add_argument("message", type=str, help="Isi pesan text")
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(0)
        
    if args.command == "status":
        asyncio.run(show_status())
    elif args.command == "restart":
        asyncio.run(restart_session())
    elif args.command == "pair":
        asyncio.run(request_pairing(args.phone))
    elif args.command == "qr":
        asyncio.run(download_qr())
    elif args.command == "send":
        asyncio.run(send_test_message(args.phone, args.message))
        
    print(f"\n{CYAN}======================================================================{NC}")

if __name__ == "__main__":
    main()
