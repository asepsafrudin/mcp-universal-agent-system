"""
Modul Akses Database SQLite (WAL Mode) untuk MCP ULA Server.

Menyimpan intake naskah non-SRIKANDI, status SLA, dan audit log di storage/ula_discovery/ula_discovery.db.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import logging
from pathlib import Path
import sqlite3
from typing import Any, Dict, Iterator, List, Optional

logger = logging.getLogger(__name__)

DB_PATH = Path("/home/aseps/MCP/storage/ula_discovery/ula_discovery.db")


@contextmanager
def get_ula_db() -> Iterator[sqlite3.Connection]:
    """Context manager untuk koneksi SQLite dengan mode WAL dan busy timeout."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), timeout=10.0)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA busy_timeout=5000;")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_ula_db_schema() -> None:
    """Inisialisasi tabel operasional intake dan audit reminder ULA."""
    with get_ula_db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS ula_intake_records (
                intake_id TEXT PRIMARY KEY,
                nomor_resi_sementara TEXT NOT NULL UNIQUE,
                waktu_registrasi_utc TEXT NOT NULL,
                kanal_asal TEXT NOT NULL,
                pengirim TEXT NOT NULL,
                perihal TEXT NOT NULL,
                sifat_surat TEXT NOT NULL DEFAULT 'BIASA',
                lampiran_path TEXT,
                catatan_loket TEXT,
                metadata_terekstrak_json TEXT,
                status_sync_srikandi TEXT NOT NULL DEFAULT 'PENDING_SRIKANDI_UPLOAD',
                unit_tujuan TEXT,
                nomor_agenda_srikandi TEXT,
                kategori_berkas TEXT NOT NULL DEFAULT 'EKSTERNAL',
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_intake_waktu ON ula_intake_records(waktu_registrasi_utc);
            CREATE INDEX IF NOT EXISTS idx_intake_status ON ula_intake_records(status_sync_srikandi);
            CREATE INDEX IF NOT EXISTS idx_intake_unit ON ula_intake_records(unit_tujuan);

            CREATE TABLE IF NOT EXISTS ula_register_sequences (
                tahun INTEGER NOT NULL,
                kategori TEXT NOT NULL,
                unit_kode TEXT NOT NULL,
                last_number INTEGER NOT NULL DEFAULT 0,
                updated_at TEXT NOT NULL,
                PRIMARY KEY (tahun, kategori, unit_kode)
            );

            CREATE INDEX IF NOT EXISTS idx_reg_seq ON ula_register_sequences(tahun, kategori);

            CREATE TABLE IF NOT EXISTS ula_sla_audit_logs (
                audit_id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL,
                penerima_pic TEXT NOT NULL,
                alasan_eskalasi TEXT NOT NULL,
                approved_by_operator INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL,
                pesan TEXT NOT NULL,
                waktu_utc TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_audit_waktu ON ula_sla_audit_logs(waktu_utc);
            """
        )
        # Migrasi kolom kategori_berkas jika database sudah ada sebelumnya
        try:
            conn.execute("ALTER TABLE ula_intake_records ADD COLUMN kategori_berkas TEXT NOT NULL DEFAULT 'EKSTERNAL';")
        except sqlite3.OperationalError:
            pass

        try:
            conn.execute("CREATE INDEX IF NOT EXISTS idx_intake_kategori ON ula_intake_records(kategori_berkas);")
        except sqlite3.OperationalError:
            pass


def query_intake_records(
    *,
    status: Optional[str] = None,
    kanal: Optional[str] = None,
    kategori: Optional[str] = None,
    unit: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> Dict[str, Any]:
    """Kueri daftar tiket intake dengan filter dan paginasi."""
    init_ula_db_schema()
    with get_ula_db() as conn:
        cur = conn.cursor()
        conditions = []
        params: List[Any] = []

        if status:
            conditions.append("status_sync_srikandi = ?")
            params.append(status.strip().upper())
        if kanal:
            conditions.append("kanal_asal = ?")
            params.append(kanal.strip().upper())
        if kategori:
            conditions.append("kategori_berkas = ?")
            params.append(kategori.strip().upper())
        if unit:
            conditions.append("unit_tujuan = ?")
            params.append(unit.strip())
        if search:
            term = f"%{search.strip()}%"
            conditions.append("(pengirim LIKE ? OR perihal LIKE ? OR nomor_resi_sementara LIKE ? OR intake_id LIKE ?)")
            params.extend([term, term, term, term])

        where_clause = f" WHERE {' AND '.join(conditions)}" if conditions else ""

        # Hitung total
        count_sql = f"SELECT COUNT(*) FROM ula_intake_records{where_clause}"
        total = cur.execute(count_sql, params).fetchone()[0]

        # Ambil baris
        data_sql = (
            f"SELECT intake_id, nomor_resi_sementara, waktu_registrasi_utc, kanal_asal, "
            f"pengirim, perihal, sifat_surat, lampiran_path, catatan_loket, metadata_terekstrak_json, "
            f"status_sync_srikandi, unit_tujuan, nomor_agenda_srikandi, kategori_berkas, updated_at "
            f"FROM ula_intake_records{where_clause} ORDER BY waktu_registrasi_utc DESC LIMIT ? OFFSET ?"
        )
        fetch_params = list(params) + [limit, offset]
        rows = cur.execute(data_sql, fetch_params).fetchall()

        items = []
        for r in rows:
            meta = {}
            if r["metadata_terekstrak_json"]:
                try:
                    meta = json.loads(r["metadata_terekstrak_json"])
                except Exception:
                    meta = {}
            items.append({
                "intake_id": r["intake_id"],
                "nomor_resi_sementara": r["nomor_resi_sementara"],
                "waktu_registrasi_utc": r["waktu_registrasi_utc"],
                "kanal_asal": r["kanal_asal"],
                "pengirim": r["pengirim"],
                "perihal": r["perihal"],
                "sifat_surat": r["sifat_surat"],
                "lampiran_path": r["lampiran_path"],
                "catatan_loket": r["catatan_loket"],
                "metadata_terekstrak": meta,
                "status_sync_srikandi": r["status_sync_srikandi"],
                "unit_tujuan": r["unit_tujuan"],
                "nomor_agenda_srikandi": r["nomor_agenda_srikandi"],
                "kategori_berkas": r["kategori_berkas"] if "kategori_berkas" in r.keys() else "EKSTERNAL",
                "updated_at": r["updated_at"],
            })

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "items": items,
        }


def get_single_intake(intake_id: str) -> Optional[Dict[str, Any]]:
    """Mengambil satu detail tiket intake berdasarkan intake_id."""
    init_ula_db_schema()
    with get_ula_db() as conn:
        cur = conn.cursor()
        r = cur.execute(
            "SELECT * FROM ula_intake_records WHERE intake_id = ? OR nomor_resi_sementara = ?",
            (intake_id, intake_id),
        ).fetchone()
        if not r:
            return None

        meta = {}
        if r["metadata_terekstrak_json"]:
            try:
                meta = json.loads(r["metadata_terekstrak_json"])
            except Exception:
                meta = {}

        return {
            "intake_id": r["intake_id"],
            "nomor_resi_sementara": r["nomor_resi_sementara"],
            "waktu_registrasi_utc": r["waktu_registrasi_utc"],
            "kanal_asal": r["kanal_asal"],
            "pengirim": r["pengirim"],
            "perihal": r["perihal"],
            "sifat_surat": r["sifat_surat"],
            "lampiran_path": r["lampiran_path"],
            "catatan_loket": r["catatan_loket"],
            "metadata_terekstrak": meta,
            "status_sync_srikandi": r["status_sync_srikandi"],
            "unit_tujuan": r["unit_tujuan"],
            "nomor_agenda_srikandi": r["nomor_agenda_srikandi"],
            "kategori_berkas": r["kategori_berkas"] if "kategori_berkas" in r.keys() else "EKSTERNAL",
            "updated_at": r["updated_at"],
        }


def update_intake_status(
    intake_id: str,
    *,
    status_sync_srikandi: Optional[str] = None,
    nomor_agenda_srikandi: Optional[str] = None,
    catatan_loket: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Memperbarui status tiket intake, nomor agenda SRIKANDI, atau catatan loket."""
    init_ula_db_schema()
    from datetime import datetime, timezone
    now_iso = datetime.now(timezone.utc).isoformat()

    with get_ula_db() as conn:
        cur = conn.cursor()
        existing = cur.execute("SELECT intake_id FROM ula_intake_records WHERE intake_id = ?", (intake_id,)).fetchone()
        if not existing:
            return None

        updates = ["updated_at = ?"]
        params: List[Any] = [now_iso]

        if status_sync_srikandi is not None:
            updates.append("status_sync_srikandi = ?")
            params.append(status_sync_srikandi.strip().upper())
        if nomor_agenda_srikandi is not None:
            updates.append("nomor_agenda_srikandi = ?")
            params.append(nomor_agenda_srikandi.strip())
        if catatan_loket is not None:
            updates.append("catatan_loket = ?")
            params.append(catatan_loket.strip())

        params.append(intake_id)
        cur.execute(f"UPDATE ula_intake_records SET {', '.join(updates)} WHERE intake_id = ?", params)

    return get_single_intake(intake_id)


def query_audit_logs(limit: int = 50, offset: int = 0) -> Dict[str, Any]:
    """Mengambil daftar log audit reminder SLA."""
    init_ula_db_schema()
    with get_ula_db() as conn:
        cur = conn.cursor()
        total = cur.execute("SELECT COUNT(*) FROM ula_sla_audit_logs").fetchone()[0]
        rows = cur.execute(
            "SELECT audit_id, doc_id, penerima_pic, alasan_eskalasi, approved_by_operator, status, pesan, waktu_utc "
            "FROM ula_sla_audit_logs ORDER BY waktu_utc DESC LIMIT ? OFFSET ?",
            (limit, offset),
        ).fetchall()
        items = [
            {
                "audit_id": r["audit_id"],
                "doc_id": r["doc_id"],
                "penerima_pic": r["penerima_pic"],
                "alasan_eskalasi": r["alasan_eskalasi"],
                "approved_by_operator": bool(r["approved_by_operator"]),
                "status": r["status"],
                "pesan": r["pesan"],
                "waktu_utc": r["waktu_utc"],
            }
            for r in rows
        ]
        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "items": items,
        }
