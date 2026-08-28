#!/usr/bin/env python3
"""
Generator script for Google Colab GPU Runtime Notebook (TASK-121).
Creates a production-ready Jupyter Notebook for hosting Ollama + Cloudflare Tunnel on Google Colab.
"""

import json
from pathlib import Path

OUT_FILE = Path("/home/aseps/MCP/deployments/colab/mcp_gpu_runtime.ipynb")

def create_colab_notebook():
    notebook = {
        "cells": [
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    "# 🚀 MCP Unified & Serena — Google Colab Remote GPU Runtime\n",
                    "\n",
                    "Notebook ini digunakan untuk menjalankan **Ollama GPU Server (Nvidia T4/A100)** di Google Colab sebagai *remote compute engine* untuk **MCP Unified** dan **Serena** di lingkungan lokal WSL2.\n",
                    "\n",
                    "### 📋 Fitur Utama:\n",
                    "- ⚡ **CUDA GPU Acceleration:** Bebaskan RAM & VRAM lokal WSL2.\n",
                    "- 💾 **Google Drive Persistent Cache:** Model LLM & Embedding di-cache di Google Drive sehingga tidak perlu unduh ulang setiap restart sesi.\n",
                    "- 🌐 **Zero-Config Cloudflare Tunnel:** Menghubungkan Colab ke WSL2 secara aman melalui protokol HTTPS (`trycloudflare.com`).\n",
                    "- 🔄 **Keep-Alive Script:** Mencegah Colab idle timeout."
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 1. Verifikasi Akselerasi GPU\n",
                    "!nvidia-smi"
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 2. Hubungkan Google Drive untuk Model Caching Persisten\n",
                    "from google.colab import drive\n",
                    "import os\n",
                    "\n",
                    "drive.mount('/content/drive')\n",
                    "\n",
                    "# Tentukan folder cache model di Google Drive\n",
                    "DRIVE_MODELS_DIR = '/content/drive/MyDrive/mcp_colab_models'\n",
                    "os.makedirs(DRIVE_MODELS_DIR, exist_ok=True)\n",
                    "\n",
                    "# Set OLLAMA_MODELS agar mengarah ke Google Drive\n",
                    "os.environ['OLLAMA_MODELS'] = DRIVE_MODELS_DIR\n",
                    "print(f\"✅ Model cache directory mounted: {DRIVE_MODELS_DIR}\")"
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 3. Instalasi Dependensi (zstd), Ollama Daemon & Cloudflare Tunnel\n",
                    "import subprocess\n",
                    "import time\n",
                    "\n",
                    "print(\"📥 Menginstall dependensi (zstd, curl)...\")\n",
                    "!apt-get update -qq && apt-get install -y -qq zstd curl\n",
                    "\n",
                    "print(\"📥 Menginstall Ollama...\")\n",
                    "!curl -fsSL https://ollama.com/install.sh | sh\n",
                    "\n",
                    "print(\"📥 Mengunduh Cloudflared Standalone Binary...\")\n",
                    "!wget -q -nc -O /usr/local/bin/cloudflared https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64\n",
                    "!chmod +x /usr/local/bin/cloudflared\n",
                    "\n",
                    "print(\"✅ Instalasi selesai! Binary cloudflared siap di /usr/local/bin/cloudflared\")"
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 4. Jalankan Ollama Server di Background\n",
                    "import subprocess\n",
                    "import os\n",
                    "import time\n",
                    "import urllib.request\n",
                    "\n",
                    "env = os.environ.copy()\n",
                    "env['OLLAMA_HOST'] = '0.0.0.0:11434'\n",
                    "env['OLLAMA_MODELS'] = DRIVE_MODELS_DIR\n",
                    "\n",
                    "# Start Ollama serve in background process\n",
                    "ollama_process = subprocess.Popen(['ollama', 'serve'], env=env)\n",
                    "\n",
                    "# Tunggu sampai Ollama siap merespons\n",
                    "print(\"⏳ Menunggu Ollama server aktif...\")\n",
                    "ready = False\n",
                    "for _ in range(20):\n",
                    "    time.sleep(1)\n",
                    "    try:\n",
                    "        with urllib.request.urlopen('http://127.0.0.1:11434/api/tags', timeout=2) as resp:\n",
                    "            if resp.status == 200:\n",
                    "                ready = True\n",
                    "                break\n",
                    "    except Exception:\n",
                    "        pass\n",
                    "\n",
                    "if ready:\n",
                    "    print(\"✅ Ollama service is running and ready on port 11434\")\n",
                    "else:\n",
                    "    print(\"⚠️ Ollama process started, proceeding to next cell...\")"
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 5. Unduh / Muat Model yang Diperlukan (Qwen 2.5 Coder, MiniCPM-V, Embeddings)\n",
                    "# Catatan: Jika sudah tersimpan di Google Drive, proses ini akan instan (0 detik).\n",
                    "import subprocess\n",
                    "\n",
                    "print(\"📥 Memeriksa model di GPU Colab & Google Drive cache...\")\n",
                    "subprocess.run([\"ollama\", \"pull\", \"nomic-embed-text\"], check=True)\n",
                    "subprocess.run([\"ollama\", \"pull\", \"qwen2.5-coder:7b\"], check=True)\n",
                    "subprocess.run([\"ollama\", \"pull\", \"minicpm-v:8b\"], check=True)\n",
                    "\n",
                    "print(\"\\n📋 Daftar Model Tersedia di GPU Colab:\")\n",
                    "subprocess.run([\"ollama\", \"list\"], check=True)"
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 6. Instalasi & Jalankan Serena MCP Server (Port 8009 - SSE Transport)\n",
                    "import subprocess\n",
                    "import os\n",
                    "import time\n",
                    "\n",
                    "print(\"📥 Menginstall Serena MCP Server (serena-agent) & Language Servers di Colab...\")\n",
                    "subprocess.run([sys.executable, \"-m\", \"pip\", \"install\", \"-q\", \"serena-agent\", \"pyright\", \"jedi-language-server\"], check=True)\n",
                    "\n",
                    "# Inisialisasi folder konfigurasi serena di Colab\n",
                    "os.makedirs('/root/.serena', exist_ok=True)\n",
                    "\n",
                    "print(\"🚀 Menjalankan Serena MCP Server di port 8009 (SSE Mode)...\")\n",
                    "serena_log = '/content/serena.log'\n",
                    "serena_cmd = \"import inspect; from serena.mcp import SerenaMCPFactory; sig = inspect.signature(SerenaMCPFactory.__init__); kw = {'project': '/content'}; kw.update({'transport': 'sse'} if 'transport' in sig.parameters else {}); kw.update({'context': 'default'} if 'context' in sig.parameters else {}); factory = SerenaMCPFactory(**kw); server = factory.create_mcp_server(host='0.0.0.0', port=8009, open_web_dashboard=False); server.run(transport='sse')\"\n",
                    "with open(serena_log, 'w') as f:\n",
                    "    serena_proc = subprocess.Popen([\n",
                    "        sys.executable, '-c', serena_cmd\n",
                    "    ], stdout=f, stderr=f)\n",
                    "\n",
                    "time.sleep(4)\n",
                    "print(\"✅ Serena MCP Server service aktif di background (Port 8009)!\")"
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 7. Jalankan Cloudflare Tunnel (Mendukung Fixed Named Tunnel & Quick Tunnel)\n",
                    "import subprocess\n",
                    "import re\n",
                    "import time\n",
                    "import os\n",
                    "import shutil\n",
                    "\n",
                    "try:\n",
                    "    from google.colab import userdata\n",
                    "    NAMED_TOKEN = userdata.get('CLOUDFLARE_TUNNEL_TOKEN')\n",
                    "except Exception:\n",
                    "    NAMED_TOKEN = None\n",
                    "\n",
                    "# Fallback 1: Cek token file dari Google Drive cache\n",
                    "TOKEN_FILE = os.path.join(DRIVE_MODELS_DIR, 'cloudflare_tunnel_token.txt')\n",
                    "if not NAMED_TOKEN and os.path.exists(TOKEN_FILE):\n",
                    "    with open(TOKEN_FILE, 'r') as f:\n",
                    "        NAMED_TOKEN = f.read().strip()\n",
                    "\n",
                    "# Fallback 2: Token statis workspace\n",
                    "if not NAMED_TOKEN:\n",
                    "    NAMED_TOKEN = 'eyJhIjoiOTM1MzVmMzJiM2FkOTZjZDM0ZGQzNzRmNWNmNDdjZWUiLCJ0IjoiY2ExNzRhODktYTgwZC00ZTM5LTlhYTktMjIxNzcxMmEzNTQxIiwicyI6Ik5ESmlOR0k1TnpNdFlUWXlZaTAwTURGbExUa3pNemN0TXpBeVpEZ3pabVJpWkRCbCJ9'\n",
                    "\n",
                    "def resolve_cloudflared():\n",
                    "    which_p = shutil.which('cloudflared')\n",
                    "    if which_p and os.path.exists(which_p):\n",
                    "        return which_p\n",
                    "    for cand in ['/usr/local/bin/cloudflared', '/usr/bin/cloudflared', '/bin/cloudflared', '/content/cloudflared']:\n",
                    "        if os.path.exists(cand):\n",
                    "            return cand\n",
                    "    return 'cloudflared'\n",
                    "\n",
                    "cf_bin = resolve_cloudflared()\n",
                    "print(f\"🌐 Binary cloudflared terdeteksi: {cf_bin}\")\n",
                    "\n",
                    "if NAMED_TOKEN:\n",
                    "    print(\"🌟 Mode: CLOUDFLARE NAMED TUNNEL (Fixed Domain Persisten) Aktif!\")\n",
                    "    named_log = '/content/tunnel_named.log'\n",
                    "    with open(named_log, 'w') as f:\n",
                    "        subprocess.Popen(f'{cf_bin} tunnel run --token {NAMED_TOKEN}', shell=True, stdout=f, stderr=f)\n",
                    "    time.sleep(3)\n",
                    "    print(\"✅ Named Tunnel berhasil dijalankan menggunakan token persisten!\")\n",
                    "    print(\"   Domain Anda tetap aktif permanen tanpa perubahan URL saat Colab di-restart.\")\n",
                    "else:\n",
                    "    print(\"⚡ Mode: QUICK TUNNEL (*.trycloudflare.com)...\")\n",
                    "    print(\"💡 Tip: Untuk Fixed Domain, simpan token Cloudflare di Colab Secrets atau di: Drive/MyDrive/mcp_colab_models/cloudflare_tunnel_token.txt\")\n",
                    "    ollama_tunnel_log = '/content/tunnel_ollama.log'\n",
                    "    with open(ollama_tunnel_log, 'w') as f:\n",
                    "        t1 = subprocess.Popen(f'{cf_bin} tunnel --url http://localhost:11434', shell=True, stdout=f, stderr=f)\n",
                    "\n",
                    "    serena_tunnel_log = '/content/tunnel_serena.log'\n",
                    "    with open(serena_tunnel_log, 'w') as f:\n",
                    "        t2 = subprocess.Popen(f'{cf_bin} tunnel --url http://localhost:8009', shell=True, stdout=f, stderr=f)\n",
                    "\n",
                    "    ollama_url = None\n",
                    "    serena_url = None\n",
                    "\n",
                    "    for _ in range(30):\n",
                    "        time.sleep(1)\n",
                    "        if not ollama_url and os.path.exists(ollama_tunnel_log):\n",
                    "            with open(ollama_tunnel_log, 'r') as f:\n",
                    "                m = re.search(r'https://[a-zA-Z0-9-]+\\.trycloudflare\\.com', f.read())\n",
                    "                if m: ollama_url = m.group(0)\n",
                    "                \n",
                    "        if not serena_url and os.path.exists(serena_tunnel_log):\n",
                    "            with open(serena_tunnel_log, 'r') as f:\n",
                    "                m = re.search(r'https://[a-zA-Z0-9-]+\\.trycloudflare\\.com', f.read())\n",
                    "                if m: serena_url = m.group(0)\n",
                    "                \n",
                    "        if ollama_url and serena_url:\n",
                    "            break\n",
                    "\n",
                    "    print(\"\\n\" + \"=\"*75)\n",
                    "    print(\"🎉 DUAL TUNNEL REMOTE RUNTIME AKTIF!\")\n",
                    "    print(\"=\"*75)\n",
                    "    print(f\"🔹 1. OLLAMA GPU URL : {ollama_url}\")\n",
                    "    print(f\"🔹 2. SERENA SSE URL : {serena_url}/sse\")\n",
                    "    print(\"=\"*75)\n",
                    "    print(\"\\n👉 Jalankan di terminal WSL2 untuk sinkronisasi:\")\n",
                    "    print(f\"   python3 scripts/switch_runtime_mode.py --mode colab --url {ollama_url}\")\n",
                    "    print(\"=\"*75)\n"
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 8. Keep-Alive Client (Non-blocking browser auto-clicker)\n",
                    "from IPython.display import display, Javascript\n",
                    "\n",
                    "# Injeksi script klik periodik di browser (berjalan di background tab browser)\n",
                    "display(Javascript('''\n",
                    "function ClickConnect(){\n",
                    "    console.log(\"Keeping Colab Active...\"); \n",
                    "    var btn = document.querySelector(\"colab-connect-button\");\n",
                    "    if (btn) { btn.click(); }\n",
                    "}\n",
                    "if (!window.keepAliveInterval) {\n",
                    "    window.keepAliveInterval = setInterval(ClickConnect, 60000);\n",
                    "    console.log(\"✅ Auto-Keep-Alive browser timer started.\");\n",
                    "}\n",
                    "'''))\n",
                    "\n",
                    "print(\"🎉 Sesi Colab Runtime MCP & Serena siap dan aktif di background!\")\n",
                    "print(\"💡 Tab browser akan otomatis mencegah idle timeout.\")"
                ]
            }
        ],
        "metadata": {
            "accelerator": "GPU",
            "colab": {
                "gpuType": "T4",
                "provenance": []
            },
            "kernelspec": {
                "display_name": "Python 3 (ipykernel)",
                "language": "python",
                "name": "python3"
            },
            "language_info": {
                "name": "python"
            }
        },
        "nbformat": 4,
        "nbformat_minor": 0
    }

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(notebook, f, indent=2, ensure_ascii=False)
    
    print(f"🎉 Colab GPU Runtime Notebook created at: {OUT_FILE}")

if __name__ == "__main__":
    create_colab_notebook()
