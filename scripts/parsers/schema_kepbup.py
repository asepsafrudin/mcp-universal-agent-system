from typing import List, Optional
from pydantic import BaseModel, Field

class KegiatanBKKRecord(BaseModel):
    no: int = Field(description="Nomor urut kegiatan")
    nama_kegiatan: str = Field(description="Nama Kegiatan (misal: Pembangunan/Rehabilitasi Jalan...)")
    desa: str = Field(description="Nama desa")
    kecamatan: str = Field(description="Nama kecamatan")
    jumlah: int = Field(description="Jumlah uang dalam bentuk angka bulat (misal 100000000). Hilangkan titik/koma.")
    bbox: List[float] = Field(description="Bounding box coordinates [x_min, y_min, x_max, y_max]")

class KeputusanBupati(BaseModel):
    judul_keputusan: Optional[str] = Field(description="Judul/Nama Keputusan (contoh: KEPUTUSAN BUPATI PURBALINGGA)")
    nomor_keputusan: Optional[str] = Field(description="Nomor Keputusan (contoh: 900/113 TAHUN 2026)")
    tentang: Optional[str] = Field(description="Topik atau 'TENTANG' dari keputusan tersebut")
    konsideran_menimbang: Optional[str] = Field(description="Isi bagian 'Menimbang'")
    konsideran_mengingat: Optional[str] = Field(description="Isi bagian 'Mengingat'")
    diktum_memutuskan: Optional[str] = Field(description="Teks pada bagian 'MEMUTUSKAN' dan diktum-diktumnya (KESATU, KEDUA, KETIGA, dll)")
    tanggal_ditetapkan: Optional[str] = Field(description="Tanggal ditetapkannya keputusan (contoh: 5 Januari 2026)")
    tempat_ditetapkan: Optional[str] = Field(description="Tempat ditetapkannya keputusan (contoh: Purbalingga)")
    penandatangan_nama: Optional[str] = Field(description="Nama pejabat yang menandatangani")
    is_signed: bool = Field(description="Apakah terdapat tanda tangan basah (wet_signature) pada dokumen?")
    is_stamped: bool = Field(description="Apakah terdapat stempel resmi (stamp_official) pada dokumen?")
    daftar_kegiatan: List[KegiatanBKKRecord] = Field(description="Daftar rincian kegiatan dan alokasi dana pada lampiran")
