from typing import List, Optional
from pydantic import BaseModel, Field

class DesaRecord(BaseModel):
    no: int = Field(description="Nomor urut desa")
    kode_desa: str = Field(description="Kode desa, contoh: 0101, 0102")
    nama_desa: str = Field(description="Nama desa")
    kecamatan: str = Field(description="Nama kecamatan")
    jumlah_penyaluran: int = Field(description="Jumlah penyaluran dalam bentuk angka bulat (misal 43579000). Hilangkan titik/koma.")
    no_rekening: str = Field(description="Nomor rekening")
    bbox: List[float] = Field(description="Bounding box coordinates [x_min, y_min, x_max, y_max]")

class PenyaluranADD(BaseModel):
    nomor_surat: Optional[str] = Field(description="Nomor surat pengantar")
    tanggal_surat: Optional[str] = Field(description="Tanggal surat, contoh: 23 Januari 2026")
    tujuan_surat: Optional[str] = Field(description="Kepada siapa surat ditujukan, contoh: Bupati Purbalingga")
    perihal_surat: Optional[str] = Field(description="Perihal surat pengantar (Jenis Surat yang Dikirim)")
    daftar_lampiran: List[str] = Field(description="Daftar item lampiran yang ada di halaman awal")
    teks_body_surat: Optional[str] = Field(description="Teks narasi/body utama dari surat pengantar")
    periode_penyaluran: Optional[str] = Field(description="Bulan dan tahun penyaluran, contoh: Januari 2026")
    is_signed: bool = Field(description="Apakah terdapat tanda tangan basah (wet_signature) pada surat pengantar?")
    is_stamped: bool = Field(description="Apakah terdapat stempel resmi (stamp_official) pada surat pengantar?")
    penandatangan_nama: Optional[str] = Field(description="Nama pejabat penandatangan")
    penandatangan_nip: Optional[str] = Field(description="NIP pejabat penandatangan")
    penandatangan_jabatan: Optional[str] = Field(description="Jabatan pejabat penandatangan")
    daftar_desa: List[DesaRecord] = Field(description="Daftar penyaluran per desa")
