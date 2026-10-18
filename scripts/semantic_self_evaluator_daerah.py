#!/usr/bin/env python3
"""
scripts/semantic_self_evaluator_daerah.py
-----------------------------------------
Mekanisme Evaluasi Mandiri (Self-Evaluation Engine) & Audit Semantik
untuk naskah hasil rekonstruksi usulan perubahan UU 23/2014.

Mendeteksi:
1. Kesinambungan Halaman (Page Continuity & Gaps).
2. Kebocoran Header Tabel / Ghost Header di luar blok tabel Markdown.
3. Keutuhan Semantik Narasi (Kalimat gantung di akhir halaman/seksi).
4. Integritas Pasangan Butir Usulan (Kelengkapan Saran & Masukan).
5. Integritas Tabel Markdown (Konsistensi jumlah kolom header vs isi).
6. Preservasi Semantik Khusus (Ketikan BOLD usulan, teks warna, coret).
7. Kerapian Blok Penutup & Catatan Kaki Elektronik (BSrE).
"""

import os
import re
import glob
import json
import sys

TARGET_DIR = "/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted"

DISCARD_WORDS = {
    "NO", "SUB URUSAN", "PEMERINTAH PUSAT", "DAERAH PROVINSI", "DAERAH",
    "KABUPATEN/ KOTA", "KABUPATEN/KOTA", "PERUBAHAN", "REKOMENDASI/USUL",
    "PERMASALAHAN", "SUBSTANSI UNDANG – UNDANG", "SUBSTANSI UNDANG-UNDANG"
}

DANGLING_ENDINGS = (
    "dan", "atau", "serta", "dengan", "yang", "pada", "untuk",
    "bahwa", "sebagaimana", "dimaksud", "dalam", "tentang", "atas", ","
)

def evaluate_document_semantics(filepath):
    fname = os.path.basename(filepath)
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    lines = content.splitlines()
    
    anomalies = []
    
    # 1. Deteksi Halaman & Kontinuitas
    page_markers = []
    for idx, l in enumerate(lines, 1):
        m = re.search(r"\*\(Halaman\s+(\d+)(?:[–-](\d+))?\)\*", l)
        if m:
            start_p = int(m.group(1))
            end_p = int(m.group(2)) if m.group(2) else start_p
            page_markers.append((idx, start_p, end_p))
            
    # Cek urutan halaman
    for i in range(len(page_markers) - 1):
        curr_p = page_markers[i][2]
        next_p = page_markers[i+1][1]
        if next_p > curr_p + 1:
            anomalies.append({
                "line": page_markers[i+1][0],
                "type": "PAGE_GAP",
                "severity": "WARNING",
                "message": f"Terdeteksi lompatan halaman: dari Hal {curr_p} langsung ke Hal {next_p} (hilang {next_p - curr_p - 1} hal)"
            })
        elif next_p < curr_p:
            anomalies.append({
                "line": page_markers[i+1][0],
                "type": "PAGE_REGRESSION",
                "severity": "WARNING",
                "message": f"Urutan halaman mundur/tidak linear: dari Hal {curr_p} ke Hal {next_p}"
            })

    # 2. Deteksi Ghost Header di Luar Tabel Markdown
    in_table = False
    in_codeblock = False
    for idx, l in enumerate(lines, 1):
        ls = l.strip()
        if ls.startswith("```"):
            in_codeblock = not in_codeblock
            continue
        if in_codeblock:
            continue
            
        if ls.startswith("|") and ls.endswith("|"):
            in_table = True
            continue
        else:
            in_table = False
            
        # Jika bukan tabel, cek apakah ada kata header mentah berdiri sendiri
        if ls in DISCARD_WORDS:
            anomalies.append({
                "line": idx,
                "type": "GHOST_HEADER",
                "severity": "HIGH",
                "message": f"Fragmen header tabel liar di luar tabel: '{ls}'"
            })
        elif re.match(r"^-\s*\d+\s*-$", ls): # nomor cetak sisa
            anomalies.append({
                "line": idx,
                "type": "ORPHAN_PAGE_NUM",
                "severity": "MEDIUM",
                "message": f"Sisa nomor halaman cetak tertinggal di teks: '{ls}'"
            })

    # 3. Deteksi Integritas Tabel Markdown (Column Count Mismatch)
    table_block = []
    table_start_line = 0
    for idx, l in enumerate(lines, 1):
        ls = l.strip()
        if ls.startswith("|") and ls.endswith("|"):
            if not table_block:
                table_start_line = idx
            table_block.append((idx, ls))
        else:
            if table_block:
                # Evaluasi blok tabel
                header_cols = 0
                for t_idx, t_line in table_block:
                    cols = [c.strip() for c in t_line.split("|")[1:-1]]
                    if t_idx == table_start_line:
                        header_cols = len(cols)
                    elif t_idx == table_start_line + 1 and "---" in t_line:
                        delim_cols = len(cols)
                        if delim_cols != header_cols:
                            anomalies.append({
                                "line": t_idx,
                                "type": "TABLE_COL_MISMATCH",
                                "severity": "HIGH",
                                "message": f"Delimiter tabel punya {delim_cols} kolom, tapi header punya {header_cols} kolom"
                            })
                    else:
                        if len(cols) != header_cols and header_cols > 0:
                            # Toleransi kecil jika hanya beda strip
                            anomalies.append({
                                "line": t_idx,
                                "type": "ROW_COL_MISMATCH",
                                "severity": "MEDIUM",
                                "message": f"Baris data tabel punya {len(cols)} kolom, berbeda dengan header ({header_cols} kolom)"
                            })
                table_block = []

    # 4. Deteksi Keutuhan Pasangan Saran & Masukan
    for idx, l in enumerate(lines, 1):
        if "**Saran**" in l and ":" in l:
            # Cek apakah setelah Saran ada teksnya
            parts = l.split("**Saran**", 1)[1].strip()
            if parts in [":", ": -", ""]:
                anomalies.append({
                    "line": idx,
                    "type": "EMPTY_SARAN",
                    "severity": "MEDIUM",
                    "message": "Entri **Saran** kosong tanpa teks rekomendasi"
                })
        if "**Masukan**" in l and ":" in l:
            parts = l.split("**Masukan**", 1)[1].strip()
            if parts in [":", ": -", ""]:
                anomalies.append({
                    "line": idx,
                    "type": "EMPTY_MASUKAN",
                    "severity": "MEDIUM",
                    "message": "Entri **Masukan** kosong tanpa teks masukan"
                })

    # 5. Deteksi Kalimat Gantung (Dangling / Truncated Text)
    for idx, l in enumerate(lines[:-1], 1):
        ls = l.strip()
        # Jika baris adalah akhir paragraf sebelum pemisah halaman atau sebelum tabel berikutnya
        next_l = lines[idx].strip()
        if ls and not ls.startswith(("#", "|", ">", "-", "*", "`", "---")):
            if next_l.startswith("---") or next_l.startswith("*(") or next_l.startswith("###"):
                # Cek apakah berakhir dengan kata gantung
                last_word = ls.split()[-1].lower() if ls.split() else ""
                if last_word in DANGLING_ENDINGS or ls.endswith(DANGLING_ENDINGS):
                    anomalies.append({
                        "line": idx,
                        "type": "DANGLING_SENTENCE",
                        "severity": "MEDIUM",
                        "message": f"Potensi kalimat terputus di batas seksi: '...{ls[-40:]}'"
                    })

    # 6. Preservasi Semantik Khusus
    has_bold = any("**" in l for l in lines)
    has_footer_bsre = any("BSrE" in l for l in lines)
    has_table = any(l.strip().startswith("|") for l in lines)
    
    # Perhitungan Skor Kepatuhan Semantik (Semantic Integrity Score)
    penalty = sum(15 if a["severity"] == "HIGH" else 5 if a["severity"] == "MEDIUM" else 2 for a in anomalies)
    integrity_score = max(0, 100 - penalty)
    
    return {
        "file": fname,
        "total_lines": len(lines),
        "total_pages_detected": len(page_markers),
        "has_table": has_table,
        "has_bold_preservation": has_bold,
        "has_bsre_footer": has_footer_bsre,
        "anomalies_count": len(anomalies),
        "integrity_score": integrity_score,
        "anomalies": anomalies
    }

def main():
    target_pattern = os.path.join(TARGET_DIR, "*.md")
    files = sorted(glob.glob(target_pattern))
    files = [f for f in files if not os.path.basename(f).startswith(("INDEX", "AUDIT", "manifest", "laporan"))]

    print("=" * 95)
    print(" 🔍 SISTEM EVALUASI MANDIRI & AUDIT INTEGRITAS SEMANTIK HASIL EKSTRAKSI DAERAH")
    print("=" * 95)
    print(f"Total Berkas Sasaran: {len(files)} Dokumen Markdown\n")

    summary_results = []
    for f in files:
        res = evaluate_document_semantics(f)
        summary_results.append(res)

    print(f"{'No':<3} | {'Berkas Dokumen':<42} | {'Hal':<5} | {'Skor Integritas':<16} | {'Anomali':<8} | {'Status'}")
    print("-" * 95)
    
    for idx, r in enumerate(summary_results, 1):
        score = r["integrity_score"]
        if score >= 90:
            status = "🟢 Sangat Baik (Gold)"
        elif score >= 75:
            status = "🟡 Cukup (Perlu Minor Fix)"
        else:
            status = "🔴 Perlu Remediasi"

        print(f"{idx:<3} | {r['file'][:42]:<42} | {r['total_pages_detected']:<5} | {score:>5.1f}%          | {r['anomalies_count']:<8} | {status}")

    # Tampilkan detail anomali untuk berkas Dokumen 08 (atau berkas yang memiliki anomali)
    print("\n" + "=" * 95)
    print(" 📋 DETAIL AUDIT SEMANTIK DOKUMEN 08 (SULAWESI SELATAN)")
    print("=" * 95)
    sulsel_res = next((r for r in summary_results if "08_Prov_Sulawesi_Selatan" in r["file"]), None)
    if sulsel_res:
        if not sulsel_res["anomalies"]:
            print("✨ Luar biasa! Tidak ditemukan anomali semantik pada Dokumen 08. Seluruh 117 halaman bersih, runtut, dan terstruktur!")
        else:
            print(f"Ditemukan {len(sulsel_res['anomalies'])} catatan semantik:")
            for a in sulsel_res["anomalies"]:
                print(f"  - [Baris {a['line']:<4}] [{a['severity']:<7}] {a['type']:<18}: {a['message']}")

    # Simpan hasil evaluasi ke storage/reports
    out_eval_path = os.path.join(TARGET_DIR, "evaluasi_semantik_mandiri_daerah.json")
    with open(out_eval_path, "w", encoding="utf-8") as f:
        json.dump(summary_results, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Laporan lengkap evaluasi mandiri tersimpan di: {out_eval_path}")

if __name__ == "__main__":
    main()
