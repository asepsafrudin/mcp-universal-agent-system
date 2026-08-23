from typing import List, Optional
from pydantic import BaseModel, Field

class Pasal(BaseModel):
    bab_nomor: Optional[str] = Field(description="Nomor BAB (misal 'I', 'II', dst), bisa null jika tidak ada")
    bab_judul: Optional[str] = Field(description="Judul BAB (misal 'KETENTUAN UMUM'), bisa null jika tidak ada")
    pasal_nomor: str = Field(description="Nomor pasal (misal '1', '2')")
    isi_pasal: str = Field(description="Seluruh isi teks pada pasal tersebut, gabungan dari semua ayat")

class PeraturanBupati(BaseModel):
    nomor_peraturan: Optional[str] = Field(description="Nomor peraturan (misal '1')")
    tahun_peraturan: Optional[str] = Field(description="Tahun peraturan (misal '2026')")
    tentang: Optional[str] = Field(description="Judul TENTANG dari peraturan")
    menimbang: List[str] = Field(description="Daftar poin-poin konsideran (Menimbang), misalnya ['bahwa dalam upaya...', 'bahwa berdasarkan...']")
    mengingat: List[str] = Field(description="Daftar poin-poin dasar hukum (Mengingat), misalnya ['Undang-Undang Nomor 13 Tahun 1950...', '...']")
    menetapkan: Optional[str] = Field(description="Keputusan penetapan (Memutuskan -> Menetapkan)")
    pasal_pasal: List[Pasal] = Field(description="Daftar pasal-pasal batang tubuh regulasi")
