#!/usr/bin/env python3
"""
Master Data Structure & ERD Migration for Substansi PUU
======================================================
Berdasarkan Surat Tugas Dirjen Bina Pembangunan Daerah
Nomor: 800.1.3.1/2737/Bangda Tanggal 1 April 2026
"""

import os
import json
import psycopg
from dotenv import load_dotenv

load_dotenv('/home/aseps/MCP/workspace/korespondensi-server/.env')

dsn = os.getenv("DATABASE_URL", "postgresql://mcp_user:mcp_password_2024@localhost:5433/mcp_knowledge")

def migrate():
    print(f"Connecting to database: {dsn}...")
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            print("1. Creating tables for Master Struktur Organisasi PUU...")
            
            # Table: Surat Tugas / Legal Mandate
            cur.execute("""
                CREATE TABLE IF NOT EXISTS master_puu_surat_tugas (
                    id SERIAL PRIMARY KEY,
                    nomor_surat_tugas VARCHAR(100) UNIQUE NOT NULL,
                    tanggal_penetapan DATE NOT NULL,
                    pejabat_penetap VARCHAR(255) NOT NULL,
                    nama_pejabat VARCHAR(255) NOT NULL,
                    tahun_anggaran INT DEFAULT 2026,
                    dasar_hukum JSONB DEFAULT '[]'::jsonb,
                    tupoksi JSONB DEFAULT '[]'::jsonb,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)

            # Table: Tim Kerja
            cur.execute("""
                CREATE TABLE IF NOT EXISTS master_puu_tim_kerja (
                    id SERIAL PRIMARY KEY,
                    kode_tim VARCHAR(50) UNIQUE NOT NULL,
                    nama_tim VARCHAR(255) NOT NULL,
                    singkatan VARCHAR(50),
                    deskripsi_tupoksi TEXT,
                    urutan INT DEFAULT 1,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)

            # Table: Pegawai / Anggota Tim
            cur.execute("""
                CREATE TABLE IF NOT EXISTS master_puu_pegawai (
                    id SERIAL PRIMARY KEY,
                    nip VARCHAR(30) UNIQUE NOT NULL,
                    nama_lengkap VARCHAR(255) NOT NULL,
                    nama_gelar VARCHAR(255) NOT NULL,
                    pangkat_gol VARCHAR(100),
                    golongan VARCHAR(20),
                    status_kepegawaian VARCHAR(20), -- 'PNS', 'PPPK'
                    jabatan_fungsional VARCHAR(255),
                    peran_organisasi VARCHAR(50), -- 'PENANGGUNG_JAWAB', 'KETUA_TIM', 'ANGGOTA'
                    tim_kerja_id INT REFERENCES master_puu_tim_kerja(id) ON DELETE SET NULL,
                    surat_tugas_id INT REFERENCES master_puu_surat_tugas(id) ON DELETE SET NULL,
                    urutan INT DEFAULT 1,
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMPTZ DEFAULT NOW(),
                    updated_at TIMESTAMPTZ DEFAULT NOW()
                );
            """)

            print("2. Populating Master Surat Tugas...")
            dasar_hukum = [
                "Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintahan Daerah",
                "Undang-Undang Nomor 61 Tahun 2024 tentang Perubahan atas Undang-Undang Nomor 39 Tahun 2008 tentang Kementerian Negara",
                "Peraturan Presiden Nomor 149 Tahun 2024 tentang Kementerian Dalam Negeri",
                "Peraturan Presiden Nomor 139 Tahun 2024 tentang Penataan Tugas dan Fungsi Kementerian Negara Kabinet Merah Putih Periode Tahun 2024-2029",
                "Peraturan Presiden Nomor 140 Tahun 2024 tentang Organisasi Kementerian Negara",
                "Peraturan Menteri Dalam Negeri Nomor 137 Tahun 2022 tentang Organisasi dan Tata Kerja Kementerian Dalam Negeri",
                "Keputusan Menteri Dalam Negeri Nomor 000.9.6-1325 Tahun 2023 tentang Pelaksanaan Sistem Kerja dan Pengelolaan Kinerja Pegawai ASN Pasca Penyetaraan Jabatan Administrasi ke Dalam Jabatan Fungsional di Lingkungan Kemendagri"
            ]
            tupoksi = [
                "Melaksanakan tugas pada Tim Penyusun Peraturan Perundang-Undangan, Advokasi dan Dokumentasi Informasi bidang Hukum Lingkup Ditjen Bina Pembangunan Daerah Kemendagri.",
                "Melakukan penyiapan penyusunan rancangan peraturan perundang-undangan.",
                "Melakukan pengelolaan dokumentasi dan informasi hukum.",
                "Melakukan penyiapan penyusunan dan fasilitasi penyelesaian masalah hukum, sengketa dalam hubungan kedinasan serta pemberian mitigasi, advokasi dan perlindungan hukum.",
                "Melaksanakan fungsi lain yang diberikan oleh pimpinan.",
                "Melaporkan hasil pelaksanaan dari Surat Tugas ini kepada Sekretaris Ditjen Bina Pembangunan Daerah.",
                "Pelaksanaan tugas dimaksud terhitung mulai tanggal ditetapkannya Surat Tugas ini."
            ]

            cur.execute("""
                INSERT INTO master_puu_surat_tugas (
                    nomor_surat_tugas, tanggal_penetapan, pejabat_penetap, nama_pejabat, tahun_anggaran, dasar_hukum, tupoksi
                ) VALUES (
                    '800.1.3.1/2737/Bangda', '2026-04-01', 'Dirjen Bina Pembangunan Daerah', 'Restuardy Daud', 2026, %s::jsonb, %s::jsonb
                )
                ON CONFLICT (nomor_surat_tugas) DO UPDATE 
                SET tanggal_penetapan = EXCLUDED.tanggal_penetapan,
                    pejabat_penetap = EXCLUDED.pejabat_penetap,
                    nama_pejabat = EXCLUDED.nama_pejabat,
                    dasar_hukum = EXCLUDED.dasar_hukum,
                    tupoksi = EXCLUDED.tupoksi,
                    updated_at = NOW()
                RETURNING id;
            """, [json.dumps(dasar_hukum), json.dumps(tupoksi)])
            st_id = cur.fetchone()[0]

            print("3. Populating Master Tim Kerja...")
            tim_kerja_data = [
                (
                    "TIM_KOORDINATOR", 
                    "Pimpinan & Penanggung Jawab Substansi PUU", 
                    "PUU Induk", 
                    "Memimpin, mengoordinasikan, dan mengarahkan seluruh pelaksanaan tugas penyiapan regulasi, advokasi hukum, dan dokumentasi informasi hukum lingkup Ditjen Bina Bangda.", 
                    1
                ),
                (
                    "TIM_PENYUSUN_PUU", 
                    "Tim Kerja Penyusunan Perundang-Undangan", 
                    "Penyusunan PUU", 
                    "Melakukan penyiapan dan penyusunan rancangan peraturan perundang-undangan (UU, PP, Perpres, Permendagri, Kepmendagri, Surat Edaran).", 
                    2
                ),
                (
                    "TIM_ADVOKASI", 
                    "Tim Kerja Advokasi", 
                    "Advokasi Hukum", 
                    "Melakukan penyiapan penyusunan dan fasilitasi penyelesaian masalah hukum, sengketa dalam hubungan kedinasan serta mitigasi, advokasi dan perlindungan hukum.", 
                    3
                ),
                (
                    "TIM_DOKINFO", 
                    "Tim Kerja Dokumentasi dan Informasi", 
                    "Dokinfo Hukum", 
                    "Melakukan pengelolaan, digitalisasi, publikasi, dan penyebarluasan dokumentasi informasi hukum serta database produk hukum.", 
                    4
                ),
            ]

            tim_ids = {}
            for kode, nama, singkatan, desc, urutan in tim_kerja_data:
                cur.execute("""
                    INSERT INTO master_puu_tim_kerja (kode_tim, nama_tim, singkatan, deskripsi_tupoksi, urutan)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (kode_tim) DO UPDATE
                    SET nama_tim = EXCLUDED.nama_tim,
                        singkatan = EXCLUDED.singkatan,
                        deskripsi_tupoksi = EXCLUDED.deskripsi_tupoksi,
                        urutan = EXCLUDED.urutan,
                        updated_at = NOW()
                    RETURNING id;
                """, (kode, nama, singkatan, desc, urutan))
                tim_ids[kode] = cur.fetchone()[0]

            print("4. Populating Master Pegawai / Personel PUU...")
            pegawai_data = [
                # I. Penanggung Jawab
                {
                    "nip": "198303062008122001",
                    "nama_lengkap": "Lady Diana Handayani",
                    "nama_gelar": "Lady Diana Handayani, S.St.Pi., MH",
                    "pangkat_gol": "Pembina Tingkat I (IV/b)",
                    "golongan": "IV/b",
                    "status_kepegawaian": "PNS",
                    "jabatan_fungsional": "Analis Hukum Ahli Madya",
                    "peran_organisasi": "PENANGGUNG_JAWAB",
                    "tim_kode": "TIM_KOORDINATOR",
                    "urutan": 1
                },
                # II. Ketua Tim Penyusunan PUU
                {
                    "nip": "198109192006041025",
                    "nama_lengkap": "Faisal Baharuddin",
                    "nama_gelar": "Faisal Baharuddin, SH",
                    "pangkat_gol": "Penata Tingkat I (III/d)",
                    "golongan": "III/d",
                    "status_kepegawaian": "PNS",
                    "jabatan_fungsional": "Analis Hukum Ahli Muda",
                    "peran_organisasi": "KETUA_TIM",
                    "tim_kode": "TIM_PENYUSUN_PUU",
                    "urutan": 1
                },
                # III. Ketua Tim Advokasi
                {
                    "nip": "198310012010122001",
                    "nama_lengkap": "Lucia Hapsari Asrining Rini",
                    "nama_gelar": "Lucia Hapsari Asrining Rini, SH., MH",
                    "pangkat_gol": "Pembina (IV/a)",
                    "golongan": "IV/a",
                    "status_kepegawaian": "PNS",
                    "jabatan_fungsional": "Analis Hukum Ahli Muda",
                    "peran_organisasi": "KETUA_TIM",
                    "tim_kode": "TIM_ADVOKASI",
                    "urutan": 1
                },
                # IV. Ketua Tim Dokinfo
                {
                    "nip": "197909172008121001",
                    "nama_lengkap": "Sukma Adi Nugroho",
                    "nama_gelar": "Sukma Adi Nugroho, SH",
                    "pangkat_gol": "Penata Tingkat I (III/d)",
                    "golongan": "III/d",
                    "status_kepegawaian": "PNS",
                    "jabatan_fungsional": "Analis Hukum Ahli Muda",
                    "peran_organisasi": "KETUA_TIM",
                    "tim_kode": "TIM_DOKINFO",
                    "urutan": 1
                },
                # V. Anggota Tim Penyusun PUU
                {
                    "nip": "199705012025041002",
                    "nama_lengkap": "Dennis Rahmat H.",
                    "nama_gelar": "Dennis Rahmat H., S.H",
                    "pangkat_gol": "Penata Muda (III/a)",
                    "golongan": "III/a",
                    "status_kepegawaian": "PNS",
                    "jabatan_fungsional": "Analis Hukum Ahli Pertama",
                    "peran_organisasi": "ANGGOTA",
                    "tim_kode": "TIM_PENYUSUN_PUU",
                    "urutan": 2
                },
                {
                    "nip": "198503292025212020",
                    "nama_lengkap": "Fannia",
                    "nama_gelar": "Fannia, A.md",
                    "pangkat_gol": "PPPK (VII)",
                    "golongan": "VII",
                    "status_kepegawaian": "PPPK",
                    "jabatan_fungsional": "Pengelola Layanan Operasional",
                    "peran_organisasi": "ANGGOTA",
                    "tim_kode": "TIM_PENYUSUN_PUU",
                    "urutan": 3
                },
                # VI. Anggota Tim Advokasi
                {
                    "nip": "199012082022031003",
                    "nama_lengkap": "Dedi Kristi Susanto Simatupang",
                    "nama_gelar": "Dedi Kristi Susanto Simatupang, S.H.",
                    "pangkat_gol": "Penata Muda Tingkat I (III/b)",
                    "golongan": "III/b",
                    "status_kepegawaian": "PNS",
                    "jabatan_fungsional": "Analis Hukum Ahli Pertama",
                    "peran_organisasi": "ANGGOTA",
                    "tim_kode": "TIM_ADVOKASI",
                    "urutan": 2
                },
                {
                    "nip": "198106072025211025",
                    "nama_lengkap": "Amir Salim",
                    "nama_gelar": "Amir Salim, SE",
                    "pangkat_gol": "PPPK (IX)",
                    "golongan": "IX",
                    "status_kepegawaian": "PPPK",
                    "jabatan_fungsional": "Penata Layanan Operasional",
                    "peran_organisasi": "ANGGOTA",
                    "tim_kode": "TIM_ADVOKASI",
                    "urutan": 3
                },
                {
                    "nip": "197402162025211014",
                    "nama_lengkap": "Ahmad Subarjo",
                    "nama_gelar": "Ahmad Subarjo",
                    "pangkat_gol": "PPPK (V)",
                    "golongan": "V",
                    "status_kepegawaian": "PPPK",
                    "jabatan_fungsional": "Pengadministrasi Perkantoran",
                    "peran_organisasi": "ANGGOTA",
                    "tim_kode": "TIM_ADVOKASI",
                    "urutan": 4
                },
                # VII. Anggota Tim Dokinfo
                {
                    "nip": "198208282010121001",
                    "nama_lengkap": "Romi Nugraha",
                    "nama_gelar": "Romi Nugraha, ST., MA., CPSp",
                    "pangkat_gol": "Penata Tingkat I (III/d)",
                    "golongan": "III/d",
                    "status_kepegawaian": "PNS",
                    "jabatan_fungsional": "Penata Kelola Hukum dan Perundang-undangan",
                    "peran_organisasi": "ANGGOTA",
                    "tim_kode": "TIM_DOKINFO",
                    "urutan": 2
                },
                {
                    "nip": "197809112025211014",
                    "nama_lengkap": "Asep Safrudin",
                    "nama_gelar": "Asep Safrudin, S.Kom",
                    "pangkat_gol": "PPPK (IX)",
                    "golongan": "IX",
                    "status_kepegawaian": "PPPK",
                    "jabatan_fungsional": "Penata Layanan Operasional",
                    "peran_organisasi": "ANGGOTA",
                    "tim_kode": "TIM_DOKINFO",
                    "urutan": 3
                },
            ]

            for p in pegawai_data:
                tim_id = tim_ids.get(p["tim_kode"])
                cur.execute("""
                    INSERT INTO master_puu_pegawai (
                        nip, nama_lengkap, nama_gelar, pangkat_gol, golongan, 
                        status_kepegawaian, jabatan_fungsional, peran_organisasi, 
                        tim_kerja_id, surat_tugas_id, urutan
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    )
                    ON CONFLICT (nip) DO UPDATE
                    SET nama_lengkap = EXCLUDED.nama_lengkap,
                        nama_gelar = EXCLUDED.nama_gelar,
                        pangkat_gol = EXCLUDED.pangkat_gol,
                        golongan = EXCLUDED.golongan,
                        status_kepegawaian = EXCLUDED.status_kepegawaian,
                        jabatan_fungsional = EXCLUDED.jabatan_fungsional,
                        peran_organisasi = EXCLUDED.peran_organisasi,
                        tim_kerja_id = EXCLUDED.tim_kerja_id,
                        surat_tugas_id = EXCLUDED.surat_tugas_id,
                        urutan = EXCLUDED.urutan,
                        updated_at = NOW();
                """, (
                    p["nip"], p["nama_lengkap"], p["nama_gelar"], p["pangkat_gol"],
                    p["golongan"], p["status_kepegawaian"], p["jabatan_fungsional"],
                    p["peran_organisasi"], tim_id, st_id, p["urutan"]
                ))

            print("5. Creating comprehensive View: v_master_puu_organisasi...")
            cur.execute("""
                CREATE OR REPLACE VIEW v_master_puu_organisasi AS
                SELECT 
                    p.id AS pegawai_id,
                    p.nip,
                    p.nama_lengkap,
                    p.nama_gelar,
                    p.pangkat_gol,
                    p.golongan,
                    p.status_kepegawaian,
                    p.jabatan_fungsional,
                    p.peran_organisasi,
                    t.id AS tim_id,
                    t.kode_tim,
                    t.nama_tim,
                    t.singkatan AS tim_singkatan,
                    st.nomor_surat_tugas,
                    st.tanggal_penetapan,
                    st.nama_pejabat AS pejabat_sk
                FROM master_puu_pegawai p
                LEFT JOIN master_puu_tim_kerja t ON p.tim_kerja_id = t.id
                LEFT JOIN master_puu_surat_tugas st ON p.surat_tugas_id = st.id
                WHERE p.is_active = TRUE
                ORDER BY t.urutan ASC NULLS FIRST, 
                    CASE p.peran_organisasi
                        WHEN 'PENANGGUNG_JAWAB' THEN 1
                        WHEN 'KETUA_TIM' THEN 2
                        WHEN 'ANGGOTA' THEN 3
                        ELSE 4
                    END,
                    p.urutan ASC;
            """)

            conn.commit()
            print("Migration and Master Database creation completed successfully!")

if __name__ == "__main__":
    migrate()
