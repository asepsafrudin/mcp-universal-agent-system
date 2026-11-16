"""
PUU Correspondence Register & Smart Numbering Tools.

Menyediakan engine penomoran korespondensi resmi untuk Substansi PUU
(Direktorat Jenderal Bina Pembangunan Daerah Kemendagri) berbasis:
1. Alokasi Blok Rentang Khusus (Opsi 3: mulai dari 501) untuk membedakan
   secara pasti naskah terbitan mesin/AI dengan naskah register manual.
2. Klasifikasi kode arsip Permendagri 83/2022 otomatis berdasarkan analisis teks perihal.
3. Transaksi atomik PostgreSQL dengan advisory lock untuk pencegahan nomor ganda (zero collision).
4. Jejak ketertelusuran arsip digital (audit trail ID: REG-{tahun}-PUU-{nomor_urut}).
"""
from __future__ import annotations

import asyncio
import datetime
import json
import logging
import os
import pathlib
import sqlite3
from typing import Any, Dict, List, Optional

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.office.tools.reference_lookup_tools import _search_klasifikasi_sync

logger = logging.getLogger("puu_register_tools")

_ROOT = pathlib.Path(__file__).resolve().parents[3]
_SQLITE_FALLBACK_DB = _ROOT / "storage" / "admin_data" / "puu_register_korespondensi.db"
_DEFAULT_START_RANGE = 501


def _get_pg_conn():
    """Mendapatkan koneksi PostgreSQL dari environment workspace."""
    try:
        from scripts.load_env import load_env
        load_env()
    except Exception:
        pass

    try:
        import psycopg2
        conn_str = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")
        if not conn_str:
            user = os.getenv("POSTGRES_USER", "aseps")
            pwd = os.getenv("POSTGRES_PASSWORD", "")
            host = os.getenv("POSTGRES_HOST", "localhost")
            port = os.getenv("POSTGRES_PORT", "5432")
            db = os.getenv("POSTGRES_DB", "mcp_unified")
            conn_str = f"postgresql://{user}:{pwd}@{host}:{port}/{db}"
        return psycopg2.connect(conn_str)
    except Exception as e:
        logger.warning("Gagal menghubungkan ke PostgreSQL (%s), menggunakan fallback SQLite", e)
        return None


def _init_sqlite_db(db_path: pathlib.Path):
    """Inisialisasi tabel fallback SQLite jika PostgreSQL tidak tersedia."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS puu_register_korespondensi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tahun INTEGER NOT NULL,
            nomor_urut INTEGER NOT NULL,
            kode_klasifikasi TEXT NOT NULL,
            nomor_lengkap TEXT NOT NULL,
            tanggal_surat TEXT NOT NULL,
            hal TEXT NOT NULL,
            tujuan TEXT,
            jenis_naskah TEXT NOT NULL DEFAULT 'Nota Dinas',
            pembuat TEXT DEFAULT 'Substansi PUU / AI',
            jalur TEXT NOT NULL DEFAULT 'BLOK_501',
            audit_id TEXT NOT NULL,
            file_path TEXT,
            metadata TEXT DEFAULT '{}',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (tahun, nomor_urut)
        );
        """)
        conn.commit()


def infer_kode_klasifikasi(hal: str) -> str:
    """Menentukan kode klasifikasi Permendagri 83/2022 berdasarkan analisis teks perihal."""
    h = hal.lower().strip()
    
    # Aturan Heuristik Prioritas Bangda & PUU
    if any(k in h for k in ["telaah", "net konsep", "keputusan menteri", "kepmen", "keputusan kpa", "sk kpa", "draf sk"]):
        return "100.4.3"
    if any(k in h for k in ["rancangan undang-undang", "ruu", "perppu"]):
        return "100.4.2.1"
    if any(k in h for k in ["rancangan peraturan pemerintah", "rpp"]):
        return "100.4.2.2"
    if any(k in h for k in ["rperpres", "rkeppres", "rinpres", "peraturan presiden", "instruksi presiden"]):
        return "100.4.2.3"
    if any(k in h for k in ["ranperda", "raperda", "rapergub", "raperbup", "perda", "peraturan daerah"]):
        return "100.4.2.4"
    if any(k in h for k in ["surat edaran", "instruksi menteri", "inmen", "se menteri"]):
        return "100.4.4.1"
    if any(k in h for k in ["mou", "pks", "kesepakatan", "kesepahaman", "kerja sama", "perjanjian kerja sama"]):
        return "100.4.7.1"
    if any(k in h for k in ["notula", "risalah rapat", "laporan rapat", "laporan hasil rapat", "rakor", "fgd"]):
        return "000.1.5"
    if any(k in h for k in ["cuti", "kepegawaian", "skp", "surat tugas cuti"]):
        return "800.1.11.5"
    if any(k in h for k in ["spm", "standar pelayanan minimal"]):
        return "100.4.6"
    if any(k in h for k in ["keuangan", "laporan keuangan", "pipk", "uakpa"]):
        return "100.4.3"  # Terkait telaah / produk penetapan keuangan PUU

    # Fallback pencarian semantik ke database penuh
    res = _search_klasifikasi_sync(hal)
    if res.get("matches"):
        return res["matches"][0]["kode"]

    # Default umum substansi PUU
    return "100.4.3"


def allocate_nomor_sync(
    hal: str,
    tujuan: str = "Sekretaris Ditjen Bina Pembangunan Daerah",
    jenis_naskah: str = "Nota Dinas",
    kode_klasifikasi: Optional[str] = None,
    drafter: str = "Substansi PUU / AI",
    file_path: Optional[str] = None,
    tahun: Optional[int] = None,
    start_range: int = _DEFAULT_START_RANGE,
    tanggal_surat: Optional[str] = None,
) -> Dict[str, Any]:
    """Alokasi nomor urut atomik blok khusus 501+."""
    if not tahun:
        tahun = datetime.date.today().year

    if not tanggal_surat:
        tanggal_surat = datetime.date.today().isoformat()

    # Tentukan kode klasifikasi
    kode = kode_klasifikasi.strip() if kode_klasifikasi else infer_kode_klasifikasi(hal)

    pg_conn = _get_pg_conn()
    if pg_conn:
        try:
            with pg_conn:
                with pg_conn.cursor() as cur:
                    # Kunci transaksi advisory lock khusus tahun agar race-condition safe
                    cur.execute("SELECT pg_advisory_xact_lock(hashtext('puu_register_' || %s));", (str(tahun),))
                    
                    # Dapatkan nomor urut tertinggi pada blok khusus (>= start_range)
                    cur.execute(
                        "SELECT COALESCE(MAX(nomor_urut), %s - 1) FROM puu_register_korespondensi WHERE tahun = %s AND nomor_urut >= %s;",
                        (start_range, tahun, start_range)
                    )
                    last_num = cur.fetchone()[0]
                    next_num = max(int(last_num) + 1, start_range)

                    nomor_lengkap = f"{kode}/{next_num}/PUU"
                    audit_id = f"REG-{tahun}-PUU-{next_num}"

                    meta = {
                        "allocated_by": "mcp-office-server",
                        "engine": "puu_register_tools",
                        "range_type": "DEDICATED_BLOCK_501",
                    }

                    cur.execute("""
                        INSERT INTO puu_register_korespondensi (
                            tahun, nomor_urut, kode_klasifikasi, nomor_lengkap,
                            tanggal_surat, hal, tujuan, jenis_naskah, pembuat,
                            jalur, audit_id, file_path, metadata
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id, created_at;
                    """, (
                        tahun, next_num, kode, nomor_lengkap,
                        tanggal_surat, hal, tujuan, jenis_naskah, drafter,
                        "BLOK_501", audit_id, file_path, json.dumps(meta)
                    ))
                    rec_id, created_at = cur.fetchone()

                    return {
                        "status": "success",
                        "id": rec_id,
                        "tahun": tahun,
                        "nomor_urut": next_num,
                        "kode_klasifikasi": kode,
                        "nomor_lengkap": nomor_lengkap,
                        "hal": hal,
                        "tujuan": tujuan,
                        "jenis_naskah": jenis_naskah,
                        "tanggal_surat": str(tanggal_surat),
                        "pembuat": drafter,
                        "jalur": "BLOK_501",
                        "audit_id": audit_id,
                        "database": "PostgreSQL",
                        "created_at": created_at.isoformat() if hasattr(created_at, "isoformat") else str(created_at)
                    }
        except Exception as e:
            logger.error("Error alokasi nomor di PostgreSQL: %s. Mencoba fallback SQLite.", e)
        finally:
            pg_conn.close()

    # Fallback SQLite
    _init_sqlite_db(_SQLITE_FALLBACK_DB)
    with sqlite3.connect(_SQLITE_FALLBACK_DB) as s_conn:
        cur = s_conn.cursor()
        cur.execute(
            "SELECT COALESCE(MAX(nomor_urut), ? - 1) FROM puu_register_korespondensi WHERE tahun = ? AND nomor_urut >= ?;",
            (start_range, tahun, start_range)
        )
        last_num = cur.fetchone()[0]
        next_num = max(int(last_num) + 1, start_range)

        nomor_lengkap = f"{kode}/{next_num}/PUU"
        audit_id = f"REG-{tahun}-PUU-{next_num}"

        cur.execute("""
            INSERT INTO puu_register_korespondensi (
                tahun, nomor_urut, kode_klasifikasi, nomor_lengkap,
                tanggal_surat, hal, tujuan, jenis_naskah, pembuat,
                jalur, audit_id, file_path, metadata
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """, (
            tahun, next_num, kode, nomor_lengkap,
            tanggal_surat, hal, tujuan, jenis_naskah, drafter,
            "BLOK_501", audit_id, file_path, json.dumps({"source": "sqlite_fallback"})
        ))
        rec_id = cur.lastrowid
        s_conn.commit()

        return {
            "status": "success",
            "id": rec_id,
            "tahun": tahun,
            "nomor_urut": next_num,
            "kode_klasifikasi": kode,
            "nomor_lengkap": nomor_lengkap,
            "hal": hal,
            "tujuan": tujuan,
            "jenis_naskah": jenis_naskah,
            "tanggal_surat": str(tanggal_surat),
            "pembuat": drafter,
            "jalur": "BLOK_501",
            "audit_id": audit_id,
            "database": "SQLite (Fallback)",
        }


def query_register_sync(
    tahun: Optional[int] = None,
    query: Optional[str] = None,
    limit: int = 20
) -> Dict[str, Any]:
    """Mencari dan menampilkan data buku register digital PUU."""
    if not tahun:
        tahun = datetime.date.today().year

    pg_conn = _get_pg_conn()
    rows = []
    db_used = "PostgreSQL"

    if pg_conn:
        try:
            with pg_conn:
                with pg_conn.cursor() as cur:
                    if query and query.strip():
                        q_pattern = f"%{query.strip()}%"
                        cur.execute("""
                            SELECT id, tahun, nomor_urut, kode_klasifikasi, nomor_lengkap,
                                   tanggal_surat, hal, tujuan, jenis_naskah, pembuat, jalur, audit_id, file_path, created_at
                            FROM puu_register_korespondensi
                            WHERE tahun = %s AND (hal ILIKE %s OR nomor_lengkap ILIKE %s OR tujuan ILIKE %s OR audit_id ILIKE %s)
                            ORDER BY nomor_urut DESC
                            LIMIT %s;
                        """, (tahun, q_pattern, q_pattern, q_pattern, q_pattern, limit))
                    else:
                        cur.execute("""
                            SELECT id, tahun, nomor_urut, kode_klasifikasi, nomor_lengkap,
                                   tanggal_surat, hal, tujuan, jenis_naskah, pembuat, jalur, audit_id, file_path, created_at
                            FROM puu_register_korespondensi
                            WHERE tahun = %s
                            ORDER BY nomor_urut DESC
                            LIMIT %s;
                        """, (tahun, limit))
                    raw_rows = cur.fetchall()
                    for r in raw_rows:
                        rows.append({
                            "id": r[0],
                            "tahun": r[1],
                            "nomor_urut": r[2],
                            "kode_klasifikasi": r[3],
                            "nomor_lengkap": r[4],
                            "tanggal_surat": str(r[5]),
                            "hal": r[6],
                            "tujuan": r[7],
                            "jenis_naskah": r[8],
                            "pembuat": r[9],
                            "jalur": r[10],
                            "audit_id": r[11],
                            "file_path": r[12],
                            "created_at": r[13].isoformat() if hasattr(r[13], "isoformat") else str(r[13]),
                        })
        except Exception as e:
            logger.error("Error query register di PostgreSQL: %s", e)
            pg_conn = None
        finally:
            if pg_conn:
                pg_conn.close()

    if not pg_conn and _SQLITE_FALLBACK_DB.exists():
        db_used = "SQLite (Fallback)"
        with sqlite3.connect(_SQLITE_FALLBACK_DB) as s_conn:
            cur = s_conn.cursor()
            if query and query.strip():
                q_pattern = f"%{query.strip()}%"
                cur.execute("""
                    SELECT id, tahun, nomor_urut, kode_klasifikasi, nomor_lengkap,
                           tanggal_surat, hal, tujuan, jenis_naskah, pembuat, jalur, audit_id, file_path, created_at
                    FROM puu_register_korespondensi
                    WHERE tahun = ? AND (hal LIKE ? OR nomor_lengkap LIKE ? OR tujuan LIKE ? OR audit_id LIKE ?)
                    ORDER BY nomor_urut DESC
                    LIMIT ?;
                """, (tahun, q_pattern, q_pattern, q_pattern, q_pattern, limit))
            else:
                cur.execute("""
                    SELECT id, tahun, nomor_urut, kode_klasifikasi, nomor_lengkap,
                           tanggal_surat, hal, tujuan, jenis_naskah, pembuat, jalur, audit_id, file_path, created_at
                    FROM puu_register_korespondensi
                    WHERE tahun = ?
                    ORDER BY nomor_urut DESC
                    LIMIT ?;
                """, (tahun, limit))
            for r in cur.fetchall():
                rows.append({
                    "id": r[0],
                    "tahun": r[1],
                    "nomor_urut": r[2],
                    "kode_klasifikasi": r[3],
                    "nomor_lengkap": r[4],
                    "tanggal_surat": str(r[5]),
                    "hal": r[6],
                    "tujuan": r[7],
                    "jenis_naskah": r[8],
                    "pembuat": r[9],
                    "jalur": r[10],
                    "audit_id": r[11],
                    "file_path": r[12],
                    "created_at": str(r[13]),
                })

    return {
        "database": db_used,
        "tahun": tahun,
        "count": len(rows),
        "registers": rows,
    }


@register_tool
class AllocateNomorPuuTool(BaseTool):
    """Mengalokasikan nomor korespondensi resmi PUU pada blok khusus 501+."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="allocate_nomor_puu",
            description="Mengalokasikan nomor urut korespondensi resmi PUU Bangda (Blok Khusus 501+) dengan klasifikasi otomatis Permendagri 83/2022 dan pencegahan nomor ganda.",
            returns="Objek JSON berisi nomor lengkap, kode klasifikasi, nomor urut, dan audit_id",
            parameters=[
                ToolParameter(
                    name="hal",
                    type="string",
                    description="Perihal atau hal naskah dinas (misal: 'Penyampaian Hasil Pengkajian dan Rancangan Akhir Keputusan Kuasa Pengguna Anggaran tentang Pembentukan Tim Penilai PIPK').",
                    required=True,
                ),
                ToolParameter(
                    name="tujuan",
                    type="string",
                    description="Pejabat atau instansi tujuan surat/naskah dinas.",
                    required=False,
                    default="Sekretaris Ditjen Bina Pembangunan Daerah",
                ),
                ToolParameter(
                    name="jenis_naskah",
                    type="string",
                    description="Jenis naskah dinas (Nota Dinas, Telaahan Hukum, Surat Tugas, Undangan).",
                    required=False,
                    default="Nota Dinas",
                ),
                ToolParameter(
                    name="kode_klasifikasi",
                    type="string",
                    description="Override manual kode arsip jika sudah ditentukan (misal '100.4.3'). Jika kosong, sistem menganalisis teks hal secara otomatis.",
                    required=False,
                    default="",
                ),
                ToolParameter(
                    name="drafter",
                    type="string",
                    description="Identitas pembuat draf atau operator penomoran.",
                    required=False,
                    default="Substansi PUU / AI",
                ),
                ToolParameter(
                    name="file_path",
                    type="string",
                    description="Jalur berkas .docx atau .pdf naskah terkait jika ada.",
                    required=False,
                    default="",
                ),
                ToolParameter(
                    name="tahun",
                    type="integer",
                    description="Tahun takwim penomoran (default tahun berjalan).",
                    required=False,
                    default=0,
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        hal = str(payload.get("hal", "")).strip()
        if not hal:
            return ToolResult.failure("Parameter 'hal' wajib diisi.")

        tujuan = str(payload.get("tujuan", "Sekretaris Ditjen Bina Pembangunan Daerah")).strip()
        jenis_naskah = str(payload.get("jenis_naskah", "Nota Dinas")).strip()
        kode_klasifikasi = str(payload.get("kode_klasifikasi", "")).strip() or None
        drafter = str(payload.get("drafter", "Substansi PUU / AI")).strip()
        file_path = str(payload.get("file_path", "")).strip() or None
        tahun_val = int(payload.get("tahun", 0)) or None

        res = await asyncio.to_thread(
            allocate_nomor_sync,
            hal=hal,
            tujuan=tujuan,
            jenis_naskah=jenis_naskah,
            kode_klasifikasi=kode_klasifikasi,
            drafter=drafter,
            file_path=file_path,
            tahun=tahun_val,
            start_range=_DEFAULT_START_RANGE,
        )
        return ToolResult.success(res)


@register_tool
class QueryRegisterPuuTool(BaseTool):
    """Melihat dan mencari rekaman buku register digital korespondensi PUU."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="query_register_puu",
            description="Mencari dan menampilkan buku register digital nomor korespondensi PUU Bangda yang dialokasikan oleh sistem.",
            returns="Objek JSON daftar nomor register, tanggal, perihal, dan audit trail",
            parameters=[
                ToolParameter(
                    name="tahun",
                    type="integer",
                    description="Tahun takwim register (default tahun berjalan).",
                    required=False,
                    default=0,
                ),
                ToolParameter(
                    name="query",
                    type="string",
                    description="Kata kunci pencarian perihal, nomor, tujuan, atau audit_id.",
                    required=False,
                    default="",
                ),
                ToolParameter(
                    name="limit",
                    type="integer",
                    description="Batas jumlah rekaman yang ditampilkan (default 20).",
                    required=False,
                    default=20,
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        tahun_val = int(payload.get("tahun", 0)) or None
        query = str(payload.get("query", "")).strip()
        limit = int(payload.get("limit", 20))

        res = await asyncio.to_thread(
            query_register_sync,
            tahun=tahun_val,
            query=query,
            limit=limit,
        )
        return ToolResult.success(res)
