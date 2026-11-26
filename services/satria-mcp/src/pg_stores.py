"""Store persisten PostgreSQL (:5432) untuk profil rekursif dan korespondensi privat."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

import psycopg

from correspondence_store import (
    CorrespondenceDirection,
    CorrespondenceRecord,
    CorrespondenceStatus,
)
from profile_store import (
    JurisdictionLevel,
    LegalTrackPreference,
    OutputStyle,
    ProfileUpdateInput,
    RecursiveUserProfile,
)

# Skema tabel terisolasi untuk database satria_retail di PostgreSQL :5432
ENSURE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS satria_user_profiles (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    profession_segment TEXT NOT NULL DEFAULT 'umum',
    jurisdiction_level TEXT NOT NULL DEFAULT 'unspecified',
    preferred_legal_track TEXT NOT NULL DEFAULT 'balanced',
    output_style TEXT NOT NULL DEFAULT 'standard',
    domain_focus JSONB NOT NULL DEFAULT '[]'::jsonb,
    confidence DOUBLE PRECISION NOT NULL DEFAULT 0.3,
    stateless_mode BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE IF NOT EXISTS satria_private_correspondence (
    record_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    nomor_surat TEXT NOT NULL,
    perihal TEXT NOT NULL,
    pihak_terkait TEXT NOT NULL DEFAULT '-',
    arah TEXT NOT NULL DEFAULT 'masuk',
    status TEXT NOT NULL DEFAULT 'baru',
    catatan_progres TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_satria_corr_owner
    ON satria_private_correspondence (tenant_id, user_id, status);

-- S3-2: isolasi tenant ditegakkan di level database.
ALTER TABLE satria_user_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE satria_user_profiles FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS satria_profiles_tenant ON satria_user_profiles;
CREATE POLICY satria_profiles_tenant ON satria_user_profiles
    USING (
        current_setting('app.tenant_id', true) = '*'
        OR tenant_id = current_setting('app.tenant_id', true)
    )
    WITH CHECK (
        current_setting('app.tenant_id', true) = '*'
        OR tenant_id = current_setting('app.tenant_id', true)
    );

ALTER TABLE satria_private_correspondence ENABLE ROW LEVEL SECURITY;
ALTER TABLE satria_private_correspondence FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS satria_corr_tenant ON satria_private_correspondence;
CREATE POLICY satria_corr_tenant ON satria_private_correspondence
    USING (
        current_setting('app.tenant_id', true) = '*'
        OR tenant_id = current_setting('app.tenant_id', true)
    )
    WITH CHECK (
        current_setting('app.tenant_id', true) = '*'
        OR tenant_id = current_setting('app.tenant_id', true)
    );
"""


async def _set_tenant(cur, tenant_id: str | None) -> None:
    """Set GUC transaksi untuk RLS tenant (S3-2); '*' = audit lintas-tenant."""
    await cur.execute(
        "SELECT set_config('app.tenant_id', %s, true)",
        ("*" if tenant_id is None else tenant_id,),
    )


async def ensure_retail_schema(dsn: str) -> None:
    """Pastikan tabel satria_retail tersedia (idempoten, aman dijalankan berulang)."""
    async with await psycopg.AsyncConnection.connect(dsn) as conn:
        async with conn.cursor() as cur:
            await cur.execute(ENSURE_SCHEMA_SQL)
        await conn.commit()


class PostgresProfileStore:
    """Repositori profil kerja rekursif non-PII di PostgreSQL :5432."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    async def get(self, tenant_id: str, user_id: str) -> RecursiveUserProfile:
        async with await psycopg.AsyncConnection.connect(self._dsn) as conn:
            async with conn.cursor() as cur:
                await _set_tenant(cur, tenant_id)
                await cur.execute(
                    """
                    SELECT tenant_id, user_id, profession_segment, jurisdiction_level,
                           preferred_legal_track, output_style, domain_focus,
                           confidence, stateless_mode, updated_at
                    FROM satria_user_profiles
                    WHERE tenant_id = %s AND user_id = %s
                    """,
                    (tenant_id, user_id),
                )
                row = await cur.fetchone()
        if row is None:
            return RecursiveUserProfile(tenant_id=tenant_id, user_id=user_id)
        return RecursiveUserProfile(
            tenant_id=row[0],
            user_id=row[1],
            profession_segment=row[2],
            jurisdiction_level=JurisdictionLevel(row[3]),
            preferred_legal_track=LegalTrackPreference(row[4]),
            output_style=OutputStyle(row[5]),
            domain_focus=list(row[6] or []),
            confidence=float(row[7]),
            stateless_mode=bool(row[8]),
            updated_at=row[9].isoformat() if hasattr(row[9], "isoformat") else str(row[9]),
        )

    async def update(
        self,
        tenant_id: str,
        user_id: str,
        patch: ProfileUpdateInput,
        confidence_delta: float = 0.1,
    ) -> RecursiveUserProfile:
        current = await self.get(tenant_id, user_id)
        updates = patch.model_dump(exclude_none=True)
        if current.stateless_mode and updates.get("stateless_mode") is not False:
            return current

        merged = current.model_dump()
        merged.update(updates)
        merged["confidence"] = min(1.0, round(current.confidence + confidence_delta, 2))
        merged["updated_at"] = datetime.now(timezone.utc).isoformat()
        validated = RecursiveUserProfile(**merged)

        async with await psycopg.AsyncConnection.connect(self._dsn) as conn:
            async with conn.cursor() as cur:
                await _set_tenant(cur, tenant_id)
                await cur.execute(
                    """
                    INSERT INTO satria_user_profiles (
                        tenant_id, user_id, profession_segment, jurisdiction_level,
                        preferred_legal_track, output_style, domain_focus,
                        confidence, stateless_mode, updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, NOW())
                    ON CONFLICT (tenant_id, user_id) DO UPDATE SET
                        profession_segment = EXCLUDED.profession_segment,
                        jurisdiction_level = EXCLUDED.jurisdiction_level,
                        preferred_legal_track = EXCLUDED.preferred_legal_track,
                        output_style = EXCLUDED.output_style,
                        domain_focus = EXCLUDED.domain_focus,
                        confidence = EXCLUDED.confidence,
                        stateless_mode = EXCLUDED.stateless_mode,
                        updated_at = NOW()
                    """,
                    (
                        validated.tenant_id,
                        validated.user_id,
                        validated.profession_segment,
                        validated.jurisdiction_level.value,
                        validated.preferred_legal_track.value,
                        validated.output_style.value,
                        json.dumps(validated.domain_focus),
                        validated.confidence,
                        validated.stateless_mode,
                    ),
                )
            await conn.commit()
        return validated

    async def reset(self, tenant_id: str, user_id: str) -> RecursiveUserProfile:
        async with await psycopg.AsyncConnection.connect(self._dsn) as conn:
            async with conn.cursor() as cur:
                await _set_tenant(cur, tenant_id)
                await cur.execute(
                    "DELETE FROM satria_user_profiles WHERE tenant_id = %s AND user_id = %s",
                    (tenant_id, user_id),
                )
            await conn.commit()
        return RecursiveUserProfile(tenant_id=tenant_id, user_id=user_id)


class PostgresCorrespondenceStore:
    """Repositori korespondensi privat per (tenant_id, user_id) di PostgreSQL :5432."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    async def create(
        self,
        tenant_id: str,
        user_id: str,
        nomor_surat: str,
        perihal: str,
        pihak_terkait: str = "-",
        arah: CorrespondenceDirection = CorrespondenceDirection.MASUK,
        catatan_progres: str = "",
    ) -> CorrespondenceRecord:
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
        async with await psycopg.AsyncConnection.connect(self._dsn) as conn:
            async with conn.cursor() as cur:
                await _set_tenant(cur, tenant_id)
                await cur.execute(
                    """
                    INSERT INTO satria_private_correspondence (
                        record_id, tenant_id, user_id, nomor_surat, perihal,
                        pihak_terkait, arah, status, catatan_progres, updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                    """,
                    (
                        rec.record_id,
                        rec.tenant_id,
                        rec.user_id,
                        rec.nomor_surat,
                        rec.perihal,
                        rec.pihak_terkait,
                        rec.arah.value,
                        rec.status.value,
                        rec.catatan_progres,
                    ),
                )
            await conn.commit()
        return rec

    async def search(
        self,
        tenant_id: str,
        user_id: str,
        query: str = "",
        status: CorrespondenceStatus | None = None,
    ) -> list[CorrespondenceRecord]:
        sql = [
            "SELECT record_id, tenant_id, user_id, nomor_surat, perihal,",
            "       pihak_terkait, arah, status, catatan_progres, updated_at",
            "FROM satria_private_correspondence",
            "WHERE tenant_id = %s AND user_id = %s",
        ]
        params: list[object] = [tenant_id, user_id]
        if status is not None:
            sql.append("AND status = %s")
            params.append(status.value)
        q = query.strip()
        if q:
            like = f"%{q}%"
            sql.append(
                "AND (nomor_surat ILIKE %s OR perihal ILIKE %s "
                "OR pihak_terkait ILIKE %s OR catatan_progres ILIKE %s)"
            )
            params.extend([like, like, like, like])
        sql.append("ORDER BY updated_at DESC LIMIT 50")

        async with await psycopg.AsyncConnection.connect(self._dsn) as conn:
            async with conn.cursor() as cur:
                await _set_tenant(cur, tenant_id)
                await cur.execute("\n".join(sql), tuple(params))
                rows = await cur.fetchall()

        return [
            CorrespondenceRecord(
                record_id=r[0],
                tenant_id=r[1],
                user_id=r[2],
                nomor_surat=r[3],
                perihal=r[4],
                pihak_terkait=r[5],
                arah=CorrespondenceDirection(r[6]),
                status=CorrespondenceStatus(r[7]),
                catatan_progres=r[8],
                updated_at=r[9].isoformat() if hasattr(r[9], "isoformat") else str(r[9]),
            )
            for r in rows
        ]

    async def search_all(
        self,
        tenant_id: str | None,
        query: str = "",
        status: CorrespondenceStatus | None = None,
    ) -> list[CorrespondenceRecord]:
        """Cari korespondensi lintas pengguna (khusus Administrator).

        ``tenant_id=None`` berarti audit lintas-tenant (kapabilitas admin_system).
        """
        sql = [
            "SELECT record_id, tenant_id, user_id, nomor_surat, perihal,",
            "       pihak_terkait, arah, status, catatan_progres, updated_at",
            "FROM satria_private_correspondence",
            "WHERE 1 = 1",
        ]
        params: list[object] = []
        if tenant_id:
            sql.append("AND tenant_id = %s")
            params.append(tenant_id)
        if status is not None:
            sql.append("AND status = %s")
            params.append(status.value)
        q = query.strip()
        if q:
            like = f"%{q}%"
            sql.append(
                "AND (nomor_surat ILIKE %s OR perihal ILIKE %s "
                "OR pihak_terkait ILIKE %s OR catatan_progres ILIKE %s)"
            )
            params.extend([like, like, like, like])
        sql.append("ORDER BY updated_at DESC LIMIT 50")

        async with await psycopg.AsyncConnection.connect(self._dsn) as conn:
            async with conn.cursor() as cur:
                await _set_tenant(cur, tenant_id)
                await cur.execute("\n".join(sql), tuple(params))
                rows = await cur.fetchall()

        return [
            CorrespondenceRecord(
                record_id=r[0],
                tenant_id=r[1],
                user_id=r[2],
                nomor_surat=r[3],
                perihal=r[4],
                pihak_terkait=r[5],
                arah=CorrespondenceDirection(r[6]),
                status=CorrespondenceStatus(r[7]),
                catatan_progres=r[8],
                updated_at=r[9].isoformat() if hasattr(r[9], "isoformat") else str(r[9]),
            )
            for r in rows
        ]

    async def update_status(
        self,
        tenant_id: str,
        user_id: str,
        record_id: str,
        status: CorrespondenceStatus,
        catatan_progres: str | None = None,
    ) -> CorrespondenceRecord | None:
        async with await psycopg.AsyncConnection.connect(self._dsn) as conn:
            async with conn.cursor() as cur:
                await _set_tenant(cur, tenant_id)
                await cur.execute(
                    """
                    UPDATE satria_private_correspondence
                    SET status = %s,
                        catatan_progres = COALESCE(%s, catatan_progres),
                        updated_at = NOW()
                    WHERE record_id = %s AND tenant_id = %s AND user_id = %s
                    RETURNING record_id, tenant_id, user_id, nomor_surat, perihal,
                              pihak_terkait, arah, status, catatan_progres, updated_at
                    """,
                    (
                        status.value,
                        catatan_progres.strip() if catatan_progres is not None else None,
                        record_id,
                        tenant_id,
                        user_id,
                    ),
                )
                row = await cur.fetchone()
            await conn.commit()

        if row is None:
            return None
        return CorrespondenceRecord(
            record_id=row[0],
            tenant_id=row[1],
            user_id=row[2],
            nomor_surat=row[3],
            perihal=row[4],
            pihak_terkait=row[5],
            arah=CorrespondenceDirection(row[6]),
            status=CorrespondenceStatus(row[7]),
            catatan_progres=row[8],
            updated_at=row[9].isoformat() if hasattr(row[9], "isoformat") else str(row[9]),
        )

