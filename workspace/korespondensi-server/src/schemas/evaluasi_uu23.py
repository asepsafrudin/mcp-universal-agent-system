"""
Pydantic models for Evaluasi UU 23/2014 matriks komparasi responses.
Serves as the schema contract between backend (router) and frontend (LampiranPage.tsx).

Generated from JSON master structure:
  /home/aseps/MCP/storage/reports/matriks_komparasi_lampiran_uu23.json

F-5: Extracted from implicit dict.get() usage in router + frontend field access.
"""

from typing import Optional
from pydantic import BaseModel, Field


# === Dokumen Sumber (Google Drive) ===
class DokumenSumber(BaseModel):
    """Metadata dokumen sumber dari Google Drive."""
    instansi: str = Field(description="Nama instansi/K/L pemilik dokumen")
    file_name: str = Field(description="Nama file di Google Drive")
    file_id: Optional[str] = Field(None, description="Google Drive file ID")
    url: str = Field(description="URL akses dokumen")


# === Kewenangan Eksisting (per tingkat pemerintahan) ===
class ButirKewenangan(BaseModel):
    """Butir kewenangan (huruf a, b, c, ...)."""
    huruf: str = Field(description="Huruf identifier (a, b, c, ...)")
    teks: str = Field(description="Teks lengkap butir kewenangan")


class LingkupKewenangan(BaseModel):
    """Kewenangan untuk satu lingkup (pusat/provinsi/kab-kota)."""
    teks_umum: str = Field(description="Teks umum pembuka lingkup")
    butir: list[ButirKewenangan] = Field(default_factory=list, description="Daftar butir kewenangan")


class KewenanganEksisting(BaseModel):
    """Struktur kewenangan eksisting UU 23/2014 (3 tingkat pemerintahan)."""
    pusat: LingkupKewenangan = Field(description="Kewenangan Pemerintah Pusat")
    provinsi: LingkupKewenangan = Field(description="Kewenangan Daerah Provinsi")
    kab_kota: LingkupKewenangan = Field(description="Kewenangan Daerah Kabupaten/Kota")


# === Sub Urusan ===
class SubUrusan(BaseModel):
    """Sub urusan dalam satu bidang."""
    nomor: str = Field(description="Nomor sub urusan (1, 2, 3, ...)")
    nama_sub_urusan: str = Field(description="Nama lengkap sub urusan")
    kewenangan_eksisting: KewenanganEksisting = Field(description="Struktur kewenangan eksisting")
    usulan_perubahan_kewenangan: Optional[list] = Field(None, description="Usulan perubahan (jika ada)")
    usulan_daerah: Optional[list] = Field(None, description="Usulan daerah untuk sub urusan ini")


# === Usulan K/L ===
class UsulanKL(BaseModel):
    """Usulan dari Kementerian/Lembaga."""
    instansi: str = Field(description="Nama instansi K/L pengusul")
    substansi: str = Field(description="Substansi usulan")
    permasalahan: Optional[str] = Field(None, description="Permasalahan yang diidentifikasi")
    rekomendasi: Optional[str] = Field(None, description="Rekomendasi redaksional")
    file_name: Optional[str] = Field(None, description="Nama file sumber")
    file_url: Optional[str] = Field(None, description="URL file sumber")
    file_id: Optional[str] = Field(None, description="Google Drive file ID")


# === Usulan Daerah ===
class UsulanDaerah(BaseModel):
    """Usulan dari Pemerintah Daerah."""
    daerah: str = Field(description="Nama daerah pengusul")
    substansi: str = Field(description="Substansi usulan")
    permasalahan: Optional[str] = Field(None, description="Permasalahan yang diidentifikasi")
    rekomendasi: Optional[str] = Field(None, description="Rekomendasi redaksional")
    file_name: Optional[str] = Field(None, description="Nama file sumber")
    file_url: Optional[str] = Field(None, description="URL file sumber")


# === Bidang Komparasi (top-level) ===
class BidangKomparasi(BaseModel):
    """Struktur satu bidang dalam matriks komparasi."""
    kode: str = Field(description="Kode bidang (A, B, C, ..., FF, LINTAS_BIDANG)")
    judul: str = Field(description="Judul bidang")
    nama_bidang: str = Field(description="Nama lengkap bidang urusan")
    is_new_bidang: bool = Field(False, description="True jika bidang baru (usulan)")
    nspk_terkait: list[str] = Field(default_factory=list, description="Daftar regulasi NSPK terkait")
    dokumen_sumber_gdrive: list[DokumenSumber] = Field(default_factory=list, description="Dokumen sumber dari GDrive")
    sub_urusan_list: list[SubUrusan] = Field(default_factory=list, description="Daftar sub urusan")
    usulan_kl_bidang: list[UsulanKL] = Field(default_factory=list, description="Usulan K/L untuk bidang ini")
    usulan_daerah_bidang: list[UsulanDaerah] = Field(default_factory=list, description="Usulan daerah untuk bidang ini")


# === Metadata ===
class MatriksMetadata(BaseModel):
    """Metadata matriks komparasi."""
    judul: str = Field(description="Judul matriks")
    tanggal_dibuat: str = Field(description="Timestamp pembuatan")
    total_bidang_eksisting: int = Field(description="Jumlah bidang eksisting UU 23")
    total_sub_urusan: int = Field(description="Jumlah sub urusan")
    total_butir_kewenangan_eksisting: int = Field(description="Jumlah butir kewenangan eksisting")
    total_usulan_kl: int = Field(description="Jumlah usulan K/L")
    total_usulan_daerah: int = Field(description="Jumlah usulan daerah")
    total_regulasi_nspk_rujukan: int = Field(description="Jumlah regulasi NSPK rujukan")
    dokumen_sumber_tertaut: int = Field(description="Jumlah dokumen sumber tertaut")
    truncation_applied: bool = Field(False, description="True jika ada pemotongan teks")
    zero_data_loss_verified: bool = Field(True, description="True jika verifikasi lossless OK")


# === Response Models ===
class MatriksKomparasiResponse(BaseModel):
    """Response untuk GET /api/uu23/matriks-komparasi."""
    status: str = Field("success", description="Status response")
    metadata: MatriksMetadata = Field(description="Metadata matriks")
    total_bidang: int = Field(description="Jumlah bidang yang dikembalikan (setelah filter)")
    data_komparasi: list[BidangKomparasi] = Field(description="Daftar bidang (setelah filter)")


class SummaryResponse(BaseModel):
    """Response untuk GET /api/uu23/summary."""
    status: str = Field("success", description="Status response")
    data: dict = Field(description="Statistik kuantitatif")
