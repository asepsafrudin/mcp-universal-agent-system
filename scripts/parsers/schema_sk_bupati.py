from typing import List, Optional
from pydantic import BaseModel, Field

class Diktum(BaseModel):
    nama_diktum: str = Field(description="Nama diktum (misal 'KESATU', 'KEDUA', 'KETIGA')")
    isi_diktum: str = Field(description="Isi teks dari keputusan/diktum tersebut")

class SuratKeputusanBupati(BaseModel):
    nomor_keputusan: Optional[str] = Field(description="Nomor keputusan (misal '900/113')")
    tahun_keputusan: Optional[str] = Field(description="Tahun keputusan (misal '2026')")
    tentang: Optional[str] = Field(description="Judul TENTANG dari keputusan")
    menimbang: List[str] = Field(description="Daftar poin-poin konsideran (Menimbang)")
    mengingat: List[str] = Field(description="Daftar poin-poin dasar hukum (Mengingat)")
    menetapkan: Optional[str] = Field(description="Teks penetapan (Menetapkan)")
    diktum_keputusan: List[Diktum] = Field(description="Daftar poin-poin keputusan (KESATU, KEDUA, dst)")
    ditetapkan_di: Optional[str] = Field(description="Tempat ditetapkannya (misal 'Purbalingga')")
    tanggal_ditetapkan: Optional[str] = Field(description="Tanggal penetapan (misal '5 Januari 2026')")
    penandatangan_nama: Optional[str] = Field(description="Nama yang bertanda tangan (Bupati)")
    tembusan: List[str] = Field(description="Daftar nama instansi/jabatan untuk Tembusan")
