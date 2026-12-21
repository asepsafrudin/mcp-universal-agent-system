from fastapi import APIRouter, HTTPException, Depends
import logging
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
from src.database import execute_query
from src.security import scrub_sensitive

logger = logging.getLogger("master_istilah")
router = APIRouter(prefix="/api/master/istilah", tags=["master_istilah"])

class IstilahCreate(BaseModel):
    kategori: str
    kode: str
    label: str
    aktif: bool = True

class IstilahUpdate(BaseModel):
    kategori: Optional[str] = None
    kode: Optional[str] = None
    label: Optional[str] = None
    aktif: Optional[bool] = None

@router.get("")
async def get_all_istilah():
    query = "SELECT id, kategori, kode, label, aktif, created_at FROM master_istilah ORDER BY kategori, kode"
    rows = execute_query(query)
    return rows

@router.post("")
async def create_istilah(data: IstilahCreate):
    try:
        query = """
        INSERT INTO master_istilah (kategori, kode, label, aktif)
        VALUES (%s, %s, %s, %s) RETURNING id
        """
        result = execute_query(query, (data.kategori.upper(), data.kode.upper(), data.label, data.aktif))
        return {"status": "success", "id": result[0]['id'], "message": "Istilah berhasil ditambahkan"}
    except Exception as e:
        logger.warning("Gagal menambah istilah: %s", scrub_sensitive(e))
        raise HTTPException(status_code=400, detail="Gagal menambah istilah")

@router.put("/{id}")
async def update_istilah(id: int, data: IstilahUpdate):
    try:
        # Build dynamic query
        fields = []
        values = []
        if data.kategori is not None:
            fields.append("kategori = %s")
            values.append(data.kategori.upper())
        if data.kode is not None:
            fields.append("kode = %s")
            values.append(data.kode.upper())
        if data.label is not None:
            fields.append("label = %s")
            values.append(data.label)
        if data.aktif is not None:
            fields.append("aktif = %s")
            values.append(data.aktif)
            
        if not fields:
            return {"status": "success", "message": "Tidak ada perubahan"}
            
        values.append(id)
        set_clause = ", ".join(fields)
        query = f"UPDATE master_istilah SET {set_clause} WHERE id = %s"
        execute_query(query, tuple(values), fetch=False)
        return {"status": "success", "message": "Istilah berhasil diperbarui"}
    except Exception as e:
        logger.warning("Gagal memperbarui istilah %s: %s", id, scrub_sensitive(e))
        raise HTTPException(status_code=400, detail="Gagal memperbarui istilah")

@router.delete("/{id}")
async def delete_istilah(id: int):
    try:
        execute_query("DELETE FROM master_istilah WHERE id = %s", (id,), fetch=False)
        return {"status": "success", "message": "Istilah berhasil dihapus"}
    except Exception as e:
        logger.warning("Gagal menghapus istilah %s: %s", id, scrub_sensitive(e))
        raise HTTPException(status_code=400, detail="Gagal menghapus istilah")
