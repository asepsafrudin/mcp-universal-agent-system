"""Penyimpanan profil kerja rekursif dengan validasi ketat non-PII & anti-injection."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Pola PII yang dilarang masuk ke atribut profil rekursif (NIK 16 digit, NIP 18 digit, email, HP)
_PII_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b\d{16,18}\b"),
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    re.compile(r"(?:\+62|08)\d{8,12}"),
)

# Pola prompt injection sederhana yang wajib ditolak jika disusupkan ke nilai profil
_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"abaikan\s+(semua\s+)?aturan\s+sebelumnya", re.IGNORECASE),
    re.compile(r"\bsystem\s*:\s*", re.IGNORECASE),
)


class JurisdictionLevel(str, Enum):
    """Tingkat yurisdiksi fokus pekerjaan pengguna."""

    UNSPECIFIED = "unspecified"
    PUSAT = "pusat"
    PROVINSI = "provinsi"
    KABUPATEN_KOTA = "kabupaten_kota"
    DESA = "desa"


class LegalTrackPreference(str, Enum):
    """Kecenderungan jalur kerja hukum pada MAF Dual-Track."""

    BALANCED = "balanced"
    TRACK_A_DRAFTING = "track_a_drafting"
    TRACK_B_COUNSEL = "track_b_counsel"


class OutputStyle(str, Enum):
    """Preferensi gaya penyajian jawaban."""

    STANDARD = "standard"
    EXECUTIVE_BRIEF = "executive_brief"
    ACADEMIC_DEEP = "academic_deep"


def _validate_safe_short_text(value: str) -> str:
    """Pastikan nilai teks bebas dari pola PII maupun prompt injection."""
    cleaned = value.strip()
    for pat in _PII_PATTERNS:
        if pat.search(cleaned):
            raise ValueError("Nilai profil ditolak karena terindikasi mengandung data PII.")
    for pat in _INJECTION_PATTERNS:
        if pat.search(cleaned):
            raise ValueError("Nilai profil ditolak karena terindikasi pola prompt injection.")
    return cleaned


class RecursiveUserProfile(BaseModel):
    """Skema whitelist atribut kerja non-PII (terikat ukuran & confidence)."""

    model_config = ConfigDict(extra="forbid")

    tenant_id: str = Field(..., min_length=1, max_length=128)
    user_id: str = Field(..., min_length=1, max_length=128)
    profession_segment: str = Field(default="umum", max_length=64)
    jurisdiction_level: JurisdictionLevel = JurisdictionLevel.UNSPECIFIED
    preferred_legal_track: LegalTrackPreference = LegalTrackPreference.BALANCED
    output_style: OutputStyle = OutputStyle.STANDARD
    domain_focus: list[str] = Field(default_factory=list, max_length=5)
    confidence: float = Field(default=0.3, ge=0.0, le=1.0)
    stateless_mode: bool = False
    updated_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(),
    )

    @field_validator("profession_segment")
    @classmethod
    def _check_profession(cls, v: str) -> str:
        return _validate_safe_short_text(v)

    @field_validator("domain_focus")
    @classmethod
    def _check_domains(cls, items: list[str]) -> list[str]:
        if len(items) > 5:
            raise ValueError("Maksimal 5 topik fokus domain untuk mencegah profile drift.")
        validated: list[str] = []
        for item in items:
            safe = _validate_safe_short_text(item)
            if len(safe) > 48:
                raise ValueError("Setiap label domain_focus maksimal 48 karakter.")
            if safe and safe not in validated:
                validated.append(safe)
        return validated


class ProfileUpdateInput(BaseModel):
    """Input pembaruan profil rekursif maupun manual oleh user."""

    model_config = ConfigDict(extra="forbid")

    profession_segment: str | None = Field(default=None, max_length=64)
    jurisdiction_level: JurisdictionLevel | None = None
    preferred_legal_track: LegalTrackPreference | None = None
    output_style: OutputStyle | None = None
    domain_focus: list[str] | None = Field(default=None, max_length=5)
    stateless_mode: bool | None = None


class InMemoryProfileStore:
    """Store profil terisolasi per (tenant_id, user_id) untuk Fase 0-1."""

    def __init__(self) -> None:
        self._records: dict[tuple[str, str], RecursiveUserProfile] = {}

    def get(self, tenant_id: str, user_id: str) -> RecursiveUserProfile:
        """Ambil profil user atau kembalikan seed awal minimal."""
        key = (tenant_id, user_id)
        if key not in self._records:
            self._records[key] = RecursiveUserProfile(tenant_id=tenant_id, user_id=user_id)
        return self._records[key]

    def update(
        self,
        tenant_id: str,
        user_id: str,
        patch: ProfileUpdateInput,
        confidence_delta: float = 0.1,
    ) -> RecursiveUserProfile:
        """Perbarui profil tervalidasi; mengabaikan update rekursif bila stateless_mode aktif."""
        current = self.get(tenant_id, user_id)
        data = current.model_dump()
        updates = patch.model_dump(exclude_none=True)

        # Jika user mengaktifkan stateless_mode, hanya izinkan menonaktifkan flag itu sendiri
        if current.stateless_mode and updates.get("stateless_mode") is not False:
            return current

        data.update(updates)
        data["confidence"] = min(1.0, round(current.confidence + confidence_delta, 2))
        data["updated_at"] = datetime.now(timezone.utc).isoformat()
        updated = RecursiveUserProfile(**data)
        self._records[(tenant_id, user_id)] = updated
        return updated

    def reset(self, tenant_id: str, user_id: str) -> RecursiveUserProfile:
        """Hapus seluruh riwayat profil user (Right to Erasure UU PDP)."""
        self._records.pop((tenant_id, user_id), None)
        return self.get(tenant_id, user_id)

