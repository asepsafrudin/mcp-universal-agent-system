-- ==============================================================================
-- SKEMA DATABASE TERPADU RAKOR PERTUMBUHAN EKONOMI DAERAH (2026)
-- Database Target: PostgreSQL (Relational + Star Schema + JSONB + pgvector)
-- ==============================================================================

-- 1. EXTENSIONS
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
DO $$ 
BEGIN
    CREATE EXTENSION IF NOT EXISTS vector;
EXCEPTION WHEN OTHERS THEN
    RAISE NOTICE 'Extension vector (pgvector) belum terpasang atau memerlukan hak superuser. Melewati pgvector...';
END $$;

-- 2. MASTER & REFERENSI WILAYAH
CREATE TABLE IF NOT EXISTS ref_pulau (
    id SERIAL PRIMARY KEY,
    nama_pulau VARCHAR(50) NOT NULL UNIQUE,
    koordinator_nama VARCHAR(150),
    koordinator_nip VARCHAR(50),
    koordinator_jabatan VARCHAR(150),
    keterangan TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ref_provinsi (
    kode_prov VARCHAR(10) PRIMARY KEY,
    nama_provinsi VARCHAR(100) NOT NULL,
    pulau_id INTEGER REFERENCES ref_pulau(id) ON DELETE SET NULL,
    pj_nama VARCHAR(150),
    pj_nip VARCHAR(50),
    pj_jabatan VARCHAR(150),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ref_kabkota (
    kode_kabkota VARCHAR(10) PRIMARY KEY,
    kode_prov VARCHAR(10) REFERENCES ref_provinsi(kode_prov) ON DELETE CASCADE,
    nama_kabkota VARCHAR(100) NOT NULL,
    tipe_daerah VARCHAR(20) DEFAULT 'Kabupaten', -- 'Kabupaten' / 'Kota'
    pj_nama VARCHAR(150),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 3. TATA KELOLA & USERS VERIFIKATOR (Website KendaliEkonomi)
CREATE TABLE IF NOT EXISTS users_verifikator (
    id SERIAL PRIMARY KEY,
    no_urut INTEGER,
    nama_daerah VARCHAR(150) NOT NULL,
    username VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    kode_wilayah VARCHAR(10),
    role VARCHAR(50) DEFAULT 'verifikator_daerah', -- 'koor_pulau', 'pj_provinsi', 'verifikator_daerah', 'admin'
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 4. DIMENSI SEKTOR PDRB & PENGELUARAN BPS
CREATE TABLE IF NOT EXISTS dim_sektor_pdrb (
    kode_sektor VARCHAR(10) PRIMARY KEY, -- 'A', 'B', 'C', dst.
    nama_sektor VARCHAR(150) NOT NULL,
    deskripsi TEXT
);

CREATE TABLE IF NOT EXISTS dim_komponen_pengeluaran (
    kode_komponen VARCHAR(20) PRIMARY KEY, -- 'PK-RT', 'PK-LNPRT', 'PK-P', 'PMTB', 'E-LN', 'I-LN', 'NET-REG'
    nama_komponen VARCHAR(150) NOT NULL,
    deskripsi TEXT
);

-- 5. FAKTA PDRB LAPANGAN USAHA BPS (Q1 & Q2 2026)
CREATE TABLE IF NOT EXISTS fact_pdrb_lapangan_usaha (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    kode_prov VARCHAR(10),
    kode_wilayah VARCHAR(20) NOT NULL,
    nama_wilayah VARCHAR(150) NOT NULL,
    level_wilayah VARCHAR(20), -- 'Nasional', 'Pulau', 'Provinsi', 'Kab/Kota'
    tahun INTEGER NOT NULL,
    triwulan INTEGER NOT NULL,
    periode VARCHAR(20) NOT NULL, -- 'Q1-2026', 'Q2-2026'
    jenis_tabel VARCHAR(30) NOT NULL, -- 'ADHB', 'ADHK', 'YoY', 'QtQ', 'CtC', 'Dist', 'SoG'
    
    -- Agregat Total
    pdrb_total NUMERIC(18, 6),
    pdrb_tanpa_migas NUMERIC(18, 6),
    
    -- 17 Kategori Sektor Lapangan Usaha (A s/d Q)
    sektor_a_pertanian NUMERIC(18, 6),
    sektor_b_pertambangan NUMERIC(18, 6),
    sektor_c_industri NUMERIC(18, 6),
    sektor_d_pengadaan_listrik NUMERIC(18, 6),
    sektor_e_pengadaan_air NUMERIC(18, 6),
    sektor_f_konstruksi NUMERIC(18, 6),
    sektor_g_perdagangan NUMERIC(18, 6),
    sektor_h_transportasi NUMERIC(18, 6),
    sektor_i_akmamin NUMERIC(18, 6),
    sektor_j_informasi_komunikasi NUMERIC(18, 6),
    sektor_k_jasa_keuangan NUMERIC(18, 6),
    sektor_l_real_estate NUMERIC(18, 6),
    sektor_m_n_jasa_perusahaan NUMERIC(18, 6),
    sektor_o_administrasi_pemerintahan NUMERIC(18, 6),
    sektor_p_jasa_pendidikan NUMERIC(18, 6),
    sektor_q_jasa_kesehatan NUMERIC(18, 6),
    sektor_r_s_t_u_jasa_lainnya NUMERIC(18, 6),
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_pdrb_lu UNIQUE(kode_wilayah, periode, jenis_tabel)
);

-- 6. FAKTA PDRB PENGELUARAN BPS (Q1 & Q2 2026)
CREATE TABLE IF NOT EXISTS fact_pdrb_pengeluaran (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    kode_kabkota VARCHAR(20) NOT NULL,
    nama_kabkota VARCHAR(150) NOT NULL,
    tahun INTEGER NOT NULL,
    triwulan INTEGER NOT NULL,
    periode VARCHAR(20) NOT NULL, -- 'Q1-2026', 'Q2-2026'
    jenis_tabel VARCHAR(30) NOT NULL, -- 'ADHB', 'ADHK', 'YoY', 'QtQ', 'CtC', 'Dist', 'SoG'
    
    -- 7 Komponen Pengeluaran
    pk_rt NUMERIC(18, 6),
    pk_lnprt NUMERIC(18, 6),
    pk_p NUMERIC(18, 6),
    pmtb NUMERIC(18, 6),
    perubahan_inventori NUMERIC(18, 6),
    ekspor_luar_negeri NUMERIC(18, 6),
    impor_luar_negeri NUMERIC(18, 6),
    ekspor_netto_antar_daerah NUMERIC(18, 6),
    pdrb_total NUMERIC(18, 6),
    
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_pdrb_pengeluaran UNIQUE(kode_kabkota, periode, jenis_tabel)
);

-- 7. PENGUMPULAN & KONSOLIDASI KERTAS KERJA (137 Berkas / 60 Folder)
CREATE TABLE IF NOT EXISTS trx_kertas_kerja_submission (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    folder_provinsi VARCHAR(100) NOT NULL,
    nama_file VARCHAR(255) NOT NULL,
    file_path TEXT NOT NULL,
    file_size_bytes BIGINT,
    checksum_md5 VARCHAR(32),
    
    -- Isian Header Berkas
    nama_provinsi_isian VARCHAR(100),
    nama_kabkota_isian VARCHAR(100),
    penanggung_jawab_isian VARCHAR(150),
    kode_kabkota_matched VARCHAR(10) REFERENCES ref_kabkota(kode_kabkota) ON DELETE SET NULL,
    
    -- Workflow Status
    status_verifikasi VARCHAR(30) DEFAULT 'SUBMITTED', -- 'SUBMITTED', 'VERIFIED_BY_DESK', 'APPROVED', 'NEEDS_REVISION'
    catatan_verifikator TEXT,
    verified_by VARCHAR(100),
    verified_at TIMESTAMP WITH TIME ZONE,
    
    -- Semi-Structured Payload (Isu, Hambatan, Strategi Sektoral, Rencana Aksi Pemda)
    payload_kualitatif JSONB,
    
    extracted_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_submission_file UNIQUE(folder_provinsi, nama_file)
);

CREATE TABLE IF NOT EXISTS fact_kertas_kerja_target (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    submission_id UUID REFERENCES trx_kertas_kerja_submission(id) ON DELETE CASCADE,
    kode_kabkota VARCHAR(10),
    target_pertumbuhan_ekonomi NUMERIC(6, 2),
    realisasi_pertumbuhan_ekonomi NUMERIC(6, 2),
    target_inflasi NUMERIC(6, 2),
    alokasi_apbd_pertumbuhan NUMERIC(18, 2),
    sektor_prioritas_1 VARCHAR(150),
    sektor_prioritas_2 VARCHAR(150),
    sektor_prioritas_3 VARCHAR(150),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 8. KNOWLEDGE BASE & DOKUMEN RAKOR (RAG Store)
CREATE TABLE IF NOT EXISTS knowledge_rakor_documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    nama_file VARCHAR(255) NOT NULL UNIQUE,
    file_type VARCHAR(20) NOT NULL, -- 'pdf', 'pptx', 'xlsx'
    file_path TEXT NOT NULL,
    kategori VARCHAR(50) NOT NULL, -- 'Panduan_Website', 'Panduan_Verifikator', 'Paparan_Pulau', 'Bahan_Narasumber', 'Bahan_Fasilitator'
    pulau VARCHAR(50),
    total_pages_or_slides INTEGER DEFAULT 0,
    file_size_bytes BIGINT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS knowledge_rakor_nodes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    doc_id UUID REFERENCES knowledge_rakor_documents(id) ON DELETE CASCADE,
    node_index INTEGER NOT NULL, -- nomor halaman / slide
    section_title VARCHAR(255),
    content_text TEXT NOT NULL,
    token_count INTEGER,
    metadata JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 9. INDEXES UNTUK PERFORMA KUERI TINGGI
CREATE INDEX IF NOT EXISTS idx_pdrb_lu_periode ON fact_pdrb_lapangan_usaha(periode, jenis_tabel);
CREATE INDEX IF NOT EXISTS idx_pdrb_lu_wilayah ON fact_pdrb_lapangan_usaha(kode_wilayah);
CREATE INDEX IF NOT EXISTS idx_pdrb_pengeluaran_periode ON fact_pdrb_pengeluaran(periode, jenis_tabel);
CREATE INDEX IF NOT EXISTS idx_submission_provinsi ON trx_kertas_kerja_submission(folder_provinsi);
CREATE INDEX IF NOT EXISTS idx_submission_payload ON trx_kertas_kerja_submission USING GIN (payload_kualitatif);
CREATE INDEX IF NOT EXISTS idx_knowledge_nodes_doc ON knowledge_rakor_nodes(doc_id);
