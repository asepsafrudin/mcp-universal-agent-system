"""
Router FastAPI: Evaluasi UU 23 Tahun 2014 & Portal Konsultasi Terverifikasi
Endpoints:
- /api/uu23/summary
- /api/uu23/batang-tubuh
- /api/uu23/lampiran
- /api/uu23/matriks-komparasi
- /api/uu23/nspk-inventory
- /api/uu23/korespondensi
- /api/uu23/client/submit
- /api/uu23/curation/pending
- /api/uu23/curation/{id}/approve
"""

import os
import sys
import json
import uuid
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Body
from fastapi.responses import FileResponse
from pydantic import BaseModel
import psycopg
from dotenv import load_dotenv

# F-5: Schema contracts (Pydantic models for response validation & documentation)
from ..schemas.evaluasi_uu23 import (
    MatriksKomparasiResponse,
    SummaryResponse,
    BidangKomparasi,
)

router = APIRouter(prefix="/api/uu23", tags=["Evaluasi UU 23/2014"])

WORKSPACE_DIR = "/home/aseps/MCP"
STORAGE_REPORTS_DIR = os.path.join(WORKSPACE_DIR, "storage", "reports")
STORAGE_RAW_DIR = os.path.join(WORKSPACE_DIR, "storage", "raw_documents", "uu23_regulasi_pdf")
MASTER_JSON_PATH = os.path.join(STORAGE_REPORTS_DIR, "matriks_komparasi_lampiran_uu23.json")
NSPK_JSON_PATH = os.path.join(STORAGE_REPORTS_DIR, "inventaris_nspk_terstruktur.json")
BATANG_TUBUH_JSON_PATH = os.path.join(STORAGE_REPORTS_DIR, "matriks_komparasi_batang_tubuh_uu23.json")
NASKAH_ASLI_JSON_PATH = os.path.join(STORAGE_REPORTS_DIR, "uu23_2014_naskah_asli.json")
PDF_OFFICIAL_PATH = os.path.join(STORAGE_RAW_DIR, "UU_Nomor_23_Tahun_2014.pdf")
PDF_PAGE_MAP_PATH = os.path.join(STORAGE_REPORTS_DIR, "uu23_pdf_page_map.json")
MASTER_INDEX_RELASI_PEMDA_PATH = os.path.join(STORAGE_REPORTS_DIR, "master_index_relasi_pemda_gdrive.json")

# Kontrak validasi index korespondensi Sarmak Daerah (index_sarmak_daerah.json)
SARMAK_DAERAH_REQUIRED_KEYS = (
    "id", "unique_id", "kategori", "dari", "nomor_surat",
    "tanggal_surat", "hal", "dim_link", "butir_usulan",
    "pasal_terdampak", "file_url",
)
SARMAK_DAERAH_STALENESS_DAYS = 30

load_dotenv(os.path.join(WORKSPACE_DIR, "config/env/.env.core"))
load_dotenv(os.path.join(WORKSPACE_DIR, ".env"))

DB_HOST = os.getenv("PG_HOST", "localhost")
DB_PORT = int(os.getenv("PG_PORT", "5433"))
DB_NAME = os.getenv("PG_DATABASE", "mcp_knowledge")
DB_USER = os.getenv("PG_USER", "mcp_user")
DB_PASS = os.getenv("PG_PASSWORD") or os.getenv("POSTGRES_PASSWORD")
if not DB_PASS:
    raise RuntimeError(
        "DB credential missing: set PG_PASSWORD or POSTGRES_PASSWORD env variable. "
        "See config/env/.env.core template."
    )

def get_db_conn():
    return psycopg.connect(host=DB_HOST, port=DB_PORT, dbname=DB_NAME, user=DB_USER, password=DB_PASS)

# In-memory / Persistent Storage for Client Submissions
CLIENT_SUBMISSIONS_FILE = os.path.join(STORAGE_REPORTS_DIR, "client_submissions.json")

def load_client_submissions():
    if os.path.exists(CLIENT_SUBMISSIONS_FILE):
        with open(CLIENT_SUBMISSIONS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_client_submissions(data):
    with open(CLIENT_SUBMISSIONS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

# Pydantic Model for Client Submission
class ClientSubmissionRequest(BaseModel):
    instansi_pengusul: str
    tipe_instansi: str # "KEMENTERIAN_LEMBAGA" | "PEMPROV" | "PEMKAB_PEMKOT"
    nama_pejabat: Optional[str] = ""
    nomor_surat_pengantar: str
    tanggal_surat: Optional[str] = ""
    bidang_kode: str # "A" s.d. "FF" / "NEW-xx"
    nama_sub_urusan: str
    permasalahan_lapangan: str
    usulan_rekomendasi_redaksional: str
    tipologi_perubahan: str # "REFORMULASI" | "MANDAT_BARU" | "PERGESERAN_WEWENANG"
    rujukan_regulasi_nspk: Optional[str] = ""
    file_surat_url: Optional[str] = ""

@router.get("/pdf/raw")
@router.get("/pdf/stream")
async def get_uu23_pdf_stream():
    """Mengalirkan file PDF naskah otentik UU 23/2014 resmi BPK RI."""
    if not os.path.exists(PDF_OFFICIAL_PATH):
        fallback_win = "/mnt/c/Users/aseps/Downloads/UU Nomor 23 Tahun 2014.pdf"
        if os.path.exists(fallback_win):
            return FileResponse(fallback_win, media_type="application/pdf", filename="UU_Nomor_23_Tahun_2014.pdf")
        raise HTTPException(status_code=404, detail="File PDF naskah otentik UU 23/2014 tidak ditemukan.")
    return FileResponse(PDF_OFFICIAL_PATH, media_type="application/pdf", filename="UU_Nomor_23_Tahun_2014.pdf")

@router.get("/pdf/toc-map")
async def get_uu23_pdf_toc_map():
    """Mengambil peta indeks halaman PDF untuk Smart TOC (Bab, Pasal, Penjelasan, Lampiran)."""
    if not os.path.exists(PDF_PAGE_MAP_PATH):
        raise HTTPException(status_code=404, detail="Peta indeks halaman PDF belum digenerate.")
    with open(PDF_PAGE_MAP_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

@router.get("/naskah-asli")
async def get_naskah_asli(
    bab: Optional[str] = Query(None, description="Filter BAB (mis. BAB I)"),
    search: Optional[str] = Query(None, description="Pencarian kata kunci pasal / teks")
):
    """Mengambil naskah asli UU No. 23 Tahun 2014 terstruktur lengkap dengan normalisasi properti."""
    if not os.path.exists(NASKAH_ASLI_JSON_PATH):
        raise HTTPException(status_code=404, detail="File naskah asli belum digenerate.")
    with open(NASKAH_ASLI_JSON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    # Normalisasi bab dan pasal agar selalu konsisten
    normalized_babs = []
    for b in data.get("bab_list", []):
        b_copy = dict(b)
        pasal_list = b.get("pasal_list", [])
        norm_pasal = []
        for p in pasal_list:
            p_copy = dict(p)
            p_nomor = p_copy.get("nomor", 0)
            p_copy["label"] = p_copy.get("label") or f"Pasal {p_nomor}"
            p_copy["isi"] = p_copy.get("isi") or p_copy.get("teks_lengkap") or " ".join(p_copy.get("ayat", []))
            p_copy["teks_lengkap"] = p_copy.get("teks_lengkap") or p_copy["isi"]
            p_copy["penjelasan"] = p_copy.get("penjelasan") or "Cukup jelas."
            norm_pasal.append(p_copy)
        
        b_copy["pasal_list"] = norm_pasal
        if norm_pasal:
            first_p = norm_pasal[0].get("nomor", 1)
            last_p = norm_pasal[-1].get("nomor", first_p)
            b_copy["pasal_range"] = b_copy.get("pasal_range") or (f"Pasal {first_p} s.d. Pasal {last_p}" if first_p != last_p else f"Pasal {first_p}")
        else:
            b_copy["pasal_range"] = b_copy.get("pasal_range") or "-"
        b_copy["deskripsi"] = b_copy.get("deskripsi") or f"Memuat {len(norm_pasal)} pasal ({b_copy['pasal_range']})."
        normalized_babs.append(b_copy)
    
    data["bab_list"] = normalized_babs
    
    if bab and bab.upper() != "SEMUA":
        data["bab_list"] = [b for b in data.get("bab_list", []) if b.get("nomor", "").upper() == bab.upper()]
    
    if search:
        s_low = search.lower()
        filtered_babs = []
        for b in data.get("bab_list", []):
            matching_pasal = [
                p for p in b.get("pasal_list", [])
                if s_low in p.get("label", "").lower() 
                or s_low in p.get("isi", "").lower() 
                or s_low in str(p.get("nomor", ""))
                or s_low in p.get("penjelasan", "").lower()
            ]
            if s_low in b.get("judul", "").lower() or s_low in b.get("nomor", "").lower() or matching_pasal:
                b_copy = dict(b)
                if matching_pasal:
                    b_copy["pasal_list"] = matching_pasal
                filtered_babs.append(b_copy)
        data["bab_list"] = filtered_babs
        
    return {
        "status": "success",
        "data": data
    }

@router.get("/konsideran")
async def get_uu23_konsideran():
    """Mengambil materi konsideran Menimbang & Mengingat UU 23/2014 dengan struktur yuridis terperinci."""
    if not os.path.exists(NASKAH_ASLI_JSON_PATH):
        raise HTTPException(status_code=404, detail="File naskah asli belum digenerate.")
    with open(NASKAH_ASLI_JSON_PATH, "r", encoding="utf-8") as f:
        raw_data = json.load(f)
        
    metadata = raw_data.get("metadata", {})
    menimbang_raw = raw_data.get("menimbang", [])
    mengingat_raw = raw_data.get("mengingat", [])
    penjelasan_raw = raw_data.get("penjelasan_umum", "")
    
    # Enrich Menimbang dengan Taksonomi Landasan
    enriched_menimbang = [
        {
            "huruf": "a",
            "kategori": "Landasan Yuridis Konstitusional",
            "kategori_badge": "bg-indigo-100 text-indigo-800 border-indigo-200",
            "esensi": "Mandat Pasal 18 ayat (7) UUD 1945 mengenai pengaturan susunan dan tata cara penyelenggaraan Pemda dalam Undang-Undang.",
            "teks": menimbang_raw[0] if len(menimbang_raw) > 0 else "",
            "fokus": "Kepatuhan terhadap hierarki norma konstitusi."
        },
        {
            "huruf": "b",
            "kategori": "Landasan Filosofis & Teleologis",
            "kategori_badge": "bg-emerald-100 text-emerald-800 border-emerald-200",
            "esensi": "Akselerasi kesejahteraan masyarakat melalui peningkatan pelayanan publik, pemberdayaan, peran serta masyarakat, dan daya saing daerah berlandaskan demokrasi, pemerataan, keadilan, dan kekhasan daerah dalam NKRI.",
            "teks": menimbang_raw[1] if len(menimbang_raw) > 1 else "",
            "fokus": "Tujuan hakiki penyelenggaraan otonomi daerah."
        },
        {
            "huruf": "c",
            "kategori": "Landasan Efisiensi & Hubungan Tata Kelola",
            "kategori_badge": "bg-blue-100 text-blue-800 border-blue-200",
            "esensi": "Peningkatan efisiensi dan efektivitas melalui pembinaan hubungan harmonis Pusat-Daerah dan Antar-Daerah, pengelolaan potensi keragaman, serta antisipasi persaingan global.",
            "teks": menimbang_raw[2] if len(menimbang_raw) > 2 else "",
            "fokus": "Harmonisasi hubungan vertikal & horizontal pemerintahan."
        },
        {
            "huruf": "d",
            "kategori": "Landasan Sosiologis & Transformasi Regulasi",
            "kategori_badge": "bg-amber-100 text-amber-800 border-amber-200",
            "esensi": "Undang-Undang Nomor 32 Tahun 2004 sudah tidak sesuai lagi dengan dinamika ketatanegaraan dan tuntutan zaman sehingga perlu diganti secara komprehensif.",
            "teks": menimbang_raw[3] if len(menimbang_raw) > 3 else "",
            "fokus": "Urgensi pergantian UU 32/2004."
        },
        {
            "huruf": "e",
            "kategori": "Landasan Formal Penetapan UU",
            "kategori_badge": "bg-purple-100 text-purple-800 border-purple-200",
            "esensi": "Keputusan pembentukan Undang-Undang tentang Pemerintahan Daerah berdasarkan pertimbangan huruf a, b, c, dan d.",
            "teks": menimbang_raw[4] if len(menimbang_raw) > 4 else "",
            "fokus": "Dasar pembentukan undang-undang baru."
        }
    ]
    
    # Enrich Mengingat dengan Rujukan UUD 1945
    pasal_uud_rujukan = [
        {
            "pasal": "Pasal 1 UUD 1945",
            "substansi": "Negara Indonesia ialah Negara Kesatuan yang berbentuk Republik (kedaulatan di tangan rakyat).",
            "implikasi": "Prinsip dasar kesatuan wilayah dan tata kelola nasional yang tidak terbagi."
        },
        {
            "pasal": "Pasal 4 UUD 1945",
            "substansi": "Presiden Republik Indonesia memegang kekuasaan pemerintahan menurut Undang-Undang Dasar.",
            "implikasi": "Presiden sebagai pemegang tanggung jawab akhir penyelenggaraan pemerintahan negara."
        },
        {
            "pasal": "Pasal 5 ayat (1) UUD 1945",
            "substansi": "Presiden berhak mengajukan rancangan undang-undang kepada Dewan Perwakilan Rakyat.",
            "implikasi": "Inisiatif eksekutif dalam legislasi nasional."
        },
        {
            "pasal": "Pasal 17 ayat (1) & (3) UUD 1945",
            "substansi": "Presiden dibantu menteri-menteri negara; setiap menteri membidangi urusan tertentu dalam pemerintahan.",
            "implikasi": "Dasar kewenangan K/L teknis dalam pembagian urusan konkuren."
        },
        {
            "pasal": "Pasal 18 UUD 1945",
            "substansi": "Pembagian daerah provinsi, kabupaten/kota; wewenang mengatur & mengurus urusan pemerintahan menurut Asas Otonomi dan Tugas Pembantuan.",
            "implikasi": "Pondasi utama hukum otonomi daerah di Indonesia."
        },
        {
            "pasal": "Pasal 18A UUD 1945",
            "substansi": "Hubungan wewenang, pelayanan umum, dan pemanfaatan sumber daya antara pemerintah pusat dan daerah diatur secara adil dan selaras.",
            "implikasi": "Keseimbangan fiskal dan pembagian kewenangan konkuren."
        },
        {
            "pasal": "Pasal 18B UUD 1945",
            "substansi": "Pengakuan satuan pemerintahan daerah khusus/istimewa dan kesatuan masyarakat hukum adat beserta hak-hak tradisionalnya.",
            "implikasi": "Asas asimetris dan penghormatan kearifan lokal."
        },
        {
            "pasal": "Pasal 20 UUD 1945",
            "substansi": "DPR memegang kekuasaan membentuk UU; setiap RUU dibahas bersama Presiden untuk mendapat persetujuan bersama.",
            "implikasi": "Legitimasi legislasi bersama DPR RI & Presiden."
        },
        {
            "pasal": "Pasal 22D ayat (2) UUD 1945",
            "substansi": "DPD ikut membahas RUU yang berkaitan dengan otonomi daerah, hubungan pusat-daerah, serta pembentukan/pemekaran daerah.",
            "implikasi": "Keterlibatan perwakilan daerah dalam perumusan kebijakan otonomi."
        },
        {
            "pasal": "Pasal 23E ayat (2) UUD 1945",
            "substansi": "Hasil pemeriksaan keuangan BPK diserahkan kepada DPR, DPD, dan DPRD sesuai kewenangannya.",
            "implikasi": "Akuntabilitas dan audit pengawasan keuangan daerah."
        }
    ]
    
    return {
        "status": "success",
        "data": {
            "metadata": metadata,
            "menimbang": enriched_menimbang,
            "mengingat": {
                "teks_asli": mengingat_raw[0] if mengingat_raw else "",
                "daftar_rujukan_uud": pasal_uud_rujukan,
                "klausa_persetujuan": "Dengan Persetujuan Bersama DEWAN PERWAKILAN RAKYAT REPUBLIK INDONESIA dan PRESIDEN REPUBLIK INDONESIA MEMUTUSKAN: Menetapkan UNDANG-UNDANG TENTANG PEMERINTAHAN DAERAH."
            },
            "penjelasan_umum": {
                "teks_lengkap": penjelasan_raw,
                "total_karakter": len(penjelasan_raw) if isinstance(penjelasan_raw, str) else 0
            }
        }
    }

@router.get("/summary")
async def get_uu23_summary():
    """Mengambil statistik kuantitatif portal evaluasi UU 23."""
    # Initialize with sentinel values (not magic numbers)
    total_usulan_kl = 0
    total_usulan_daerah = 0
    total_bidang = 0
    total_nspk = 0
    total_sub_urusan = 0
    total_butir = 0
    
    if os.path.exists(MASTER_JSON_PATH):
        with open(MASTER_JSON_PATH, "r", encoding="utf-8") as f:
            m_data = json.load(f)
            meta = m_data.get("metadata", {})
            total_usulan_kl = meta.get("total_usulan_kl", 0)
            total_usulan_daerah = meta.get("total_usulan_daerah", 0)
            total_bidang = meta.get("total_bidang_eksisting", 0)
            total_nspk = meta.get("total_regulasi_nspk_rujukan", 0)
            total_sub_urusan = meta.get("total_sub_urusan", 0)
            total_butir = meta.get("total_butir_kewenangan_eksisting", 0)
    
    # Fallback: query DB live if metadata missing these fields
    if total_sub_urusan == 0 or total_butir == 0 or total_bidang == 0:
        try:
            conn = get_db_conn()
            cur = conn.cursor()
            if total_bidang == 0:
                cur.execute("SELECT COUNT(*) FROM uu23_lampiran_bidang;")
                total_bidang = cur.fetchone()[0]
            if total_sub_urusan == 0:
                cur.execute("SELECT COUNT(*) FROM uu23_lampiran_sub_urusan;")
                total_sub_urusan = cur.fetchone()[0]
            if total_butir == 0:
                cur.execute("SELECT COUNT(*) FROM uu23_lampiran_kewenangan_butir;")
                total_butir = cur.fetchone()[0]
            cur.close()
            conn.close()
        except Exception:
            # DB unavailable — leave as 0 (frontend should handle gracefully)
            pass
            
    submissions = load_client_submissions()
    pending_submissions = len([s for s in submissions if s.get("status") == "PENDING"])
    approved_submissions = len([s for s in submissions if s.get("status") == "APPROVED"])
    
    return {
        "status": "success",
        "data": {
            "total_bidang_lampiran": total_bidang,
            "total_sub_urusan": total_sub_urusan,
            "total_butir_kewenangan_eksisting": total_butir,
            "total_usulan_kl": total_usulan_kl,
            "total_usulan_daerah": total_usulan_daerah,
            "total_usulan_terintegrasi": total_usulan_kl + total_usulan_daerah,
            "total_regulasi_nspk": total_nspk,
            "client_submissions_pending": pending_submissions,
            "client_submissions_approved": approved_submissions,
            "last_updated": datetime.now().isoformat()
        }
    }

@router.get("/matriks-komparasi")
async def get_matriks_komparasi(
    bidang_kode: Optional[str] = Query(None, description="Kode Bidang (A s.d. FF)"),
    search: Optional[str] = Query(None, description="Pencarian kata kunci"),
    pengusul: Optional[str] = Query(None, description="Filter K/L atau Pemda")
):
    """Mengambil data matriks komparasi 3-kolom lengkap."""
    if not os.path.exists(MASTER_JSON_PATH):
        raise HTTPException(status_code=404, detail="File master matriks belum digenerate.")
        
    with open(MASTER_JSON_PATH, "r", encoding="utf-8") as f:
        master = json.load(f)
        
    data = master.get("data_komparasi", [])
    
    # Filter by Bidang
    if bidang_kode and bidang_kode.upper() != "SEMUA":
        data = [b for b in data if b.get("kode", "").upper() == bidang_kode.upper()]
        
    # Filter by Search Keyword
    if search:
        s_lower = search.lower()
        filtered = []
        for b in data:
            match_bidang = s_lower in b.get("nama_bidang", "").lower() or s_lower in b.get("judul", "").lower()
            matching_kl = [u for u in b.get("usulan_kl_bidang", []) if s_lower in u.get("substansi", "").lower() or s_lower in u.get("permasalahan", "").lower() or s_lower in u.get("rekomendasi", "").lower() or s_lower in u.get("instansi", "").lower()]
            matching_daerah = [u for u in b.get("usulan_daerah_bidang", []) if s_lower in u.get("substansi", "").lower() or s_lower in u.get("permasalahan", "").lower() or s_lower in u.get("rekomendasi", "").lower() or s_lower in u.get("daerah", "").lower()]
            
            if match_bidang or matching_kl or matching_daerah:
                b_copy = dict(b)
                if matching_kl:
                    b_copy["usulan_kl_bidang"] = matching_kl
                if matching_daerah:
                    b_copy["usulan_daerah_bidang"] = matching_daerah
                filtered.append(b_copy)
        data = filtered
        
    return {
        "status": "success",
        "total_bidang_returned": len(data),
        "data": data
    }

@router.get("/nspk-inventory")
async def get_nspk_inventory(bidang: Optional[str] = None, search: Optional[str] = None):
    """Mengambil inventaris regulasi pelaksana NSPK dari PostgreSQL nspk_regulasi_master (dengan fallback JSON)."""
    # 1. Coba ambil dari living database modul nspk-registry
    try:
        nspk_registry_path = os.path.join(WORKSPACE_DIR, "workspace", "nspk-registry")
        if nspk_registry_path not in sys.path:
            sys.path.insert(0, nspk_registry_path)
        from connectors.korespondensi_enricher import fetch_nspk_inventory_from_db
        db_res = fetch_nspk_inventory_from_db(bidang=bidang, search=search, limit=500)
        if db_res and db_res.get("total", 0) > 0:
            return db_res
    except Exception as e:
        print(f"Fallback nspk JSON karena error DB: {e}")

    # 2. Fallback ke file JSON statis jika DB kosong atau tidak terhubung
    if not os.path.exists(NSPK_JSON_PATH):
        raise HTTPException(status_code=404, detail="File inventaris NSPK belum tersedia.")
        
    with open(NSPK_JSON_PATH, "r", encoding="utf-8") as f:
        nspk_data = json.load(f)
        
    regulasi = nspk_data.get("daftar_regulasi", [])
    
    if bidang and bidang.upper() != "SEMUA":
        regulasi = [r for r in regulasi if bidang.lower() in r.get("bidang", "").lower()]
        
    if search:
        s_lower = search.lower()
        regulasi = [r for r in regulasi if s_lower in r.get("judul_regulasi", "").lower() or s_lower in r.get("bidang", "").lower()]
        
    return {
        "status": "success",
        "total": len(regulasi),
        "data": regulasi
    }

@router.get("/matriks-batang-tubuh")
async def get_matriks_batang_tubuh(
    kluster: Optional[str] = Query(None, description="Kluster Isu"),
    bab: Optional[str] = Query(None, description="Nomor Bab"),
    pasal: Optional[int] = Query(None, description="Nomor Pasal"),
    search: Optional[str] = Query(None, description="Kata Kunci Pencarian")
):
    """Mengambil matriks komparasi 3-kolom Batang Tubuh UU 23/2014 (Pasal per Pasal)."""
    if not os.path.exists(BATANG_TUBUH_JSON_PATH):
        raise HTTPException(status_code=404, detail="File master matriks batang tubuh belum digenerate.")
        
    with open(BATANG_TUBUH_JSON_PATH, "r", encoding="utf-8") as f:
        master = json.load(f)
        
    data = master.get("data_komparasi_pasal", [])
    
    # Filter by Kluster
    if kluster and kluster.upper() != "SEMUA":
        data = [p for p in data if p.get("kluster_isu", "").lower() == kluster.lower()]
        
    # Filter by Bab
    if bab and bab.upper() != "SEMUA":
        data = [p for p in data if bab.lower() in p.get("bab_nomor", "").lower()]
        
    # Filter by Nomor Pasal
    if pasal:
        data = [p for p in data if p.get("pasal_nomor") == pasal]
        
    # Filter by Search
    if search:
        s_lower = search.lower()
        filtered = []
        for p in data:
            match_header = (
                s_lower in p.get("pasal_label", "").lower()
                or s_lower in p.get("bab_judul", "").lower()
                or s_lower in p.get("kluster_isu", "").lower()
                or s_lower in p.get("teks_eksisting", "").lower()
            )
            matching_kl = [
                u for u in p.get("usulan_kl_mk", [])
                if s_lower in u.get("instansi", "").lower()
                or s_lower in u.get("substansi", "").lower()
                or s_lower in u.get("uraian", "").lower()
            ]
            matching_daerah = [
                u for u in p.get("usulan_daerah", [])
                if s_lower in u.get("daerah", "").lower()
                or s_lower in u.get("substansi", "").lower()
                or s_lower in u.get("rekomendasi", "").lower()
            ]
            if match_header or matching_kl or matching_daerah:
                p_copy = dict(p)
                filtered.append(p_copy)
        data = filtered
        
    return {
        "status": "success",
        "metadata": master.get("metadata", {}),
        "daftar_kluster": master.get("daftar_kluster", []),
        "total_pasal_returned": len(data),
        "data": data
    }

@router.get("/batang-tubuh")
async def get_batang_tubuh(pasal: Optional[int] = None, bab: Optional[str] = None):
    """Mengambil data pasal dan batang tubuh UU 23/2014."""
    # Priority fallback to structured matriks if available
    if os.path.exists(BATANG_TUBUH_JSON_PATH):
        with open(BATANG_TUBUH_JSON_PATH, "r", encoding="utf-8") as f:
            master = json.load(f)
            data = master.get("data_komparasi_pasal", [])
            if pasal:
                data = [p for p in data if p.get("pasal_nomor") == pasal]
            if bab:
                data = [p for p in data if bab.lower() in p.get("bab_nomor", "").lower()]
            return {
                "status": "success",
                "total": len(data),
                "data": data
            }
            
    try:
        with get_db_conn() as conn:
            with conn.cursor() as cur:
                query = """
                    SELECT p.id, p.nomor as no_pasal, p.judul as judul_pasal, p.teks as teks_pasal, b.nomor as no_bab, b.judul as judul_bab
                    FROM uu23_pasal p
                    LEFT JOIN uu23_bab b ON p.bab_id = b.id
                """
                params = []
                if pasal:
                    query += " WHERE p.nomor = %s"
                    params.append(pasal)
                query += " ORDER BY p.nomor LIMIT 100;"
                
                cur.execute(query, params)
                rows = cur.fetchall()
                
                result = []
                for r in rows:
                    result.append({
                        "pasal_id": r[0],
                        "no_pasal": r[1],
                        "judul_pasal": r[2] or f"Pasal {r[1]}",
                        "teks_pasal": r[3] or "",
                        "no_bab": r[4] or "",
                        "judul_bab": r[5] or ""
                    })
                return {"status": "success", "total": len(result), "data": result}
    except Exception as e:
        return {"status": "success", "data": [], "message": f"Database fallback: {e}"}

def _load_sarmak_daerah_index():
    """Memuat & memvalidasi index korespondensi Sarmak Daerah.

    Mengembalikan tuple ``(records, meta)``. ``meta`` memuat status validasi
    (``ok``/``warning``/``error``), jumlah record, dan penanda sinkronisasi
    (``terakhir_sinkronisasi`` + ``is_stale``) untuk deteksi index basi.
    """
    index_path = os.path.join(STORAGE_REPORTS_DIR, "index_sarmak_daerah.json")
    meta = {
        "status": "ok",
        "total_records": 0,
        "invalid_records": 0,
        "terakhir_sinkronisasi": None,
        "is_stale": None,
        "staleness_days": SARMAK_DAERAH_STALENESS_DAYS,
        "source_file": index_path,
    }

    if not os.path.exists(index_path):
        meta["status"] = "error"
        meta["message"] = "Index Sarmak Daerah tidak ditemukan."
        return [], meta

    try:
        with open(index_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        records = data.get("records", []) if isinstance(data, dict) else []
        if not isinstance(records, list):
            raise ValueError("Struktur 'records' bukan list.")
    except Exception as err:
        meta["status"] = "error"
        meta["message"] = f"Gagal membaca index Sarmak Daerah: {err}"
        return [], meta

    valid_records, invalid = [], 0
    for rec in records:
        if isinstance(rec, dict) and all(k in rec for k in SARMAK_DAERAH_REQUIRED_KEYS):
            valid_records.append(rec)
        else:
            invalid += 1

    # Penanda sinkronisasi: metadata master index relasi (utama) -> mtime file (fallback).
    synced = None
    if os.path.exists(MASTER_INDEX_RELASI_PEMDA_PATH):
        try:
            with open(MASTER_INDEX_RELASI_PEMDA_PATH, "r", encoding="utf-8") as f:
                synced = (json.load(f).get("metadata") or {}).get("terakhir_sinkronisasi")
        except Exception:
            synced = None
    if not synced:
        synced = datetime.fromtimestamp(os.path.getmtime(index_path)).strftime("%Y-%m-%d %H:%M:%S")

    meta["total_records"] = len(valid_records)
    meta["invalid_records"] = invalid
    meta["terakhir_sinkronisasi"] = synced
    meta["status"] = "warning" if invalid else "ok"

    try:
        age_days = (datetime.now() - datetime.strptime(synced, "%Y-%m-%d %H:%M:%S")).days
        meta["age_days"] = age_days
        meta["is_stale"] = age_days > SARMAK_DAERAH_STALENESS_DAYS
    except Exception:
        meta["is_stale"] = None

    return valid_records, meta


@router.get("/korespondensi")
async def get_korespondensi_uu23():
    """
    Mengambil daftar terintegrasi korespondensi masukan:
    1. Surat Resmi Sarmak 24 Kementerian & Lembaga (37 Dokumen Google Drive)
    2. Surat Masuk Sarmak Pemerintah Daerah (Pemprov / Pemkab / Pemkot)
    3. Surat Masuk & Nota Dinas PUU Eksternal di Database PostgreSQL
    """
    result = []
    
    # 1. Load Sarmak K/L from Master GDrive Index & DIM
    sarmak_kl_index_path = os.path.join(STORAGE_REPORTS_DIR, "index_sarmak_kl_gdrive.json")
    master_dim_path = os.path.join(STORAGE_REPORTS_DIR, "master_dim_24_kl_uu23.json")
    
    dim_map_by_kl = {}
    if os.path.exists(master_dim_path):
        try:
            with open(master_dim_path, "r", encoding="utf-8") as f:
                m_data = json.load(f)
                for it in m_data.get("items", []):
                    inst = it.get("instansi", "")
                    if inst not in dim_map_by_kl:
                        dim_map_by_kl[inst] = {
                            "nomor": it.get("nomor_surat"),
                            "tgl": it.get("tanggal_surat"),
                            "penandatangan": it.get("penandatangan"),
                            "url": it.get("gdrive_url"),
                            "count": 0
                        }
                    dim_map_by_kl[inst]["count"] += 1
        except Exception as e:
            print(f"Error loading master DIM map: {e}")

    if os.path.exists(sarmak_kl_index_path):
        try:
            with open(sarmak_kl_index_path, "r", encoding="utf-8") as f:
                idx_data = json.load(f)
                files = idx_data.get("files", [])
                
                # Group files by instansi
                grouped_kl = {}
                for f_item in files:
                    inst = f_item.get("instansi", "Kementerian / Lembaga")
                    if inst not in grouped_kl:
                        grouped_kl[inst] = []
                    grouped_kl[inst].append(f_item)
                    
                for idx, (inst, f_list) in enumerate(grouped_kl.items(), 1):
                    primary_f = f_list[0]
                    dim_info = dim_map_by_kl.get(inst, {})
                    nomor_surat = dim_info.get("nomor") or primary_f.get("nomor_surat") or f"SR-KL/{idx:03d}/BANGDA/2025"
                    tgl_surat = dim_info.get("tgl") or primary_f.get("tanggal") or "2025-10-15"
                    tahun_val = tgl_surat[:4] if len(tgl_surat) >= 4 and tgl_surat[:4].isdigit() else "2025"
                    penandatangan = dim_info.get("penandatangan") or "Pimpinan Kementerian/Lembaga"
                    dim_count = dim_info.get("count", len(f_list))
                    
                    result.append({
                        "id": f"sarmak-kl-{idx}",
                        "unique_id": f"SARMAK-KL-{idx:03d}",
                        "kategori": "SARMAK_KL",
                        "kategori_label": "Kementerian / Lembaga",
                        "dari": inst,
                        "nomor_surat": nomor_surat,
                        "tanggal_surat": tgl_surat,
                        "tahun_arsip": tahun_val,
                        "penandatangan": penandatangan,
                        "hal": f"Penyampaian Rekomendasi & Saran Masukan Arah Kebijakan Perubahan UU No. 23 Tahun 2014 ({dim_count} Butir Usulan)",
                        "disposisi": f"Terinventarisasi pada Sub-Modul DIM ({dim_count} Butir Rekomendasi)",
                        "total_files": len(f_list),
                        "file_url": primary_f.get("gdrive_url"),
                        "all_files": [
                            {"filename": f.get("filename"), "tipe": f.get("tipe"), "gdrive_url": f.get("gdrive_url")}
                            for f in f_list
                        ],
                        "dim_link": f"/evaluasi-uu23/dim-kl?instansi={inst}"
                    })
        except Exception as err:
            print(f"Error building sarmak KL korespondensi: {err}")

    # 2. Sarmak Pemerintah Daerah (Provinsi / Kabupaten / Kota)
    #    Dikelompokkan per Pemda (pola `all_files` ala K/L): 19 berkas -> 16 baris.
    daerah_records, sarmak_daerah_meta = _load_sarmak_daerah_index()
    if sarmak_daerah_meta.get("status") == "error":
        print(f"[korespondensi] {sarmak_daerah_meta.get('message')}")

    grouped_daerah, daerah_order = {}, []
    for rec in daerah_records:
        key = rec.get("daerah") or (rec.get("dari", "") or "").replace("Pemerintah ", "").strip()
        if key not in grouped_daerah:
            grouped_daerah[key] = []
            daerah_order.append(key)
        grouped_daerah[key].append(rec)

    for gidx, key in enumerate(daerah_order, 1):
        files = grouped_daerah[key]
        primary = files[0]
        merged_butir = sorted({b for f in files for b in (f.get("butir_usulan") or [])})
        merged_pasal = sorted({p for f in files for p in (f.get("pasal_terdampak") or [])})

        result.append({
            "id": f"sarmak-daerah-{gidx:02d}",
            "unique_id": f"SARMAK-PEMDA-{gidx:03d}",
            "kategori": "SARMAK_DAERAH",
            "kategori_label": primary.get("kategori_label"),
            "dari": primary.get("dari"),
            "daerah": key,
            "nomor_surat": primary.get("nomor_surat"),
            "catatan": primary.get("catatan"),
            "tanggal_surat": primary.get("tanggal_surat"),
            "tahun_arsip": primary.get("tahun_arsip"),
            "penandatangan": primary.get("penandatangan"),
            "hal": primary.get("hal"),
            "disposisi": primary.get("disposisi"),
            "total_files": len(files),
            "file_url": primary.get("file_url"),
            "file_download_url": primary.get("file_download_url"),
            "file_sha256": primary.get("file_sha256"),
            "size": primary.get("size"),
            "dim_link": primary.get("dim_link"),
            "butir_usulan": merged_butir,
            "pasal_terdampak": merged_pasal,
            "all_files": [
                {
                    "filename": f.get("filename"),
                    "tipe": f.get("format") or "PDF",
                    "size": f.get("size"),
                    "gdrive_url": f.get("file_url"),
                    "gdrive_download_url": f.get("file_download_url"),
                }
                for f in files
            ],
        })

    # 3. Query Surat Masuk from PostgreSQL DB
    try:
        with get_db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, unique_id, tanggal_surat::text, dari, hal
                    FROM surat_masuk_puu_eksternal
                    WHERE hal ILIKE '%23%' OR hal ILIKE '%lampiran%' OR hal ILIKE '%urusan%' OR hal ILIKE '%masukan%' OR hal ILIKE '%saran%' OR hal ILIKE '%kebijakan%' OR hal ILIKE '%otonomi%'
                    ORDER BY id DESC LIMIT 30;
                """)
                rows = cur.fetchall()
                for r in rows:
                    tgl = r[2] or "2026-01-01"
                    result.append({
                        "id": f"db-surat-{r[0]}",
                        "unique_id": r[1] or f"PUU-EXT-{r[0]}",
                        "kategori": "SURAT_EKSTERNAL",
                        "kategori_label": "Register PUU",
                        "tanggal_surat": tgl,
                        "tahun_arsip": tgl[:4] if len(tgl) >= 4 else "2026",
                        "dari": r[3] or "Instansi Pemohon",
                        "hal": r[4] or "Permohonan Harmonisasi Regulasi",
                        "disposisi": "Tercatat di Register Arsip Surat Masuk PUU",
                        "nomor_surat": r[1] or "—",
                        "file_url": "https://drive.google.com/drive/folders/1l8lBkA9alVVz3oH28qVli99HBJr8ajs0"
                    })
    except Exception as e:
        print(f"Database query error in korespondensi: {e}")

    return {
        "status": "success",
        "total": len(result),
        "total_sarmak_kl": len([r for r in result if r.get("kategori") == "SARMAK_KL"]),
        "total_sarmak_daerah": len([r for r in result if r.get("kategori") == "SARMAK_DAERAH"]),
        "total_surat_eksternal": len([r for r in result if r.get("kategori") == "SURAT_EKSTERNAL"]),
        "sarmak_daerah_meta": sarmak_daerah_meta,
        "data": result
    }

@router.post("/client/submit")
async def submit_client_proposal(proposal: ClientSubmissionRequest):
    """Menerima input usulan dari Klien Terverifikasi."""
    submissions = load_client_submissions()
    
    new_id = str(uuid.uuid4())
    submission_entry = {
        "id": new_id,
        "instansi_pengusul": proposal.instansi_pengusul,
        "tipe_instansi": proposal.tipe_instansi,
        "nama_pejabat": proposal.nama_pejabat,
        "nomor_surat_pengantar": proposal.nomor_surat_pengantar,
        "tanggal_surat": proposal.tanggal_surat or datetime.now().strftime("%Y-%m-%d"),
        "bidang_kode": proposal.bidang_kode.upper(),
        "nama_sub_urusan": proposal.nama_sub_urusan,
        "permasalahan_lapangan": proposal.permasalahan_lapangan,
        "usulan_rekomendasi_redaksional": proposal.usulan_rekomendasi_redaksional,
        "tipologi_perubahan": proposal.tipologi_perubahan,
        "rujukan_regulasi_nspk": proposal.rujukan_regulasi_nspk,
        "file_surat_url": proposal.file_surat_url,
        "status": "PENDING", # PENDING | APPROVED | REJECTED
        "submitted_at": datetime.now().isoformat(),
        "verified_badge": f"TERVERIFIKASI: {proposal.instansi_pengusul.upper()} (NO: {proposal.nomor_surat_pengantar})"
    }
    
    submissions.append(submission_entry)
    save_client_submissions(submissions)
    
    return {
        "status": "success",
        "message": "Usulan berhasil dikirimkan dan masuk ke Meja Kurasi Analis PUU Bangda.",
        "submission_id": new_id
    }

@router.get("/curation/pending")
async def get_pending_curation():
    """Mengambil antrean usulan yang menunggu kurasi analis."""
    submissions = load_client_submissions()
    pending = [s for s in submissions if s.get("status") == "PENDING"]
    return {"status": "success", "total": len(pending), "data": pending}

@router.put("/curation/{submission_id}/approve")
async def approve_submission(submission_id: str, catatan_analis: Optional[str] = Body(None, embed=True)):
    """Menyetujui usulan dan menggabungkannya ke dalam Matriks Master."""
    submissions = load_client_submissions()
    found = False
    target_sub = None
    
    for s in submissions:
        if s.get("id") == submission_id:
            s["status"] = "APPROVED"
            s["approved_at"] = datetime.now().isoformat()
            s["catatan_analis"] = catatan_analis or "Disetujui untuk diintegrasikan ke draf matriks resmi."
            found = True
            target_sub = s
            break
            
    if not found:
        raise HTTPException(status_code=404, detail="Submission tidak ditemukan.")
        
    save_client_submissions(submissions)
    
    # Inject to Master JSON
    if os.path.exists(MASTER_JSON_PATH) and target_sub:
        with open(MASTER_JSON_PATH, "r", encoding="utf-8") as f:
            m_data = json.load(f)
            
        b_target = target_sub["bidang_kode"]
        new_point = {
            "instansi": target_sub["instansi_pengusul"],
            "daerah": target_sub["instansi_pengusul"],
            "file_name": target_sub["nomor_surat_pengantar"],
            "file_url": target_sub.get("file_surat_url", ""),
            "bidang_nama_asli": target_sub["nama_sub_urusan"],
            "bidang_kode": b_target,
            "substansi": target_sub["nama_sub_urusan"],
            "permasalahan": target_sub["permasalahan_lapangan"],
            "rekomendasi": target_sub["usulan_rekomendasi_redaksional"],
            "keterangan": f"Disetujui melalui Portal Klien Terverifikasi ({target_sub['verified_badge']})"
        }
        
        for b in m_data.get("data_komparasi", []):
            if b.get("kode") == b_target:
                if target_sub["tipe_instansi"] == "KEMENTERIAN_LEMBAGA":
                    b["usulan_kl_bidang"].append(new_point)
                else:
                    b["usulan_daerah_bidang"].append(new_point)
                break
                
        with open(MASTER_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(m_data, f, indent=2, ensure_ascii=False)
            
    return {
        "status": "success",
        "message": f"Usulan ID {submission_id} berhasil disetujui dan dimasukkan ke Matriks Master.",
        "submission": target_sub
    }

@router.get("/inventaris-bangda")
async def get_inventaris_bangda(
    bidang: Optional[str] = Query(None, description="Filter Bidang Urusan"),
    urusan_konkuren: Optional[str] = Query(None, description="Filter Kategori Urusan Konkuren"),
    search: Optional[str] = Query(None, description="Pencarian kata kunci")
):
    """Mengambil 108 catatan inventaris masalah & solusi Ditjen Bina Bangda dari Google Form."""
    try:
        with get_db_conn() as conn:
            with conn.cursor() as cur:
                query = """
                    SELECT 
                        id, 
                        timestamp::text, 
                        urusan_konkuren, 
                        bidang_urusan, 
                        sub_urusan, 
                        permasalahan_umum_pusat, 
                        kewenangan_pusat, 
                        nspk_pusat, 
                        alokasi_anggaran_pusat, 
                        permasalahan_umum_daerah, 
                        kewenangan_daerah, 
                        kebijakan_nspk_daerah, 
                        solusi_pusat, 
                        solusi_daerah, 
                        tindak_lanjut_pusat, 
                        tindak_lanjut_daerah
                    FROM uu23_implementasi_clean
                    WHERE 1=1
                """
                params = []
                
                if bidang and bidang.upper() != "SEMUA":
                    query += " AND bidang_urusan ILIKE %s"
                    params.append(f"%{bidang}%")
                    
                if urusan_konkuren and urusan_konkuren.upper() != "SEMUA":
                    query += " AND urusan_konkuren ILIKE %s"
                    params.append(f"%{urusan_konkuren}%")
                    
                if search:
                    query += """ AND (
                        bidang_urusan ILIKE %s OR 
                        sub_urusan ILIKE %s OR 
                        permasalahan_umum_pusat ILIKE %s OR 
                        permasalahan_umum_daerah ILIKE %s OR 
                        solusi_pusat ILIKE %s OR 
                        solusi_daerah ILIKE %s
                    )"""
                    s_param = f"%{search}%"
                    params.extend([s_param, s_param, s_param, s_param, s_param, s_param])
                    
                query += " ORDER BY id ASC;"
                cur.execute(query, params)
                rows = cur.fetchall()
                
                # Load structured modal details if available
                modal_details_map = {}
                details_json_path = "/home/aseps/MCP/storage/reports/bangda_modal_details.json"
                if os.path.exists(details_json_path):
                    try:
                        with open(details_json_path, "r", encoding="utf-8") as f:
                            details_list = json.load(f)
                            for d in details_list:
                                key = f"{d.get('bidang_urusan', '').lower().strip()}||{d.get('sub_urusan', '').lower().strip()}"
                                modal_details_map[key] = d
                    except Exception as err:
                        print(f"Error loading modal details: {err}")

                result = []
                for r in rows:
                    bidang_u = r[3] or "Umum"
                    sub_u = r[4] or "Umum / Lintas Sub-Urusan"
                    lookup_key = f"{bidang_u.lower().strip()}||{sub_u.lower().strip()}"
                    
                    # Exact or fuzzy match in modal_details_map
                    matched_detail = modal_details_map.get(lookup_key)
                    if not matched_detail:
                        for k, v in modal_details_map.items():
                            k_bidang, k_sub = k.split("||") if "||" in k else ("", "")
                            if (k_bidang in bidang_u.lower() or bidang_u.lower() in k_bidang) and (k_sub in sub_u.lower() or sub_u.lower() in k_sub):
                                matched_detail = v
                                break

                    result.append({
                        "id": r[0],
                        "timestamp": r[1],
                        "urusan_konkuren": r[2] or "Urusan Pemerintahan Konkuren",
                        "bidang_urusan": bidang_u,
                        "sub_urusan": sub_u,
                        "permasalahan_pusat": r[5] or "",
                        "kewenangan_pusat": r[6] or "",
                        "nspk_pusat": r[7] or "",
                        "anggaran_pusat": r[8] or "",
                        "permasalahan_daerah": r[9] or "",
                        "kewenangan_daerah": r[10] or "",
                        "nspk_daerah": r[11] or "",
                        "solusi_pusat": r[12] or "",
                        "solusi_daerah": r[13] or "",
                        "tindak_lanjut_pusat": r[14] or "",
                        "tindak_lanjut_daerah": r[15] or "",
                        "detail_structured": matched_detail
                    })
                    
                return {
                    "status": "success",
                    "total": len(result),
                    "sumber": "Google Form: Inventarisasi Masalah Implementasi UU 23/2014 Ditjen Bina Bangda",
                    "google_form_url": "https://docs.google.com/forms/d/1zBlddN_HrFA811Kl5oBkrE-XhTPToGseXh7hplMS9es/viewform",
                    "data": result
                }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@router.get("/laporan-sesditjen")
async def get_laporan_sesditjen():
    """Mengambil naskah rekap laporan lengkap dengan struktur penulisan & indentasi resmi ke Sesditjen."""
    report_json_path = "/home/aseps/MCP/storage/reports/laporan_ses_bangda_structured.json"
    if not os.path.exists(report_json_path):
        raise HTTPException(status_code=404, detail="Naskah rekap laporan belum digenerate.")
        
    with open(report_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
        
    return {
        "status": "success",
        "data": data,
        "docx_download_url": "/static/docs/LAPORAN_INVENTARISASI_MASALAH_UU23_Ses.docx"
    }

class KuesionerSubditInput(BaseModel):
    id: Optional[int] = None
    email_address: Optional[str] = "analis.bangda@kemendagri.go.id"
    urusan_konkuren: Optional[str] = "Urusan Wajib Pelayanan Dasar"
    bidang_urusan: str
    sub_urusan: str
    permasalahan_umum_pusat: Optional[str] = ""
    kewenangan_pusat: Optional[str] = ""
    nspk_pusat: Optional[str] = ""
    alokasi_anggaran_pusat: Optional[str] = ""
    permasalahan_umum_daerah: Optional[str] = ""
    kewenangan_daerah: Optional[str] = ""
    kebijakan_nspk_daerah: Optional[str] = ""
    solusi_pusat: Optional[str] = ""
    solusi_daerah: Optional[str] = ""
    tindak_lanjut_pusat: Optional[str] = ""
    tindak_lanjut_daerah: Optional[str] = ""

@router.post("/inventaris-bangda/submit")
async def submit_kuesioner_subdit(payload: KuesionerSubditInput):
    """Menyimpan atau mengoreksi masukan kuesioner subdit Ditjen Bina Bangda (Reverse Input)."""
    try:
        with get_db_conn() as conn:
            with conn.cursor() as cur:
                if payload.id:
                    # Update existing entry
                    query = """
                        UPDATE uu23_implementasi_clean SET
                            urusan_konkuren = %s,
                            bidang_urusan = %s,
                            sub_urusan = %s,
                            permasalahan_umum_pusat = %s,
                            kewenangan_pusat = %s,
                            nspk_pusat = %s,
                            alokasi_anggaran_pusat = %s,
                            permasalahan_umum_daerah = %s,
                            kewenangan_daerah = %s,
                            kebijakan_nspk_daerah = %s,
                            solusi_pusat = %s,
                            solusi_daerah = %s,
                            tindak_lanjut_pusat = %s,
                            tindak_lanjut_daerah = %s,
                            timestamp = NOW()
                        WHERE id = %s
                        RETURNING id;
                    """
                    cur.execute(query, (
                        payload.urusan_konkuren,
                        payload.bidang_urusan,
                        payload.sub_urusan,
                        payload.permasalahan_umum_pusat,
                        payload.kewenangan_pusat,
                        payload.nspk_pusat,
                        payload.alokasi_anggaran_pusat,
                        payload.permasalahan_umum_daerah,
                        payload.kewenangan_daerah,
                        payload.kebijakan_nspk_daerah,
                        payload.solusi_pusat,
                        payload.solusi_daerah,
                        payload.tindak_lanjut_pusat,
                        payload.tindak_lanjut_daerah,
                        payload.id
                    ))
                    updated_id = cur.fetchone()[0]
                    conn.commit()
                    return {
                        "status": "success",
                        "action": "UPDATE",
                        "id": updated_id,
                        "message": f"Respon kuesioner ID #{updated_id} ({payload.bidang_urusan} - {payload.sub_urusan}) berhasil diperbarui!"
                    }
                else:
                    # Insert new entry
                    query = """
                        INSERT INTO uu23_implementasi_clean (
                            timestamp, email_address, urusan_konkuren, bidang_urusan, sub_urusan,
                            permasalahan_umum_pusat, kewenangan_pusat, nspk_pusat, alokasi_anggaran_pusat,
                            permasalahan_umum_daerah, kewenangan_daerah, kebijakan_nspk_daerah,
                            solusi_pusat, solusi_daerah, tindak_lanjut_pusat, tindak_lanjut_daerah
                        ) VALUES (
                            NOW(), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                        ) RETURNING id;
                    """
                    cur.execute(query, (
                        payload.email_address,
                        payload.urusan_konkuren,
                        payload.bidang_urusan,
                        payload.sub_urusan,
                        payload.permasalahan_umum_pusat,
                        payload.kewenangan_pusat,
                        payload.nspk_pusat,
                        payload.alokasi_anggaran_pusat,
                        payload.permasalahan_umum_daerah,
                        payload.kewenangan_daerah,
                        payload.kebijakan_nspk_daerah,
                        payload.solusi_pusat,
                        payload.solusi_daerah,
                        payload.tindak_lanjut_pusat,
                        payload.tindak_lanjut_daerah
                    ))
                    new_id = cur.fetchone()[0]
                    conn.commit()
                    return {
                        "status": "success",
                        "action": "INSERT",
                        "id": new_id,
                        "message": f"Entri kuesioner baru ID #{new_id} ({payload.bidang_urusan} - {payload.sub_urusan}) berhasil ditambahkan!"
                    }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gagal menyimpan respon kuesioner: {str(e)}")



# =====================================================================
# SUB-MODUL DAFTAR INVENTARISASI MASALAH (DIM) LINTAS 24 KEMENTERIAN/LEMBAGA
# =====================================================================

MASTER_DIM_JSON_PATH = os.path.join(STORAGE_REPORTS_DIR, "master_dim_24_kl_uu23.json")
MASTER_DIM_MD_PATH = os.path.join(STORAGE_REPORTS_DIR, "master_dim_24_kl_uu23.md")
MASTER_DIM_PEMDA_JSON_PATH = os.path.join(STORAGE_REPORTS_DIR, "master_dim_pemda_uu23.json")
MASTER_DIM_PEMDA_MD_PATH = os.path.join(STORAGE_REPORTS_DIR, "master_dim_pemda_uu23.md")
MASTER_INDEX_RELASI_PEMDA_PATH = os.path.join(STORAGE_REPORTS_DIR, "master_index_relasi_pemda_gdrive.json")

SLUG_TO_KL_MAP = {
    "bpom": "Badan Pengawas Obat dan Makanan (BPOM)",
    "bappenas": "Kementerian PPN / Bappenas",
    "bapanas": "Badan Pangan Nasional (Bapanas)",
    "kemnaker": "Kementerian Ketenagakerjaan",
    "kemensos": "Kementerian Sosial",
    "anri": "Arsip Nasional Republik Indonesia (ANRI)",
    "polkam": "Kementerian Koordinator Bidang Politik dan Keamanan",
    "bssn": "Badan Siber dan Sandi Negara (BSSN)",
    "kemenko_pangan": "Kementerian Koordinator Bidang Pangan",
    "kemhan": "Kementerian Pertahanan RI",
    "kemendag": "Kementerian Perdagangan RI",
    "atrbpn": "Kementerian ATR/BPN",
    "kementan": "Kementerian Pertanian RI",
    "kemenko_perekonomian": "Kementerian Koordinator Bidang Perekonomian",
    "kemenhub": "Kementerian Perhubungan RI",
    "kp2mi": "Kementerian Pelindungan Pekerja Migran Indonesia (KP2MI)",
    "kemenpora": "Kementerian Pemuda dan Olahraga RI",
    "kkp": "Kementerian Kelautan dan Perikanan RI",
    "komdigi": "Kementerian Komunikasi dan Digital RI",
    "kemendagri_perumahan": "Kementerian Perumahan dan Kawasan Permukiman",
    "ekraf": "Kementerian Ekonomi Kreatif RI",
    "kemendikdasmen": "Kementerian Pendidikan Dasar dan Menengah",
    "kemenpu": "Kementerian Pekerjaan Umum RI",
    "bkkbn": "Kementerian Kependudukan dan Pembangunan Keluarga / BKKBN"
}


@router.get("/dim/summary")
async def get_dim_summary():
    """
    Mengambil ringkasan eksekutif dan statistik agregat Sub-Modul DIM Revisi UU 23/2014.
    Menyajikan sebaran 7 Pilar Taksonomi DIM, Status Inventarisasi Netral, dan Daftar 24 K/L.
    """
    if os.path.exists(MASTER_DIM_JSON_PATH):
        with open(MASTER_DIM_JSON_PATH, "r", encoding="utf-8") as f:
            m_data = json.load(f)
            
        return {
            "status": "success",
            "data": {
                "judul": m_data.get("judul"),
                "regulasi_target": m_data.get("regulasi_target"),
                "tanggal_kompilasi": m_data.get("tanggal_kompilasi"),
                "total_instansi": m_data.get("total_instansi", 24),
                "total_butir_dim": m_data.get("total_seluruh_dim", 109),
                "distribusi_pilar": m_data.get("distribusi_pilar", {}),
                "distribusi_status_inventarisasi": m_data.get("distribusi_status_inventarisasi", {}),
                "daftar_instansi": m_data.get("daftar_instansi", []),
                "folder_master_gdrive": "https://drive.google.com/drive/folders/1l8lBkA9alVVz3oH28qVli99HBJr8ajs0"
            }
        }
    
    # Fallback to Database Query if JSON not found
    try:
        with get_db_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT count(*) FROM dim_uu23_konsolidasi;")
                total = cur.fetchone()[0]
                
                cur.execute("SELECT pilar_dim, count(*) FROM dim_uu23_konsolidasi GROUP BY pilar_dim;")
                pilar_dist = {r[0]: r[1] for r in cur.fetchall()}
                
                cur.execute("SELECT status_inventarisasi, count(*) FROM dim_uu23_konsolidasi GROUP BY status_inventarisasi;")
                status_dist = {r[0]: r[1] for r in cur.fetchall()}
                
                cur.execute("SELECT DISTINCT instansi FROM dim_uu23_konsolidasi ORDER BY instansi;")
                instansi_list = [r[0] for r in cur.fetchall()]
                
                return {
                    "status": "success",
                    "data": {
                        "total_instansi": len(instansi_list),
                        "total_butir_dim": total,
                        "distribusi_pilar": pilar_dist,
                        "distribusi_status_inventarisasi": status_dist,
                        "daftar_instansi": instansi_list
                    }
                }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gagal mengambil ringkasan DIM: {str(e)}")


@router.get("/dim/items")
async def get_dim_items(
    instansi: Optional[str] = Query(None, description="Filter Kementerian/Lembaga pengusul"),
    pilar: Optional[str] = Query(None, description="Filter Taksonomi Pilar (1 s.d. 7 atau kata kunci nama pilar)"),
    status: Optional[str] = Query(None, description="Filter Status Inventarisasi"),
    search: Optional[str] = Query(None, description="Pencarian teks bebas pada pasal, substansi, masalah, atau usulan"),
    page: int = Query(1, ge=1, description="Nomor halaman (1-indexed)"),
    page_size: int = Query(20, ge=0, description="Jumlah item per halaman (0 untuk mengambil semua)")
):
    """
    Mengambil daftar butir inventarisasi masalah (DIM) dengan dukungan filter multi-dimensi dan paginasi.
    """
    # Sanitize parameters in case of direct Python invocation
    inst_val = instansi if isinstance(instansi, str) else None
    pilar_val = pilar if isinstance(pilar, str) else None
    status_val = status if isinstance(status, str) else None
    search_val = search if isinstance(search, str) else None
    page_num = page if isinstance(page, int) else 1
    p_size = page_size if isinstance(page_size, int) else 20

    # 1. Coba kueri dari PostgreSQL terlebih dahulu
    try:
        with get_db_conn() as conn:
            with conn.cursor() as cur:
                query = """
                    SELECT id_dim, instansi, nomor_surat, tanggal_surat, penandatangan,
                           pasal_terkait, pokok_substansi, permasalahan, usulan_perubahan,
                           pilar_dim, kategori_aksi, status_inventarisasi, gdrive_url, sumber_kutipan
                    FROM dim_uu23_konsolidasi
                    WHERE 1=1
                """
                params = []
                
                if inst_val and inst_val.upper() != "SEMUA":
                    query += " AND instansi ILIKE %s"
                    params.append(f"%{inst_val}%")
                    
                if pilar_val and pilar_val.upper() != "SEMUA":
                    query += " AND pilar_dim ILIKE %s"
                    params.append(f"%{pilar_val}%")
                    
                if status_val and status_val.upper() != "SEMUA":
                    query += " AND status_inventarisasi ILIKE %s"
                    params.append(f"%{status_val}%")
                    
                if search_val:
                    s_param = f"%{search_val}%"
                    query += """ AND (
                        id_dim ILIKE %s OR
                        instansi ILIKE %s OR
                        pasal_terkait ILIKE %s OR
                        pokok_substansi ILIKE %s OR
                        permasalahan ILIKE %s OR
                        usulan_perubahan ILIKE %s
                    )"""
                    params.extend([s_param, s_param, s_param, s_param, s_param, s_param])
                    
                query += " ORDER BY id ASC"
                
                cur.execute(query, params)
                rows = cur.fetchall()
                
                total_records = len(rows)
                
                # Apply pagination
                if p_size > 0:
                    start_idx = (page_num - 1) * p_size
                    end_idx = start_idx + p_size
                    paginated_rows = rows[start_idx:end_idx]
                else:
                    paginated_rows = rows
                    
                items = [
                    {
                        "id_dim": r[0],
                        "instansi": r[1],
                        "nomor_surat": r[2],
                        "tanggal_surat": r[3],
                        "penandatangan": r[4],
                        "pasal_terkait": r[5],
                        "pokok_substansi": r[6],
                        "permasalahan": r[7],
                        "usulan_perubahan": r[8],
                        "pilar_dim": r[9],
                        "kategori_aksi": r[10],
                        "status_inventarisasi": r[11],
                        "gdrive_url": r[12],
                        "sumber_kutipan": r[13] if len(r) > 13 and r[13] is not None else []
                    }
                    for r in paginated_rows
                ]
                
                return {
                    "status": "success",
                    "total": total_records,
                    "total_records": total_records,
                    "page": page_num,
                    "page_size": p_size,
                    "total_pages": ((total_records + p_size - 1) // p_size) if p_size > 0 else 1,
                    "data": items,
                    "source": "postgresql"
                }
    except Exception as db_err:
        # 2. Fallback to Master JSON if DB error
        if os.path.exists(MASTER_DIM_JSON_PATH):
            with open(MASTER_DIM_JSON_PATH, "r", encoding="utf-8") as f:
                m_data = json.load(f)
                
            all_items = m_data.get("items", [])
            filtered = all_items
            
            if inst_val and inst_val.upper() != "SEMUA":
                filtered = [it for it in filtered if inst_val.lower() in it.get("instansi", "").lower()]
            if pilar_val and pilar_val.upper() != "SEMUA":
                filtered = [it for it in filtered if pilar_val.lower() in it.get("pilar_dim", "").lower()]
            if status_val and status_val.upper() != "SEMUA":
                filtered = [it for it in filtered if status_val.lower() in it.get("status_inventarisasi", "").lower()]
            if search_val:
                s_low = search_val.lower()
                filtered = [
                    it for it in filtered
                    if s_low in it.get("id_dim", "").lower()
                    or s_low in it.get("instansi", "").lower()
                    or s_low in it.get("pasal_terkait", "").lower()
                    or s_low in it.get("pokok_substansi", "").lower()
                    or s_low in it.get("permasalahan", "").lower()
                    or s_low in it.get("usulan_perubahan", "").lower()
                ]
                
            total_records = len(filtered)
            if p_size > 0:
                start_idx = (page_num - 1) * p_size
                end_idx = start_idx + p_size
                p_items = filtered[start_idx:end_idx]
            else:
                p_items = filtered
                
            return {
                "status": "success",
                "source": "json_fallback",
                "total_records": total_records,
                "page": page_num,
                "page_size": p_size,
                "total_pages": ((total_records + p_size - 1) // p_size) if p_size > 0 else 1,
                "data": p_items
            }
        raise HTTPException(status_code=500, detail=f"Gagal mengambil data DIM: {str(db_err)}")


@router.get("/dim/kl/{slug_or_name}")
async def get_dim_by_kl(slug_or_name: str):
    """
    Mengambil butir DIM resmi spesifik untuk satu Kementerian/Lembaga tertentu.
    Mendukung pencarian via slug (misal: 'bpom', 'bappenas', 'kemensos') maupun nama instansi lengkap.
    """
    slug = slug_or_name.lower().strip()
    instansi_target = SLUG_TO_KL_MAP.get(slug, slug_or_name)
    
    # 1. Check individual JSON
    indiv_json = os.path.join(STORAGE_REPORTS_DIR, f"dim_resmi_uu23_{slug}.json")
    indiv_md = os.path.join(STORAGE_REPORTS_DIR, f"dim_resmi_uu23_{slug}.md")
    
    if os.path.exists(indiv_json):
        with open(indiv_json, "r", encoding="utf-8") as f:
            data = json.load(f)
            
        md_text = ""
        if os.path.exists(indiv_md):
            with open(indiv_md, "r", encoding="utf-8") as mf:
                md_text = mf.read()
                
        return {
            "status": "success",
            "instansi": data.get("instansi"),
            "nomor_surat": data.get("nomor_surat"),
            "tanggal_surat": data.get("tanggal_surat"),
            "penandatangan": data.get("penandatangan"),
            "total_dim": data.get("total_dim", len(data.get("items", []))),
            "items": data.get("items", []),
            "markdown_report": md_text
        }
        
    # 2. Fallback filter from master items
    res = await get_dim_items(instansi=instansi_target, page=1, page_size=0)
    if res.get("data"):
        items = res["data"]
        return {
            "status": "success",
            "instansi": items[0]["instansi"],
            "nomor_surat": items[0]["nomor_surat"],
            "tanggal_surat": items[0]["tanggal_surat"],
            "penandatangan": items[0]["penandatangan"],
            "total_dim": len(items),
            "items": items,
            "markdown_report": ""
        }
        
    raise HTTPException(status_code=404, detail=f"Data DIM untuk instansi '{slug_or_name}' tidak ditemukan.")


@router.get("/dim/pilar/{pilar_id}")
async def get_dim_by_pilar(pilar_id: str):
    """
    Mengambil seluruh butir DIM yang terkelompokkan dalam pilar taksonomi tertentu (1 s.d. 7).
    """
    pilar_pattern = f"Pilar {pilar_id}"
    return await get_dim_items(pilar=pilar_pattern, page=1, page_size=0)


@router.get("/dim/export/json")
async def export_dim_json():
    """
    Mengunduh berkas Grand Master DIM JSON lengkap (109 butir dari 24 K/L).
    """
    if not os.path.exists(MASTER_DIM_JSON_PATH):
        raise HTTPException(status_code=404, detail="Berkas master DIM JSON belum tersedia.")
    return FileResponse(MASTER_DIM_JSON_PATH, media_type="application/json", filename="master_dim_24_kl_uu23.json")


@router.get("/dim/export/markdown")
async def export_dim_markdown():
    """
    Mengunduh berkas Grand Master DIM Markdown resmi (109 butir dari 24 K/L).
    """
    if not os.path.exists(MASTER_DIM_MD_PATH):
        raise HTTPException(status_code=404, detail="Berkas master DIM Markdown belum tersedia.")
    return FileResponse(MASTER_DIM_MD_PATH, media_type="text/markdown", filename="master_dim_24_kl_uu23.md")


@router.get("/master-index-pemda-gdrive")
async def get_master_index_pemda_gdrive():
    """
    Mengambil Master Data Index Relasi & SHA-256 Change Tracking Berkas GDrive Pemda.
    """
    if not os.path.exists(MASTER_INDEX_RELASI_PEMDA_PATH):
        raise HTTPException(status_code=404, detail="Berkas master index relasi GDrive belum tersedia.")
    with open(MASTER_INDEX_RELASI_PEMDA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


@router.get("/dim-daerah/summary")
async def get_dim_daerah_summary():
    """
    Mengambil ringkasan eksekutif dan statistik agregat Sub-Modul DIM Daerah (16 Pemda).
    """
    if os.path.exists(MASTER_DIM_PEMDA_JSON_PATH):
        with open(MASTER_DIM_PEMDA_JSON_PATH, "r", encoding="utf-8") as f:
            m_data = json.load(f)
            return {
                "status": "success",
                "judul": m_data.get("judul"),
                "total_daerah": m_data.get("total_daerah", 16),
                "total_seluruh_dim": m_data.get("total_seluruh_dim", 201),
                "daftar_daerah": m_data.get("daftar_daerah", []),
                "ringkasan_disposisi": m_data.get("ringkasan_disposisi", {}),
                "gdrive_folder_url": "https://drive.google.com/drive/u/0/folders/1Me3rq8ofC9ft5YcGCKQTv7Sn4-aZ3GCm"
            }
    raise HTTPException(status_code=404, detail="Master DIM Daerah belum tersedia.")


@router.get("/dim-daerah/items")
async def get_dim_daerah_items(
    daerah: Optional[str] = None,
    pilar: Optional[str] = None,
    disposisi: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 50
):
    """
    Mengambil butir-butir DIM Daerah dengan filter daerah, pilar 7, disposisi, dan pencarian teks.
    Prioritas: Database PostgreSQL `dim_uu23_konsolidasi` (fallback ke master JSON jika offline).
    """
    # 1. Prioritaskan kueri dari database PostgreSQL
    try:
        with get_db_conn() as conn:
            with conn.cursor() as cur:
                where_clauses = ["(id_dim LIKE 'DIM-UU23-KAB-%%' OR id_dim LIKE 'DIM-UU23-KOTA-%%' OR id_dim LIKE 'DIM-UU23-PROV-%%')"]
                params = []

                if daerah:
                    where_clauses.append("instansi ILIKE %s")
                    params.append(f"%{daerah}%")
                if disposisi:
                    where_clauses.append("status_inventarisasi ILIKE %s")
                    params.append(f"%{disposisi}%")
                if pilar:
                    where_clauses.append("pilar_dim ILIKE %s")
                    params.append(f"%{pilar}%")
                if search:
                    where_clauses.append("(pokok_substansi ILIKE %s OR permasalahan ILIKE %s OR usulan_perubahan ILIKE %s OR instansi ILIKE %s)")
                    s_param = f"%{search}%"
                    params.extend([s_param, s_param, s_param, s_param])

                where_sql = " AND ".join(where_clauses)
                count_query = f"SELECT count(*) FROM dim_uu23_konsolidasi WHERE {where_sql};"
                cur.execute(count_query, params)
                total_filtered = cur.fetchone()[0]

                if total_filtered > 0:
                    data_query = f"""
                        SELECT 
                            id_dim, instansi as daerah, instansi as instansi_pengusul,
                            nomor_surat, tanggal_surat, penandatangan, pasal_terkait,
                            pokok_substansi, permasalahan, usulan_perubahan, pilar_dim,
                            kategori_aksi, status_inventarisasi, gdrive_url, sumber_kutipan
                        FROM dim_uu23_konsolidasi
                        WHERE {where_sql}
                        ORDER BY id ASC
                    """
                    if page_size > 0:
                        offset = (page - 1) * page_size
                        data_query += f" LIMIT {page_size} OFFSET {offset};"
                        cur.execute(data_query, params)
                    else:
                        cur.execute(data_query, params)

                    columns = [desc[0] for desc in cur.description]
                    rows = cur.fetchall()
                    db_items = []
                    for r in rows:
                        item_dict = dict(zip(columns, r))
                        kutipan = item_dict.get("sumber_kutipan")
                        if isinstance(kutipan, str):
                            try:
                                kutipan = json.loads(kutipan)
                            except Exception:
                                pass
                        if isinstance(kutipan, dict):
                            item_dict["disposisi_kode"] = kutipan.get("disposisi_kode", "APPROVED")
                            item_dict["status_rekomendasi"] = kutipan.get("status_rekomendasi", "✅ Disetujui (Approved)")
                            item_dict["bidang_urusan"] = kutipan.get("bidang_urusan", "")
                            item_dict["sub_urusan"] = kutipan.get("sub_urusan", "")
                            item_dict["tingkat_wilayah"] = kutipan.get("tingkat_wilayah", "")
                            item_dict["provinsi"] = kutipan.get("provinsi", "")
                            item_dict["filename"] = kutipan.get("filename", "")
                            item_dict["sumber_kutipan"] = kutipan.get("raw_kutipan", [])
                        else:
                            item_dict["disposisi_kode"] = "APPROVED"
                            item_dict["status_rekomendasi"] = "✅ Disetujui (Approved)"
                        db_items.append(item_dict)

                    return {
                        "status": "success",
                        "total": total_filtered,
                        "total_records": total_filtered,
                        "page": page,
                        "page_size": page_size,
                        "total_pages": ((total_filtered + page_size - 1) // page_size) if page_size > 0 else 1,
                        "data": db_items,
                        "source": "postgresql"
                    }
    except Exception as db_err:
        print(f"[dim-daerah] PostgreSQL fallback to JSON: {db_err}")

    # 2. Fallback aman ke master JSON
    if not os.path.exists(MASTER_DIM_PEMDA_JSON_PATH):
        raise HTTPException(status_code=404, detail="Master DIM Daerah belum tersedia.")
    
    with open(MASTER_DIM_PEMDA_JSON_PATH, "r", encoding="utf-8") as f:
        m_data = json.load(f)
        all_items = m_data.get("items", [])

    filtered = all_items
    if daerah:
        d_lower = daerah.lower()
        filtered = [it for it in filtered if d_lower in it.get("daerah", "").lower()]

    if disposisi:
        disp_upper = disposisi.upper()
        filtered = [it for it in filtered if it.get("disposisi_kode") == disp_upper]

    if pilar:
        p_lower = pilar.lower()
        filtered = [it for it in filtered if p_lower in str(it.get("taksonomi_7_pilar", {})).lower() or p_lower in it.get("pilar_dim", "").lower()]

    if search:
        s_lower = search.lower()
        filtered = [
            it for it in filtered
            if s_lower in it.get("pokok_substansi", "").lower()
            or s_lower in it.get("usulan_perubahan", "").lower()
            or s_lower in it.get("permasalahan", "").lower()
            or s_lower in it.get("daerah", "").lower()
        ]

    total_filtered = len(filtered)
    if page_size > 0:
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        paginated_items = filtered[start_idx:end_idx]
    else:
        paginated_items = filtered

    return {
        "status": "success",
        "total": total_filtered,
        "page": page,
        "page_size": page_size,
        "data": paginated_items,
        "source": "json_fallback"
    }


@router.get("/dim-daerah/export/json")
async def export_dim_daerah_json():
    """
    Mengunduh berkas Grand Master DIM Daerah JSON lengkap.
    """
    if not os.path.exists(MASTER_DIM_PEMDA_JSON_PATH):
        raise HTTPException(status_code=404, detail="Berkas master DIM Daerah JSON belum tersedia.")
    return FileResponse(MASTER_DIM_PEMDA_JSON_PATH, media_type="application/json", filename="master_dim_pemda_uu23.json")


@router.get("/dim-daerah/export/markdown")
async def export_dim_daerah_markdown():
    """
    Mengunduh berkas Grand Master DIM Daerah Markdown resmi.
    """
    if not os.path.exists(MASTER_DIM_PEMDA_MD_PATH):
        raise HTTPException(status_code=404, detail="Berkas master DIM Daerah Markdown belum tersedia.")
    return FileResponse(MASTER_DIM_PEMDA_MD_PATH, media_type="text/markdown", filename="master_dim_pemda_uu23.md")



