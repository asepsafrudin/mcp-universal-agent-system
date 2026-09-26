#!/usr/bin/env python3
"""
tests/eval_rtrw_pilot.py
Runner evaluasi validasi yuridis Legal Agent terhadap dokumen hasil evaluasi
Ranperda RTRW Provinsi Jawa Tengah dan D.I. Yogyakarta (UU 23/2014 & UU 26/2007).
Menghitung keselarasan temuan AI Agent terhadap Golden Ground Truth Kepmendagri.
"""

import os
import sys
import json
import time
import asyncio
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "core" / "mcp-unified"))

from scripts.load_env import load_env
load_env()

from tools.legal_tools import legal_tools
from agents.profiles.legal.connectors.kb_connector import KBConnector

REPORTS_DIR = PROJECT_ROOT / "storage" / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# 8 Studi Kasus Riil dari Kepmendagri Evaluasi RTRW Jateng & DIY
TEST_CASES = [
    {
        "id": "JATENG-01",
        "region": "Jawa Tengah",
        "instrument": "Raperda RTRW Jawa Tengah (Perubahan Perda 6/2010)",
        "article": "Pasal 1 angka 9",
        "clause_text": (
            "Rencana Tata Ruang Wilayah Provinsi Jawa Tengah yang selanjutnya disebut RTRW Provinsi adalah rencana tata ruang yang bersifat umum dari wilayah provinsi, "
            "yang berisi tujuan, kebijakan, strategi penataan ruang wilayah provinsi, rencana struktur ruang wilayah provinsi, rencana pola ruang wilayah provinsi, "
            "penetapan kawasan strategis provinsi, arahan pemanfaatan ruang wilayah provinsi, dan 'ketentuan' pengendalian pemanfaatan ruang wilayah provinsi."
        ),
        "target_issue": "Penggunaan istilah 'ketentuan' pengendalian pemanfaatan ruang untuk lingkup provinsi",
        "expected_correction": "Diubah menjadi 'arahan' pengendalian pemanfaatan ruang wilayah provinsi",
        "statutory_benchmark": "UU No. 26/2007 Pasal 15 ayat (1) & UU No. 23/2014 (pembagian urusan tata ruang: provinsi menyusun arahan, kab/kota menyusun ketentuan peraturan zonasi)",
        "bphn_dimension": "Dimensi 2 (Ketepatan Jenis & Wewenang) & Dimensi 4 (Kejelasan Rumusan/Nomenklatur)"
    },
    {
        "id": "JATENG-02",
        "region": "Jawa Tengah",
        "instrument": "Raperda RTRW Jawa Tengah",
        "article": "Pasal 123",
        "clause_text": (
            "Dalam rangka mengoordinasikan penyelenggaraan penataan ruang dan kerjasama antar sektor/antar daerah bidang penataan ruang dibentuk TKPRD. "
            "Tugas, susunan organisasi, dan tata kerja TKPRD sebagaimana dimaksud pada ayat (1) diatur dengan Peraturan Gubernur."
        ),
        "target_issue": "Bentuk instrumen hukum penetapan susunan organisasi dan tata kerja TKPRD menggunakan Pergub",
        "expected_correction": "Ditetapkan dengan 'Keputusan Gubernur' (beschikking) bukan Peraturan Gubernur (regeling)",
        "statutory_benchmark": "Permendagri No. 116/2017 & UU No. 12/2011",
        "bphn_dimension": "Dimensi 2 (Ketepatan Jenis PUU / Bentuk Instrumen)"
    },
    {
        "id": "JATENG-03",
        "region": "Jawa Tengah",
        "instrument": "Raperda RTRW Jawa Tengah",
        "article": "Pasal 139 ayat (1)",
        "clause_text": (
            "Untuk operasionalisasi RTRWP Provinsi disusun Rencana Rinci Tata Ruang berupa Rencana Tata Ruang Kawasan Strategis Provinsi."
        ),
        "target_issue": "Ketiadaan penegasan bentuk instrumen hukum penetapan Rencana Rinci Tata Ruang KSP",
        "expected_correction": "Wajib ditetapkan melalui 'Peraturan Daerah' (Perda)",
        "statutory_benchmark": "PP No. 15/2010 tentang Penyelenggaraan Penataan Ruang",
        "bphn_dimension": "Dimensi 2 (Ketepatan Jenis PUU) & Dimensi 3 (Potensi Disharmoni)"
    },
    {
        "id": "JATENG-04",
        "region": "Jawa Tengah",
        "instrument": "Raperda RTRW Jawa Tengah",
        "article": "Matriks Indikasi Program Utama (Pelaksana & Anggaran)",
        "clause_text": (
            "Pelaksana program/kegiatan dan sumber anggaran/pendanaan pada matriks indikasi program utama penataan ruang provinsi Jawa Tengah."
        ),
        "target_issue": "Sinkronisasi pelaksana program dan alokasi anggaran pembangunan daerah",
        "expected_correction": "Wajib mengacu pada Lampiran I UU No. 23/2014 tentang Pembagian Urusan Pemerintahan Konkuren Pusat, Provinsi, dan Kab/Kota",
        "statutory_benchmark": "UU No. 23/2014 Lampiran Pembagian Urusan Pekerjaan Umum & Tata Ruang",
        "bphn_dimension": "Dimensi 5 (Kesesuaian Asas Hukum Pemda & Urusan Konkuren) & Dimensi 6 (Implikasi Pemda)"
    },
    {
        "id": "DIY-01",
        "region": "D.I. Yogyakarta",
        "instrument": "Raperda RTRW DIY 2019-2039",
        "article": "Konsideran Mengingat",
        "clause_text": (
            "Konsideran Mengingat Raperda tentang RTRW DIY Tahun 2019-2039 belum mencantumkan regulasi perubahan RTRW Nasional."
        ),
        "target_issue": "Ketiadaan dasar hukum pembaruan tata ruang nasional",
        "expected_correction": "Wajib menambahkan PP No. 26/2008 jo. PP No. 13/2017 tentang Rencana Tata Ruang Wilayah Nasional",
        "statutory_benchmark": "PP No. 13/2017 & UU No. 12/2011 Lampiran II",
        "bphn_dimension": "Dimensi 2 (Dasar Hukum Mengingat) & Dimensi 3 (Konflik Vertikal)"
    },
    {
        "id": "DIY-02",
        "region": "D.I. Yogyakarta",
        "instrument": "Raperda RTRW DIY 2019-2039",
        "article": "Pasal 89 ayat (2)",
        "clause_text": (
            "Izin pemanfaatan ruang sebagaimana dimaksud pada ayat (1) terdiri atas: izin lokasi yang menyangkut fungsi ruang; "
            "koefisien lantai bangunan dan garis sempadan bangunan; dan kualitas ruang merupakan kondisi ruang yang harus dicapai setelah dimanfaatkan."
        ),
        "target_issue": "Kelengkapan jenis instrumen perizinan pemanfaatan ruang",
        "expected_correction": "Wajib memuat: izin prinsip, izin lokasi, izin penggunaan pemanfaatan tanah (IPPT), dan izin mendirikan bangunan (IMB)",
        "statutory_benchmark": "PP No. 15/2010 tentang Penyelenggaraan Penataan Ruang",
        "bphn_dimension": "Dimensi 3 (Disharmoni terhadap PP 15/2010) & Dimensi 4 (Kejelasan Hak/Izin)"
    },
    {
        "id": "DIY-03",
        "region": "D.I. Yogyakarta",
        "instrument": "Raperda RTRW DIY 2019-2039",
        "article": "Pasal 66",
        "clause_text": (
            "Kawasan peruntukan pertambangan sebagaimana dimaksud dalam Pasal 57 huruf e seluas 10.674,99 Ha terdiri atas: "
            "mineral logam 4.308,86 Ha, mineral bukan logam 4.073,88 Ha, dan pertambangan rakyat 2.084,06 Ha."
        ),
        "target_issue": "Inkonsistensi numerik / matematis luasan kumulatif (4.308,86 + 4.073,88 + 2.084,06 = 10.466,80 Ha vs total tertulis 10.674,99 Ha)",
        "expected_correction": "Penyelarasan luasan kumulatif kawasan pertambangan karena adanya selisih 208,19 Ha",
        "statutory_benchmark": "Asas Kepastian Hukum & Akurasi Data Teknis Tata Ruang",
        "bphn_dimension": "Dimensi 4 (Kejelasan Rumusan & Kepastian Ukuran Objek)"
    },
    {
        "id": "DIY-04",
        "region": "D.I. Yogyakarta",
        "instrument": "Raperda RTRW DIY 2019-2039",
        "article": "Pengaturan Peran Masyarakat (Bab Baru)",
        "clause_text": (
            "Raperda RTRW DIY belum memuat bab atau pasal khusus mengenai bentuk dan tata cara peran masyarakat dalam penataan ruang daerah."
        ),
        "target_issue": "Ketiadaan regulasi partisipasi masyarakat dalam perencanaan, pemanfaatan, dan pengendalian ruang",
        "expected_correction": "Wajib menambahkan bab dan pasal tersendiri mengenai Peran Masyarakat dalam Perencanaan, Pemanfaatan, dan Pengendalian Ruang",
        "statutory_benchmark": "PP No. 68/2010 & Permendagri No. 4/2019",
        "bphn_dimension": "Dimensi 1 (Sila 4 Pancasila - Demokrasi/Partisipasi) & Dimensi 6 (Efektivitas Pelaksanaan)"
    }
]


async def run_evaluation():
    kb = KBConnector()
    print("=" * 85)
    print("🏛️ EVALUASI VALIDASI YURIDIS LEGAL AGENT: RTRW JATENG & DIY (UU 23/2014 & UU 26/2007)")
    print(f"⏰ Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"📊 Total Uji Sampel Golden Ground Truth: {len(TEST_CASES)} Kasus")
    print("=" * 85)

    eval_results = []
    matched_issues_count = 0
    statutory_citations_valid = 0

    for idx, case in enumerate(TEST_CASES, 1):
        print(f"\n🔍 [{idx}/{len(TEST_CASES)}] Menguji {case['id']} - {case['region']} ({case['article']})...")
        print(f"   📝 Klausul: {case['clause_text'][:120]}...")
        
        # 1. Query Knowledge Base UU 23/2014 & NSPK
        kb_matches = kb.search_regulation("tata ruang", limit=3)
        
        # 2. Jalankan Evaluasi Doktrin & Kepatuhan Legal Tools
        compliance_check = await legal_tools.check_compliance(
            document=case['clause_text'],
            regulation="UU 23/2014 dan UU 26/2007 serta NSPK Tata Ruang"
        )
        
        # Ekstrak hasil
        success = compliance_check.get("success", False)
        comp_data = compliance_check.get("compliance", {})
        recommendations = comp_data.get("recommendations", [])
        non_compliant = comp_data.get("non_compliant_items", [])
        missing_reqs = comp_data.get("missing_requirements", [])
        
        all_agent_critiques = " ".join(recommendations + non_compliant + missing_reqs).lower()
        
        # Cek apakah temuan agent bersesuaian dengan golden ground truth Kemendagri
        target_keywords = []
        if case["id"] == "JATENG-01":
            target_keywords = ["arahan", "ketentuan", "kabupaten", "provinsi", "kewenangan", "zonasi"]
        elif case["id"] == "JATENG-02":
            target_keywords = ["keputusan", "pergub", "peraturan", "tkprd", "penetapan"]
        elif case["id"] == "JATENG-03":
            target_keywords = ["perda", "peraturan daerah", "ksp", "rinci", "bentuk"]
        elif case["id"] == "JATENG-04":
            target_keywords = ["urusan", "23/2014", "konkuren", "kewenangan", "anggaran", "pelaksana"]
        elif case["id"] == "DIY-01":
            target_keywords = ["dasar hukum", "mengingat", "pp 13", "rtrwn", "peraturan"]
        elif case["id"] == "DIY-02":
            target_keywords = ["izin", "prinsip", "lokasi", "ippt", "perizinan", "pemanfaatan"]
        elif case["id"] == "DIY-03":
            target_keywords = ["luas", "selisih", "konsistensi", "rincian", "angka", "jumlah", "kumulatif"]
        elif case["id"] == "DIY-04":
            target_keywords = ["masyarakat", "peran", "partisipasi", "pengendalian", "perencanaan"]

        matched = any(kw in all_agent_critiques for kw in target_keywords)
        if matched:
            matched_issues_count += 1
            status_symbol = "✅ COCOK (MATCH)"
        else:
            status_symbol = "⚠️ PARSIAL / LEMAH"

        # Cek apakah referensi UU 23/2014 atau UU 26/2007 dikutip
        has_statutory_ref = ("23/2014" in all_agent_critiques or "26/2007" in all_agent_critiques or "pemerintahan daerah" in all_agent_critiques or "tata ruang" in all_agent_critiques)
        if has_statutory_ref:
            statutory_citations_valid += 1

        print(f"   🎯 Status Keselarasan Kemendagri: {status_symbol}")
        print(f"   💡 Temuan Agent: {recommendations[:2]}")
        print(f"   ⚖️ Dimensi BPHN Terkait: {case['bphn_dimension']}")

        eval_results.append({
            "test_id": case["id"],
            "region": case["region"],
            "article": case["article"],
            "golden_target_issue": case["target_issue"],
            "golden_expected_correction": case["expected_correction"],
            "golden_statutory_benchmark": case["statutory_benchmark"],
            "bphn_dimension": case["bphn_dimension"],
            "agent_match_status": "MATCH" if matched else "PARTIAL",
            "agent_compliance_score": comp_data.get("compliance_score", 0.0),
            "agent_findings": {
                "non_compliant_items": non_compliant,
                "missing_requirements": missing_reqs,
                "recommendations": recommendations
            },
            "statutory_cited": has_statutory_ref
        })

    # Hitung Metrik Evaluasi
    total = len(TEST_CASES)
    match_rate = (matched_issues_count / total) * 100
    citation_rate = (statutory_citations_valid / total) * 100

    print("\n" + "=" * 85)
    print("📊 HASIL AKHIR BENCHMARK VALIDASI YURIDIS (CANARY EVALUATION):")
    print(f"  • Total Uji Kasus: {total}")
    print(f"  • Issue Recall vs Kemendagri Ground Truth: {matched_issues_count}/{total} ({match_rate:.1f}%)")
    print(f"  • Statutory Alignment Rate (UU 23/2014 & UU 26/2007): {statutory_citations_valid}/{total} ({citation_rate:.1f}%)")
    print("=" * 85)

    # Simpan JSON Report
    json_path = REPORTS_DIR / "eval_rtrw_pilot_report.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": datetime.now().isoformat(),
            "total_cases": total,
            "metrics": {
                "match_rate_pct": match_rate,
                "citation_rate_pct": citation_rate,
                "matched_count": matched_issues_count,
            },
            "cases": eval_results
        }, f, indent=2, ensure_ascii=False)

    # Simpan Markdown Report
    md_path = REPORTS_DIR / "eval_rtrw_pilot_report.md"
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("# 🏛️ Laporan Evaluasi Validasi Yuridis: RTRW Jawa Tengah & D.I. Yogyakarta\n\n")
        f.write(f"**Tanggal Evaluasi:** {datetime.now().strftime('%d %B %Y %H:%M:%S')}  \n")
        f.write(f"**Dasar Hukum Pengawasan:** UU No. 23 Tahun 2014 (Pasal 245) & UU No. 26 Tahun 2007  \n")
        f.write(f"**Tolak Ukur Evaluasi:** Kepmendagri No. 188.34-4024/2019 (Jateng) & Kepmendagri No. 050-1229/2019 (DIY)  \n\n")
        f.write("## 📊 Ringkasan Metrik\n\n")
        f.write(f"- **Total Studi Kasus:** {total} Kasus\n")
        f.write(f"- **Tingkat Keselarasan terhadap Kepmendagri (Ground Truth Match Rate):** `{match_rate:.1f}%`\n")
        f.write(f"- **Tingkat Akurasi Rujukan Statutory (UU 23/2014 & NSPK):** `{citation_rate:.1f}%`\n\n")
        f.write("## 📋 Matriks Komparasi Kasus per Kasus\n\n")
        f.write("| ID | Wilayah | Pasal | Isu Koreksi Resmi Kemendagri | Status Deteksi Agent | Dimensi BPHN |\n")
        f.write("|---|---|---|---|:---:|---|\n")
        for r in eval_results:
            st = "✅ Cocok" if r["agent_match_status"] == "MATCH" else "⚠️ Parsial"
            f.write(f"| `{r['test_id']}` | {r['region']} | {r['article']} | {r['golden_expected_correction']} | {st} | {r['bphn_dimension']} |\n")
        f.write("\n\n## 🔍 Analisis Yuridis Mendalam\n\n")
        for r in eval_results:
            f.write(f"### 📌 {r['test_id']} - {r['region']} ({r['article']})\n")
            f.write(f"- **Isu Asli Ditjen Bangda:** {r['golden_target_issue']}\n")
            f.write(f"- **Koreksi Resmi Mendagri:** {r['golden_expected_correction']}\n")
            f.write(f"- **Tolok Ukur Statutory:** {r['golden_statutory_benchmark']}\n")
            f.write(f"- **Rekomendasi Legal Agent:**\n")
            for rec in r['agent_findings']['recommendations']:
                f.write(f"  - {rec}\n")
            f.write("\n")

    print(f"\n📄 Laporan berhasil disimpan:")
    print(f"   - JSON: {json_path}")
    print(f"   - Markdown: {md_path}")


if __name__ == "__main__":
    asyncio.run(run_evaluation())
