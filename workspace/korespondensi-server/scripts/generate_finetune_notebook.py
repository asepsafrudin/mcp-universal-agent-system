#!/usr/bin/env python3
"""
docTR Colab Fine-Tuning Notebook Generator
========================================================================
Creates a dedicated, premium Jupyter Notebook (MCP_docTR_FineTuning.ipynb)
with advanced cells to orchestrate end-to-end PyTorch fine-tuning of Mindee
docTR Detection and Recognition models on Google Colab (Tesla T4 GPU).
"""

import json
from pathlib import Path

OUT_FILE = Path("/home/aseps/MCP/korespondensi-server/scratch/MCP_docTR_FineTuning.ipynb")

def create_notebook():
    notebook = {
        "cells": [
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    "# 🏛️ Mindee docTR Custom Fine-Tuning Pipeline (GPU-Accelerated)\n",
                    "\n",
                    "Selamat datang di notebook pelatihan **Mindee docTR**! Notebook ini dikonfigurasi secara optimal untuk melatih model deteksi teks (**DBNet**) dan rekognisi teks (**CRNN**) menggunakan dataset kustom kementerian PUU Anda.\n",
                    "\n",
                    "### ⚙️ Cara Mengaktifkan GPU Colab:\n",
                    "1. Klik menu **Runtime** di bagian atas.\n",
                    "2. Pilih **Change runtime type**.\n",
                    "3. Pilih **T4 GPU** di bawah *Hardware accelerator*.\n",
                    "4. Klik **Save**."
                ]
            },
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    "## 📦 Langkah 1: Pemasangan Dependencies & Akselerasi PyTorch\n",
                    "Sel berikut akan mengklon repositori docTR dan menginstalnya langsung dari kode sumber (`source`) untuk memastikan kompatibilitas 100% dengan skrip latihnya."
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 1. Pastikan runtime menggunakan CUDA GPU\n",
                    "import torch\n",
                    "device = 'cuda' if torch.cuda.is_available() else 'cpu'\n",
                    "print(f'🚀 Runtime Device: {device.upper()}')\n",
                    "assert device == 'cuda', '❌ ERROR: GPU belum aktif! Silakan pilih menu Runtime -> Change runtime type -> T4 GPU.'\n",
                    "\n",
                    "# 2. Klon repositori docTR untuk mengakses reference training scripts\n",
                    "!git clone https://github.com/mindee/doctr.git\n",
                    "\n",
                    "# 3. Instal library Mindee docTR dari kode sumber\n",
                    "%cd /content/doctr\n",
                    "!pip install -e .[torch]\n",
                    "\n",
                    "print('✅ Instalasi selesai dan siap digunakan!')"
                ]
            },
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    "## 📁 Langkah 2: Mount Google Drive & Ekstraksi Dataset\n",
                    "Sel ini akan menghubungkan Google Colab dengan penyimpanan Google Drive Anda untuk membaca dataset `doctr_finetune.zip` secara langsung."
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "from google.colab import drive\n",
                    "import os\n",
                    "import zipfile\n",
                    "\n",
                    "# 1. Hubungkan Google Drive\n",
                    "print('🔄 Menghubungkan ke Google Drive Anda...')\n",
                    "drive.mount('/content/drive', force_remount=True)\n",
                    "\n",
                    "# 2. Tentukan path zip dataset di Drive Anda\n",
                    "zip_path = '/content/drive/MyDrive/MCP_AI_Training/doctr_finetune.zip'\n",
                    "extract_path = '/content/doctr_dataset'\n",
                    "\n",
                    "# 3. Ekstrak dataset secara lokal ke memori Colab (Instan & Cepat)\n",
                    "if os.path.exists(zip_path):\n",
                    "    print('📦 Dataset ditemukan! Mengekstrak file dataset...')\n",
                    "    with zipfile.ZipFile(zip_path, 'r') as zip_ref:\n",
                    "        zip_ref.extractall(extract_path)\n",
                    "    print('✅ Ekstraksi selesai! Dataset siap digunakan.')\n",
                    "    \n",
                    "    # Tampilkan statistik singkat dataset\n",
                    "    det_images = len(os.listdir(os.path.join(extract_path, 'detection/images')))\n",
                    "    rec_images = len(os.listdir(os.path.join(extract_path, 'recognition/images')))\n",
                    "    print(f'📊 Statistik Dataset Kustom PUU:')\n",
                    "    print(f'   - Jumlah Halaman Deteksi (DBNet): {det_images} halaman')\n",
                    "    print(f'   - Jumlah Potongan Teks Rekognisi (CRNN): {rec_images} potongan kata/baris')\n",
                    "else:\n",
                    "    print(f'❌ ERROR: Berkas dataset tidak ditemukan di: {zip_path}')\n",
                    "    print('💡 Pastikan Anda telah mengunggah doctr_finetune.zip ke folder MCP_AI_Training/ di Drive Anda.')"
                ]
            },
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    "## 🎯 Langkah 3: Fine-Tuning Model Deteksi Teks (DBNet - `db_resnet50`)\n",
                    "Model deteksi bertugas menemukan wilayah teks (*bounding boxes*) pada halaman dokumen. Kita akan melatih model **DBNet** (`db_resnet50`) kustom Anda agar mengenali area nomor surat, tanda tangan, cap, dan teks kementerian secara presisi.\n",
                    "\n",
                    "### 💡 Tips ML (Freeze Backbone):\n",
                    "Kita mengaktifkan `--pretrained` agar model tidak belajar dari nol (memanfaatkan transfer learning). Hasil checkpoints bobot model terbaik (`.pt`) akan disimpan **secara real-time langsung ke Google Drive** sehingga aman dari diskonstruksi runtime Colab!"
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "import os\n",
                    "\n",
                    "# 1. Buat folder keluaran bobot model di Drive\n",
                    "output_dir = '/content/drive/MyDrive/MCP_AI_Training/doctr_weights/detection'\n",
                    "os.makedirs(output_dir, exist_ok=True)\n",
                    "\n",
                    "# 2. Mulai Latihan Model Deteksi (DBNet)\n",
                    "# Kita gunakan 15 Epochs, batch size 2 (optimal untuk VRAM T4 GPU)\n",
                    "print('⚡ Memulai pelatihan model deteksi (DBNet)...')\n",
                    "%cd /content/doctr\n",
                    "!python references/detection/train.py db_resnet50 \\\n",
                    "    --train_path /content/doctr_dataset/detection \\\n",
                    "    --val_path /content/doctr_dataset/detection \\\n",
                    "    --pretrained \\\n",
                    "    --epochs 15 \\\n",
                    "    --batch_size 2 \\\n",
                    "    --lr 0.001 \\\n",
                    "    --output_dir {output_dir}\n",
                    "\n",
                    "print('\\n🎉 PELATIHAN DETEKSI SELESAI!')\n",
                    "print(f'💾 Checkpoint bobot terbaik disimpan di Drive Anda: {output_dir}')"
                ]
            },
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    "## ✍️ Langkah 4: Fine-Tuning Model Rekognisi Teks (CRNN - `crnn_vgg16_bn`)\n",
                    "Model rekognisi membaca potongan gambar teks (*cropped text patches*) dan mengubahnya menjadi karakter digital kementerian (sangat penting untuk mengenali tulisan tangan atau format nomor unik PUU).\n",
                    "\n",
                    "Kita akan melatih model **CRNN** (`crnn_vgg16_bn`) menggunakan **1,150+ potongan kata** yang telah diekstrak secara otomatis oleh pipeline parser lokal."
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "import os\n",
                    "\n",
                    "# 1. Buat folder keluaran bobot model di Drive\n",
                    "output_dir = '/content/drive/MyDrive/MCP_AI_Training/doctr_weights/recognition'\n",
                    "os.makedirs(output_dir, exist_ok=True)\n",
                    "\n",
                    "# 2. Mulai Latihan Model Rekognisi (CRNN)\n",
                    "# Kita latih selama 15 Epochs dengan batch size 16 agar konvergen optimal\n",
                    "print('⚡ Memulai pelatihan model rekognisi (CRNN)...')\n",
                    "%cd /content/doctr\n",
                    "!python references/recognition/train.py crnn_vgg16_bn \\\n",
                    "    --train_path /content/doctr_dataset/recognition \\\n",
                    "    --val_path /content/doctr_dataset/recognition \\\n",
                    "    --pretrained \\\n",
                    "    --epochs 15 \\\n",
                    "    --batch_size 16 \\\n",
                    "    --lr 0.001 \\\n",
                    "    --output_dir {output_dir}\n",
                    "\n",
                    "print('\\n🎉 PELATIHAN REKOGNISI SELESAI!')\n",
                    "print(f'💾 Checkpoint bobot terbaik disimpan di Drive Anda: {output_dir}')"
                ]
            },
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    "## 🛡️ Langkah 5: Panduan Integrasi Lokal (Deployment)\n",
                    "Setelah pelatihan selesai, bobot model kustom Anda siap digunakan secara lokal oleh engine `DoctrUniversalAdapter`. \n",
                    "\n",
                    "### 📥 Cara Mengunduh Model Bobot ke PC Lokal:\n",
                    "Jalankan perintah sinkronisasi `rclone` di terminal WSL Anda untuk mengunduh bobot secara instan:\n",
                    "```bash\n",
                    "rclone copy gdrive:MCP_AI_Training/doctr_weights/ /home/aseps/MCP/mcp-data/models/doctr/\n",
                    "```\n",
                    "\n",
                    "### 🛠️ Kode Integrasi ke `doctr_engine.py`:\n",
                    "Ganti inisialisasi model default Anda di `/home/aseps/MCP/core/mcp-unified/services/ocr/doctr_engine.py` dengan kode berikut:\n",
                    "\n",
                    "```python\n",
                    "from doctr.models import db_resnet50, crnn_vgg16_bn, ocr_predictor\n",
                    "\n",
                    "# 1. Load Custom Detection Model\n",
                    "det_model = db_resnet50(pretrained=False, pretrained_backbone=False)\n",
                    "det_model.load_state_dict(torch.load('/home/aseps/MCP/mcp-data/models/doctr/detection/db_resnet50.pt', map_location='cpu'))\n",
                    "\n",
                    "# 2. Load Custom Recognition Model\n",
                    "reco_model = crnn_vgg16_bn(pretrained=False, pretrained_backbone=False)\n",
                    "reco_model.load_state_dict(torch.load('/home/aseps/MCP/mcp-data/models/doctr/recognition/crnn_vgg16_bn.pt', map_location='cpu'))\n",
                    "\n",
                    "# 3. Bungkus ke dalam Predictor hibrida kustom Anda\n",
                    "cls._instance.predictor = ocr_predictor(\n",
                    "    det_arch=det_model,\n",
                    "    reco_arch=reco_model,\n",
                    "    assume_straight_pages=False\n",
                    ")\n",
                    "```"
                ]
            }
        ],
        "metadata": {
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
    
    with open(OUT_FILE, "w") as f:
        json.dump(notebook, f, indent=2)
    print(f"🎉 Google Colab training notebook created at: {OUT_FILE}")

if __name__ == "__main__":
    create_notebook()
