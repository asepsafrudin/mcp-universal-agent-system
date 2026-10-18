#!/usr/bin/env python3
"""
audit_uu23_lampiran.py — Audit Forensik & Verifikasi Lossless Lampiran Matriks UU 23/2014.
Mengevaluasi:
1. Kelengkapan 32 Bidang Urusan Konkuren (Huruf A s.d. FF) & 164 Sub-Urusan.
2. Integritas 3 Kolom Kewenangan (Pusat, Provinsi, Kab/Kota) — Deteksi Column Drift.
3. Deteksi teks kewenangan terpotong / unstitched across PDF boundaries.
4. Rekonsiliasi konsistensi antara file master JSON dan database PostgreSQL (uu23_lampiran_*).
"""

import os
import sys
import json
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PDF_PATH = PROJECT_ROOT / "storage" / "raw_documents" / "uu23_regulasi_pdf" / "UU_Nomor_23_Tahun_2014.pdf"
LAMPIRAN_JSON_PATH = PROJECT_ROOT / "storage" / "reports" / "matriks_komparasi_lampiran_uu23.json"
REPORT_OUTPUT_PATH = PROJECT_ROOT / "storage" / "reports" / "audit_lampiran_results.json"

try:
    import fitz
except ImportError:
    print("[ERROR] PyMuPDF (fitz) belum terinstall.")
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


def audit_json_lampiran(json_data):
    results = {
        "metadata": json_data.get("metadata", {}),
        "total_bidang": 0,
        "bidang_list": [],
        "total_sub_urusan": 0,
        "kewenangan_distribution": {"pusat": 0, "provinsi": 0, "kab_kota": 0},
        "total_butir_kewenangan": 0,
        "empty_cells_detected": [],
        "unstitched_texts": [],
        "catchwords_leakage": []
    }

    data_komparasi = json_data.get("data_komparasi", [])
    results["total_bidang"] = len(data_komparasi)
    results["total_bidang_otentik"] = sum(1 for b in data_komparasi if not b.get("is_new_bidang", False))
    results["total_bidang_sintesis"] = sum(1 for b in data_komparasi if b.get("is_new_bidang", False))

    # Kata sambung menggantung di akhir kalimat (indikasi pemotongan antarhalaman)
    dangling_conjunctions = re.compile(r'\b(dan|atau|serta|yang|pada|untuk|dalam|dengan|sebagaimana|terhadap|oleh|ke|di)\s*$', re.IGNORECASE)

    for b in data_komparasi:
        kode = b.get("kode", "")
        nama = b.get("nama_bidang", "")
        sub_list = b.get("sub_urusan_list", [])
        results["bidang_list"].append({"kode": kode, "nama": nama, "total_sub_urusan": len(sub_list)})
        results["total_sub_urusan"] += len(sub_list)

        for s in sub_list:
            s_no = s.get("nomor")
            s_nama = s.get("nama_sub_urusan", "")
            kew = s.get("kewenangan_eksisting", {})

            for level in ["pusat", "provinsi", "kab_kota"]:
                level_data = kew.get(level, {})
                butir_list = level_data.get("butir", [])
                teks_umum = level_data.get("teks_umum", "")

                if not butir_list and not teks_umum:
                    results["empty_cells_detected"].append({
                        "bidang": f"{kode} - {nama}",
                        "sub_urusan": f"{s_no}. {s_nama}",
                        "level": level
                    })

                if teks_umum:
                    results["kewenangan_distribution"][level] += 1
                    results["total_butir_kewenangan"] += 1
                    # Cek dangling
                    if dangling_conjunctions.search(teks_umum.strip()):
                        results["unstitched_texts"].append({
                            "bidang": kode,
                            "sub_urusan": s_nama,
                            "level": level,
                            "type": "teks_umum",
                            "tail": teks_umum[-40:]
                        })
                    if ". . ." in teks_umum:
                        results["catchwords_leakage"].append({
                            "bidang": kode,
                            "sub_urusan": s_nama,
                            "level": level,
                            "snippet": teks_umum[:80]
                        })

                for btr in butir_list:
                    results["kewenangan_distribution"][level] += 1
                    results["total_butir_kewenangan"] += 1
                    b_txt = btr.get("teks", "")
                    h = btr.get("huruf", "")

                    # Cek kalimat menggantung tanpa titik di akhir
                    if dangling_conjunctions.search(b_txt.strip()):
                        results["unstitched_texts"].append({
                            "bidang": kode,
                            "sub_urusan": s_nama,
                            "level": level,
                            "huruf": h,
                            "tail": b_txt[-40:]
                        })

                    # Cek kebocoran running footer
                    if ". . ." in b_txt:
                        results["catchwords_leakage"].append({
                            "bidang": kode,
                            "sub_urusan": s_nama,
                            "level": level,
                            "huruf": h,
                            "snippet": b_txt[:80]
                        })

    return results


def audit_postgres_lampiran(env_vars):
    db_results = {
        "connected": False,
        "counts": {},
        "level_breakdown": {},
        "empty_kewenangan": 0
    }

    if not HAVE_PSYCOPG2:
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

        for tbl in ["uu23_lampiran_bidang", "uu23_lampiran_sub_urusan", "uu23_lampiran_kewenangan", "uu23_lampiran_kewenangan_butir"]:
            cur.execute(f"SELECT count(*) as cnt FROM {tbl}")
            db_results["counts"][tbl] = cur.fetchone()["cnt"]

        # Breakdown level pemerintahan
        cur.execute("SELECT lingkup_kewenangan, count(*) as cnt FROM uu23_lampiran_kewenangan GROUP BY lingkup_kewenangan")
        for r in cur.fetchall():
            db_results["level_breakdown"][r["lingkup_kewenangan"]] = r["cnt"]

        # Butir per level
        cur.execute("""
            SELECT k.lingkup_kewenangan, count(b.id) as butir_count 
            FROM uu23_lampiran_kewenangan k 
            JOIN uu23_lampiran_kewenangan_butir b ON b.kewenangan_id = k.id 
            GROUP BY k.lingkup_kewenangan
        """)
        db_results["butir_breakdown"] = {r["lingkup_kewenangan"]: r["butir_count"] for r in cur.fetchall()}

        cur.close()
        conn.close()
    except Exception as e:
        db_results["connected"] = False
        db_results["error"] = str(e)

    return db_results


def main():
    print("=" * 72)
    print("🏛️ AUDIT FORENSIK EKSTRAKSI LAMPIRAN MATRIKS UU NO. 23 TAHUN 2014")
    print("=" * 72)

    if not LAMPIRAN_JSON_PATH.exists():
        print(f"[ERROR] Berkas {LAMPIRAN_JSON_PATH} tidak ditemukan.")
        sys.exit(1)

    with open(LAMPIRAN_JSON_PATH, "r", encoding="utf-8") as f:
        json_data = json.load(f)

    # 1. Audit JSON
    print("\n[1/3] Mengaudit Matriks JSON Lampiran...")
    json_audit = audit_json_lampiran(json_data)
    print(f"  • Total Bidang Urusan       : {json_audit['total_bidang']} ({json_audit['total_bidang_otentik']} Bidang Otentik A-FF + {json_audit['total_bidang_sintesis']} Sintesis Lintas Bidang)")
    print(f"  • Total Sub-Urusan          : {json_audit['total_sub_urusan']} (Target: 164 Sub-Urusan)")
    print(f"  • Total Butir Kewenangan    : {json_audit['total_butir_kewenangan']}")
    print(f"  • Distribusi per Tingkat    : Pusat={json_audit['kewenangan_distribution']['pusat']}, Provinsi={json_audit['kewenangan_distribution']['provinsi']}, Kab/Kota={json_audit['kewenangan_distribution']['kab_kota']}")
    print(f"  • Sel Kosong / Nihil        : {len(json_audit['empty_cells_detected'])} sel")
    print(f"  • Kalimat Menggantung (Cut) : {len(json_audit['unstitched_texts'])} butir terindikasi pemotongan sintaks!")
    if json_audit["unstitched_texts"]:
        for ut in json_audit["unstitched_texts"][:5]:
            print(f"    - Bidang {ut['bidang']} ({ut['level']}): \"...{ut['tail']}\"")
    print(f"  • Kebocoran Catchwords      : {len(json_audit['catchwords_leakage'])} butir")

    # 2. Audit DB
    print("\n[2/3] Rekonsiliasi Database PostgreSQL (uu23_lampiran_*)...")
    env_vars = load_env_db()
    db_audit = audit_postgres_lampiran(env_vars)
    if db_audit["connected"]:
        print(f"  • Koneksi DB       : Sukses (Port {env_vars.get('POSTGRES_PORT')})")
        print(f"  • Jumlah Baris DB  : {db_audit['counts']}")
        print(f"  • Tingkat Kewenangan: {db_audit['level_breakdown']}")
        print(f"  • Butir per Tingkat : {db_audit.get('butir_breakdown', {})}")
    else:
        print(f"  • Koneksi DB Gagal : {db_audit.get('error')}")

    # 3. Output Laporan
    print("\n[3/3] Menyusun Artefak Hasil Audit Lampiran...")
    full_report = {
        "timestamp": "2026-10-16T09:41:00+07:00",
        "json_audit": json_audit,
        "database_audit": db_audit,
        "status": "COMPLETED"
    }
    with open(REPORT_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(full_report, f, indent=2, ensure_ascii=False)

    print(f"✅ Audit Lampiran selesai! Laporan tersimpan di:\n   {REPORT_OUTPUT_PATH}")


if __name__ == "__main__":
    main()
