#!/usr/bin/env python3
# ==============================================================================
# WAHA WhatsApp Gateway Manager CLI (Migrated to Baileys Native)
# ==============================================================================
# Lokasi: /home/aseps/MCP/scripts/waha_manager.py
# Deskripsi: Alat bantu CLI untuk memeriksa status layanan Baileys Native.
# ==============================================================================

import sys
import os
import argparse
import asyncio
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

# Colors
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
     📩  WHATSAPP BOT MANAGER CLI (BAILEYS NATIVE)  📩
======================================================================{NC}
"""
    print(banner)

def get_service_status():
    """Mengecek apakah service whatsapp-bot-ai sedang aktif via systemctl."""
    try:
        res = subprocess.run(
            ["systemctl", "is-active", "whatsapp-bot-ai.service"],
            capture_output=True, text=True, check=False
        )
        return res.stdout.strip()
    except Exception:
        return "unknown"

async def show_status():
    """Menampilkan status layanan WhatsApp Bot (Baileys Native)."""
    print(f"{BOLD}🔍 Memeriksa Status WhatsApp Bot (Baileys Native)...{NC}\n")
    
    # 1. Cek Systemd Service
    service_status = get_service_status()
    print(f"{BOLD}1. Status Layanan Systemd (whatsapp-bot-ai.service):{NC}")
    if service_status == "active":
        print(f"   [Service] ➔ {GREEN}● ACTIVE (RUNNING){NC}")
    else:
        print(f"   [Service] ➔ {RED}● INACTIVE ({service_status.upper()}){NC}")
    
    if not HAS_INTEGRATIONS:
        print(f"\n{RED}❌ Error: Tidak dapat memuat modul integrasi mcp-unified.{NC}")
        return

    # 2. Cek Sesi Bot (Membaca log dari journalctl)
    print(f"\n{BOLD}2. Status Sesi Bot:{NC}")
    if service_status == "active":
        print(f"   [Sesi default]  ➔ {GREEN}● WORKING (Terkoneksi via systemd){NC}")
        print(f"   [Engine Type]  ➔ BAILEYS NATIVE")
        print(f"   [Admin UI]     ➔ http://127.0.0.1:3001/admin/ (Gunakan ADMIN_TOKEN)")
        try:
            res = subprocess.run(["journalctl", "-u", "whatsapp-bot-ai.service", "-n", "50", "--no-pager"], capture_output=True, text=True)
            if "terhubung ke WhatsApp!" in res.stdout:
                print(f"   [Koneksi WA]   ➔ {GREEN}Sudah Terhubung ke WhatsApp{NC}")
            elif "Unhandled promise rejection" in res.stdout:
                print(f"   [Koneksi WA]   ➔ {RED}Terjadi Error (cek log: journalctl -u whatsapp-bot-ai.service){NC}")
            else:
                print(f"   [Koneksi WA]   ➔ {YELLOW}Menunggu/Proses Koneksi{NC}")
        except Exception:
            pass
    else:
         print(f"   {RED}❌ Service tidak aktif. Jalankan 'sudo systemctl restart whatsapp-bot-ai.service' untuk memperbaiki.{NC}")

async def restart_session():
    """Melakukan restart service via systemctl."""
    print(f"{BOLD}🔄 Melakukan Restart pada Service WhatsApp Bot...{NC}\n")
    try:
        subprocess.run(["sudo", "systemctl", "restart", "whatsapp-bot-ai.service"], check=True)
        print(f"✅ {GREEN}Service berhasil direstart.{NC}")
        print("💡 Anda bisa mengecek status menggunakan perintah: python3 waha_manager.py status")
    except subprocess.CalledProcessError:
        print(f"{RED}❌ Gagal merestart service. Pastikan Anda memiliki hak akses sudo.{NC}")

async def request_pairing(phone_number: str):
    """Menampilkan instruksi pairing untuk Baileys."""
    print(f"{BOLD}🔑 Instruksi Pairing untuk Nomor: {phone_number}...{NC}\n")
    print(f"{YELLOW}⚠️ Pada implementasi Baileys Native saat ini, QR Code akan tercetak otomatis di log systemd jika bot belum login.{NC}")
    print("Cara menghubungkan:")
    print("1. Jalankan: journalctl -u whatsapp-bot-ai.service -f")
    print("2. Scan QR Code yang muncul di terminal menggunakan aplikasi WhatsApp Anda.")

async def download_qr():
    """Instruksi untuk QR Code Baileys."""
    print(f"{BOLD}📷 Instruksi QR Code WhatsApp...{NC}\n")
    print(f"{YELLOW}⚠️ QR API dinonaktifkan di Baileys Native.{NC}")
    print("QR Code akan tercetak secara ASCII di log systemd saat service dimulai pertama kali (jika belum tersambung).")
    print("Silakan cek menggunakan perintah: journalctl -u whatsapp-bot-ai.service -f")

async def send_test_message(phone: str, message: str):
    """Mengirim pesan uji coba."""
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
        res = await client.send_message(chat_id, message)
        print(f"\n✅ {GREEN}PESAN BERHASIL DIKIRIM KE WEBHOOK LOKAL!{NC}")
    except Exception as e:
        print(f"{RED}❌ Gagal mengirim pesan: {e}{NC}")

def main():
    print_banner()
    
    parser = argparse.ArgumentParser(description="WhatsApp Bot Manager CLI (Baileys Native)")
    subparsers = parser.add_subparsers(dest="command", help="Perintah yang tersedia")
    
    # Subcommand status
    subparsers.add_parser("status", help="Memeriksa status service dan sesi WhatsApp")
    
    # Subcommand restart
    subparsers.add_parser("restart", help="Melakukan restart pada service WhatsApp")
    
    # Subcommand pair
    parser_pair = subparsers.add_parser("pair", help="Instruksi Pairing Code")
    parser_pair.add_argument("phone", type=str, help="Nomor handphone target")
    
    # Subcommand qr
    subparsers.add_parser("qr", help="Instruksi QR Code aktif")
    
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

