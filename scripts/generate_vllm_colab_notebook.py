#!/usr/bin/env python3
"""
generate_vllm_colab_notebook.py — Generator Notebook vLLM GPU Runtime untuk Google Colab.

Menghasilkan deployments/colab/vllm_gpu_runtime.ipynb yang menjalankan:
  1. vLLM Server (port 11434, OpenAI-compatible API) untuk model Qwen/Qwen2.5-Coder-7B-Instruct.
  2. Cache model HuggingFace permanen di Google Drive (/content/drive/MyDrive/huggingface_cache).
  3. Cloudflare Named Tunnel untuk expose ke https://ollama.supd2.net.
  4. Script keep-alive in-browser untuk mencegah timeout.
"""

import json
import os
from pathlib import Path

CF_TUNNEL_TOKEN = os.getenv("CLOUDFLARE_TUNNEL_TOKEN", "")
OUTPUT_FILE = Path("/home/aseps/MCP/deployments/colab/vllm_gpu_runtime.ipynb")


def code_cell(source_lines: list[str]) -> dict:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": source_lines,
    }


def markdown_cell(source_lines: list[str]) -> dict:
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": source_lines,
    }


def create_notebook():
    cells = [
        # ── HEADER ──────────────────────────────────────────────────────────────
        markdown_cell([
            "# 🚀 vLLM High-Performance GPU Runtime — Google Colab\n",
            "\n",
            "Notebook produksi untuk menjalankan **vLLM (OpenAI-Compatible Engine)** pada GPU Nvidia T4/A100:\n",
            "- **Model Utama:** `Qwen/Qwen2.5-Coder-7B-Instruct` (State-of-the-Art Code & Reasoning).\n",
            "- **Engine:** vLLM dengan PagedAttention (2-4x lebih kencang dari Ollama, tanpa isu systemd).\n",
            "- **OpenAI Compatible API (Port 11434):** `/v1/chat/completions`, `/v1/models`, `/v1/completions`.\n",
            "- **Model Cache:** Disimpan di Google Drive (0 detik re-download saat reconnect).\n",
            "- **Cloudflare Named Tunnel:** Terhubung persisten ke `https://ollama.supd2.net`.\n",
            "\n",
            "> ⚠️ **Urutan eksekusi:** Klik menu **Runtime → Run all** (atau tekan `Ctrl+F9`).\n",
        ]),

        # ── CELL 1: GPU CHECK ────────────────────────────────────────────────────
        markdown_cell(["## 🖥️ Cell 1 — Verifikasi Akselerasi GPU (Nvidia T4/A100)"]),
        code_cell([
            "# Pastikan GPU aktif: Runtime → Change runtime type → T4 GPU\n",
            "!nvidia-smi\n",
            "import torch\n",
            "print(f'PyTorch: {torch.__version__}, CUDA Available: {torch.cuda.is_available()}')\n",
            "if torch.cuda.is_available():\n",
            "    print(f'Device Name: {torch.cuda.get_device_name(0)}')\n",
        ]),

        # ── CELL 2: MOUNT GOOGLE DRIVE ───────────────────────────────────────────
        markdown_cell(["## 💾 Cell 2 — Mount Google Drive (Persistent HuggingFace Cache)"]),
        code_cell([
            "from google.colab import drive\n",
            "import os\n",
            "\n",
            "drive.mount('/content/drive')\n",
            "\n",
            "HF_CACHE_DIR = '/content/drive/MyDrive/huggingface_cache'\n",
            "os.makedirs(HF_CACHE_DIR, exist_ok=True)\n",
            "os.environ['HF_HOME'] = HF_CACHE_DIR\n",
            "os.environ['TRANSFORMERS_CACHE'] = HF_CACHE_DIR\n",
            "\n",
            "print(f'✅ Model cache directory mounted: {HF_CACHE_DIR}')\n",
        ]),

        # ── CELL 3: INSTALL VLLM & CLOUDFLARED ───────────────────────────────────
        markdown_cell(["## 📦 Cell 3 — Instalasi vLLM & Cloudflared"]),
        code_cell([
            "import subprocess, os, shutil\n",
            "\n",
            "# 1. Install vLLM (Pre-built CUDA wheels untuk Google Colab)\n",
            "print('📥 [1/2] Installing vLLM...')\n",
            "!pip install -q vllm\n",
            "\n",
            "# 2. Install Cloudflared\n",
            "print('📥 [2/2] Installing Cloudflared...')\n",
            "subprocess.run([\n",
            "    'curl', '-fsSL',\n",
            "    'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64',\n",
            "    '-o', '/usr/local/bin/cloudflared'\n",
            "], check=True)\n",
            "os.chmod('/usr/local/bin/cloudflared', 0o755)\n",
            "\n",
            "print('✅ vLLM & Cloudflared berhasil terinstall!')\n",
        ]),

        # ── CELL 4: JALANKAN VLLM SERVER ────────────────────────────────────────
        markdown_cell(["## ⚡ Cell 4 — Jalankan vLLM Server (Port 11434)"]),
        code_cell([
            "import subprocess, time, urllib.request, os\n",
            "\n",
            "MODEL_NAME = 'Qwen/Qwen2.5-Coder-7B-Instruct'\n",
            "PORT = 11434\n",
            "LOG_FILE = '/content/vllm.log'\n",
            "\n",
            "print(f'🚀 Memulai vLLM Server untuk model: {MODEL_NAME}...')\n",
            "print(f'   Port: {PORT} (OpenAI Compatible API)')\n",
            "\n",
            "cmd = [\n",
            "    'python3', '-m', 'vllm.entrypoints.openai.api_server',\n",
            "    '--model', MODEL_NAME,\n",
            "    '--port', str(PORT),\n",
            "    '--host', '0.0.0.0',\n",
            "    '--dtype', 'float16',\n",
            "    '--max-model-len', '4096',\n",
            "    '--gpu-memory-utilization', '0.88',\n",
            "    '--trust-remote-code',\n",
            "    '--disable-log-requests',\n",
            "]\n",
            "\n",
            "vllm_proc = subprocess.Popen(\n",
            "    cmd,\n",
            "    stdout=open(LOG_FILE, 'w'),\n",
            "    stderr=subprocess.STDOUT,\n",
            ")\n",
            "\n",
            "print('⏳ Menunggu vLLM memuat model ke GPU VRAM (biasanya 45-90 detik)...')\n",
            "ready = False\n",
            "for attempt in range(60):\n",
            "    time.sleep(3)\n",
            "    if vllm_proc.poll() is not None:\n",
            "        print('❌ vLLM crash! Log terakhir:')\n",
            "        with open(LOG_FILE) as f: print(f.read()[-1200:])\n",
            "        raise RuntimeError('vLLM gagal start.')\n",
            "    try:\n",
            "        with urllib.request.urlopen(f'http://127.0.0.1:{PORT}/v1/models', timeout=3) as r:\n",
            "            if r.status == 200:\n",
            "                ready = True\n",
            "                print(f'\\n✅ vLLM SERVER READY! (PID: {vllm_proc.pid}, waktu: ~{(attempt+1)*3}s)')\n",
            "                break\n",
            "    except Exception:\n",
            "        print(f'  [{(attempt+1)*3}s] Memuat model...', end='\\r')\n",
            "\n",
            "if not ready:\n",
            "    print('\\n⚠️ Model masih dalam proses download/load. Cek: !tail -n 25 /content/vllm.log')\n",
        ]),

        # ── CELL 5: CLOUDFLARE TUNNEL ────────────────────────────────────────────
        markdown_cell(["## 🌐 Cell 5 — Jalankan Cloudflare Named Tunnel (Port 11434)"]),
        code_cell([
            "import subprocess, time, os\n",
            "try:\n",
            "    from google.colab import userdata\n",
            "    CF_TOKEN = userdata.get('CLOUDFLARE_TUNNEL_TOKEN') or userdata.get('CF_TOKEN')\n",
            "except Exception:\n",
            "    CF_TOKEN = None\n",
            "CF_TOKEN = CF_TOKEN or os.getenv('CLOUDFLARE_TUNNEL_TOKEN', '')\n",
            "\n",
            "print('🌐 Menghubungkan Cloudflare Named Tunnel ke https://ollama.supd2.net...')\n",
            "tunnel_log = '/content/tunnel.log'\n",
            "tunnel_proc = subprocess.Popen(\n",
            "    f'/usr/local/bin/cloudflared tunnel run --token {CF_TOKEN}',\n",
            "    shell=True,\n",
            "    stdout=open(tunnel_log, 'w'),\n",
            "    stderr=subprocess.STDOUT,\n",
            ")\n",
            "\n",
            "time.sleep(5)\n",
            "print('=' * 60)\n",
            "print('🎉 VLLM GPU RUNTIME TELAH AKTIF SECARA PENUH!')\n",
            "print('=' * 60)\n",
            "print('🔹 Endpoint Remote : https://ollama.supd2.net/v1')\n",
            "print('🔹 Model Tersedia  : Qwen/Qwen2.5-Coder-7B-Instruct')\n",
            "print('🔹 Tunnel PID      :', tunnel_proc.pid)\n",
            "print('=' * 60)\n",
        ]),

        # ── CELL 6: IN-BROWSER TEST INFERENCE ────────────────────────────────────
        markdown_cell(["## 🧪 Cell 6 — Uji Coba Inferensi Langsung (Smoke Test)"]),
        code_cell([
            "import urllib.request, json\n",
            "\n",
            "payload = {\n",
            "    'model': 'Qwen/Qwen2.5-Coder-7B-Instruct',\n",
            "    'messages': [\n",
            "        {'role': 'system', 'content': 'Kamu adalah AI assistant coding yang cerdas dan ringkas.'},\n",
            "        {'role': 'user', 'content': 'Tulis fungsi Python cepat untuk menghitung deret Fibonacci secara iteratif.'}\n",
            "    ],\n",
            "    'max_tokens': 150,\n",
            "    'temperature': 0.2,\n",
            "}\n",
            "\n",
            "req = urllib.request.Request(\n",
            "    'http://127.0.0.1:11434/v1/chat/completions',\n",
            "    data=json.dumps(payload).encode('utf-8'),\n",
            "    headers={'Content-Type': 'application/json'},\n",
            "    method='POST',\n",
            ")\n",
            "\n",
            "print('🤖 Menguji inferensi vLLM...')\n",
            "with urllib.request.urlopen(req, timeout=15) as resp:\n",
            "    result = json.loads(resp.read().decode('utf-8'))\n",
            "    print('\\n--- Jawaban Model ---')\n",
            "    print(result['choices'][0]['message']['content'])\n",
            "    print('---------------------')\n",
            "    print(f'⚡ Token generated: {result[\"usage\"][\"completion_tokens\"]} tokens')\n",
        ]),

        # ── CELL 7: KEEP-ALIVE ───────────────────────────────────────────────────
        markdown_cell(["## 🛡️ Cell 7 — JavaScript In-Browser Keep-Alive"]),
        code_cell([
            "from IPython.display import display, Javascript\n",
            "\n",
            "display(Javascript('''\n",
            "function KeepAlive() {\n",
            "    console.log('[vLLM Keep-Alive] Clicking Connect button...');\n",
            "    let btn = document.querySelector('colab-connect-button');\n",
            "    if (btn) btn.click();\n",
            "}\n",
            "setInterval(KeepAlive, 60000);\n",
            "console.log('✅ vLLM Keep-Alive timer aktif (setiap 60 detik)');\n",
            "'''))\n",
            "print('✅ In-browser keep-alive terpasang.')\n",
        ]),
    ]

    notebook_data = {
        "cells": cells,
        "metadata": {
            "accelerator": "GPU",
            "colab": {
                "provenance": [],
                "gpuType": "T4"
            },
            "language_info": {
                "name": "python"
            }
        },
        "nbformat": 4,
        "nbformat_minor": 0
    }

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(notebook_data, f, indent=2, ensure_ascii=False)

    print(f"✅ vLLM Colab Notebook berhasil dibuat di: {OUTPUT_FILE}")


if __name__ == "__main__":
    create_notebook()
