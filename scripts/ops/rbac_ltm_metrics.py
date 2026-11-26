#!/usr/bin/env python3
"""Metrik read-only untuk gerbang RBAC & isolasi LTM (TASK-333).

Menghitung metrik M2-M4, M7, M8, M11, dan M12 tanpa mengekstrak PII:
tidak ada kolom identitas yang dibaca, hanya agregat dan status konfigurasi.

Jalankan: .venv/bin/python scripts/ops/rbac_ltm_metrics.py
Keluaran : JSON satu baris ke stdout (exit 0 walau sebagian metrik gagal).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
ENV_CORE = BASE / "config" / "env" / ".env.core"


def _load_env(path: Path) -> None:
    """Muat KEY=VALUE tanpa menimpa environment yang sudah ada."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([A-Z0-9_]+)=(.*)$", line.strip())
        if match:
            os.environ.setdefault(match.group(1), match.group(2).strip().strip('"').strip("'"))


def _pg():
    import psycopg2

    return psycopg2.connect(
        dbname=os.getenv("PG_DB", "mcp_knowledge"),
        user=os.getenv("PG_USER", "mcp_user"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        host=os.getenv("PG_HOST", "127.0.0.1"),
        port=os.getenv("PG_PORT", "5433"),
        connect_timeout=4,
    )


def _listener(port: int) -> list[str]:
    try:
        out = subprocess.run(
            ["ss", "-ltn"], capture_output=True, text=True, timeout=5, check=False
        ).stdout
    except Exception:  # noqa: BLE001
        return []
    hosts: list[str] = []
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[3].rsplit(":", 1)[-1] == str(port):
            hosts.append(parts[3].rsplit(":", 1)[0])
    return sorted(set(hosts))


def _librechat_registration() -> str | None:
    try:
        with urllib.request.urlopen("http://127.0.0.1:3080/api/config", timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return "open" if data.get("registrationEnabled") else "closed"
    except Exception:  # noqa: BLE001
        return None


def _env_file_value(path: Path, key: str) -> str | None:
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith(key + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    except OSError:
        return None
    return None


def _satria_rls() -> str | None:
    """RLS + FORCE pada tabel sensitif satria_* (:5432), dibaca dari DSN layanan."""
    dsn = os.getenv("SATRIA_MCP_PG_DSN") or _env_file_value(
        BASE / "config" / "env" / ".env.satria-mcp", "SATRIA_MCP_PG_DSN"
    )
    if not dsn:
        return None
    try:
        import psycopg

        with psycopg.connect(dsn, connect_timeout=3) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT count(*), count(*) FILTER (WHERE relforcerowsecurity) "
                    "FROM pg_class WHERE relname IN "
                    "('satria_user_profiles','satria_private_correspondence',"
                    "'satria_user_entitlements','satria_billing_orders')"
                )
                total, forced = cur.fetchone()
        return f"{forced}/{total}"
    except Exception:  # noqa: BLE001
        return None


def _wa_memory_stats() -> tuple[int, int] | None:
    """Statistik ``whatsapp_bot.memories`` via DSN khusus bot (opsional).

    TASK-334 memindahkan kepemilikan schema ``whatsapp_bot`` ke role
    ``satria_bot`` dan mencabut SELECT ``mcp_user``. Bila ``WA_MEMORY_PG_DSN``
    tersedia, metrik dibaca lewat koneksi terpisah; operasi agregat ini
    lintas-scope sehingga memakai bypass audit ``app.identity_lookup`` (wajib
    setelah RLS FORCE). Bila variabel belum diisi, pemanggil memakai jalur lama
    agar skrip tetap kompatibel selama masa transisi.

    Returns: ``(total_baris, baris_tanpa_hash)`` atau ``None`` bila tidak tersedia.
    """
    dsn = (os.getenv("WA_MEMORY_PG_DSN") or "").strip()
    if not dsn:
        return None
    try:
        import psycopg2

        with psycopg2.connect(dsn, connect_timeout=4) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT set_config('app.identity_lookup', 'on', true)")
                cur.execute(
                    "SELECT count(*), count(*) FILTER (WHERE scope_id_hash IS NULL) "
                    "FROM whatsapp_bot.memories"
                )
                total, missing = cur.fetchone()
        return int(total), int(missing)
    except Exception:  # noqa: BLE001 - metrik tidak boleh menggagalkan skrip
        return None


def main() -> int:
    _load_env(ENV_CORE)
    # TASK-334: setelah kepemilikan whatsapp_bot berpindah ke satria_bot, mcp_user
    # tidak lagi bisa membaca tabel memori bot. Env khusus konsumen baca menyediakan
    # WA_MEMORY_PG_DSN (tanpa DATABASE_URL, agar identitas DB utama tidak tertimpa).
    # Fallback lama dipertahankan untuk instalasi yang belum punya berkas baru.
    for candidate in (".env.memory-bot", ".env.whatsapp-bot"):
        path = BASE / "config" / "env" / candidate
        if path.is_file():
            _load_env(path)
            break
    result: dict[str, object] = {
        "date": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
    }
    try:
        conn = _pg()
        # FORCE RLS aktif: agregat lintas-namespace butuh bypass audit eksplisit
        # (tanpa ini semua hitungan = 0 dan laporan menyesatkan).
        with conn.cursor() as cur:
            cur.execute("SELECT set_config('app.namespace_all', 'on', false)")
        with conn.cursor() as cur:
            cur.execute("SELECT count(*), count(DISTINCT namespace) FROM public.memories")
            total, distinct = cur.fetchone()
            cur.execute(
                "SELECT count(*) FROM public.memories "
                "WHERE namespace IN ('default', 'bot:satria:memory')"
            )
            legacy = cur.fetchone()[0]
            cur.execute(
                "SELECT count(*) FROM public.memories "
                "WHERE namespace ~ '^(puu|ghs):' OR namespace LIKE 'shared\\_%'"
            )
            canonical = cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM public.memories WHERE namespace = 'shared_tech'")
            shared = cur.fetchone()[0]
            wa_stats = _wa_memory_stats()
            if wa_stats is not None:
                wa_total, unhashed = wa_stats
                result["M8_whatsapp_bot_rows"] = wa_total
            else:
                try:
                    cur.execute(
                        "SELECT count(*) FROM whatsapp_bot.memories WHERE scope_id_hash IS NULL"
                    )
                except Exception:  # noqa: BLE001 - kolom belum ada pada instalasi lama
                    conn.rollback()
                    cur.execute(
                        "SELECT count(*) FROM whatsapp_bot.memories WHERE scope_id LIKE '%@%'"
                    )
                unhashed = cur.fetchone()[0]
            cur.execute(
                "SELECT count(*) FROM pg_class c "
                "WHERE c.relnamespace = 'public'::regnamespace "
                "AND c.relname IN ('memories','member_profiles') AND c.relrowsecurity"
            )
            rls_on = cur.fetchone()[0]
            cur.execute(
                "SELECT count(*) FROM pg_class c "
                "WHERE c.relnamespace = 'public'::regnamespace "
                "AND c.relname IN ('memories','member_profiles')"
            )
            rls_expected = cur.fetchone()[0]
            # Tabel bernama sama di schema lain TIDAK tercakup policy public.*
            # (mis. whatsapp_bot.memories milik bot Node) — laporkan apa adanya.
            cur.execute(
                "SELECT n.nspname, c.relname, c.relrowsecurity, c.relforcerowsecurity "
                "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE c.relname IN ('memories','member_profiles') "
                "AND n.nspname <> 'public' ORDER BY 1,2"
            )
            outside = [
                {"schema": s, "table": t, "rls": bool(rls), "force": bool(force)}
                for s, t, rls, force in cur.fetchall()
            ]
        conn.rollback()
        conn.close()
        result.update(
            {
                "M2_distinct_namespace": distinct,
                "M3_legacy_rows": legacy,
                "M4_canonical_pct": round(100 * canonical / total, 2) if total else 0.0,
                "M4_shared_rows": shared,
                "M8_rls": f"{rls_on}/{rls_expected}",
                "M8_outside_public": outside,
                "M8_whatsapp_bot_rls": next(
                    (
                        "on" if entry["rls"] else "off"
                        for entry in outside
                        if entry["schema"] == "whatsapp_bot" and entry["table"] == "memories"
                    ),
                    "absent",
                ),
                "M11_unhashed_rows": unhashed,
            }
        )
    except Exception as exc:  # noqa: BLE001
        result["db_error"] = type(exc).__name__
    result["M7_5432_hosts"] = _listener(5432)
    result["M8_satria_rls"] = _satria_rls()
    result["M12_registration"] = _librechat_registration()
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
