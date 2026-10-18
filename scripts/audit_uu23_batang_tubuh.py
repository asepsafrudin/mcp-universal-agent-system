#!/usr/bin/env python3
"""
audit_uu23_batang_tubuh.py — Audit Forensik & Verifikasi Lossless Batang Tubuh UU 23/2014.
Mengevaluasi:
1. Integritas struktural (Konsiderans, 27 Bab, 411 Pasal, Penjelasan).
2. Deteksi kebocoran kata penuntun/catchwords (misal: "Mengingat . . .", "4. Dewan . . .") dari PDF otentik BPK RI.
3. Rekonsiliasi konsistensi antara PDF otentik, file master JSON, dan database PostgreSQL (uu23_*).
"""

import os
import sys
import json
import re
from pathlib import Path

# Setup paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
PDF_PATH = PROJECT_ROOT / "storage" / "raw_documents" / "uu23_regulasi_pdf" / "UU_Nomor_23_Tahun_2014.pdf"
JSON_ASLI_PATH = PROJECT_ROOT / "storage" / "reports" / "uu23_2014_naskah_asli.json"
REPORT_OUTPUT_PATH = PROJECT_ROOT / "storage" / "reports" / "audit_batang_tubuh_results.json"

try:
    import fitz  # PyMuPDF
except ImportError:
    print("[ERROR] PyMuPDF (fitz) belum terinstall di environment.")
    sys.exit(1)

try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    HAVE_PSYCOPG2 = True
except ImportError:
    HAVE_PSYCOPG2 = False


def load_env_db():
    env_file = PROJECT_ROOT / "config" / "env" / ".env.core"
    env_vars = {}
    if env_file.exists():
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    env_vars[k.strip()] = v.strip().strip("'\"")
    return env_vars


def audit_json_batang_tubuh(json_data):
    """Memeriksa integritas naskah asli di file master JSON."""
    results = {
        "metadata_check": {},
        "bab_check": {"total": 0, "expected": 27, "valid": False, "bab_numbers": []},
        "pasal_check": {
            "total": 0,
            "expected": 411,
            "valid": False,
            "missing_pasal": [],
            "duplicate_pasal": [],
            "pasal_numbers": []
        },
        "penjelasan_check": {
            "penjelasan_umum_present": False,
            "penjelasan_umum_length": 0,
            "total_pasal_with_penjelasan": 0,
            "total_pasal_missing_penjelasan": 0
        },
        "catchwords_leakage": {
            "total_leaks": 0,
            "affected_articles": [],
            "affected_sections": [],
            "samples": []
        }
    }

    meta = json_data.get("metadata", {})
    results["metadata_check"] = {
        "judul_resmi": meta.get("judul_resmi"),
        "total_bab_klaim": meta.get("total_bab"),
        "total_pasal_klaim": meta.get("total_pasal"),
        "sumber": meta.get("sumber_dokumen")
    }

    # 1. Audit Bab
    bab_list = json_data.get("bab_list", [])
    results["bab_check"]["total"] = len(bab_list)
    results["bab_check"]["bab_numbers"] = [b.get("nomor") for b in bab_list]
    results["bab_check"]["valid"] = (len(bab_list) == 27)

    # 2. Audit Pasal
    pasal_list = json_data.get("pasal_list", [])
    if not pasal_list and bab_list:
        # Kumpulkan dari bab_list jika di root tidak ada
        all_p = []
        for b in bab_list:
            all_p.extend(b.get("pasal_list", []))
        pasal_list = all_p

    results["pasal_check"]["total"] = len(pasal_list)
    seen_pasal = set()
    duplicates = set()
    numbers = []

    # Pola catchwords (kata penuntun halaman di pojok kanan bawah PDF BPK RI)
    # Contoh: "Mengingat . . .", "4. Dewan . . .", "12. Daerah . . .", "Cakupan . . .", "Pasal . . ."
    catchword_pattern = re.compile(r'(\b[A-Za-z0-9\-\(\)]+\s+){0,3}\.\s*\.\s*\.', re.IGNORECASE)

    # Cek konsiderans
    for section_name in ["menimbang", "mengingat"]:
        items = json_data.get(section_name, [])
        if isinstance(items, list):
            for idx, text in enumerate(items):
                matches = catchword_pattern.findall(text)
                if matches or ". . ." in text or "..." in text:
                    found_str = [m for m in re.finditer(r'([^\n\.\;]{0,30}\.\s*\.\s*\.[^\n\.\;]{0,10})', text)]
                    results["catchwords_leakage"]["total_leaks"] += len(found_str)
                    results["catchwords_leakage"]["affected_sections"].append({
                        "section": f"{section_name}[{idx}]",
                        "leaks": [f.group(0).strip() for f in found_str]
                    })
        elif isinstance(items, str):
            if ". . ." in items or "..." in items:
                found_str = [m for m in re.finditer(r'([^\n\.\;]{0,30}\.\s*\.\s*\.[^\n\.\;]{0,10})', items)]
                results["catchwords_leakage"]["total_leaks"] += len(found_str)
                results["catchwords_leakage"]["affected_sections"].append({
                    "section": section_name,
                    "leaks": [f.group(0).strip() for f in found_str]
                })

    for p in pasal_list:
        p_no = p.get("nomor")
        try:
            p_int = int(p_no)
            numbers.append(p_int)
            if p_int in seen_pasal:
                duplicates.add(p_int)
            seen_pasal.add(p_int)
        except (ValueError, TypeError):
            pass

        # Cek penjelasan
        pj = p.get("penjelasan", "")
        if pj and pj.strip():
            results["penjelasan_check"]["total_pasal_with_penjelasan"] += 1
        else:
            results["penjelasan_check"]["total_pasal_missing_penjelasan"] += 1

        # Cek kebocoran di isi pasal
        teks_target = []
        if p.get("teks_lengkap"):
            teks_target.append(("teks_lengkap", p.get("teks_lengkap")))
        if p.get("isi"):
            teks_target.append(("isi", p.get("isi")))
        if p.get("ayat") and isinstance(p.get("ayat"), list):
            for a_idx, a_txt in enumerate(p.get("ayat")):
                teks_target.append((f"ayat[{a_idx}]", str(a_txt)))
        if pj:
            teks_target.append(("penjelasan", pj))

        pasal_leaks = []
        for field_name, txt in teks_target:
            if ". . ." in txt:
                found_str = [m.group(0).strip() for m in re.finditer(r'([^\n\.\;]{0,30}\.\s*\.\s*\.[^\n\.\;]{0,20})', txt)]
                if found_str:
                    pasal_leaks.append({"field": field_name, "snippets": found_str})
                    results["catchwords_leakage"]["total_leaks"] += len(found_str)

        if pasal_leaks:
            results["catchwords_leakage"]["affected_articles"].append({
                "pasal": p_no,
                "leaks": pasal_leaks
            })

    # Cek kelengkapan urutan 1..411
    expected_set = set(range(1, 412))
    missing = sorted(list(expected_set - seen_pasal))
    results["pasal_check"]["missing_pasal"] = missing
    results["pasal_check"]["duplicate_pasal"] = sorted(list(duplicates))
    results["pasal_check"]["valid"] = (len(missing) == 0 and len(pasal_list) == 411)

    # Penjelasan umum
    pu = json_data.get("penjelasan_umum", "")
    results["penjelasan_check"]["penjelasan_umum_present"] = bool(pu and len(pu.strip()) > 100)
    results["penjelasan_check"]["penjelasan_umum_length"] = len(pu)

    return results


def audit_pdf_ground_truth(pdf_path):
    """Mengecek karakteristik naskah fisik PDF otentik BPK RI."""
    pdf_info = {
        "exists": False,
        "total_pages": 0,
        "batang_tubuh_pages": "1-212",
        "penjelasan_pages": "213-313",
        "lampiran_pages": "314-460",
        "sample_footer_analysis": []
    }

    if not pdf_path.exists():
        return pdf_info

    doc = fitz.open(str(pdf_path))
    pdf_info["exists"] = True
    pdf_info["total_pages"] = len(doc)

    # Analisis margin bawah (catchwords) pada 10 halaman acak di batang tubuh
    sample_pages = [1, 2, 5, 10, 25, 50, 100, 150, 200, 212]
    for page_num in sample_pages:
        if page_num <= len(doc):
            page = doc[page_num - 1]
            rect = page.rect
            # Ambil kotak 50 pt paling bawah (area running footer / catchwords)
            footer_rect = fitz.Rect(rect.x0, rect.y1 - 60, rect.x1, rect.y1)
            footer_text = page.get_text("text", clip=footer_rect).strip()
            pdf_info["sample_footer_analysis"].append({
                "page": page_num,
                "footer_rect": [footer_rect.x0, footer_rect.y0, footer_rect.x1, footer_rect.y1],
                "footer_raw_text": footer_text.replace("\n", " | ")
            })

    doc.close()
    return pdf_info


def audit_database_postgres(env_vars):
    """Mengecek konsistensi data batang tubuh di tabel PostgreSQL."""
    db_results = {
        "connected": False,
        "table_counts": {},
        "catchword_leaks_in_db": {
            "pasal_with_catchwords": 0,
            "ayat_with_catchwords": 0,
            "samples": []
        },
        "range_pasal": {}
    }

    if not HAVE_PSYCOPG2:
        db_results["error"] = "psycopg2 not installed"
        return db_results

    try:
        conn = psycopg2.connect(
            host=env_vars.get("POSTGRES_HOST", "localhost"),
            port=env_vars.get("POSTGRES_PORT", 5433),
            dbname=env_vars.get("POSTGRES_DB", "mcp_knowledge"),
            user=env_vars.get("POSTGRES_USER", "mcp_user"),
            password=env_vars.get("POSTGRES_PASSWORD", "")
        )
        cur = conn.cursor(cursor_factory=RealDictCursor)
        db_results["connected"] = True

        # Hitung jumlah baris
        for tbl in ["uu23_bab", "uu23_pasal", "uu23_ayat", "uu23_butir"]:
            cur.execute(f"SELECT count(*) as cnt FROM {tbl}")
            r = cur.fetchone()
            db_results["table_counts"][tbl] = r["cnt"]

        # Range nomor pasal
        cur.execute("SELECT min(nomor) as min_p, max(nomor) as max_p, count(distinct nomor) as uniq_p FROM uu23_pasal")
        r_range = cur.fetchone()
        db_results["range_pasal"] = r_range

        # Deteksi kebocoran catchwords di uu23_pasal
        cur.execute("SELECT nomor, label, substring(teks from 1 for 120) as snippet FROM uu23_pasal WHERE teks ILIKE '%. . .%' OR teks ILIKE '%...%' LIMIT 10")
        rows_p = cur.fetchall()
        cur.execute("SELECT count(*) as cnt FROM uu23_pasal WHERE teks ILIKE '%. . .%' OR teks ILIKE '%...%'")
        cnt_p = cur.fetchone()["cnt"]
        db_results["catchword_leaks_in_db"]["pasal_with_catchwords"] = cnt_p

        # Deteksi kebocoran catchwords di uu23_ayat
        cur.execute("SELECT count(*) as cnt FROM uu23_ayat WHERE teks ILIKE '%. . .%' OR teks ILIKE '%...%'")
        cnt_a = cur.fetchone()["cnt"]
        db_results["catchword_leaks_in_db"]["ayat_with_catchwords"] = cnt_a

        for row in rows_p:
            db_results["catchword_leaks_in_db"]["samples"].append({
                "pasal": row["nomor"],
                "snippet": row["snippet"]
            })

        cur.close()
        conn.close()
    except Exception as e:
        db_results["connected"] = False
        db_results["error"] = str(e)

    return db_results


def main():
    print("=" * 72)
    print("🏛️ AUDIT FORENSIK EKSTRAKSI BATANG TUBUH UU NO. 23 TAHUN 2014")
    print("=" * 72)

    # 1. Audit Ground Truth PDF
    print("\n[1/4] Memeriksa Berkas Otentik PDF BPK RI...")
    pdf_info = audit_pdf_ground_truth(PDF_PATH)
    print(f"  • Berkas PDF : {PDF_PATH}")
    print(f"  • Eksis      : {pdf_info['exists']} ({pdf_info['total_pages']} halaman)")
    print(f"  • Sampel Running Footer / Catchwords PDF:")
    for sf in pdf_info["sample_footer_analysis"][:4]:
        print(f"    - Hal {sf['page']}: \"{sf['footer_raw_text']}\"")

    # 2. Audit JSON Naskah Asli
    print("\n[2/4] Mengaudit File Master Ekstraksi JSON (uu23_2014_naskah_asli.json)...")
    if not JSON_ASLI_PATH.exists():
        print(f"  [ERROR] File JSON tidak ditemukan di {JSON_ASLI_PATH}")
        sys.exit(1)

    with open(JSON_ASLI_PATH, "r", encoding="utf-8") as f:
        json_data = json.load(f)

    json_audit = audit_json_batang_tubuh(json_data)
    print(f"  • Total Bab Terdeteksi   : {json_audit['bab_check']['total']} / 27 (Valid: {json_audit['bab_check']['valid']})")
    print(f"  • Total Pasal Terdeteksi : {json_audit['pasal_check']['total']} / 411 (Valid: {json_audit['pasal_check']['valid']})")
    print(f"  • Missing Pasal          : {json_audit['pasal_check']['missing_pasal'] or 'Tidak ada (100% Lengkap)'}")
    print(f"  • Duplikasi Pasal        : {json_audit['pasal_check']['duplicate_pasal'] or 'Tidak ada'}")
    print(f"  • Penjelasan Umum        : {'Tersedia (' + str(json_audit['penjelasan_check']['penjelasan_umum_length']) + ' chars)' if json_audit['penjelasan_check']['penjelasan_umum_present'] else 'Kosong/Tidak Lengkap'}")
    print(f"  • Penjelasan Pasal       : {json_audit['penjelasan_check']['total_pasal_with_penjelasan']} pasal ada, {json_audit['penjelasan_check']['total_pasal_missing_penjelasan']} kosong")

    print(f"\n[3/4] Deteksi Kebocoran Catchwords / Kata Penuntun Halaman ('. . .'):")
    leaks = json_audit["catchwords_leakage"]
    print(f"  • Total Anomali Catchwords : {leaks['total_leaks']} insiden!")
    print(f"  • Pasal yang Terdampak     : {len(leaks['affected_articles'])} pasal")
    print(f"  • Bagian Non-Pasal         : {len(leaks['affected_sections'])} bagian (Menimbang/Mengingat)")
    if leaks["affected_sections"]:
        print("    Contoh bocoran Konsiderans:")
        for sec in leaks["affected_sections"]:
            print(f"      - {sec['section']}: {sec['leaks']}")
    if leaks["affected_articles"]:
        print("    Contoh pasal terdampak:")
        for aff in leaks["affected_articles"][:5]:
            snippets = [s for sub in aff["leaks"] for s in sub["snippets"]]
            print(f"      - Pasal {aff['pasal']}: {snippets[:2]}")

    # 4. Audit PostgreSQL
    print("\n[4/4] Rekonsiliasi Database PostgreSQL (Tabel uu23_*)...")
    env_vars = load_env_db()
    db_audit = audit_database_postgres(env_vars)
    if db_audit["connected"]:
        print(f"  • Koneksi DB       : Sukses (Port {env_vars.get('POSTGRES_PORT')})")
        print(f"  • Jumlah Baris DB  : {db_audit['table_counts']}")
        print(f"  • Rentang Pasal DB : Min {db_audit['range_pasal']['min_p']}, Max {db_audit['range_pasal']['max_p']}, Unik {db_audit['range_pasal']['uniq_p']}")
        print(f"  • Catchwords di DB : {db_audit['catchword_leaks_in_db']['pasal_with_catchwords']} pasal, {db_audit['catchword_leaks_in_db']['ayat_with_catchwords']} ayat mengandung '. . .'")
        if db_audit["catchword_leaks_in_db"]["samples"]:
            print("    Contoh snippet di DB:")
            for smp in db_audit["catchword_leaks_in_db"]["samples"][:3]:
                print(f"      - Pasal {smp['pasal']}: \"{smp['snippet']}...\"")
    else:
        print(f"  • Koneksi DB Gagal: {db_audit.get('error')}")

    # Gabungkan laporan akhir
    full_report = {
        "timestamp": "2026-10-16T09:40:00+07:00",
        "pdf_ground_truth": pdf_info,
        "json_master_audit": json_audit,
        "database_audit": db_audit,
        "remediation_required": {
            "catchwords_sanitization": True,
            "total_incidents": leaks["total_leaks"],
            "affected_articles_count": len(leaks["affected_articles"]),
            "db_affected_articles_count": db_audit.get("catchword_leaks_in_db", {}).get("pasal_with_catchwords", 0)
        }
    }

    REPORT_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(full_report, f, indent=2, ensure_ascii=False)

    print(f"\n✅ Audit selesai! Laporan artefak tersimpan di:\n   {REPORT_OUTPUT_PATH}")


if __name__ == "__main__":
    main()
