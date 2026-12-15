#!/usr/bin/env python3
"""
Colab Notebook Generator for Batch OCR using docTR.
"""

import json
from pathlib import Path

OUT_FILE = Path("/home/aseps/MCP/workspace/scratch/Colab_Batch_OCR.ipynb")

def create_notebook():
    notebook = {
        "cells": [
            {
                "cell_type": "markdown",
                "metadata": {},
                "source": [
                    "# 🚀 Colab Batch OCR dengan Mindee docTR\n",
                    "\n",
                    "Notebook ini dikhususkan untuk mengekstrak teks tata letak dari dokumen berukuran besar agar terhindar dari *crash* RAM di lokal/WSL.\n",
                    "\n",
                    "### ⚠️ Persiapan Awal:\n",
                    "1. Pastikan Anda telah mengunggah file `workspace/scratch/batch_ocr_input.zip` ke Google Drive Anda, di dalam folder yang sama dengan notebook ini (misal: `1UJ4yIGiY7I-V4fwHxCePzGFkX4O5Mv29`).\n",
                    "2. Aktifkan GPU: **Runtime** -> **Change runtime type** -> **T4 GPU**."
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 1. Hubungkan ke Google Drive\n",
                    "from google.colab import drive\n",
                    "import os\n",
                    "import shutil\n",
                    "\n",
                    "drive.mount('/content/drive')\n",
                    "\n",
                    "# Sesuaikan dengan path folder output di Drive Anda\n",
                    "DRIVE_DIR = '/content/drive/MyDrive/MCP_AI_Training' # Ganti jika nama foldernya berbeda\n",
                    "WORK_DIR = '/content/ocr_workspace'\n",
                    "\n",
                    "os.makedirs(WORK_DIR, exist_ok=True)\n",
                    "print(\"Drive mounted and workspace ready!\")"
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 2. Ekstrak Data Input dari Google Drive ke Memori Colab\n",
                    "ZIP_PATH = os.path.join(DRIVE_DIR, 'batch_ocr_input.zip')\n",
                    "\n",
                    "if os.path.exists(ZIP_PATH):\n",
                    "    print(\"Mengekstrak data...\")\n",
                    "    shutil.unpack_archive(ZIP_PATH, WORK_DIR)\n",
                    "    print(\"Ekstraksi selesai!\")\n",
                    "else:\n",
                    "    print(f\"FILE TIDAK DITEMUKAN: {ZIP_PATH}. Harap pastikan file zip sudah diunggah ke Drive!\")"
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 3. Install Dependensi docTR\n",
                    "!pip install -q python-doctr[torch]\n",
                    "!pip install -q PyMuPDF opencv-python\n",
                    "print(\"Instalasi docTR selesai!\")"
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 4. Jalankan Pemrosesan Batch OCR\n",
                    "import torch\n",
                    "from doctr.io import DocumentFile\n",
                    "from doctr.models import ocr_predictor\n",
                    "import glob\n",
                    "from pathlib import Path\n",
                    "from tqdm.auto import tqdm\n",
                    "\n",
                    "print(f\"Menggunakan GPU: {torch.cuda.is_available()}\")\n",
                    "\n",
                    "# Inisialisasi Model OCR\n",
                    "predictor = ocr_predictor(det_arch='db_resnet50', reco_arch='crnn_vgg16_bn', pretrained=True, assume_straight_pages=False)\n",
                    "if torch.cuda.is_available():\n",
                    "    predictor = predictor.cuda()\n",
                    "\n",
                    "OUTPUT_DIR = '/content/ocr_results'\n",
                    "os.makedirs(OUTPUT_DIR, exist_ok=True)\n",
                    "\n",
                    "def extract_layout(export):\n",
                    "    full_text = []\n",
                    "    for page in export.get('pages', []):\n",
                    "        page_text = []\n",
                    "        for block in page.get('blocks', []):\n",
                    "            block_text = []\n",
                    "            for line in block.get('lines', []):\n",
                    "                line_text = \" \".join(word['value'] for word in line.get('words', []))\n",
                    "                block_text.append(line_text)\n",
                    "            page_text.append(\"\\n\".join(block_text))\n",
                    "        full_text.append(\"\\n\\n\".join(page_text))\n",
                    "    return \"\\n\\n--- Page Break ---\\n\\n\".join(full_text)\n",
                    "\n",
                    "files_to_process = []\n",
                    "for ext in ['**/*.pdf', '**/*.png', '**/*.jpg', '**/*.jpeg']:\n",
                    "    files_to_process.extend(glob.glob(f'{WORK_DIR}/{ext}', recursive=True))\n",
                    "\n",
                    "print(f\"Ditemukan {len(files_to_process)} file untuk diproses.\")\n",
                    "\n",
                    "for file_path in tqdm(files_to_process, desc=\"OCR Progress\"):\n",
                    "    try:\n",
                    "        path = Path(file_path)\n",
                    "        if path.suffix.lower() == '.pdf':\n",
                    "            doc = DocumentFile.from_pdf(str(path))\n",
                    "        else:\n",
                    "            doc = DocumentFile.from_images(str(path))\n",
                    "        \n",
                    "        result = predictor(doc)\n",
                    "        text_result = extract_layout(result.export())\n",
                    "        \n",
                    "        # Simpan hasilnya dengan mempertahankan nama asli\n",
                    "        out_filename = path.stem + \"_ocr.txt\"\n",
                    "        out_path = os.path.join(OUTPUT_DIR, out_filename)\n",
                    "        with open(out_path, 'w', encoding='utf-8') as f:\n",
                    "            f.write(text_result)\n",
                    "            \n",
                    "    except Exception as e:\n",
                    "        print(f\"Error processing {file_path}: {e}\")"
                ]
            },
            {
                "cell_type": "code",
                "execution_count": None,
                "metadata": {},
                "outputs": [],
                "source": [
                    "# 5. Kompres dan Simpan Kembali ke Google Drive\n",
                    "OUT_ZIP = '/content/batch_ocr_output.zip'\n",
                    "shutil.make_archive(OUT_ZIP.replace('.zip', ''), 'zip', OUTPUT_DIR)\n",
                    "\n",
                    "FINAL_DRIVE_ZIP = os.path.join(DRIVE_DIR, 'batch_ocr_output.zip')\n",
                    "shutil.copy(OUT_ZIP, FINAL_DRIVE_ZIP)\n",
                    "\n",
                    "print(f\"🎉 Selesai! Hasil OCR berhasil disimpan ke: {FINAL_DRIVE_ZIP}\")\n",
                    "print(\"Anda kini dapat mengunduh file tersebut untuk diproses ContextRefiner di WSL.\")"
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
