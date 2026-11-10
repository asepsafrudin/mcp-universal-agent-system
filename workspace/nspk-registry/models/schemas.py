"""
workspace/nspk-registry/models/schemas.py
Skema data Pydantic untuk NSPK Living Registry.
"""

from datetime import date, datetime
from typing import Optional, List, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field

class StatusKeberlakuan(str, Enum):
    BERLAKU = "BERLAKU"
    DICABUT = "DICABUT"
    DIUBAH = "DIUBAH"
    MENGUBAH = "MENGUBAH"
    TIDAK_DIKETAHUI = "TIDAK_DIKETAHUI"

class JenisRegulasi(str, Enum):
    UNDANG_UNDANG = "UNDANG_UNDANG"
    PERATURAN_PEMERINTAH = "PERATURAN_PEMERINTAH"
    PERPRES = "PERPRES"
    PERMEN = "PERMEN"
    KEPMEN = "KEPMEN"
    SURAT_EDARAN = "SURAT_EDARAN"
    LAINNYA = "LAINNYA"

class NspkRegulasiBase(BaseModel):
    bidang_kode: str = Field(..., description="Kode urusan A s.d. FF (UU 23/2014)")
    jenis_regulasi: JenisRegulasi
    nomor: str
    tahun: int
    judul: str
    instansi_pemrakarsa: Optional[str] = None
    tanggal_pengundangan: Optional[date] = None
    status_keberlakuan: StatusKeberlakuan = StatusKeberlakuan.BERLAKU
    regulasi_pengganti: Optional[str] = None
    url_sumber: Optional[str] = None
    url_pdf: Optional[str] = None
    sha256_dokumen: Optional[str] = None
    ringkasan_nspk: Optional[str] = None
    konsiderans_uu23: Optional[str] = None
    pasal_kewenangan_terkait: Optional[str] = None
    sumber_data: str = "LIGHTPANDA_HARVEST"

class NspkRegulasiCreate(NspkRegulasiBase):
    pass

class NspkRegulasiResponse(NspkRegulasiBase):
    id: int
    bidang_id: Optional[int] = None
    nama_bidang: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class NspkSearchFilter(BaseModel):
    bidang_kode: Optional[str] = None
    jenis_regulasi: Optional[str] = None
    tahun: Optional[int] = None
    status: Optional[str] = None
    keyword: Optional[str] = None
    limit: int = 50
    offset: int = 0

class NspkGapAuditResult(BaseModel):
    bidang_kode: str
    nama_bidang: str
    kategori_urusan: str
    total_regulasi: int
    total_berlaku: int
    total_dicabut: int
    has_spm_or_pp: bool
    status_kelengkapan: str # LENGKAP, PARSIAL, RAWAN_VACUUM

