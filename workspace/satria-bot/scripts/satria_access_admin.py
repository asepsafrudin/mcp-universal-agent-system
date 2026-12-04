#!/usr/bin/env python3
"""CLI admin akses web Satria (TASK-273 Fase 5).

Perintah:
    status
    sessions [--limit N]
    revoke <session_id>
    revoke-all
    unlock <phone>
    add-user <phone> <nip>
    purge [--apply] [--flow-days 7] [--session-days 30] [--audit-days 90]
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

MCP_ROOT = Path(__file__).resolve().parents[3]
SRC = MCP_ROOT / "workspace" / "satria-bot" / "src"
sys.path.insert(0, str(SRC))

from _bootstrap_path import ensure_paths  # noqa: E402

ensure_paths()

from scripts.load_env import load_env  # noqa: E402

load_env()

from access.config import load_settings  # noqa: E402
from access.store import AccessStore  # noqa: E402
from access.whitelist import RealWhitelist  # noqa: E402
from integrations.whatsapp.onboarding_manager import lookup_employee_by_nip  # noqa: E402
from integrations.whatsapp.whitelist_guard import normalize_phone_number  # noqa: E402

STATE_DB = Path(
    os.getenv(
        "SATRIA_ONBOARDING_DB",
        str(MCP_ROOT / "storage/admin_data/satria_onboarding/state.db"),
    )
)


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="seconds")


def _mask(phone: str) -> str:
    digits = "".join(c for c in str(phone or "") if c.isdigit() or c == "+")
    if len(digits) <= 7:
        return "***"
    return f"{digits[:4]}***{digits[-3:]}"


def _state_count(query: str, params: tuple = ()) -> int:
    if not STATE_DB.exists():
        return 0
    try:
        with sqlite3.connect(STATE_DB, timeout=10) as conn:
            row = conn.execute(query, params).fetchone()
        return int(row[0]) if row else 0
    except sqlite3.Error:
        return 0


def _state_delete(query: str, params: tuple = ()) -> int:
    if not STATE_DB.exists():
        return 0
    try:
        with sqlite3.connect(STATE_DB, timeout=10) as conn:
            return conn.execute(query, params).rowcount
    except sqlite3.Error:
        return 0


def cmd_status(store: AccessStore) -> int:
    print("flows:", store.flow_counts() or {})
    counts = store.counts()
    for key, value in counts.items():
        print(f"{key}: {value}")
    print("onboarding_states:", _state_count("SELECT COUNT(*) FROM onboarding_state"))
    print("onboarding_locked:", _state_count(
        "SELECT COUNT(*) FROM onboarding_state WHERE state='LOCKED'"
    ))
    return 0


def cmd_sessions(store: AccessStore, limit: int) -> int:
    rows = store.list_sessions(active_only=True, limit=limit)
    if not rows:
        print("tidak ada sesi aktif")
        return 0
    for row in rows:
        print(
            f"{row['session_id']}  {_mask(row.get('phone')):16}  "
            f"{row.get('user_id'):24}  {row.get('role'):18}  "
            f"exp={row.get('expires_at')}"
        )
    return 0


def cmd_revoke(store: AccessStore, session_id: str) -> int:
    store.revoke_session(session_id, _iso(_now()))
    print(f"sesi {session_id} dicabut")
    return 0


def cmd_revoke_all(store: AccessStore) -> int:
    count = store.revoke_all_sessions(_iso(_now()))
    print(f"{count} sesi aktif dicabut")
    return 0


def cmd_unlock(store: AccessStore, phone: str) -> int:
    phone_n = normalize_phone_number(phone)
    states = _state_delete("DELETE FROM onboarding_state WHERE phone=?", (phone_n,))
    flows = store.reset_phone_flows(phone_n)
    print(f"unlock {_mask(phone_n)}: state dihapus={states}, flow LOCKED/EXPIRED dihapus={flows}")
    return 0


def cmd_delete_flow(store: AccessStore, flow_id: str) -> int:
    deleted = store.delete_flow(flow_id)
    print(f"flow {flow_id}: dihapus={deleted}")
    return 0


def cmd_add_user(store: AccessStore, phone: str, nip: str) -> int:
    employee = lookup_employee_by_nip(nip)
    if not employee:
        print("NIP tidak ditemukan di data kepegawaian", file=sys.stderr)
        return 1
    phone_n = normalize_phone_number(phone)
    if not phone_n:
        print("nomor tidak valid", file=sys.stderr)
        return 1
    try:
        user = RealWhitelist().save_web_user(phone_n, employee["nip"], employee["nama"])
    except Exception as exc:
        print(f"gagal menyimpan whitelist: {exc}", file=sys.stderr)
        return 1
    print(
        f"ditambahkan: {user.get('user_id')} | {employee['nama']} | "
        f"role {user.get('role')} | {_mask(phone_n)}"
    )
    return 0


def cmd_purge(
    store: AccessStore, apply: bool, flow_days: int, session_days: int, audit_days: int
) -> int:
    now = _now()
    flow_before = _iso(now - timedelta(days=flow_days))
    session_before = _iso(now - timedelta(days=session_days))
    audit_before = _iso(now - timedelta(days=audit_days))
    now_iso = _iso(now)
    preview = store.purge_counts(flow_before, session_before, audit_before, now_iso)
    print("kandidat purge:", preview)
    if not apply:
        print("dry-run; gunakan --apply untuk menghapus")
        return 0
    deleted = store.purge_expired(flow_before, session_before, audit_before, now_iso)
    states = _state_delete(
        "DELETE FROM onboarding_state WHERE expires_at < ?", (now_iso,)
    )
    print("dihapus:", {**deleted, "onboarding_states": states})
    return 0


def main() -> int:
    settings = load_settings()
    store = AccessStore(settings.db_path)

    ap = argparse.ArgumentParser(description="Admin akses web UU 23 (TASK-273)")
    sub = ap.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    p_sessions = sub.add_parser("sessions")
    p_sessions.add_argument("--limit", type=int, default=100)
    p_revoke = sub.add_parser("revoke")
    p_revoke.add_argument("session_id")
    sub.add_parser("revoke-all")
    p_unlock = sub.add_parser("unlock")
    p_unlock.add_argument("phone")
    p_delete_flow = sub.add_parser("delete-flow")
    p_delete_flow.add_argument("flow_id")
    p_add = sub.add_parser("add-user")
    p_add.add_argument("phone")
    p_add.add_argument("nip")
    p_purge = sub.add_parser("purge")
    p_purge.add_argument("--apply", action="store_true")
    p_purge.add_argument("--flow-days", type=int, default=7)
    p_purge.add_argument("--session-days", type=int, default=30)
    p_purge.add_argument("--audit-days", type=int, default=90)

    args = ap.parse_args()
    if args.command == "status":
        return cmd_status(store)
    if args.command == "sessions":
        return cmd_sessions(store, args.limit)
    if args.command == "revoke":
        return cmd_revoke(store, args.session_id)
    if args.command == "revoke-all":
        return cmd_revoke_all(store)
    if args.command == "unlock":
        return cmd_unlock(store, args.phone)
    if args.command == "delete-flow":
        return cmd_delete_flow(store, args.flow_id)
    if args.command == "add-user":
        return cmd_add_user(store, args.phone, args.nip)
    if args.command == "purge":
        return cmd_purge(
            store, args.apply, args.flow_days, args.session_days, args.audit_days
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
