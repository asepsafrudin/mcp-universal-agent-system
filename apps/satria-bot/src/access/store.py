"""Penyimpanan SQLite untuk flow registrasi, sesi, OTP, dan audit (TASK-273)."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

DDL = """
CREATE TABLE IF NOT EXISTS registration_flows (
  flow_id            TEXT PRIMARY KEY,
  phone              TEXT NOT NULL,
  status             TEXT NOT NULL
                     CHECK (status IN ('PENDING','REGISTERED','COMPLETED','EXPIRED','LOCKED')),
  handoff_hash       TEXT,
  code_hash          TEXT,
  handoff_expires_at TEXT,
  attempts           INTEGER NOT NULL DEFAULT 0,
  created_at         TEXT NOT NULL,
  updated_at         TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_flow_phone ON registration_flows(phone, status);

CREATE TABLE IF NOT EXISTS access_sessions (
  session_id  TEXT PRIMARY KEY,
  user_id     TEXT NOT NULL,
  phone       TEXT NOT NULL,
  role        TEXT NOT NULL,
  name        TEXT,
  created_at  TEXT NOT NULL,
  expires_at  TEXT NOT NULL,
  revoked_at  TEXT,
  last_seen   TEXT
);
CREATE INDEX IF NOT EXISTS idx_session_user ON access_sessions(user_id);

CREATE TABLE IF NOT EXISTS otp_codes (
  phone       TEXT PRIMARY KEY,
  code_hash   TEXT NOT NULL,
  expires_at  TEXT NOT NULL,
  attempts    INTEGER NOT NULL DEFAULT 0,
  used_at     TEXT,
  created_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS access_audit (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  at          TEXT NOT NULL,
  action      TEXT NOT NULL,
  phone_mask  TEXT,
  nip_mask    TEXT,
  result      TEXT NOT NULL,
  detail      TEXT
);
CREATE INDEX IF NOT EXISTS idx_audit_phone ON access_audit(action, phone_mask, at);
"""


class AccessStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.executescript(DDL)

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(self.path, timeout=10)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # -- registration flows -------------------------------------------------
    def create_flow(self, flow_id: str, phone: str, now: str) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO registration_flows(flow_id, phone, status, created_at, updated_at)"
                " VALUES(?,?, 'PENDING', ?, ?)",
                (flow_id, phone, now, now),
            )

    def find_pending_flow(self, phone: str) -> dict | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM registration_flows WHERE phone=? AND status='PENDING'"
                " ORDER BY created_at DESC LIMIT 1",
                (phone,),
            ).fetchone()
        return dict(row) if row else None

    def get_flow(self, flow_id: str) -> dict | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM registration_flows WHERE flow_id=?", (flow_id,)
            ).fetchone()
        return dict(row) if row else None

    def set_flow_status(self, flow_id: str, status: str, now: str) -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE registration_flows SET status=?, updated_at=? WHERE flow_id=?",
                (status, now, flow_id),
            )

    def set_handoff(
        self, flow_id: str, handoff_hash: str, code_hash: str, expires_at: str, now: str
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE registration_flows SET handoff_hash=?, code_hash=?,"
                " handoff_expires_at=?, updated_at=? WHERE flow_id=?",
                (handoff_hash, code_hash, expires_at, now, flow_id),
            )

    def increment_flow_attempts(self, flow_id: str, now: str) -> int:
        with self._conn() as conn:
            conn.execute(
                "UPDATE registration_flows SET attempts=attempts+1, updated_at=? WHERE flow_id=?",
                (now, flow_id),
            )
            row = conn.execute(
                "SELECT attempts FROM registration_flows WHERE flow_id=?", (flow_id,)
            ).fetchone()
        return int(row["attempts"]) if row else 0

    # -- sessions -----------------------------------------------------------
    def create_session(
        self,
        session_id: str,
        user_id: str,
        phone: str,
        role: str,
        name: str,
        created_at: str,
        expires_at: str,
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO access_sessions(session_id, user_id, phone, role, name,"
                " created_at, expires_at, last_seen) VALUES(?,?,?,?,?,?,?,?)",
                (session_id, user_id, phone, role, name, created_at, expires_at, created_at),
            )

    def get_session(self, session_id: str) -> dict | None:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT * FROM access_sessions WHERE session_id=?", (session_id,)
            ).fetchone()
        return dict(row) if row else None

    def touch_session(self, session_id: str, now: str) -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE access_sessions SET last_seen=? WHERE session_id=?", (now, session_id)
            )

    def revoke_session(self, session_id: str, now: str) -> None:
        with self._conn() as conn:
            conn.execute(
                "UPDATE access_sessions SET revoked_at=? WHERE session_id=?", (now, session_id)
            )

    def list_sessions(self, active_only: bool = True, limit: int = 100) -> list[dict]:
        query = "SELECT * FROM access_sessions"
        if active_only:
            query += " WHERE revoked_at IS NULL"
        query += " ORDER BY created_at DESC LIMIT ?"
        with self._conn() as conn:
            rows = conn.execute(query, (limit,)).fetchall()
        return [dict(row) for row in rows]

    def revoke_all_sessions(self, now: str) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                "UPDATE access_sessions SET revoked_at=? WHERE revoked_at IS NULL", (now,)
            )
            return cur.rowcount

    def reset_phone_flows(self, phone: str) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM registration_flows WHERE phone=? AND status IN ('LOCKED','EXPIRED')",
                (phone,),
            )
            return cur.rowcount

    def delete_flow(self, flow_id: str) -> int:
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM registration_flows WHERE flow_id=?", (flow_id,)
            )
            return cur.rowcount

    def flow_counts(self) -> dict[str, int]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) AS n FROM registration_flows GROUP BY status"
            ).fetchall()
        return {row["status"]: int(row["n"]) for row in rows}

    def counts(self) -> dict[str, int]:
        with self._conn() as conn:
            def one(query: str) -> int:
                row = conn.execute(query).fetchone()
                return int(row[0]) if row else 0

            return {
                "sessions_active": one(
                    "SELECT COUNT(*) FROM access_sessions WHERE revoked_at IS NULL"
                ),
                "sessions_total": one("SELECT COUNT(*) FROM access_sessions"),
                "otp_rows": one("SELECT COUNT(*) FROM otp_codes"),
                "audit_rows": one("SELECT COUNT(*) FROM access_audit"),
            }

    def purge_counts(
        self, flow_before: str, session_before: str, audit_before: str, now: str
    ) -> dict[str, int]:
        with self._conn() as conn:
            def one(query: str, params: tuple) -> int:
                row = conn.execute(query, params).fetchone()
                return int(row[0]) if row else 0

            return {
                "flows": one(
                    "SELECT COUNT(*) FROM registration_flows WHERE updated_at < ?",
                    (flow_before,),
                ),
                "sessions": one(
                    "SELECT COUNT(*) FROM access_sessions WHERE expires_at < ?"
                    " OR (revoked_at IS NOT NULL AND revoked_at < ?)",
                    (session_before, session_before),
                ),
                "otp": one(
                    "SELECT COUNT(*) FROM otp_codes WHERE expires_at < ?", (now,)
                ),
                "audit": one(
                    "SELECT COUNT(*) FROM access_audit WHERE at < ?", (audit_before,)
                ),
            }

    def purge_expired(
        self, flow_before: str, session_before: str, audit_before: str, now: str
    ) -> dict[str, int]:
        with self._conn() as conn:
            flows = conn.execute(
                "DELETE FROM registration_flows WHERE updated_at < ?", (flow_before,)
            ).rowcount
            sessions = conn.execute(
                "DELETE FROM access_sessions WHERE expires_at < ?"
                " OR (revoked_at IS NOT NULL AND revoked_at < ?)",
                (session_before, session_before),
            ).rowcount
            otp = conn.execute(
                "DELETE FROM otp_codes WHERE expires_at < ?", (now,)
            ).rowcount
            audit = conn.execute(
                "DELETE FROM access_audit WHERE at < ?", (audit_before,)
            ).rowcount
        return {"flows": flows, "sessions": sessions, "otp": otp, "audit": audit}

    # -- OTP ----------------------------------------------------------------
    def upsert_otp(self, phone: str, code_hash: str, expires_at: str, now: str) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO otp_codes(phone, code_hash, expires_at, attempts, used_at, created_at)"
                " VALUES(?,?,?,0,NULL,?) ON CONFLICT(phone) DO UPDATE SET"
                " code_hash=excluded.code_hash, expires_at=excluded.expires_at,"
                " attempts=0, used_at=NULL, created_at=excluded.created_at",
                (phone, code_hash, expires_at, now),
            )

    def get_otp(self, phone: str) -> dict | None:
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM otp_codes WHERE phone=?", (phone,)).fetchone()
        return dict(row) if row else None

    def increment_otp_attempts(self, phone: str) -> int:
        with self._conn() as conn:
            conn.execute(
                "UPDATE otp_codes SET attempts=attempts+1 WHERE phone=?", (phone,)
            )
            row = conn.execute(
                "SELECT attempts FROM otp_codes WHERE phone=?", (phone,)
            ).fetchone()
        return int(row["attempts"]) if row else 0

    def mark_otp_used(self, phone: str, now: str) -> None:
        with self._conn() as conn:
            conn.execute("UPDATE otp_codes SET used_at=? WHERE phone=?", (now, phone))

    def delete_otp(self, phone: str) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM otp_codes WHERE phone=?", (phone,))

    # -- audit & rate limit -------------------------------------------------
    def audit(
        self,
        at: str,
        action: str,
        phone_mask: str | None,
        nip_mask: str | None,
        result: str,
        detail: str = "",
    ) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO access_audit(at, action, phone_mask, nip_mask, result, detail)"
                " VALUES(?,?,?,?,?,?)",
                (at, action, phone_mask, nip_mask, result, detail),
            )

    def count_audit(self, action: str, phone_mask: str, since: str) -> int:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS n FROM access_audit"
                " WHERE action=? AND phone_mask=? AND at>=?",
                (action, phone_mask, since),
            ).fetchone()
        return int(row["n"]) if row else 0
