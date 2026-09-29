#!/usr/bin/env python3
"""
Document Management System - AI Summarizer
==========================================
Menggunakan LLM (Gemini) untuk membuat ringkasan dokumen per poin
dan mengklasifikasikan dokumen berdasarkan Standar Klasifikasi Arsip (Permendagri No 83 Tahun 2022).
"""

import os
import json
import logging
from typing import Dict, Optional
from pathlib import Path

# Load dotenv to ensure API key is available if running stand-alone
try:
    from dotenv import load_dotenv

    # TASK-154: config/env is the single source; the root .env was retired to
    # .env.deprecated.20260929. GEMINI_* lives in .env.ai, infra keys in .env.core.
    load_dotenv(Path("/home/aseps/MCP/config/env/.env.core"))
    load_dotenv(Path("/home/aseps/MCP/config/env/.env.ai"))
except ImportError:
    pass

logger = logging.getLogger(__name__)

class AISummarizer:
    """AI Summarizer using Google GenAI (Gemini)"""
    
    def __init__(self, model_name: str = "gemini-2.0-flash"):
        self.model_name = model_name
        self.api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        self.client = None
        self._initialized = False
        
    def _init_client(self):
        if self._initialized:
            return
            
        if not self.api_key:
            logger.warning("GEMINI_API_KEY tidak ditemukan. AI Summarizer dinonaktifkan.")
            return
            
        try:
            from google import genai
            self.client = genai.Client(api_key=self.api_key)
            self._initialized = True
            logger.info(f"✅ AI Summarizer initialized (model={self.model_name})")
        except ImportError:
            logger.error("❌ google-genai library tidak ditemukan. Install dengan: pip install google-genai")
        except Exception as e:
            logger.error(f"❌ Error initializing AI client: {e}")

    def summarize_and_classify(self, text: str, filename: str = "") -> Optional[Dict]:
        """
        Membuat ringkasan poin-poin dan mengklasifikasikan kode arsip.
        Mengembalikan dictionary berisi 'summary' dan 'archive_classification'.
        """
        self._init_client()
        if not self.client:
            return None
            
        if not text or len(text.strip()) < 50:
            return None
            
        # Batasi teks agar tidak melebihi token limit (sekitar 30.000 karakter)
        text_to_process = text[:30000]
        
        system_prompt = """
        Anda adalah asisten arsiparis profesional di pemerintahan Indonesia.
        Tugas Anda adalah:
        1. Membuat ringkasan dokumen ke dalam poin-poin penting (maksimal 5 poin).
        2. Menentukan Kode Klasifikasi Arsip berdasarkan standar Permendagri No 83 Tahun 2022 (Klasifikasi Arsip Kementerian Dalam Negeri) yang sesuai dengan isi dokumen.
        
        Format output WAJIB dalam bentuk JSON seperti berikut:
        {
            "ringkasan_poin": [
                "Poin 1...",
                "Poin 2..."
            ],
            "kode_arsip": "188.3",
            "kategori_arsip": "Peraturan Daerah/Peraturan Gubernur/Peraturan Bupati"
        }
        
        Pastikan output hanya berupa JSON murni tanpa ada formatting markdown ```json tambahan, agar bisa langsung di-parse oleh sistem.
        """
        
        user_prompt = f"Nama File: {filename}\n\nIsi Dokumen:\n{text_to_process}"
        
        try:
            # Gunakan response_mime_type="application/json" jika didukung, atau parsing secara manual
            config = {
                "system_instruction": system_prompt,
                "temperature": 0.2
            }
            
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=user_prompt,
                config=config
            )
            
            # Parsing response JSON
            response_text = response.text.strip()
            
            # Membersihkan tag markdown jika LLM masih menambahkannya
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
                
            response_text = response_text.strip()
            
            result_data = json.loads(response_text)
            
            return {
                "summary": result_data.get("ringkasan_poin", []),
                "archive_code": result_data.get("kode_arsip", "000"),
                "archive_category": result_data.get("kategori_arsip", "Umum")
            }
            
        except json.JSONDecodeError:
            logger.error("❌ Gagal melakukan parsing JSON dari output AI")
            return None
        except Exception as e:
            logger.error(f"❌ Error saat memanggil AI summarizer: {e}")
            return None

def main():
    """Test the Summarizer"""
    summarizer = AISummarizer()
    test_text = "UNDANG-UNDANG REPUBLIK INDONESIA NOMOR 12 TAHUN 2023 TENTANG KEPOLISIAN. Undang-undang ini mengatur mengenai struktur dan fungsi Kepolisian Republik Indonesia dalam menjaga keamanan dan ketertiban masyarakat."
    
    print("🤖 Menguji AI Summarizer...")
    result = summarizer.summarize_and_classify(test_text, "UU_Nomor_12_Tahun_2023.pdf")
    
    if result:
        print("\n✅ Hasil AI:")
        print(f"Kode Arsip: {result['archive_code']} - {result['archive_category']}")
        print("Ringkasan:")
        for i, point in enumerate(result['summary'], 1):
            print(f"  {i}. {point}")
    else:
        print("❌ Gagal mendapatkan hasil dari AI")

if __name__ == "__main__":
    main()
