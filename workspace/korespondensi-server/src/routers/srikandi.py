"""
Router API Srikandi — Pelaporan & Eksplorasi Data Naskah Persuratan SRIKANDI
Menyajikan data laporan persuratan dari storage/admin_data/srikandi_korespondensi.db
agar mudah dibaca, dicari, dan ditelaah oleh pengguna manusia.
"""

import os
import re
import json
import sqlite3
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

logger = logging.getLogger("srikandi_router")
router = APIRouter(prefix="/api/srikandi", tags=["srikandi"])

# Path ke database SQLite Srikandi (Read-Only Mode)
REPO_ROOT = Path(__file__).resolve().parents[4]
DB_PATH = REPO_ROOT / "storage" / "admin_data" / "srikandi_korespondensi.db"
ALLOWED_STORAGE_ROOT = (REPO_ROOT / "storage").resolve()


def get_db_connection() -> sqlite3.Connection:
    """Membuka koneksi SQLite dalam mode Read-Only untuk mencegah locking."""
    if not DB_PATH.exists():
        raise HTTPException(status_code=500, detail="Database Srikandi tidak ditemukan di storage/admin_data/")
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


_MONTH_MAP: Dict[str, int] = {
    "januari": 1, "jan": 1, "january": 1,
    "februari": 2, "feb": 2, "february": 2,
    "maret": 3, "mar": 3, "march": 3,
    "april": 4, "apr": 4,
    "mei": 5, "may": 5,
    "juni": 6, "jun": 6, "june": 6,
    "juli": 7, "jul": 7, "july": 7,
    "agustus": 8, "agu": 8, "ags": 8, "aug": 8, "august": 8,
    "september": 9, "sep": 9, "sept": 9,
    "oktober": 10, "okt": 10, "oct": 10, "october": 10,
    "november": 11, "nov": 11,
    "desember": 12, "des": 12, "dec": 12, "december": 12,
}


def parse_tanggal_naskah_sort_key(
    tanggal: Optional[str],
    scraped_at: Optional[str],
    row_id: int,
) -> Tuple[int, str, int]:
    """Mengubah tanggal naskah (Indonesia/ISO) menjadi kunci urut deterministik."""
    raw = (tanggal or "").strip()
    if raw:
        m_iso = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}:\d{2}))?", raw)
        if m_iso:
            hhmm = m_iso.group(4) or "00:00"
            return (1, f"{m_iso.group(1)}-{m_iso.group(2)}-{m_iso.group(3)} {hhmm}", row_id)

        m_id = re.search(
            r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})(?:.*?(\d{1,2})[:.](\d{2}))?",
            raw,
        )
        if m_id:
            day = int(m_id.group(1))
            month_num = _MONTH_MAP.get(m_id.group(2).lower())
            year = int(m_id.group(3))
            if month_num and 1 <= day <= 31:
                hh = int(m_id.group(4) or 0)
                mm = int(m_id.group(5) or 0)
                return (1, f"{year:04d}-{month_num:02d}-{day:02d} {hh:02d}:{mm:02d}", row_id)

        m_dmy = re.match(r"^(\d{1,2})[/-](\d{1,2})[/-](\d{4})", raw)
        if m_dmy:
            day, month_num, year = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
            if 1 <= month_num <= 12 and 1 <= day <= 31:
                return (1, f"{year:04d}-{month_num:02d}-{day:02d} 00:00", row_id)

    return (0, (scraped_at or "")[:16], row_id)


def is_naskah_sah(nomor: Optional[str], status: Optional[str]) -> bool:
    """Mengecek apakah naskah sudah sah/definitif atau masih berstatus draf (nomor XXX / QR merah)."""
    if not nomor or not nomor.strip():
        return False
    nomor_clean = nomor.strip().upper()
    if "XXX" in nomor_clean or "/XX/" in nomor_clean or nomor_clean.startswith("XX"):
        return False
    if status and "draft" in status.lower():
        return False
    return True


def is_valid_pdf_file(fpath: str) -> bool:
    """Verifikasi apakah berkas di disk adalah PDF biner sah (bukan HTML redirect / captcha)."""
    if not fpath:
        return False
    p = Path(fpath)
    if not p.exists() or p.stat().st_size < 100:
        return False
    try:
        with open(p, "rb") as f:
            header = f.read(5)
            return header.startswith(b"%PDF")
    except Exception:
        return False


@router.get("/stats")
async def get_srikandi_stats():
    """Mengambil metrik ringkasan eksekutif persuratan SRIKANDI untuk laporan manusia."""
    conn = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()

        # 1. Total Surat & Distribusi Status
        cur.execute("SELECT nomor_naskah, status_disposisi, module_source, scraped_at FROM srikandi_surat")
        rows = cur.fetchall()
        
        total_surat = len(rows)
        total_sah = 0
        total_draft = 0
        modules_count: Dict[str, int] = {}
        latest_scraped = ""

        for r in rows:
            nomor = r["nomor_naskah"]
            st = r["status_disposisi"]
            mod = r["module_source"] or "lainnya"
            scraped = r["scraped_at"] or ""

            if is_naskah_sah(nomor, st):
                total_sah += 1
            else:
                total_draft += 1

            modules_count[mod] = modules_count.get(mod, 0) + 1
            if scraped > latest_scraped:
                latest_scraped = scraped

        # 2. Lampiran & Kapasitas File
        total_lampiran = 0
        total_bytes = 0
        cur.execute("SELECT COUNT(*), SUM(file_size) FROM srikandi_lampiran")
        lamp_res = cur.fetchone()
        if lamp_res:
            total_lampiran = lamp_res[0] or 0
            total_bytes = lamp_res[1] or 0

        # 3. Indeks Vektor
        cur.execute("SELECT COUNT(*) FROM srikandi_vector_index")
        vector_count = cur.fetchone()[0] or 0

        conn.close()

        return {
            "status": "success",
            "data": {
                "total_surat": total_surat,
                "total_sah": total_sah,
                "total_draft": total_draft,
                "total_lampiran": total_lampiran,
                "total_size_mb": round(total_bytes / (1024 * 1024), 2),
                "total_vectors": vector_count,
                "modules": modules_count,
                "latest_scraped": latest_scraped,
            }
        }
    except Exception as e:
        logger.error(f"Gagal mengambil statistik Srikandi: {e}")
        raise HTTPException(status_code=500, detail="Gagal mengambil statistik Srikandi")
    finally:
        if conn is not None:
            conn.close()


@router.get("/surat")
async def get_srikandi_surat(
    q: Optional[str] = Query(None, description="Pencarian nomor naskah, perihal, atau pengirim"),
    status: Optional[str] = Query("all", description="Filter: all, sah, draft"),
    module: Optional[str] = Query("all", description="Filter modul persuratan"),
    sort: Optional[str] = Query("tanggal_desc", description="Urutan: tanggal_desc, tanggal_asc, id_desc"),
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=100)
):
    """Mengambil daftar naskah persuratan Srikandi dengan pagination, filter status sah/draft, dan pengurutan tanggal."""
    conn = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()

        query_conditions = []
        params: List[Any] = []

        # Filter Modul
        if module and module != "all":
            query_conditions.append("module_source = ?")
            params.append(module)

        # Filter Pencarian
        if q and q.strip():
            clean_q = f"%{q.strip()}%"
            query_conditions.append("(nomor_naskah LIKE ? OR perihal LIKE ? OR pengirim LIKE ? OR penerima LIKE ?)")
            params.extend([clean_q, clean_q, clean_q, clean_q])

        where_clause = f"WHERE {' AND '.join(query_conditions)}" if query_conditions else ""

        cur.execute(
            f"SELECT id, nomor_naskah, status_disposisi, tanggal_naskah, scraped_at "
            f"FROM srikandi_surat {where_clause} ORDER BY id DESC",
            params,
        )
        all_matches = cur.fetchall()

        # Filter status sah / draft in-memory
        filtered_rows = []
        for r in all_matches:
            sah = is_naskah_sah(r["nomor_naskah"], r["status_disposisi"])
            if status == "sah" and not sah:
                continue
            if status == "draft" and sah:
                continue
            filtered_rows.append(r)

        if sort == "tanggal_desc":
            filtered_rows.sort(
                key=lambda r: parse_tanggal_naskah_sort_key(
                    r["tanggal_naskah"], r["scraped_at"], r["id"]
                ),
                reverse=True,
            )
        elif sort == "tanggal_asc":
            filtered_rows.sort(
                key=lambda r: parse_tanggal_naskah_sort_key(
                    r["tanggal_naskah"], r["scraped_at"], r["id"]
                ),
                reverse=False,
            )

        filtered_ids = [r["id"] for r in filtered_rows]
        total_records = len(filtered_ids)
        total_pages = (total_records + limit - 1) // limit if total_records > 0 else 1

        # Paginasi ID
        offset = (page - 1) * limit
        page_ids = filtered_ids[offset:offset + limit]

        if not page_ids:
            conn.close()
            return {
                "status": "success",
                "pagination": {
                    "total": total_records,
                    "page": page,
                    "limit": limit,
                    "total_pages": total_pages,
                },
                "data": []
            }

        # Ambil data lengkap untuk page_ids dan pertahankan urutan page_ids
        placeholders = ",".join(["?"] * len(page_ids))
        cur.execute(f"""
            SELECT id, profile_id, module_source, nomor_naskah, tanggal_naskah,
                   tanggal_diterima, pengirim, penerima, perihal, sifat_naskah,
                   status_disposisi, lampiran_urls, local_file_path, scraped_at,
                   detail_metadata, detail_url
            FROM srikandi_surat
            WHERE id IN ({placeholders})
        """, page_ids)
        order_pos = {rid: idx for idx, rid in enumerate(page_ids)}
        rows = sorted(cur.fetchall(), key=lambda r: order_pos.get(r["id"], 0))

        result_data = []
        for r in rows:
            nomor = r["nomor_naskah"] or ""
            st = r["status_disposisi"] or ""
            sah = is_naskah_sah(nomor, st)

            # Ekstrak ringkasan verifikator & jumlah lampiran
            verifikator_count = 0
            lampiran_count = 0
            detail_meta = r["detail_metadata"]
            if detail_meta:
                try:
                    d_parsed = json.loads(detail_meta)
                    verifikator_count = len(d_parsed.get("verifikator_list", []))
                    lampiran_count = len(d_parsed.get("lampiran_urls", []))
                    # Hitung lampiran dari api_payload Srikandi jika lampiran_urls kosong
                    if lampiran_count == 0 and "api_payload" in d_parsed and isinstance(d_parsed["api_payload"], list):
                        for p in d_parsed["api_payload"]:
                            res = p.get("result") if isinstance(p, dict) else None
                            if isinstance(res, dict) and "lampirans" in res and isinstance(res["lampirans"], list):
                                lampiran_count = max(lampiran_count, len(res["lampirans"]))
                except Exception:
                    pass

            # Lampiran fallback dari kolom lampiran_urls
            if lampiran_count == 0 and r["lampiran_urls"]:
                try:
                    l_urls = json.loads(r["lampiran_urls"])
                    if isinstance(l_urls, list):
                        lampiran_count = len(l_urls)
                except Exception:
                    pass

            result_data.append({
                "id": r["id"],
                "nomor_naskah": nomor,
                "is_sah": sah,
                "status_badge": "Definitif / Sah" if sah else "Draf (Belum Sah)",
                "tanggal_naskah": r["tanggal_naskah"] or "-",
                "pengirim": r["pengirim"] or "-",
                "penerima": r["penerima"] or "-",
                "perihal": r["perihal"] or "(Tanpa Perihal)",
                "sifat_naskah": r["sifat_naskah"] or "Biasa",
                "status_disposisi": st or "-",
                "module_source": r["module_source"] or "verifikasi_naskah",
                "has_attachment": bool(r["local_file_path"]) or lampiran_count > 0,
                "lampiran_count": lampiran_count,
                "verifikator_count": verifikator_count,
                "scraped_at": r["scraped_at"],
            })

        conn.close()

        return {
            "status": "success",
            "pagination": {
                "total": total_records,
                "page": page,
                "limit": limit,
                "total_pages": total_pages,
            },
            "data": result_data
        }
    except Exception as e:
        logger.error(f"Gagal mengambil daftar surat Srikandi: {e}")
        raise HTTPException(status_code=500, detail="Gagal mengambil daftar surat Srikandi")
    finally:
        if conn is not None:
            conn.close()


@router.get("/surat/{surat_id}")
async def get_srikandi_surat_detail(surat_id: int):
    """Mengambil rincian mendalam naskah (detail metadata, verifikator, linimasa, dan lampiran)."""
    conn = None
    try:
        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute("SELECT * FROM srikandi_surat WHERE id = ?", (surat_id,))
        row = cur.fetchone()
        if not row:
            conn.close()
            raise HTTPException(status_code=404, detail="Naskah surat tidak ditemukan.")

        nomor = row["nomor_naskah"] or ""
        sah = is_naskah_sah(nomor, row["status_disposisi"])

        # Parse detail_metadata JSON
        detail_meta_parsed = {}
        if row["detail_metadata"]:
            try:
                detail_meta_parsed = json.loads(row["detail_metadata"])
            except Exception:
                pass

        attachments = []
        # 1. Cari berkas di tabel srikandi_lampiran (hanya jika nomor valid & bukan draf kosong)
        if nomor and len(nomor.strip()) >= 3 and not nomor.strip().startswith("XXX"):
            cur.execute("""
                SELECT id, filename, file_type, file_size, local_path, download_url, downloaded_at
                FROM srikandi_lampiran 
                WHERE nomor_naskah = ? OR nomor_naskah LIKE ?
            """, (nomor, f"%{nomor.strip()[:15]}%"))
            lampiran_rows = cur.fetchall()

            for l in lampiran_rows:
                local_path_val = l["local_path"]
                exists = Path(local_path_val).exists() if local_path_val else False
                is_pdf = is_valid_pdf_file(local_path_val) if exists else False
                attachments.append({
                    "id": str(l["id"]),
                    "filename": l["filename"],
                    "file_type": l["file_type"],
                    "file_size": l["file_size"],
                    "file_size_kb": round((l["file_size"] or 0) / 1024, 1),
                    "local_path": local_path_val,
                    "exists_on_disk": exists,
                    "is_valid_pdf": is_pdf,
                    "downloaded_at": l["downloaded_at"],
                })

        # 2. Cek juga apakah ada local_file_path langsung di srikandi_surat
        local_fp = row["local_file_path"]
        if local_fp and Path(local_fp).exists():
            p = Path(local_fp)
            if not any(a["local_path"] == str(p) for a in attachments):
                attachments.insert(0, {
                    "id": f"surat_{row['id']}",
                    "filename": p.name,
                    "file_type": p.suffix.lstrip("."),
                    "file_size": p.stat().st_size,
                    "file_size_kb": round(p.stat().st_size / 1024, 1),
                    "local_path": str(p),
                    "exists_on_disk": True,
                    "is_valid_pdf": is_valid_pdf_file(str(p)),
                    "downloaded_at": row["scraped_at"] or "-",
                    "is_main_naskah": True,
                })

        # 3. Ekstrak metadata lampiran dan naskah utama dari detail_metadata Srikandi
        ringkasan_text = row["isi_ringkas"] or ""
        seen_filenames = {a["filename"].lower() for a in attachments}

        payload_list = detail_meta_parsed.get("api_payload", [])
        if isinstance(payload_list, list):
            for p in payload_list:
                res = p.get("result") if isinstance(p, dict) else None
                if isinstance(res, dict):
                    if not ringkasan_text and res.get("ringkasan"):
                        ringkasan_text = str(res["ringkasan"]).strip()

                    # Naskah Utama Srikandi (PDF hasil konversi / docx)
                    main_file = res.get("file_convert") or res.get("file")
                    if main_file:
                        fn = Path(main_file).name
                        if fn.lower() not in seen_filenames:
                            seen_filenames.add(fn.lower())
                            attachments.append({
                                "id": f"srikandi_main_{row['id']}",
                                "filename": fn,
                                "file_type": "pdf" if fn.lower().endswith(".pdf") else "docx",
                                "file_size": 0,
                                "file_size_kb": 0,
                                "local_path": "",
                                "exists_on_disk": False,
                                "is_valid_pdf": False,
                                "downloaded_at": "-",
                                "is_main_naskah": True,
                            })

                    # Daftar Lampiran Resmi Srikandi
                    if "lampirans" in res and isinstance(res["lampirans"], list):
                        for lamp in res["lampirans"]:
                            lamp_name = lamp.get("nama") or lamp.get("file")
                            if lamp_name:
                                fn = Path(lamp_name).name
                                if fn.lower() not in seen_filenames:
                                    seen_filenames.add(fn.lower())
                                    attachments.append({
                                        "id": f"srikandi_lamp_{lamp.get('id', len(attachments))}",
                                        "filename": fn,
                                        "file_type": Path(fn).suffix.lstrip(".") or "pdf",
                                        "file_size": 0,
                                        "file_size_kb": 0,
                                        "local_path": "",
                                        "exists_on_disk": False,
                                        "is_valid_pdf": False,
                                        "downloaded_at": "-",
                                        "is_main_naskah": False,
                                    })

        conn.close()

        return {
            "status": "success",
            "data": {
                "id": row["id"],
                "nomor_naskah": nomor,
                "is_sah": sah,
                "status_badge": "Definitif / Sah" if sah else "Draf (Belum Sah)",
                "tanggal_naskah": row["tanggal_naskah"] or "-",
                "tanggal_diterima": row["tanggal_diterima"] or "-",
                "pengirim": row["pengirim"] or "-",
                "penerima": row["penerima"] or "-",
                "perihal": row["perihal"] or "(Tanpa Perihal)",
                "ringkasan": ringkasan_text,
                "sifat_naskah": row["sifat_naskah"] or "Biasa",
                "status_disposisi": row["status_disposisi"] or "-",
                "module_source": row["module_source"] or "verifikasi_naskah",
                "detail_url": row["detail_url"],
                "scraped_at": row["scraped_at"],
                "verifikator_list": detail_meta_parsed.get("verifikator_list", []),
                "history_logs": detail_meta_parsed.get("history_logs", []),
                "dom_fields": detail_meta_parsed.get("dom_fields", {}),
                "attachments": attachments,
            }
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Gagal mengambil detail naskah {surat_id}: {e}")
        raise HTTPException(status_code=500, detail="Gagal mengambil detail naskah Srikandi")
    finally:
        if conn is not None:
            conn.close()


@router.get("/lampiran/{lampiran_id}/download")
async def download_srikandi_lampiran(lampiran_id: str):
    """Mengunduh atau menampilkan berkas lampiran naskah dari storage."""
    conn = None
    try:
        fpath = None
        filename = "dokumen.pdf"
        file_type = "pdf"

        conn = get_db_connection()
        cur = conn.cursor()

        if str(lampiran_id).startswith("surat_"):
            raw_id = str(lampiran_id).replace("surat_", "", 1)
            if not raw_id.isdigit():
                raise HTTPException(status_code=400, detail="Format ID surat tidak valid.")
            surat_id = int(raw_id)
            cur.execute("SELECT local_file_path, nomor_naskah FROM srikandi_surat WHERE id = ?", (surat_id,))
            row = cur.fetchone()
            if row and row["local_file_path"]:
                fpath = row["local_file_path"]
                filename = Path(fpath).name
                file_type = Path(fpath).suffix.lstrip(".")
        else:
            if not str(lampiran_id).isdigit():
                raise HTTPException(status_code=400, detail="Format ID lampiran tidak valid.")
            cur.execute("SELECT filename, local_path, file_type FROM srikandi_lampiran WHERE id = ?", (int(lampiran_id),))
            row = cur.fetchone()
            if row:
                filename = row["filename"]
                fpath = row["local_path"]
                file_type = row["file_type"]

        if not fpath:
            raise HTTPException(status_code=404, detail="Berkas fisik PDF lampiran belum tersimpan di disk lokal.")

        resolved_path = Path(fpath).resolve()
        if not resolved_path.is_relative_to(ALLOWED_STORAGE_ROOT):
            logger.warning("Path traversal / di luar storage ditolak untuk lampiran %s: %s", lampiran_id, resolved_path)
            raise HTTPException(status_code=403, detail="Akses berkas di luar direktori storage ditolak.")

        if not resolved_path.is_file():
            raise HTTPException(status_code=404, detail="Berkas fisik PDF lampiran belum tersimpan di disk lokal.")

        is_pdf = is_valid_pdf_file(str(resolved_path))
        media_type = "application/pdf" if is_pdf else "application/octet-stream"
        return FileResponse(
            path=str(resolved_path),
            filename=filename,
            media_type=media_type,
            content_disposition_type="inline" if is_pdf else "attachment"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Gagal mengunduh lampiran Srikandi {lampiran_id}: {e}")
        raise HTTPException(status_code=500, detail="Gagal mengunduh lampiran Srikandi")
    finally:
        if conn is not None:
            conn.close()


@router.post("/sync")
async def sync_srikandi_database(dry_run: bool = Query(False, description="Simulasi tanpa menulis ke PostgreSQL")):
    """Menyinkronkan database SRIKANDI lokal (SQLite) ke PostgreSQL korespondensi-server secara idempoten."""
    import asyncio
    import importlib.util

    sync_script = REPO_ROOT / "scripts" / "ops" / "sync_srikandi_to_korespondensi.py"
    if not sync_script.exists():
        raise HTTPException(status_code=500, detail="Skrip sinkronisasi SRIKANDI tidak ditemukan.")

    try:
        spec = importlib.util.spec_from_file_location("sync_srikandi_to_korespondensi", str(sync_script))
        if spec is None or spec.loader is None:
            raise RuntimeError("Gagal memuat modul sinkronisasi SRIKANDI.")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        result = await asyncio.to_thread(mod.sync_srikandi_to_korespondensi, DB_PATH, dry_run, True)
        return {"status": "success", "data": result}
    except Exception as e:
        logger.error(f"Gagal sinkronisasi SRIKANDI ke PostgreSQL: {e}")
        raise HTTPException(status_code=500, detail="Gagal sinkronisasi SRIKANDI")
