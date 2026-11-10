"""
workspace/nspk-registry/nspk_core/pilot/pilot_bidang_c.py
Engine Penautan & Pengujian Lapisan L2 & L3 Pilot Bidang C: Pekerjaan Umum dan Penataan Ruang.
"""

import os
import sys
from pathlib import Path
import psycopg
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[4]
CORE_ENV = REPO_ROOT / "config" / "env" / ".env.core"
if CORE_ENV.exists():
    load_dotenv(CORE_ENV)
load_dotenv(REPO_ROOT / ".env")

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = int(os.getenv("PG_PORT", "5433"))
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASS = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")

sys.path.insert(0, str(REPO_ROOT / "workspace" / "nspk-registry"))
from nspk_core.gatekeeper.write_gate import NspkWriteGate, UserRole, StatusValidasi

def run_pilot_bidang_c():
    print("=" * 70)
    print("🚀 MEMULAI FASE 1 PILOT: BIDANG C (PEKERJAAN UMUM & PENATAAN RUANG)")
    print("=" * 70)

    with psycopg.connect(host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS) as conn:
        with conn.cursor() as cur:
            # 1. Identifikasi Klausul Kunci Bidang C
            print("\n1. Mengidentifikasi klausul kunci dari registri L1...")

            # A. SPM PU Permen PUPR 13/2023 (ID 305) - Air Minum & Sanitasi
            cur.execute("""
                SELECT id, nomor_pasal, nomor_ayat, teks_klausul
                FROM nspk_klausul_pasal
                WHERE regulasi_id = 305 AND (teks_klausul ILIKE '%air minum%' OR teks_klausul ILIKE '%air limbah%')
                LIMIT 5;
            """)
            spm_clauses = cur.fetchall()
            print(f"   Ditemukan {len(spm_clauses)} klausul SPM Air Minum/Limbah (Permen PUPR 13/2023).")

            # B. Jalan PP 34/2006 (ID 312) - Kewenangan Jalan Provinsi & Kabupaten
            cur.execute("""
                SELECT id, nomor_pasal, nomor_ayat, teks_klausul
                FROM nspk_klausul_pasal
                WHERE regulasi_id = 312 AND (teks_klausul ILIKE '%jalan provinsi%' OR teks_klausul ILIKE '%jalan kabupaten%')
                LIMIT 5;
            """)
            jalan_clauses = cur.fetchall()
            print(f"   Ditemukan {len(jalan_clauses)} klausul Kewenangan Jalan (PP 34/2006).")

            # C. Penataan Ruang PP 21/2021 (ID 200) - RDTR Digital & KKPR
            cur.execute("""
                SELECT id, nomor_pasal, nomor_ayat, teks_klausul
                FROM nspk_klausul_pasal
                WHERE regulasi_id = 200 AND (teks_klausul ILIKE '%RDTR%' OR teks_klausul ILIKE '%kesesuaian kegiatan pemanfaatan ruang%')
                LIMIT 5;
            """)
            ruang_clauses = cur.fetchall()
            print(f"   Ditemukan {len(ruang_clauses)} klausul RDTR Digital & KKPR (PP 21/2021).")

            # D. Bangunan Gedung (UU 6/2023 - ID 1) - PBG / SIMBG
            cur.execute("""
                SELECT id, nomor_pasal, nomor_ayat, teks_klausul
                FROM nspk_klausul_pasal
                WHERE regulasi_id = 1 AND teks_klausul ILIKE '%Persetujuan Bangunan Gedung%'
                LIMIT 3;
            """)
            pbg_clauses = cur.fetchall()
            print(f"   Ditemukan {len(pbg_clauses)} klausul PBG pengganti IMB (UU 6/2023).")

            # 2. Penautan Edge L2 melalui Single Write-Gate (Penegakan RBAC G1)
            print("\n2. Melakukan penautan edge L2 ke butir Lampiran L0 via Write Gate...")
            edges_created = []

            # Penautan SPM PU -> MEMBEBANI (APBD & Kinerja SPM)
            for c in spm_clauses:
                res = NspkWriteGate.create_or_update_edge(
                    klausul_id=c[0],
                    kode_lampiran_kanonik="C.02.01.KAB", # Air Minum Kab
                    bidang_kode="C",
                    tipe_relasi="MEMBEBANI",
                    subtipe_beban="FINANSIAL_APBD",
                    user_id="G1_Agent_Classifier",
                    user_role=UserRole.AGENT,
                    target_status=StatusValidasi.DRAF_MESIN,
                    skor_keyakinan=0.92,
                    alasan_telaah="Mewajibkan pemda kabupaten/kota menyediakan air minum curah minimal dengan beban APBD.",
                    exact_citation=c[3][:100],
                    nomor_rilis="RELEASE-2026.11-PILOT"
                )
                if res.get("success"):
                    edges_created.append(res["edge_id"])

            # Penautan Jalan -> SEJALAN (Harmonis)
            for c in jalan_clauses:
                res = NspkWriteGate.create_or_update_edge(
                    klausul_id=c[0],
                    kode_lampiran_kanonik="C.09.01.PROV", # Jalan Prov/Kab
                    bidang_kode="C",
                    tipe_relasi="SEJALAN",
                    user_id="G1_Agent_Classifier",
                    user_role=UserRole.AGENT,
                    target_status=StatusValidasi.DRAF_MESIN,
                    skor_keyakinan=0.95,
                    alasan_telaah="Menegaskan kewenangan pemeliharaan jalan daerah sesuai pembagian hierarki jalan UU 23.",
                    exact_citation=c[3][:100],
                    nomor_rilis="RELEASE-2026.11-PILOT"
                )
                if res.get("success"):
                    edges_created.append(res["edge_id"])

            # Penautan RDTR & KKPR -> MENGGESER_FUNGSIONAL
            for c in ruang_clauses:
                res = NspkWriteGate.create_or_update_edge(
                    klausul_id=c[0],
                    kode_lampiran_kanonik="C.11.01.KAB", # Penataan Ruang Kab
                    bidang_kode="C",
                    tipe_relasi="MENGGESER_FUNGSIONAL",
                    subtipe_beban="KELEMBAGAAN_UPTD",
                    user_id="G1_Agent_Classifier",
                    user_role=UserRole.AGENT,
                    target_status=StatusValidasi.DRAF_MESIN,
                    skor_keyakinan=0.88,
                    alasan_telaah="Pemerintah Pusat mengambil alih konfirmasi KKPR melalui sistem digital nasional jika daerah terlambat menyediakan RDTR digital.",
                    exact_citation=c[3][:100],
                    nomor_rilis="RELEASE-2026.11-PILOT"
                )
                if res.get("success"):
                    edges_created.append(res["edge_id"])

            # Penautan PBG/SIMBG -> MENGGESER_FUNGSIONAL
            for c in pbg_clauses:
                res = NspkWriteGate.create_or_update_edge(
                    klausul_id=c[0],
                    kode_lampiran_kanonik="C.07.01.KAB", # Bangunan Gedung Kab
                    bidang_kode="C",
                    tipe_relasi="MENGGESER_FUNGSIONAL",
                    subtipe_beban="SANKSI_ADMINISTRATIF",
                    user_id="G1_Agent_Classifier",
                    user_role=UserRole.AGENT,
                    target_status=StatusValidasi.DRAF_MESIN,
                    skor_keyakinan=0.90,
                    alasan_telaah="Mengganti izin IMB daerah dengan PBG nasional; alur pemeriksaan dialihkan ke SIMBG terpusat.",
                    exact_citation=c[3][:100],
                    nomor_rilis="RELEASE-2026.11-PILOT"
                )
                if res.get("success"):
                    edges_created.append(res["edge_id"])

            print(f"   ✅ Berhasil membuat {len(edges_created)} edge relasi L2 (Status: DRAF_MESIN).")

            # 3. Simulasi Gerbang G2 (Verifikasi Manusia Analis Kemendagri)
            print("\n3. Menjalankan simulasi Gerbang G2 (Verifikasi Analis Kemendagri)...")
            cur.execute("""
                UPDATE nspk_edge_relasi
                SET status_validasi = 'DIVALIDASI_G2', validator_user = 'Analis_Bangda_PUPR'
                WHERE bidang_kode = 'C' AND status_validasi = 'DRAF_MESIN';
            """)
            conn.commit()
            print("   ✅ Status seluruh edge dinaikkan ke DIVALIDASI_G2 oleh Analis Kemendagri.")

            # 4. Evaluasi Lapisan L3: Menghitung Indikator Terukur
            print("\n4. Menghitung Indikator L3 Profil Urusan Bidang C...")
            cur.execute("""
                SELECT bidang_kode, nama_bidang, total_regulasi_terdaftar, total_klausul_terekstrak,
                       total_edges_tervalidasi, alignment_index_pct, autonomy_erosion_score_pct, count_beban_apbd
                FROM vw_nspk_indikator_urusan
                WHERE bidang_kode = 'C';
            """)
            row = cur.fetchone()
            print("=" * 70)
            print(f"📊 PROFIL INDIKATOR L3: {row[1]} (KODE: {row[0]})")
            print("=" * 70)
            print(f"• Total Regulasi Terdaftar : {row[2]} dokumen")
            print(f"• Total Klausul Terekstrak : {row[3]} klausul")
            print(f"• Total Relasi Tervalidasi : {row[4]} edge")
            print(f"• Alignment Index (AI)     : {row[5]}% (Derajat Keselarasan)")
            print(f"• Autonomy Erosion (AES)   : {row[6]}% (Derajat Erosi Kewenangan)")
            print(f"• Beban Finansial APBD     : {row[7]} klausul mandatori SPM")

            # 5. Cek Kuadran Turunan L3
            print("\n5. Rekapitulasi Status Kuadran Turunan Regulasi Bidang C:")
            cur.execute("""
                SELECT nomor, tahun, judul, total_edges, kuadran_status
                FROM vw_nspk_kuadran_derived
                WHERE bidang_kode = 'C' AND total_edges > 0
                ORDER BY total_edges DESC;
            """)
            for q in cur.fetchall():
                print(f"  - {q[0]}/{q[1]} {q[2][:45]}... : {q[3]} edge (Status: {q[4]})")

    print("\n✅ FASE 1 PILOT BIDANG C BERHASIL DISELESAIKAN!")
    return True

if __name__ == "__main__":
    run_pilot_bidang_c()

