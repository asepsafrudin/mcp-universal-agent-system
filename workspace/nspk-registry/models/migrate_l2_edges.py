"""
workspace/nspk-registry/models/migrate_l2_edges.py
Migrasi Lapisan L2 (Edge Relasi & Penilaian) dan Lapisan L3 (View Indikator Terukur).
"""

import sys
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parents[1]
if str(MODULE_ROOT) not in sys.path:
    sys.path.insert(0, str(MODULE_ROOT))

from nspk_core.db import DB_HOST, DB_NAME, DB_PORT, get_db  # noqa: E402

DDL_L2_L3 = """
-- 1. Lapisan L2: Edge Relasi Klausul ke Butir Lampiran UU 23
CREATE TABLE IF NOT EXISTS nspk_edge_relasi (
    id SERIAL PRIMARY KEY,
    klausul_id INT NOT NULL REFERENCES nspk_klausul_pasal(id) ON DELETE CASCADE,
    lampiran_butir_id INT, -- Pointer ke ID butir kewenangan UU 23 jika ada
    kode_lampiran_kanonik VARCHAR(50) NOT NULL, -- Contoh: 'C.01.02.KAB' (Bidang C, Sub-urusan 1, Butir 2 Kab)
    bidang_kode VARCHAR(10) NOT NULL REFERENCES static.uu23_lampiran_bidang(kode),
    tipe_relasi VARCHAR(50) NOT NULL, -- 'SEJALAN', 'MENGGESER_FORMAL', 'MENGGESER_FUNGSIONAL', 'MEMBEBANI', 'MENGAMANATKAN'
    subtipe_beban VARCHAR(50), -- 'FINANSIAL_APBD', 'KELEMBAGAAN_UPTD', 'KINERJA_SPM', 'SANKSI_ADMINISTRATIF'
    status_validasi VARCHAR(50) DEFAULT 'DRAF_MESIN', -- 'DRAF_MESIN', 'LOLOS_G1', 'DIVALIDASI_G2', 'DITETAPKAN'
    skor_keyakinan NUMERIC(3, 2) DEFAULT 0.85, -- 0.00 s.d. 1.00 dari engine G1
    alasan_telaah TEXT, -- Justifikasi analitis klausul
    validator_user VARCHAR(100) DEFAULT 'SYSTEM_G1',
    nomor_rilis_dataset VARCHAR(50) DEFAULT 'RELEASE-2026.11-PILOT',
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_nspk_edge_relasi UNIQUE (klausul_id, kode_lampiran_kanonik, tipe_relasi, nomor_rilis_dataset)
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_idx_nspk_edge_relasi
ON nspk_edge_relasi(klausul_id, kode_lampiran_kanonik, tipe_relasi, nomor_rilis_dataset);
CREATE INDEX IF NOT EXISTS idx_edge_klausul ON nspk_edge_relasi(klausul_id);
CREATE INDEX IF NOT EXISTS idx_edge_bidang ON nspk_edge_relasi(bidang_kode);
CREATE INDEX IF NOT EXISTS idx_edge_tipe ON nspk_edge_relasi(tipe_relasi);
CREATE INDEX IF NOT EXISTS idx_edge_validasi ON nspk_edge_relasi(status_validasi);
CREATE INDEX IF NOT EXISTS idx_edge_rilis ON nspk_edge_relasi(nomor_rilis_dataset);

-- 2. Lapisan L3: View Penurunan Kuadran K-1 s.d. K-4 secara Dinamis (Derived View)
DROP VIEW IF EXISTS vw_nspk_kuadran_derived CASCADE;
DROP VIEW IF EXISTS vw_nspk_indikator_urusan CASCADE;

CREATE VIEW vw_nspk_kuadran_derived AS
SELECT 
    r.id AS regulasi_id,
    r.nomor,
    r.tahun,
    r.judul,
    r.bidang_kode,
    COUNT(e.id) AS total_edges,
    COUNT(CASE WHEN e.tipe_relasi = 'SEJALAN' THEN 1 END) AS count_sejalan,
    COUNT(CASE WHEN e.tipe_relasi IN ('MENGGESER_FORMAL', 'MENGGESER_FUNGSIONAL') THEN 1 END) AS count_menggeser,
    COUNT(CASE WHEN e.tipe_relasi = 'MEMBEBANI' THEN 1 END) AS count_membebani,
    COUNT(CASE WHEN e.tipe_relasi = 'MENGAMANATKAN' THEN 1 END) AS count_mengamanatkan,
    COUNT(CASE WHEN e.subtipe_beban = 'FINANSIAL_APBD' THEN 1 END) AS count_beban_apbd,
    CASE 
        WHEN COUNT(CASE WHEN e.tipe_relasi IN ('MENGGESER_FORMAL', 'MENGGESER_FUNGSIONAL') THEN 1 END) > 0 THEN 'K2_FRICTION'
        WHEN COUNT(CASE WHEN e.tipe_relasi IN ('SEJALAN', 'MENGAMANATKAN', 'MEMBEBANI') THEN 1 END) > 0 THEN 'K1_ALIGNED'
        WHEN COUNT(e.id) = 0 THEN 'K3_VACUUM_OR_UNINDEXED'
        ELSE 'K4_ORTHOGONAL'
    END AS kuadran_status,
    CASE 
        WHEN COUNT(CASE WHEN e.tipe_relasi IN ('MENGGESER_FORMAL', 'MENGGESER_FUNGSIONAL') THEN 1 END) > 0 THEN 'EROSI_KEWENANGAN'
        WHEN COUNT(CASE WHEN e.subtipe_beban = 'FINANSIAL_APBD' THEN 1 END) > 0 THEN 'BEBAN_MANDATORI_APBD'
        WHEN COUNT(CASE WHEN e.tipe_relasi IN ('SEJALAN', 'MENGAMANATKAN') THEN 1 END) > 0 THEN 'HARMONIS_SEJALAN'
        WHEN COUNT(e.id) = 0 THEN 'BELUM_TERINDAL'
        ELSE 'REGULASI_UMUM'
    END AS kategori_telaah_kebijakan
FROM nspk_regulasi_master r
LEFT JOIN nspk_klausul_pasal k ON r.id = k.regulasi_id
LEFT JOIN nspk_edge_relasi e ON k.id = e.klausul_id AND e.status_validasi != 'DITOLAK'
GROUP BY r.id, r.nomor, r.tahun, r.judul, r.bidang_kode;

-- 3. Lapisan L3: View Indikator Profil Urusan (AI, AES, Unfunded Mandate)
CREATE VIEW vw_nspk_indikator_urusan AS
SELECT 
    b.kode AS bidang_kode,
    b.nama_bidang,
    COUNT(DISTINCT r.id) AS total_regulasi_terdaftar,
    COUNT(DISTINCT k.id) AS total_klausul_terekstrak,
    COUNT(DISTINCT CASE WHEN e.status_validasi IN ('DRAF_MESIN', 'LOLOS_G1', 'PERLU_TINJAU') THEN e.id END) AS total_edges_draf,
    COUNT(DISTINCT CASE WHEN e.status_validasi IN ('DIVALIDASI_G2', 'DITETAPKAN') THEN e.id END) AS total_edges_tervalidasi,
    -- 1. Alignment Index (AI): Persentase relasi sejalan / mandat murni (dari edge aktif non-DITOLAK)
    ROUND(
        COALESCE(
            COUNT(CASE WHEN e.tipe_relasi IN ('SEJALAN', 'MENGAMANATKAN') THEN 1 END)::NUMERIC / 
            NULLIF(COUNT(e.id), 0) * 100, 
            0
        ), 2
    ) AS alignment_index_pct,
    -- 2. Autonomy Erosion Score (AES): Persentase pergeseran kewenangan (dari edge aktif non-DITOLAK)
    ROUND(
        COALESCE(
            COUNT(CASE WHEN e.tipe_relasi IN ('MENGGESER_FORMAL', 'MENGGESER_FUNGSIONAL') THEN 1 END)::NUMERIC / 
            NULLIF(COUNT(e.id), 0) * 100, 
            0
        ), 2
    ) AS autonomy_erosion_score_pct,
    -- 3. Unfunded Mandate Ratio (UMR): Persentase beban finansial APBD (dari edge aktif non-DITOLAK)
    ROUND(
        COALESCE(
            COUNT(CASE WHEN e.tipe_relasi = 'MEMBEBANI' THEN 1 END)::NUMERIC / 
            NULLIF(COUNT(e.id), 0) * 100, 
            0
        ), 2
    ) AS unfunded_mandate_ratio_pct,
    -- Jumlah klausul beban langsung
    COUNT(CASE WHEN e.subtipe_beban = 'FINANSIAL_APBD' THEN 1 END) AS count_beban_apbd
FROM static.uu23_lampiran_bidang b
LEFT JOIN nspk_regulasi_master r ON b.kode = r.bidang_kode
LEFT JOIN nspk_klausul_pasal k ON r.id = k.regulasi_id
LEFT JOIN nspk_edge_relasi e ON k.id = e.klausul_id AND e.status_validasi != 'DITOLAK'
GROUP BY b.kode, b.nama_bidang, b.id
ORDER BY b.id;
"""

def migrate():
    print(f"Menghubungkan ke PostgreSQL: {DB_HOST}:{DB_PORT}/{DB_NAME}...")
    with get_db() as conn:
        with conn.cursor() as cur:
            print("Mengeksekusi DDL nspk_edge_relasi, vw_nspk_kuadran_derived, dan vw_nspk_indikator_urusan...")
            cur.execute(DDL_L2_L3)
            conn.commit()
            print("✅ Lapisan L2 (Edge Relasi) dan L3 (View Indikator) berhasil diimplementasikan di PostgreSQL!")

if __name__ == "__main__":
    migrate()

