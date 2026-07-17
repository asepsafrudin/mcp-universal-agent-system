#!/usr/bin/env python3
"""
poc_vlm_extraction.py

Uji coba Proof of Concept (PoC) untuk mengekstrak data terstruktur dari file PDF 
menggunakan Vision-Language Model (LLaVA lokal via Ollama).
Skrip ini mengambil 3 file acak, merender halaman pertama ke gambar, lalu 
menyuruh LLaVA mendeteksinya. Tujuannya untuk mengukur bottleneck performa.
"""

import os
import sys
import time
import base64
import json
import requests
import psycopg
import fitz  # PyMuPDF

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = os.getenv("PG_PORT", "5433")
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASSWORD = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "llava:latest"

PROMPT_TEXT = """Anda adalah Arsiparis Ahli. Tugas Anda menganalisa gambar dokumen arsip ini.
1. Kenali apakah ini SURAT_DINAS, NOTA_DINAS, LEMBAR_DISPOSISI, IDENTITAS_PRIBADI, atau LAINNYA.
2. Temukan entitas penting: Pengirim, Nomor, Tanggal, atau Catatan Tangan jika ada.
3. Apakah ada stempel (true/false) atau tanda tangan basah/paraf (true/false)?
4. Keluarkan HASIL HANYA DALAM FORMAT JSON ARRAY SEPERTI INI TANPA TEKS LAIN:
[
  {
    "kategori": "NOTA_DINAS",
    "entitas": {"nomor": "...", "tanggal": "..."},
    "catatan_tangan": "...",
    "terdapat_stempel": true,
    "terdapat_ttd": true
  }
]
"""

def pdf_page_to_base64(pdf_path, page_num=0):
    try:
        doc = fitz.open(pdf_path)
        if page_num >= len(doc):
            return None
        page = doc.load_page(page_num)
        # Zoom x2 untuk kualitas lebih baik agar OCR LLaVA bisa membaca
        zoom_matrix = fitz.Matrix(2, 2)
        pix = page.get_pixmap(matrix=zoom_matrix)
        img_bytes = pix.tobytes("jpeg")
        return base64.b64encode(img_bytes).decode('utf-8')
    except Exception as e:
        print(f"Error convert PDF: {e}")
        return None

def main():
    print("🚀 Memulai Uji Coba LLaVA PoC...")
    
    try:
        conn = psycopg.connect(
            host=DB_HOST, port=int(DB_PORT),
            dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD
        )
        cur = conn.cursor()
    except Exception as e:
        print(f"❌ Gagal koneksi database: {e}")
        sys.exit(1)

    # Ambil 3 dokumen acak
    cur.execute("SELECT file_name, file_path FROM arsip.dokumentasi_bagian_puu ORDER BY RANDOM() LIMIT 3")
    rows = cur.fetchall()
    
    print(f"📊 Menemukan {len(rows)} file untuk diuji.\n" + "="*50)
    
    total_time = 0
    
    for idx, (file_name, file_path) in enumerate(rows, 1):
        print(f"\n[{idx}/3] 📄 Memproses: {file_name}")
        
        # 1. Image Conversion
        t_start_img = time.time()
        b64_img = pdf_page_to_base64(file_path, 0)
        t_img = time.time() - t_start_img
        
        if not b64_img:
            print("   ❌ Gagal render halaman 1.")
            continue
            
        print(f"   🖼️  Render PDF ke JPEG selesai ({t_img:.2f} detik)")
        
        # 2. VLM Inference
        print(f"   🧠 Mengirim ke Ollama ({MODEL_NAME})... (Harap bersabar, bisa memakan waktu)")
        payload = {
            "model": MODEL_NAME,
            "prompt": PROMPT_TEXT,
            "images": [b64_img],
            "stream": False,
            "format": "json" # Memaksa mode JSON jika didukung
        }
        
        t_start_llm = time.time()
***REMOVED***
            res = requests.post(OLLAMA_URL, json=payload, timeout=300)
            t_llm = time.time() - t_start_llm
            total_time += t_llm
            
            if res.status_code == 200:
                out = res.json().get("response", "")
                print(f"   ⏱️  Waktu Inferensi: {t_llm:.2f} detik")
                print("   ✅ Output AI:")
                print(out)
            else:
                print(f"   ❌ Ollama Error: {res.status_code} - {res.text}")
        except Exception as e:
            print(f"   ❌ Gagal memanggil Ollama: {e}")

    cur.close()
    conn.close()
    
    print("\n" + "="*50)
    print(f"🏁 Uji Coba Selesai!")
    if len(rows) > 0:
        print(f"Rata-rata waktu inferensi AI: {(total_time/len(rows)):.2f} detik per dokumen.")
    print("Silakan evaluasi hasil kecepatan (bottleneck) di atas.")

if __name__ == "__main__":
    main()
