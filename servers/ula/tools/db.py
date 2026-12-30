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
from servers.paths import REPO_ROOT_STR

logger = logging.getLogger(__name__)

DB_PATH = Path(f"{REPO_ROOT_STR}/storage/ula_discovery/ula_discovery.db")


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
        conditions: List[str] = []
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

        where_clause = " AND ".join(conditions)
        base_count_sql = "SELECT COUNT(*) FROM ula_intake_records"
        base_data_sql = (
            "SELECT intake_id, nomor_resi_sementara, waktu_registrasi_utc, kanal_asal, "
            "pengirim, perihal, sifat_surat, lampiran_path, catatan_loket, metadata_terekstrak_json, "
            "status_sync_srikandi, unit_tujuan, nomor_agenda_srikandi, kategori_berkas, updated_at "
            "FROM ula_intake_records"
        )
        count_sql = f"{base_count_sql} WHERE {where_clause}" if where_clause else base_count_sql
        total = cur.execute(count_sql, params).fetchone()[0]

        data_sql = f"{base_data_sql} WHERE {where_clause}" if where_clause else base_data_sql
        data_sql += " ORDER BY waktu_registrasi_utc DESC LIMIT ? OFFSET ?"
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
    unit_tujuan: Optional[str] = None,
    pengirim: Optional[str] = None,
    perihal: Optional[str] = None,
    sifat_surat: Optional[str] = None,
    tembusan: Optional[List[str]] = None,
    unit_tujuan_list: Optional[List[str]] = None,
    alasan_koreksi: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Memperbarui status tiket intake, nomor agenda SRIKANDI, catatan loket,
    atau koreksi metadata terstruktur secara non-destruktif (verbatim tetap utuh).
    """
    init_ula_db_schema()
    from datetime import datetime, timezone
    now_iso = datetime.now(timezone.utc).isoformat()

    with get_ula_db() as conn:
        cur = conn.cursor()
        existing = cur.execute(
            "SELECT intake_id, unit_tujuan, pengirim, perihal, sifat_surat, metadata_terekstrak_json "
            "FROM ula_intake_records WHERE intake_id = ? OR nomor_resi_sementara = ?",
            (intake_id, intake_id),
        ).fetchone()
        if not existing:
            return None

        target_intake_id = existing["intake_id"]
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

        meta: Dict[str, Any] = {}
        if existing["metadata_terekstrak_json"]:
            try:
                meta = json.loads(existing["metadata_terekstrak_json"])
            except Exception:
                meta = {}

        heur = meta.setdefault("metadata_heuristics", {})
        audit_log = meta.setdefault("koreksi_operator", [])
        meta_changed = False

        def _record_audit(field: str, old_val: Any, new_val: Any) -> None:
            if old_val != new_val:
                audit_log.append(
                    {
                        "waktu_utc": now_iso,
                        "field": field,
                        "nilai_lama": old_val,
                        "nilai_baru": new_val,
                        "alasan": (alasan_koreksi or "Koreksi metadata pasca-registrasi").strip(),
                    }
                )

        if unit_tujuan is not None:
            clean_unit = unit_tujuan.strip()
            _record_audit("unit_tujuan", existing["unit_tujuan"], clean_unit)
            updates.append("unit_tujuan = ?")
            params.append(clean_unit)
            heur["unit_tujuan_terdeteksi"] = clean_unit
            meta_changed = True

        if pengirim is not None:
            clean_pengirim = pengirim.strip()
            _record_audit("pengirim", existing["pengirim"], clean_pengirim)
            updates.append("pengirim = ?")
            params.append(clean_pengirim)
            meta_changed = True

        if perihal is not None:
            clean_perihal = perihal.strip()
            _record_audit("perihal", existing["perihal"], clean_perihal)
            updates.append("perihal = ?")
            params.append(clean_perihal)
            meta_changed = True

        if sifat_surat is not None:
            clean_sifat = sifat_surat.strip().upper()
            _record_audit("sifat_surat", existing["sifat_surat"], clean_sifat)
            updates.append("sifat_surat = ?")
            params.append(clean_sifat)
            meta_changed = True

        if tembusan is not None:
            clean_tembusan = [str(item).strip() for item in tembusan if str(item).strip()]
            _record_audit("tembusan", heur.get("tembusan", []), clean_tembusan)
            heur["tembusan"] = clean_tembusan
            meta_changed = True

        if unit_tujuan_list is not None:
            clean_units = [str(item).strip() for item in unit_tujuan_list if str(item).strip()]
            _record_audit("unit_tujuan_list", heur.get("unit_tujuan_list_terdeteksi", []), clean_units)
            heur["unit_tujuan_list_terdeteksi"] = clean_units
            meta_changed = True

        if meta_changed:
            updates.append("metadata_terekstrak_json = ?")
            params.append(json.dumps(meta, ensure_ascii=False))

        params.append(target_intake_id)
        update_sql_by_columns = {
            "updated_at = ?": "UPDATE ula_intake_records SET updated_at = ? WHERE intake_id = ?",
            "status_sync_srikandi = ?": (
                "UPDATE ula_intake_records SET updated_at = ?, status_sync_srikandi = ? WHERE intake_id = ?"
            ),
            "nomor_agenda_srikandi = ?": (
                "UPDATE ula_intake_records SET updated_at = ?, nomor_agenda_srikandi = ? WHERE intake_id = ?"
            ),
            "catatan_loket = ?": (
                "UPDATE ula_intake_records SET updated_at = ?, catatan_loket = ? WHERE intake_id = ?"
            ),
            "unit_tujuan = ?": (
                "UPDATE ula_intake_records SET updated_at = ?, unit_tujuan = ? WHERE intake_id = ?"
            ),
            "pengirim = ?": "UPDATE ula_intake_records SET updated_at = ?, pengirim = ? WHERE intake_id = ?",
            "perihal = ?": "UPDATE ula_intake_records SET updated_at = ?, perihal = ? WHERE intake_id = ?",
            "sifat_surat = ?": "UPDATE ula_intake_records SET updated_at = ?, sifat_surat = ? WHERE intake_id = ?",
            "metadata_terekstrak_json = ?": (
                "UPDATE ula_intake_records SET updated_at = ?, metadata_terekstrak_json = ? WHERE intake_id = ?"
            ),
        }
        if len(updates) == 1:
            update_sql = update_sql_by_columns[updates[0]]
            params = [params[0], params[-1]]
        else:
            update_sql = "UPDATE ula_intake_records SET updated_at = ?, " + ", ".join(updates[1:]) + " WHERE intake_id = ?"  # noqa: S608
        cur.execute(update_sql, params)

    return get_single_intake(target_intake_id)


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
