"""
Processor Logbook SIKERJA Kemendagri via Groq AI
Mengimplementasikan logika pemetaan tugas presisi dan standarisasi EYD birokrasi
langsung ke Google Spreadsheet 'Laporan sikerja 2026' (atau berkas JSON lokal).
"""

import json
import os
import time
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import requests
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


def normalisasi_urai(teks: str) -> str:
    """Normalisasi teks uraian untuk perbandingan (huruf kecil, spasi rapat)."""

    return " ".join(str(teks or "").lower().split()).rstrip(". ")


def validasi_uraian(kandidat: str, daftar: Sequence[str] = None) -> Optional[str]:
    """Pastikan keluaran model benar-benar salah satu opsi SKP (fail-closed).

    Kembalikan entri kanonik dari ``DAFTAR_TUGAS`` atau ``None`` bila tidak ada
    kecocokan yang cukup yakin (persis, atau kemiripan >= 0.97 dan unik).
    """

    opsi_daftar = list(daftar or DAFTAR_TUGAS)
    target = normalisasi_urai(kandidat)
    if not target:
        return None

    for opsi in opsi_daftar:
        if normalisasi_urai(opsi) == target:
            return opsi

    skor = sorted(
        (
            (SequenceMatcher(None, target, normalisasi_urai(opsi)).ratio(), opsi)
            for opsi in opsi_daftar
        ),
        key=lambda item: item[0],
        reverse=True,
    )
    if not skor:
        return None
    terbaik, opsi_terbaik = skor[0]
    kedua = skor[1][0] if len(skor) > 1 else 0.0
    if terbaik >= 0.97 and (terbaik - kedua) > 0.02:
        return opsi_terbaik
    return None


def rapikan_perbaikan(teks: str, fallback: str = "") -> str:
    """Rapikan narasi perbaikan: spasi, huruf kapital awal, dan titik akhir."""

    hasil = " ".join(str(teks or "").split()).strip()
    if not hasil:
        hasil = " ".join(str(fallback or "").split()).strip()
    if not hasil:
        return ""
    hasil = hasil[0].upper() + hasil[1:]
    if not hasil.endswith((".", "!", "?")):
        hasil += "."
    return hasil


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
                
                uraian_valid = validasi_uraian(parsed.get("uraian_tugas", ""))
                if uraian_valid is None:
                    return {
                        "error": "uraian tugas dari model di luar DAFTAR_TUGAS (fail-closed)",
                        "kandidat": str(parsed.get("uraian_tugas", ""))[:120],
                    }

                return {
                    "uraian_tugas": uraian_valid,
                    "perbaikan": rapikan_perbaikan(parsed.get("perbaikan", ""), keterangan_pekerjaan),
                }
            elif res.status_code == 429:
                time.sleep(3 * attempt)
            else:
                return {"error": f"Error API Groq: {res.status_code} - {res.text}"}
        except Exception:
            time.sleep(2 * attempt)

    return {"error": "Error: Timeout/Rate limit pada Groq API"}


def proses_spreadsheet(
    tab_name: str = "Oktober",
    dry_run: bool = True,
    limit: Optional[int] = None,
    report_dir: Optional[str] = "/home/aseps/MCP/storage/sikerja/reports",
) -> Dict[str, Any]:
    """Isi kolom A & E tab tertentu; **dry-run** kecuali diminta menulis.

    Penulisan memakai ``values.batchUpdate`` sehingga kolom A dan E satu baris
    dikirim dalam satu permintaan (menghindari baris setengah jadi).
    """

    from google.oauth2 import service_account
    from googleapiclient.discovery import build

    print(f"Membuka Google Spreadsheet tab '{tab_name}'...", flush=True)
    creds = service_account.Credentials.from_service_account_file(
        SA_FILE, scopes=["https://www.googleapis.com/auth/spreadsheets"]
    )
    service = build("sheets", "v4", credentials=creds)

    res = service.spreadsheets().values().get(
        spreadsheetId=SPREADSHEET_ID, range=f"{tab_name}!A1:E300"
    ).execute()

    values = res.get("values", [])
    ringkas = {
        "tab": tab_name,
        "mode": "apply" if not dry_run else "dry-run",
        "total_baris": max(len(values) - 1, 0),
        "diproses": 0,
        "tanpa_keterangan": 0,
        "tidak_perlu": 0,
        "uraian_invalid": 0,
        "gagal_api": 0,
    }
    detail: List[Dict[str, Any]] = []

    if len(values) < 2:
        print("Tidak ada data yang ditemukan di sheet.", flush=True)
        return ringkas

    for idx, row in enumerate(values[1:], start=2):
        if limit is not None and ringkas["diproses"] >= limit:
            break

        uraian_tugas = row[0].strip() if len(row) > 0 else ""
        keterangan = row[3].strip() if len(row) > 3 else ""
        perbaikan = row[4].strip() if len(row) > 4 else ""

        if not keterangan:
            ringkas["tanpa_keterangan"] += 1
            continue

        butuh_kolom_a = not uraian_tugas or "Error" in uraian_tugas
        butuh_kolom_e = not perbaikan or "Error" in perbaikan
        if not (butuh_kolom_a or butuh_kolom_e):
            ringkas["tidak_perlu"] += 1
            continue

        print(f"Memproses baris {idx}: {keterangan[:50]}...", flush=True)
        hasil = panggil_groq_ai(keterangan, uraian_tugas)

        if "error" in hasil:
            ringkas["uraian_invalid" if "DAFTAR_TUGAS" in hasil["error"] else "gagal_api"] += 1
            print(f"  GAGAL: {hasil['error']}", flush=True)
            detail.append({"baris": idx, "status": "GAGAL", "alasan": str(hasil["error"])[:160]})
            continue

        new_uraian = hasil["uraian_tugas"] if butuh_kolom_a else uraian_tugas
        new_perbaikan = hasil["perbaikan"] if butuh_kolom_e else perbaikan
        print(f"  OK: {new_uraian[:35]} | {new_perbaikan[:50]}", flush=True)

        if not dry_run:
            data = []
            if butuh_kolom_a:
                data.append({"range": f"{tab_name}!A{idx}", "values": [[new_uraian]]})
            if butuh_kolom_e:
                data.append({"range": f"{tab_name}!E{idx}", "values": [[new_perbaikan]]})
            service.spreadsheets().values().batchUpdate(
                spreadsheetId=SPREADSHEET_ID,
                body={"valueInputOption": "USER_ENTERED", "data": data},
            ).execute()

        ringkas["diproses"] += 1
        detail.append(
            {
                "baris": idx,
                "status": "OK" if not dry_run else "DRY_RUN",
                "uraian": new_uraian,
                "perbaikan": new_perbaikan,
            }
        )
        time.sleep(1.2)

    ringkas["detail"] = detail
    _tulis_laporan(ringkas, report_dir)
    print(f"\nSelesai ({ringkas['mode']}): {ringkas}", flush=True)
    return ringkas

def _tulis_laporan(ringkas: Dict[str, Any], report_dir: Optional[str]) -> None:
    """Simpan ringkasan ke storage (JSON + Markdown)."""

    if not report_dir:
        return
    target = Path(report_dir)
    target.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    json_path = target / f"groq-{stamp}.json"
    md_path = target / f"groq-{stamp}.md"
    json_path.write_text(json.dumps(ringkas, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        "# Ringkasan Groq Logbook SIKERJA",
        "",
        f"- **Tab:** {ringkas['tab']}",
        f"- **Mode:** {ringkas['mode']}",
        f"- **Total baris:** {ringkas['total_baris']}",
        f"- **Diproses:** {ringkas['diproses']}",
        f"- **Tanpa keterangan:** {ringkas['tanpa_keterangan']}",
        f"- **Tidak perlu diubah:** {ringkas['tidak_perlu']}",
        f"- **Uraian di luar daftar:** {ringkas['uraian_invalid']}",
        f"- **Gagal API:** {ringkas['gagal_api']}",
    ]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Laporan: {json_path}", flush=True)


def main(argv: Optional[List[str]] = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Pengisi logbook SIKERJA via Groq AI")
    parser.add_argument("--tab", default="Oktober", help="Nama tab spreadsheet")
    parser.add_argument(
        "--apply", action="store_true", help="Tulis ke spreadsheet (bawaan: dry-run)"
    )
    parser.add_argument("--limit", type=int, default=None, help="Batasi jumlah baris yang diproses")
    parser.add_argument(
        "--report-dir", default="/home/aseps/MCP/storage/sikerja/reports", help="Direktori laporan"
    )
    args = parser.parse_args(argv)

    if not GROQ_API_KEY:
        print("[FATAL] GROQ_API_KEY tidak ditemukan; isi config/env/.env.ai", flush=True)
        return 3

    if not args.apply:
        print("Mode dry-run: tidak ada penulisan ke spreadsheet (tambahkan --apply).", flush=True)
    proses_spreadsheet(
        args.tab, dry_run=not args.apply, limit=args.limit, report_dir=args.report_dir
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
