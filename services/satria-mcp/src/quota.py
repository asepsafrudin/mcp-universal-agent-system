"""Manajemen kuota eksekusi tool berat per tier & user (siap disambungkan ke Redis :6379)."""

from __future__ import annotations

from rbac import RoleTier

# Kuota bawaan per tier agar biaya OCR/riset tidak membengkak meski model LLM murah
DEFAULT_TIER_LIMITS: dict[RoleTier, dict[str, int]] = {
    RoleTier.FREE: {
        "search_daily": 15,
        "heavy_monthly": 0,
        "ocr_pages_monthly": 0,
    },
    RoleTier.PRO: {
        "search_daily": 200,
        "heavy_monthly": 100,
        "ocr_pages_monthly": 250,
    },
    RoleTier.INSTANSI: {
        "search_daily": 2000,
        "heavy_monthly": 2000,
        "ocr_pages_monthly": 5000,
    },
}


class InMemoryQuotaManager:
    """Penghitung kuota in-memory untuk Fase 0 (akan dipindahkan ke Redis :6379 di Fase 1)."""

    def __init__(self) -> None:
        self._usage: dict[tuple[str, str, str], int] = {}

    def consume(
        self,
        tenant_id: str,
        user_id: str,
        tier: RoleTier,
        quota_unit: str | None,
        cost: int = 1,
    ) -> tuple[bool, int, int]:
        """Kurangi kuota bila mencukupi. Mengembalikan (ok, terpakai, batas)."""
        if not quota_unit or cost <= 0:
            return True, 0, -1

        limit = DEFAULT_TIER_LIMITS[tier].get(quota_unit, 0)
        key = (tenant_id, user_id, quota_unit)
        used = self._usage.get(key, 0)
        if used + cost > limit:
            return False, used, limit

        self._usage[key] = used + cost
        return True, used + cost, limit

