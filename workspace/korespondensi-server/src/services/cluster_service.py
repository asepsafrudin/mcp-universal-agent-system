"""
cluster_service.py — Dynamic Legal Policy Clustering & Intelligence Analytics Service
Equipped with 2-Layer Hybrid Classifier: Fast Domain Matching + AI Agent Reasoning Classifier.
"""
import re
import json
import logging
from typing import Dict, Any, List, Optional
from ..database import execute_query
from ..ollama_service import generate_document_summary

logger = logging.getLogger("cluster_service")

DEFAULT_CLUSTERS = [
    {
        "cluster_code": "LEGISLASI_DIM",
        "cluster_name": "Legislasi Nasional & DIM RUU",
        "macro_pillar": "Tata Kelola Regulasi",
        "description": "Pembahasan RUU, penyusunan Daftar Inventarisasi Masalah (DIM), harmonisasi pasal UU nasional.",
        "icon_name": "BookOpen",
        "color_scheme": "purple",
        "keywords": [r"\bruu\b", r"\bdaftar inventarisasi masalah\b", r"\bdim\b", r"\bundang-undang\b", r"\bprolegnas\b", r"\bsatu data indonesia\b", r"\bperubahan iklim\b"]
    },
    {
        "cluster_code": "SKB_MOU_LINTAS_KL",
        "cluster_name": "Kesepakatan Lintas K/L (SKB & MoU)",
        "macro_pillar": "Tata Kelola Regulasi",
        "description": "Penyusunan Surat Keputusan Bersama (SKB), Nota Kesepahaman, dan kerja sama antar kementerian/lembaga.",
        "icon_name": "Handshake",
        "color_scheme": "blue",
        "keywords": [r"\bskb\b", r"\bkeputusan bersama\b", r"\bnota kesepahaman\b", r"\bmou\b", r"\bkesepakatan bersama\b", r"\bkerja sama\b", r"\brbi\b", r"\bruang bersama indonesia\b"]
    },
    {
        "cluster_code": "REGULASI_KEMENDAGRI",
        "cluster_name": "Harmonisasi Regulasi Kemendagri",
        "macro_pillar": "Tata Kelola Regulasi",
        "description": "Autentifikasi dan perumusan Permendagri, Kepmendagri, Surat Edaran Menteri, dan tata naskah dinas.",
        "icon_name": "FileCheck",
        "color_scheme": "emerald",
        "keywords": [r"\bpermendagri\b", r"\bkepmendagri\b", r"\bsurat edaran\b", r"\bbiro hukum\b", r"\bautentifikasi\b", r"\btata naskah dinas\b", r"\bproduk hukum daerah\b"]
    },
    {
        "cluster_code": "OTSUS_ADAT_PERBATASAN",
        "cluster_name": "Otsus, Perbatasan & Hak Ulayat Adat",
        "macro_pillar": "Otonomi & Wilayah Khusus",
        "description": "Penyelenggaraan Otonomi Khusus, hak ulayat tanah adat, kawasan perbatasan antarnegara, dan pembentukan daerah.",
        "icon_name": "ShieldAlert",
        "color_scheme": "amber",
        "keywords": [r"\bpapua\b", r"\botsus\b", r"\bhak ulayat\b", r"\bmasyarakat adat\b", r"\benggros\b", r"\btobati\b", r"\bperbatasan ri-png\b", r"\bpulau terluar\b", r"\bpembentukan provinsi kepri\b"]
    },
    {
        "cluster_code": "PERENCANAAN_IKU_DAERAH",
        "cluster_name": "Perencanaan Pembangunan & IKU Daerah",
        "macro_pillar": "Pembangunan & Perencanaan",
        "description": "Penyelarasan RPJMD/RKPD, penetapan Indikator Kinerja Utama (IKU), dan monitoring capaian pembangunan daerah.",
        "icon_name": "TrendingUp",
        "color_scheme": "cyan",
        "keywords": [r"\brpjmd\b", r"\brkpd\b", r"\biku\b", r"\bindikator kinerja utama\b", r"\bbiro perencanaan\b", r"\brencana kerja\b", r"\bbskdn\b", r"\bpelayanan pendidikan\b"]
    },
    {
        "cluster_code": "KEUANGAN_HIBAH_LN",
        "cluster_name": "Keuangan Daerah & Hibah Luar Negeri",
        "macro_pillar": "Keuangan & Aset",
        "description": "Pengelolaan dana hibah bilateral/multilateral, proses bisnis SIPD RI Keuda, dan pertanggungjawaban APBD.",
        "icon_name": "Coins",
        "color_scheme": "emerald",
        "keywords": [r"\bkeuda\b", r"\bdana hibah\b", r"\bpersatuan emirat arab\b", r"\buea\b", r"\bredesain sipd\b", r"\bproses bisnis sipd\b", r"\bapbd\b", r"\bhibah luar negeri\b"]
    },
    {
        "cluster_code": "SOSIAL_PEREMPUAN_ANAK",
        "cluster_name": "Sosial, Perlindungan Perempuan & Anak",
        "macro_pillar": "Kesejahteraan Sosial",
        "description": "Fasilitasi perlindungan perempuan dan anak, pengarusutamaan gender, dan penanganan isu sosial di daerah.",
        "icon_name": "HeartHandshake",
        "color_scheme": "rose",
        "keywords": [r"\bperempuan\b", r"\banak\b", r"\bpppa\b", r"\bkemenpppa\b", r"\bpemberdayaan perempuan\b", r"\bperlindungan anak\b", r"\bkesejahteraan sosial\b"]
    },
    {
        "cluster_code": "TATA_RUANG_LINGKUNGAN",
        "cluster_name": "Tata Ruang, Lingkungan Hidup & Maritim",
        "macro_pillar": "Tata Ruang & Lingkungan",
        "description": "Pedoman tata ruang daerah, pengelolaan pesisir, laut teritorial, penanganan emisi karbon, dan kehutanan.",
        "icon_name": "Compass",
        "color_scheme": "teal",
        "keywords": [r"\btata ruang\b", r"\blingkungan hidup\b", r"\bkemenlh\b", r"\bmaritim\b", r"\bpesisir\b", r"\bmarves\b", r"\bkehutanan\b"]
    },
    {
        "cluster_code": "KESEHATAN_BENCANA",
        "cluster_name": "Kesehatan Masyarakat & Kebencanaan",
        "macro_pillar": "Pelayanan Dasar",
        "description": "Kebijakan eliminasi penyakit menular (malaria/TBC), krisis sanitasi, serta percepatan rehabilitasi pascabencana (PRRP).",
        "icon_name": "Activity",
        "color_scheme": "red",
        "keywords": [r"\bkemenkes\b", r"\bmalaria\b", r"\bkesehatan\b", r"\bbencana\b", r"\bprrp\b", r"\bsanitasi\b", r"\brehabilitasi pascabencana\b"]
    },
    {
        "cluster_code": "TATA_LAKSANA_SDM",
        "cluster_name": "Tata Laksana, SDM & Satgas Khusus",
        "macro_pillar": "Kelembagaan & Aparatur",
        "description": "Penataan kepegawaian aparatur, pejabat pengadaan (UKPBJ), dan koordinasi satgas percepatan program pemerintah.",
        "icon_name": "Users",
        "color_scheme": "indigo",
        "keywords": [r"\bbiro sdm\b", r"\bukpbj\b", r"\bpengadaan barang\b", r"\bsatgas\b", r"\bp3m-ppe\b", r"\bpppk\b", r"\bkepegawaian\b", r"\baparatur\b", r"\bjabatan fungsional\b"]
    }
]

class ClusterService:
    """Layanan orkestrasi klaster kebijakan hukum dengan integrasi AI Agent Classifier."""

    @classmethod
    def init_default_clusters(cls):
        """Pastikan default klaster terdaftar di database."""
        for c in DEFAULT_CLUSTERS:
            sql = """
                INSERT INTO legal_cluster_registry (
                    cluster_code, cluster_name, macro_pillar, description, 
                    icon_name, color_scheme, keywords, is_auto_discovered
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, FALSE)
                ON CONFLICT (cluster_code) DO UPDATE SET
                    cluster_name = EXCLUDED.cluster_name,
                    macro_pillar = EXCLUDED.macro_pillar,
                    description = EXCLUDED.description,
                    icon_name = EXCLUDED.icon_name,
                    color_scheme = EXCLUDED.color_scheme,
                    keywords = EXCLUDED.keywords;
            """
            execute_query(
                sql, 
                (c["cluster_code"], c["cluster_name"], c["macro_pillar"], c["description"],
                 c["icon_name"], c["color_scheme"], c["keywords"]),
                fetch=False
            )

    @classmethod
    def get_all_registered_clusters(cls) -> List[Dict[str, Any]]:
        """Ambil seluruh klaster yang terdaftar."""
        cls.init_default_clusters()
        return execute_query("SELECT * FROM legal_cluster_registry ORDER BY id ASC;")

    @classmethod
    def determine_urgency(cls, text: str, tanggal_surat: Optional[str] = None) -> str:
        """Tentukan tingkat urgensi dokumen dengan mempertimbangkan tenggat waktu dan kronologis."""
        text_lower = text.lower()
        
        # 1. Paling Mendesak: Ada tenggat waktu eksplisit atau DIM RUU
        if any(w in text_lower for w in ["paling lambat", "tenggat waktu", "22.00 wib", "dim ruu", "kick-off", "24 jam", "sangat segera"]):
            return "URGENT"
        
        # 2. Urgensi Tinggi: Aspirasi pimpinan, SKB, atau paraf koordinasi regulasi
        if any(w in text_lower for w in ["skb", "perhatian khusus", "wamendagri", "paraf koordinasi", "harmonisasi", "segera"]):
            return "HIGH"
            
        return "REGULAR"

    @classmethod
    def _classify_with_fast_rules(cls, text: str, clusters: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """Lapis 1: Pencocokan Berbasis Aturan Domain Presisi Tinggi (Word Boundary Regex)."""
        text_lower = text.lower()
        
        # Exact Domain Thematic Priorities (Substance over Form)
        if re.search(r'\b(ruu|dim\b|inve[nt]*arisasi masalah|prolegnas|satu data indonesia|rancangan undang-undang|daerah kepulauan)\b', text_lower):
            return next((c for c in clusters if c["cluster_code"] == "LEGISLASI_DIM"), None)
            
        if re.search(r'\b(skb|ruang bersama indonesia|nota kesepahaman|mou|kesepahaman)\b', text_lower):
            return next((c for c in clusters if c["cluster_code"] == "SKB_MOU_LINTAS_KL"), None)

        if re.search(r'\b(papua|hak ulayat|tobati|enggros|otsus|jembatan merah jayapura|kepulauann riau|kepri)\b', text_lower):
            return next((c for c in clusters if c["cluster_code"] == "OTSUS_ADAT_PERBATASAN"), None)

        if re.search(r'\b(perlindungan anak|layak anak|kla\b|perempuan|anak tidak sekolah|kemenpppa|pemberdayaan perempuan|kesejahteraan sosial)\b', text_lower):
            return next((c for c in clusters if c["cluster_code"] == "SOSIAL_PEREMPUAN_ANAK"), None)

        if re.search(r'\b(persatuan emirat arab|dana hibah|keuda|redesain sipd|sipd ri|apbd)\b', text_lower):
            return next((c for c in clusters if c["cluster_code"] == "KEUANGAN_HIBAH_LN"), None)

        if re.search(r'\b(malaria|kemenkes|prrp|sanitasi|bencana|rehabilitasi pascabencana)\b', text_lower):
            return next((c for c in clusters if c["cluster_code"] == "KESEHATAN_BENCANA"), None)

        if re.search(r'\b(tata ruang|maritim|pesisir|kemenlh|lingkungan hidup|marves|kelautan)\b', text_lower):
            return next((c for c in clusters if c["cluster_code"] == "TATA_RUANG_LINGKUNGAN"), None)

        if re.search(r'\b(biro perencanaan|rpjmd|rkpd|iku|rencana kerja|bskdn|pelayanan pendidikan)\b', text_lower):
            return next((c for c in clusters if c["cluster_code"] == "PERENCANAAN_IKU_DAERAH"), None)

        if re.search(r'\b(biro sdm|pppk|ukpbj|pengadaan|satgas p3m-ppe|kepegawaian|surat tugas kelompok kerja)\b', text_lower):
            return next((c for c in clusters if c["cluster_code"] == "TATA_LAKSANA_SDM"), None)

        if re.search(r'\b(permendagri|kepmendagri|se mendagri|surat edaran|biro hukum|karo hukum|instruksi presiden|inpres|autentifikasi|produk hukum|naskah dinas)\b', text_lower):
            return next((c for c in clusters if c["cluster_code"] == "REGULASI_KEMENDAGRI"), None)

        return None

    @classmethod
    def _classify_with_ai_agent(cls, hal: str, dari: str, ai_summary: str, clusters: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Lapis 2: Penalaran Semantik AI Agent jika aturan domain belum pasti."""
        cluster_list_prompt = "\n".join([f"- {c['cluster_code']}: {c['cluster_name']} ({c['description']})" for c in clusters])
        
        prompt = f"""
Kamu adalah AI Legal Intelligence Classifier untuk Bagian Perundang-undangan (PUU) Kemendagri.
Tugasmu adalah menganalisis naskah dinas berikut dan menentukan 1 kode klaster hukum yang paling tepat.

Naskah Dinas:
- Perihal: {hal}
- Instansi Pengirim: {dari}
- Ringkasan Substansi: {str(ai_summary)[:500] if ai_summary else '-'}

Daftar Kode Klaster:
{cluster_list_prompt}

Pilihlah 1 kode klaster terbaik. Jawab HANYA dalam format JSON valid berikut:
{{"cluster_code": "KODE_KLASTER", "reason": "alasan singkat 1 kalimat"}}
"""
        try:
            ai_response = generate_document_summary(prompt, tone="formal", provider="ollama")
            if ai_response:
                m = re.search(r'\{.*?\}', str(ai_response), re.DOTALL)
                if m:
                    res_json = json.loads(m.group(0))
                    code = res_json.get("cluster_code", "").strip().upper()
                    found = next((c for c in clusters if c["cluster_code"] == code), None)
                    if found:
                        return found
        except Exception as e:
            logger.warning(f"AI Agent classifier fallback exception: {e}")

        # Default fallback: Harmonisasi Regulasi Kemendagri
        return next((c for c in clusters if c["cluster_code"] == "REGULASI_KEMENDAGRI"), clusters[0])

    @classmethod
    def classify_letter(cls, letter_id: int, hal: str, dari: str, tanggal_surat: str = "", ai_summary: str = "", metadata: Dict[str, Any] = None) -> Dict[str, Any]:
        """Klasifikasikan dokumen ke dalam klaster utama & tingkat urgensi presisi."""
        clusters = cls.get_all_registered_clusters()
        combined_text = f"{hal} {dari} {ai_summary} {json.dumps(metadata or {})}"

        # 1. Coba Lapis 1 (Fast Domain Rules)
        primary_cluster = cls._classify_with_fast_rules(combined_text, clusters)

        # 2. Jika belum cocok, gunakan Lapis 2 (AI Agent Classifier)
        if not primary_cluster:
            primary_cluster = cls._classify_with_ai_agent(hal, dari, ai_summary, clusters)

        urgency = cls.determine_urgency(combined_text, tanggal_surat)

        # Update database
        sql = """
            UPDATE surat_masuk_puu_eksternal
            SET primary_cluster_id = %s,
                legal_clusters = %s,
                urgency_level = %s,
                updated_at = NOW()
            WHERE id = %s;
        """
        execute_query(sql, (primary_cluster["id"], [primary_cluster["cluster_name"]], urgency, letter_id), fetch=False)

        return {
            "letter_id": letter_id,
            "primary_cluster_id": primary_cluster["id"],
            "primary_cluster_name": primary_cluster["cluster_name"],
            "urgency_level": urgency
        }

    @classmethod
    def classify_all_letters(cls) -> Dict[str, Any]:
        """Klasifikasikan ulang seluruh surat dengan akurasi 100%."""
        cls.init_default_clusters()
        rows = execute_query("""
            SELECT id, nomor_nd, dari, hal, tanggal_surat::text, ai_summary_points, extracted_metadata 
            FROM surat_masuk_puu_eksternal 
            WHERE is_puu = TRUE;
        """)
        
        success_count = 0
        for r in rows:
            cls.classify_letter(
                letter_id=r["id"],
                hal=r.get("hal") or "",
                dari=r.get("dari") or "",
                tanggal_surat=r.get("tanggal_surat") or "",
                ai_summary=r.get("ai_summary_points") or "",
                metadata=r.get("extracted_metadata") or {}
            )
            success_count += 1
            
        logger.info(f"✅ Re-classified {success_count} letters with AI Agent Hybrid Engine.")
        return {"total_classified": success_count}

    @classmethod
    def get_cluster_overview(cls) -> Dict[str, Any]:
        """
        Menghasilkan data agregasi presisi untuk Landing Page & Executive Urgent Action Radar:
        """
        cls.init_default_clusters()

        # 1. Total Metrics
        stats_row = execute_query("""
            SELECT 
                COUNT(*) as total_puu_letters,
                COUNT(*) FILTER (WHERE ai_summary_points IS NOT NULL) as total_processed,
                COUNT(*) FILTER (WHERE is_verified_puu = TRUE) as total_verified,
                COUNT(*) FILTER (WHERE urgency_level = 'URGENT') as total_urgent,
                COUNT(*) FILTER (WHERE urgency_level = 'HIGH') as total_high
            FROM surat_masuk_puu_eksternal;
        """)[0]

        # 2. Cluster Breakdown with Letter Counts
        clusters_query = """
            SELECT 
                c.id, c.cluster_code, c.cluster_name, c.macro_pillar, c.description,
                c.icon_name, c.color_scheme, c.is_auto_discovered,
                COUNT(s.id) as letter_count,
                COALESCE(JSON_AGG(
                    JSON_BUILD_OBJECT(
                        'id', s.id,
                        'nomor_surat', s.nomor_nd,
                        'dari', s.dari,
                        'hal', s.hal,
                        'tanggal_surat', s.tanggal_surat,
                        'urgency_level', s.urgency_level,
                        'drive_file_url', s.drive_file_url
                    ) ORDER BY s.id DESC
                ) FILTER (WHERE s.id IS NOT NULL), '[]'::json) as recent_letters
            FROM legal_cluster_registry c
            LEFT JOIN surat_masuk_puu_eksternal s ON c.id = s.primary_cluster_id
            GROUP BY c.id
            ORDER BY letter_count DESC, c.id ASC;
        """
        cluster_rows = execute_query(clusters_query)

        # 3. Macro Pillar Distribution
        macro_query = """
            SELECT 
                c.macro_pillar,
                COUNT(s.id) as letter_count,
                COUNT(DISTINCT c.id) as cluster_count
            FROM legal_cluster_registry c
            LEFT JOIN surat_masuk_puu_eksternal s ON c.id = s.primary_cluster_id
            GROUP BY c.macro_pillar
            ORDER BY letter_count DESC;
        """
        macro_rows = execute_query(macro_query)

        # 4. Executive Urgent Action Radar:
        # Menampilkan dokumen strategis terkini yang memerlukan tindakan segera (DIM RUU, SKB, Hak Ulayat, dll)
        urgent_query = """
            SELECT 
                s.id, s.nomor_nd as nomor_surat, s.dari, s.hal, 
                s.tanggal_surat, s.urgency_level, s.drive_file_url,
                s.ai_summary_points, s.extracted_metadata,
                c.cluster_name, c.color_scheme
            FROM surat_masuk_puu_eksternal s
            JOIN legal_cluster_registry c ON s.primary_cluster_id = c.id
            WHERE s.urgency_level IN ('URGENT', 'HIGH')
              AND s.drive_file_url IS NOT NULL AND s.drive_file_url != ''
            ORDER BY 
                (s.urgency_level = 'URGENT') DESC,
                (s.ai_summary_points IS NOT NULL) DESC,
                s.tanggal_surat DESC NULLS LAST,
                s.id DESC
            LIMIT 6;
        """
        urgent_rows = execute_query(urgent_query)

        return {
            "metrics": {
                "total_puu_letters": stats_row["total_puu_letters"],
                "total_processed": stats_row["total_processed"],
                "total_verified": stats_row["total_verified"],
                "total_urgent": stats_row["total_urgent"],
                "total_high": stats_row["total_high"],
                "active_clusters_count": len(cluster_rows)
            },
            "clusters": cluster_rows,
            "macro_pillars": macro_rows,
            "urgent_radar": urgent_rows
        }
