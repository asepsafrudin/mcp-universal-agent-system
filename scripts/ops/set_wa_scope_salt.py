#!/usr/bin/env python3
"""Isi/rotasi salt HMAC untuk privasi scope_id WhatsApp (TASK-333 S2-6).

Membaca ``WA_SCOPE_SALT`` dari environment/berkas env resmi. Tidak pernah
mencetak nilai salt. Tanpa ``--rotate`` skrip hanya mengisi bila belum ada,
sehingga hash lama tetap valid.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE))


def _connect():
    import psycopg2

    # TASK-334: setelah kepemilikan schema whatsapp_bot berpindah ke role
    # `satria_bot`, `mcp_user` tidak lagi punya SELECT/UPDATE di tabel memori.
    # Skrip operasional ini memakai DSN khusus bila tersedia, dan tetap
    # kompatibel dengan kredensial lama selama migrasi belum dijalankan.
    dsn = (os.getenv("WA_MEMORY_PG_DSN") or "").strip()
    if dsn:
        return psycopg2.connect(dsn, connect_timeout=5)

    return psycopg2.connect(
        dbname=os.getenv("PG_DB", "mcp_knowledge"),
        user=os.getenv("PG_USER", "mcp_user"),
        password=os.getenv("POSTGRES_PASSWORD", ""),
        host=os.getenv("PG_HOST", "127.0.0.1"),
        port=os.getenv("PG_PORT", "5433"),
        connect_timeout=5,
    )


def main() -> int:
    from scripts.load_env import load_env

    load_env(verbose=False)

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rotate", action="store_true", help="Ganti salt & hitung ulang hash")
    args = parser.parse_args()

    salt = os.getenv("WA_SCOPE_SALT", "").strip()
    if len(salt) < 32:
        print("[ABORT] WA_SCOPE_SALT tidak diset atau kurang dari 32 karakter.", file=sys.stderr)
        return 2

    conn = _connect()
    try:
        with conn, conn.cursor() as cur:
            # Rotasi salt menyentuh seluruh baris (lintas-scope). Setelah RLS
            # FORCE aktif pada whatsapp_bot.memories, bypass audit eksplisit ini
            # menjadi wajib — tanpa itu operasi hanya melihat 0 baris.
            cur.execute("SELECT set_config('app.identity_lookup', 'on', true)")
            cur.execute("SELECT salt FROM whatsapp_bot.scope_salt WHERE id = 1")
            row = cur.fetchone()
            if row and not args.rotate:
                print("salt sudah ada; tidak diubah (gunakan --rotate untuk mengganti)")
                return 0
            if row:
                cur.execute(
                    "UPDATE whatsapp_bot.scope_salt SET salt = %s, rotated_at = NOW() WHERE id = 1",
                    (salt,),
                )
                cur.execute(
                    "UPDATE whatsapp_bot.memories SET scope_id_hash = NULL, scope_id_masked = NULL"
                )
            else:
                cur.execute(
                    "INSERT INTO whatsapp_bot.scope_salt (id, salt) VALUES (1, %s)", (salt,)
                )
            # Backfill dengan fungsi yang sama seperti trigger
            cur.execute(
                """
                UPDATE whatsapp_bot.memories m
                SET scope_id_hash = encode(hmac(m.scope_id, s.salt, 'sha256'), 'hex'),
                    scope_id_masked =
                        left(m.scope_id, 4) || '****'
                        || right(split_part(m.scope_id, '@', 1), 2)
                        || CASE WHEN position('@' IN m.scope_id) > 0
                                THEN '@' || split_part(m.scope_id, '@', 2)
                                ELSE '' END
                FROM whatsapp_bot.scope_salt s
                WHERE s.id = 1 AND m.scope_id_hash IS NULL
                """
            )
            cur.execute(
                "SELECT COUNT(*), COUNT(*) FILTER (WHERE scope_id_hash IS NULL) "
                "FROM whatsapp_bot.memories"
            )
            total, missing = cur.fetchone()
        print(f"ok: total={total} tanpa_hash={missing} mode={'rotate' if args.rotate else 'init'}")
        return 0 if missing == 0 else 1
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
