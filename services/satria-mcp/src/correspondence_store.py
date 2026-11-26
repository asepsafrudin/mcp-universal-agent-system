"""Store pelacakan korespondensi privat per-user (Opsi A — terisolasi penuh)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class CorrespondenceDirection(str, Enum):
    """Arah surat dalam catatan korespondensi privat."""

    MASUK = "masuk"
    KELUAR = "keluar"


class CorrespondenceStatus(str, Enum):
    """Tahapan tindak lanjut korespondensi."""

    BARU = "baru"
    DIPROSES = "diproses"
    MENUNGGU_TANDA_TANGAN = "menunggu_tanda_tangan"
    SELESAI = "selesai"


class CorrespondenceRecord(BaseModel):
    """Catatan korespondensi privat milik satu user pada satu tenant."""

    model_config = ConfigDict(extra="forbid")

    record_id: str
    tenant_id: str
    user_id: str
    nomor_surat: str = Field(..., min_length=1, max_length=100)
    perihal: str = Field(..., min_length=1, max_length=240)
    pihak_terkait: str = Field(default="-", max_length=160)
    arah: CorrespondenceDirection = CorrespondenceDirection.MASUK
    status: CorrespondenceStatus = CorrespondenceStatus.BARU
    catatan_progres: str = Field(default="", max_length=500)
    updated_at: str


class InMemoryCorrespondenceStore:
    """Repositori korespondensi terisolasi; tidak mengakses data internal PUU/Sekretariat."""

    def __init__(self) -> None:
        self._items: dict[tuple[str, str], dict[str, CorrespondenceRecord]] = {}

    def _bucket(self, tenant_id: str, user_id: str) -> dict[str, CorrespondenceRecord]:
        return self._items.setdefault((tenant_id, user_id), {})

    def create(
        self,
        tenant_id: str,
        user_id: str,
        nomor_surat: str,
        perihal: str,
        pihak_terkait: str = "-",
        arah: CorrespondenceDirection = CorrespondenceDirection.MASUK,
        catatan_progres: str = "",
    ) -> CorrespondenceRecord:
        """Simpan catatan korespondensi baru khusus di ruang privat user."""
        rec = CorrespondenceRecord(
            record_id=f"kor-{uuid.uuid4().hex[:10]}",
            tenant_id=tenant_id,
            user_id=user_id,
            nomor_surat=nomor_surat.strip(),
            perihal=perihal.strip(),
            pihak_terkait=pihak_terkait.strip() or "-",
            arah=arah,
            status=CorrespondenceStatus.BARU,
            catatan_progres=catatan_progres.strip(),
            updated_at=datetime.now(timezone.utc).isoformat(),
        )
        self._bucket(tenant_id, user_id)[rec.record_id] = rec
        return rec

    def search(
        self,
        tenant_id: str,
        user_id: str,
        query: str = "",
        status: CorrespondenceStatus | None = None,
    ) -> list[CorrespondenceRecord]:
        """Cari korespondensi hanya pada bucket milik (tenant_id, user_id) pemanggil."""
        q = query.strip().lower()
        results: list[CorrespondenceRecord] = []
        for rec in self._bucket(tenant_id, user_id).values():
            if status is not None and rec.status != status:
                continue
            if q and not (
                q in rec.nomor_surat.lower()
                or q in rec.perihal.lower()
                or q in rec.pihak_terkait.lower()
                or q in rec.catatan_progres.lower()
            ):
                continue
            results.append(rec)
        return results

    def search_all(
        self,
        tenant_id: str | None,
        query: str = "",
        status: CorrespondenceStatus | None = None,
    ) -> list[CorrespondenceRecord]:
        """Cari korespondensi lintas pengguna (khusus Administrator).

        ``tenant_id=None`` berarti audit lintas-tenant (kapabilitas admin_system).
        """
        q = query.strip().lower()
        results: list[CorrespondenceRecord] = []
        for (t_id, _), records in self._items.items():
            if tenant_id and t_id != tenant_id:
                continue
            for rec in records.values():
                if status is not None and rec.status != status:
                    continue
                if q and not (
                    q in rec.nomor_surat.lower()
                    or q in rec.perihal.lower()
                    or q in rec.pihak_terkait.lower()
                    or q in rec.catatan_progres.lower()
                ):
                    continue
                results.append(rec)
        return sorted(results, key=lambda r: r.updated_at, reverse=True)

    def update_status(
        self,
        tenant_id: str,
        user_id: str,
        record_id: str,
        status: CorrespondenceStatus,
        catatan_progres: str | None = None,
    ) -> CorrespondenceRecord | None:
        """Perbarui status korespondensi hanya jika record berada di bucket milik user."""
        bucket = self._bucket(tenant_id, user_id)
        rec = bucket.get(record_id)
        if rec is None:
            return None
        updated = rec.model_copy(
            update={
                "status": status,
                "catatan_progres": (
                    catatan_progres.strip() if catatan_progres is not None else rec.catatan_progres
                ),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        bucket[record_id] = updated
        return updated

    def update_status_any(
        self,
        record_id: str,
        status: CorrespondenceStatus,
        catatan_progres: str | None = None,
    ) -> CorrespondenceRecord | None:
        """Perbarui status korespondensi lintas ruang privat (khusus Administrator)."""
        for bucket in self._items.values():
            rec = bucket.get(record_id)
            if rec is not None:
                updated = rec.model_copy(
                    update={
                        "status": status,
                        "catatan_progres": (
                            catatan_progres.strip() if catatan_progres is not None else rec.catatan_progres
                        ),
                        "updated_at": datetime.now(timezone.utc).isoformat(),
                    }
                )
                bucket[record_id] = updated
                return updated
        return None

