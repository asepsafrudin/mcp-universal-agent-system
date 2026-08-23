from typing import List, Optional
from pydantic import BaseModel, Field

class DesaAlokasi(BaseModel):
    no_urut_desa: Optional[str] = Field(description="Nomor urut desa, kosongkan jika ini baris kecamatan")
    nama_desa: str = Field(description="Nama Desa (misal: KEDUNGBENDA)")
    kecamatan: str = Field(description="Nama Kecamatan induk dari desa ini (misal: KEMANGKON)")
    
    # Kebutuhan Penghasilan
    siltap: Optional[int] = Field(description="Penghasilan Tetap (SILTAP) - Kolom 3")
    jaminan_sosial: Optional[int] = Field(description="Jaminan Sosial - Kolom 4")
    penghasilan_perbaikan: Optional[int] = Field(description="Penghasilan Perbaikan - Kolom 5")
    
    # Alokasi Dana Desa
    addm: Optional[int] = Field(description="Alokasi Dana Desa Minimal (ADDM) - Kolom 6")
    addp: Optional[int] = Field(description="Alokasi Dana Desa Proporsional (ADDP) - Kolom 7")
    
    addm_addp: Optional[int] = Field(description="Total ADDM + ADDP (Kolom 8)")
    pagu_add: Optional[int] = Field(description="Pagu ADD 2026 (Kolom 9)")
    tambahan: Optional[int] = Field(description="Tambahan (Kolom 10)")
    total_pagu: Optional[int] = Field(description="TOTAL PAGU (Kolom 11)")

class LampiranPerbup(BaseModel):
    nomor_peraturan: Optional[str] = Field(description="Nomor Peraturan Bupati (misal: 1)")
    tahun_peraturan: Optional[str] = Field(description="Tahun Peraturan Bupati (misal: 2026)")
    tentang: Optional[str] = Field(description="Tentang (misal: TATA CARA PENGALOKASIAN...)")
    
    # Elemen Footer / Pengesahan (Autentikator)
    tanggal_diundangkan: Optional[str] = Field(description="Tanggal diundangkan (misal: 2 Januari 2026)")
    sekretaris_daerah_nama: Optional[str] = Field(description="Nama Sekretaris Daerah (misal: HERNI SULASTI)")
    penandatangan_jabatan: Optional[str] = Field(description="Jabatan penandatangan utama (misal: BUPATI PURBALINGGA)")
    penandatangan_nama: Optional[str] = Field(description="Nama penandatangan utama (misal: FAHMI MUHAMMAD HANIF)")
    berita_daerah_tahun: Optional[str] = Field(description="Tahun Berita Daerah (misal: 2026)")
    berita_daerah_nomor: Optional[str] = Field(description="Nomor Berita Daerah (misal: 1)")
    total_pagu_keseluruhan: Optional[int] = Field(description="Angka total keseluruhan pada baris paling bawah tabel (Kolom TOTAL PAGU)")
    
    daftar_desa: List[DesaAlokasi] = Field(
        description="""Daftar alokasi dana desa per desa. 
        PENTING (ANTI-HALUSINASI): Jika teks sama sekali tidak mengandung tabel daftar desa dan rincian alokasinya, 
        kembalikan array kosong []. DILARANG KERAS mengarang data dummy!"""
    )
