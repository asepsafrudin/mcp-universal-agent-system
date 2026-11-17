"""
workspace/nspk-registry/nspk_core/gatekeeper/write_gate.py
Single Write-Gate Service & State Machine Enforcer untuk Agen & Manusia (RBAC).
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, Any, Optional

from nspk_core.db import get_db


class StatusValidasi(str, Enum):
    DRAF_MESIN = "DRAF_MESIN"
    LOLOS_G1 = "LOLOS_G1"
    PERLU_TINJAU = "PERLU_TINJAU"
    DIVALIDASI_G2 = "DIVALIDASI_G2"
    DITOLAK = "DITOLAK"
    DITETAPKAN = "DITETAPKAN"


class UserRole(str, Enum):
    AGENT = "AGENT"                       # LLM / Bot / Script otomatis
    ANALIS_DAERAH = "ANALIS_DAERAH"       # Bappeda / Biro Hukum Pemda
    ANALIS_KEMENDAGRI = "ANALIS_KEMENDAGRI" # Analis Bangda / Biro Hukum Kemendagri
    APPROVER_PIMPINAN = "APPROVER_PIMPINAN" # Direktur / Sesditjen Bangda


# Matriks Izin Transisi Status Mesin (State Transition Matrix)
ALLOWED_TRANSITIONS = {
    UserRole.AGENT: {
        None: [StatusValidasi.DRAF_MESIN],
        StatusValidasi.DRAF_MESIN: [StatusValidasi.DRAF_MESIN, StatusValidasi.LOLOS_G1, StatusValidasi.PERLU_TINJAU],
    },
    UserRole.ANALIS_DAERAH: {
        # Daerah bertindak sebagai submitter/flagger
        StatusValidasi.DRAF_MESIN: [StatusValidasi.PERLU_TINJAU],
        StatusValidasi.LOLOS_G1: [StatusValidasi.PERLU_TINJAU],
        StatusValidasi.PERLU_TINJAU: [StatusValidasi.PERLU_TINJAU],
    },
    UserRole.ANALIS_KEMENDAGRI: {
        StatusValidasi.DRAF_MESIN: [StatusValidasi.DIVALIDASI_G2, StatusValidasi.DITOLAK],
        StatusValidasi.LOLOS_G1: [StatusValidasi.DIVALIDASI_G2, StatusValidasi.DITOLAK],
        StatusValidasi.PERLU_TINJAU: [StatusValidasi.DIVALIDASI_G2, StatusValidasi.DITOLAK],
        StatusValidasi.DIVALIDASI_G2: [StatusValidasi.DIVALIDASI_G2, StatusValidasi.DITOLAK],
    },
    UserRole.APPROVER_PIMPINAN: {
        StatusValidasi.DIVALIDASI_G2: [StatusValidasi.DITETAPKAN, StatusValidasi.DITOLAK],
        StatusValidasi.DITETAPKAN: [StatusValidasi.DITETAPKAN, StatusValidasi.DITOLAK],
    }
}


class NspkWriteGate:
    """Satu gerbang tulis tunggal (Single Write-Gate) untuk seluruh mutasi relasi L2."""

    @classmethod
    def get_db(cls):
        return get_db()

    @classmethod
    def verify_exact_citation(cls, klausul_id: int, exact_quote: str) -> bool:
        """Memverifikasi bahwa kutipan pasal yang diajukan agen benar-benar ada di naskah L1 (Anti-Halusinasi)."""
        if not exact_quote or len(exact_quote.strip()) < 5:
            return False

        with cls.get_db() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT teks_klausul FROM nspk_klausul_pasal WHERE id = %s;",
                    (klausul_id,)
                )
                row = cur.fetchone()
                if not row or not row[0]:
                    return False
                
                raw_teks = row[0].replace("\n", " ")
                clean_quote = exact_quote.strip().replace("\n", " ")
                return clean_quote.lower() in raw_teks.lower()

    @classmethod
    def create_or_update_edge(
        cls,
        klausul_id: int,
        kode_lampiran_kanonik: str,
        bidang_kode: str,
        tipe_relasi: str,
        user_id: str,
        user_role: UserRole,
        target_status: StatusValidasi,
        alasan_telaah: str,
        exact_citation: Optional[str] = None,
        subtipe_beban: Optional[str] = None,
        skor_keyakinan: float = 0.85,
        nomor_rilis: str = "RELEASE-2026.11-PILOT",
        existing_edge_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """Menulis edge relasi dengan validasi RBAC dan verifikasi deterministik."""
        
        # 1. Cek Transisi RBAC (dan deteksi edge eksisting berdasarkan kunci natural bila existing_edge_id belum diisi)
        current_status = None
        with cls.get_db() as conn:
            with conn.cursor() as cur:
                if existing_edge_id:
                    cur.execute(
                        "SELECT id, status_validasi FROM nspk_edge_relasi WHERE id = %s;",
                        (existing_edge_id,)
                    )
                else:
                    cur.execute(
                        """
                        SELECT id, status_validasi FROM nspk_edge_relasi
                        WHERE klausul_id = %s AND kode_lampiran_kanonik = %s
                          AND tipe_relasi = %s AND nomor_rilis_dataset = %s;
                        """,
                        (klausul_id, kode_lampiran_kanonik, tipe_relasi, nomor_rilis)
                    )
                row = cur.fetchone()
                if row:
                    existing_edge_id = row[0]
                    current_status = StatusValidasi(row[1])

        # Jika edge sudah tervalidasi manusia (DIVALIDASI_G2 / DITETAPKAN) dan AGENT menjalankan ulang secara idempoten,
        # pertahankan status tervalidasi tanpa menurunkan kembali ke DRAF_MESIN.
        if (
            user_role == UserRole.AGENT
            and current_status in (StatusValidasi.DIVALIDASI_G2, StatusValidasi.DITETAPKAN)
            and target_status in (StatusValidasi.DRAF_MESIN, StatusValidasi.LOLOS_G1)
        ):
            return {
                "success": True,
                "edge_id": existing_edge_id,
                "status_validasi": current_status.value,
                "user_role": user_role.value,
                "user_id": user_id,
                "preserved_validated": True,
            }

        allowed = ALLOWED_TRANSITIONS.get(user_role, {}).get(current_status, [])
        if target_status not in allowed:
            raise PermissionError(
                f"RBAC Violation: Peran '{user_role.value}' TIDAK DIIZINKAN mengubah status "
                f"dari '{current_status}' ke '{target_status.value}'!"
            )

        # 2. Cek Anti-Halusinasi Wajib untuk Agen
        if user_role == UserRole.AGENT:
            if not exact_citation or not cls.verify_exact_citation(klausul_id, exact_citation):
                return {
                    "success": False,
                    "error": "Kutipan pasal wajib disertakan dan harus cocok persis di naskah L1 (Halusinasi Terdeteksi). Penulisan ditolak."
                }

        # 3. Eksekusi Penulisan Atomik
        with cls.get_db() as conn:
            with conn.cursor() as cur:
                if existing_edge_id:
                    query = """
                        UPDATE nspk_edge_relasi
                        SET tipe_relasi = %s, subtipe_beban = %s, status_validasi = %s,
                            skor_keyakinan = %s, alasan_telaah = %s, validator_user = %s,
                            nomor_rilis_dataset = %s, updated_at = CURRENT_TIMESTAMP
                        WHERE id = %s
                        RETURNING id;
                    """
                    cur.execute(query, (
                        tipe_relasi, subtipe_beban, target_status.value,
                        skor_keyakinan, alasan_telaah, user_id, nomor_rilis, existing_edge_id
                    ))
                else:
                    query = """
                        INSERT INTO nspk_edge_relasi (
                            klausul_id, kode_lampiran_kanonik, bidang_kode, tipe_relasi,
                            subtipe_beban, status_validasi, skor_keyakinan, alasan_telaah,
                            validator_user, nomor_rilis_dataset
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id;
                    """
                    cur.execute(query, (
                        klausul_id, kode_lampiran_kanonik, bidang_kode.upper(),
                        tipe_relasi, subtipe_beban, target_status.value,
                        skor_keyakinan, alasan_telaah, user_id, nomor_rilis
                    ))
                
                edge_id = cur.fetchone()[0]
                conn.commit()

        return {
            "success": True,
            "edge_id": edge_id,
            "status_validasi": target_status.value,
            "user_role": user_role.value,
            "user_id": user_id
        }

