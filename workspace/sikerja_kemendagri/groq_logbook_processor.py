"""
Processor Logbook SIKERJA Kemendagri via Groq AI
Mengimplementasikan logika pemetaan tugas presisi dan standarisasi EYD birokrasi
langsung ke Google Spreadsheet 'Laporan sikerja 2026' (atau berkas JSON lokal).
"""

import os
import sys
import json
import time
import requests
from typing import Dict, Any, List, Optional
from dotenv import load_dotenv

# Load AI Environment
load_dotenv("/home/aseps/MCP/config/env/.env.ai")
load_dotenv("/home/aseps/MCP/workspace/sikerja_kemendagri/.env")

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
SA_FILE = "/home/aseps/MCP/config/credentials/google/asepsafrudin/sa-new-mcp-unified.json"
SPREADSHEET_ID = "1Zqgs66mY8SR_5FYEWUcSDTB31M7P1h-eXTk-pgH42zk"

DAFTAR_TUGAS = [
    "Memeriksa, mengagendakan, dan menyimpan surat masuk atau nota dinas di lingkungan badan",
    "Menyusun laporan operasional yang meliputi kinerja, pengeluaran, dan pencapaian tujuan",
    "Mengumpulkan, menganalisis, dan mengevaluasi data pelayanan operasional sesuai prosedur untuk menyusun laporan",
    "Meminta data dan informasi terkait program/rencana dan kegiatan",
    "Menentukan teknis penyusunan laporan pelaksanaan tugas",
    "Melakukan tata kelola layanan teknis sesuai dengan prosedur dan ketentuan yang berlaku",
    "Melaksanakan tugas kedinasan lain yang diberikan oleh atasan baik secara tertulis maupun lisan",
    "Melaksanakan tugas kedinasan lain sesuai perintah pimpinan"
]

SYSTEM_PROMPT = f"""Anda adalah asisten kepegawaian Kementerian Dalam Negeri yang bertugas menyusun logbook kinerja (Sikerja) yang presisi.
Tugas Anda menerima 'Keterangan Pekerjaan' lalu menghasilkan output format JSON valid dengan 2 kunci:

1. 'uraian_tugas': Pilih SATU kalimat yang persis sama dari daftar tugas berikut:
{chr(10).join(f"- {t}" for t in DAFTAR_TUGAS)}

   Aturan Pemetaan Uraian Tugas:
   - Undangan / Surat Masuk -> 'Memeriksa, mengagendakan, dan menyimpan surat masuk atau nota dinas di lingkungan badan'
   - Rapat Koordinasi / Menyiapkan bahan / Harmonisasi -> 'Mengumpulkan, menganalisis, dan mengevaluasi data pelayanan operasional sesuai prosedur untuk menyusun laporan'
   - Nota Dinas / Pembahasan DIM RUU / Tugas spesifik lainnya -> 'Melaksanakan tugas kedinasan lain yang diberikan oleh atasan baik secara tertulis maupun lisan'
   - Rekapitulasi / Laporan berkala -> 'Menyusun laporan operasional yang meliputi kinerja, pengeluaran, dan pencapaian tujuan'

2. 'perbaikan': Tulis ulang 'Keterangan Pekerjaan' menjadi kalimat aktif formal birokrasi (EYD) dengan aturan KETAT berikut:
   a. Pola Kalimat Berdasarkan Konteks:
      - Jika 'Nota Dinas...' -> Awali dengan 'Menyusun rancangan nota dinas perihal...'
      - Jika 'Undangan...' -> Awali dengan 'Memeriksa, mengagendakan, dan menyimpan surat masuk/undangan...'
      - Jika 'Pelaksanaan Rapat Koordinasi...' (Rakor besar/Renja/Antar Komponen) -> Awali dengan 'Menyiapkan bahan dalam rangka rapat koordinasi...'
      - Jika 'Pelaksanaan Rapat Harmonisasi / Pembahasan...' (Rapat teknis/RUU) -> Awali dengan 'Melaksanakan rapat...' atau 'Melaksanakan pembahasan...'
   b. Jabarkan Singkatan (WAJIB): Ubah singkatan menjadi kepanjangan resminya (Contoh: 'Kemendagri' -> 'Kementerian Dalam Negeri', 'Kemenkumham' -> 'Kementerian Hukum dan HAM', 'TA' -> 'Tahun Anggaran').
   c. Format Waktu & Tanda Kurung: Hilangkan tanda kurung. Ubah '(Hari Ke-1)' menjadi 'pada hari pertama', '(Hari Ke-2)' menjadi 'pada hari kedua', dst. Lebur tanggal di dalam kurung menjadi kalimat utuh di akhir.

CONTOH ACUAN (FEW-SHOT):
- Input: 'Nota Dinas Direktur SUPD IV ke Mendagri terkait Penyampaian Rancangan SE SPPG Satgas MBG'
  Output perbaikan: 'Menyusun rancangan nota dinas perihal penyampaian Rancangan Surat Edaran SPPG Satgas MBG kepada Menteri Dalam Negeri.'
- Input: 'Pelaksanaan Rapat Harmonisasi Rancangan PermenPANRB tentang Jabatan Fungsional (Kemenkumham)'
  Output perbaikan: 'Melaksanakan rapat harmonisasi rancangan PermenPANRB tentang Jabatan Fungsional bersama Kementerian Hukum dan HAM.'
- Input: 'Pelaksanaan Rapat Koordinasi Antar Komponen Kemendagri Penyusunan Rencana Kerja TA 2027 (Hari Ke-1)'
  Output perbaikan: 'Menyiapkan bahan dalam rangka rapat koordinasi antar komponen Kementerian Dalam Negeri dalam rangka penyusunan Rencana Kerja Tahun Anggaran 2027 pada hari pertama.'

OUTPUT HANYA JSON MURNI TANPA MARKDOWN: {{"uraian_tugas": "...", "perbaikan": "..."}}"""


def panggil_groq_ai(keterangan_pekerjaan: str, uraian_tugas_existing: str = "") -> Dict[str, str]:
    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY tidak ditemukan di environment.")

    url = "https://api.groq.com/openai/v1/chat/completions"
    user_message = f"Keterangan Pekerjaan: {keterangan_pekerjaan}"
    if uraian_tugas_existing and "Error" not in uraian_tugas_existing and uraian_tugas_existing.strip():
        user_message += f"\n(Catatan: Uraian Tugas sebelumnya adalah: {uraian_tugas_existing}. Koreksi jika tidak sesuai dengan panduan pemetaan di atas.)"

    payload = {
        "model": "openai/gpt-oss-120b",
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message}
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.1
    }

    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }

    for attempt in range(1, 4):
        try:
            res = requests.post(url, headers=headers, json=payload, timeout=20)
            if res.status_code == 200:
                data = res.json()
                content = data["choices"][0]["message"]["content"].strip()
                parsed = json.loads(content)
                
                uraian_hasil = parsed.get("uraian_tugas") or "Melaksanakan tugas kedinasan lain yang diberikan oleh atasan baik secara tertulis maupun lisan"
                perbaikan_hasil = parsed.get("perbaikan") or keterangan_pekerjaan
                
                # Guardrail Formatting
                perbaikan_hasil = " ".join(perbaikan_hasil.split()).strip()
                if perbaikan_hasil:
                    perbaikan_hasil = perbaikan_hasil[0].upper() + perbaikan_hasil[1:]
                    if not perbaikan_hasil.endswith("."):
                        perbaikan_hasil += "."
                        
                return {
                    "uraian_tugas": uraian_hasil,
                    "perbaikan": perbaikan_hasil
                }
            elif res.status_code == 429:
                time.sleep(3 * attempt)
            else:
                return {"error": f"Error API Groq: {res.status_code} - {res.text}"}
        except Exception as e:
            time.sleep(2 * attempt)

    return {"error": "Error: Timeout/Rate limit pada Groq API"}


def proses_spreadsheet(tab_name: str = "Oktober", dry_run: bool = False):
    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    print(f"Membuka Google Spreadsheet tab '{tab_name}'...", flush=True)
    creds = service_account.Credentials.from_service_account_file(
        SA_FILE, scopes=["https://www.googleapis.com/auth/spreadsheets"]
    )
    service = build("sheets", "v4", credentials=creds)

    res = service.spreadsheets().values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{tab_name}!A1:E300"
    ).execute()

    values = res.get("values", [])
    if len(values) < 2:
        print("Tidak ada data yang ditemukan di sheet.")
        return

    print(f"Total baris ditemukan: {len(values) - 1}", flush=True)
    updates = []
    diproses = 0

    for idx, row in enumerate(values[1:], start=2):
        uraian_tugas = row[0].strip() if len(row) > 0 else ""
        keterangan = row[3].strip() if len(row) > 3 else ""
        perbaikan = row[4].strip() if len(row) > 4 else ""

        # Hanya proses baris yang memiliki Keterangan Pekerjaan (Kolom D)
        if keterangan:
            butuh_kolom_a = (not uraian_tugas or "Error" in uraian_tugas)
            butuh_kolom_e = (not perbaikan or "Error" in perbaikan)

            if butuh_kolom_a or butuh_kolom_e:
                print(f"Memproses baris {idx}: {keterangan[:50]}...", flush=True)
                hasil = panggil_groq_ai(keterangan, uraian_tugas)

                if "error" in hasil:
                    print(f"  ❌ Error: {hasil['error']}", flush=True)
                else:
                    new_uraian = hasil["uraian_tugas"] if butuh_kolom_a else uraian_tugas
                    new_perbaikan = hasil["perbaikan"] if butuh_kolom_e else perbaikan
                    print(f"  ✅ Hasil: {new_uraian[:35]} | {new_perbaikan[:50]}", flush=True)

                    if not dry_run:
                        # Update baris di Google Sheets
                        if butuh_kolom_a:
                            service.spreadsheets().values().update(
                                spreadsheetId=SPREADSHEET_ID,
                                range=f"{tab_name}!A{idx}",
                                valueInputOption="USER_ENTERED",
                                body={"values": [[new_uraian]]}
                            ).execute()
                        if butuh_kolom_e:
                            service.spreadsheets().values().update(
                                spreadsheetId=SPREADSHEET_ID,
                                range=f"{tab_name}!E{idx}",
                                valueInputOption="USER_ENTERED",
                                body={"values": [[new_perbaikan]]}
                            ).execute()
                    diproses += 1
                    time.sleep(1.2)

    print(f"\nSelesai! Berhasil memproses {diproses} baris.", flush=True)


if __name__ == "__main__":
    tab = sys.argv[1] if len(sys.argv) > 1 else "Oktober"
    proses_spreadsheet(tab, dry_run=False)
