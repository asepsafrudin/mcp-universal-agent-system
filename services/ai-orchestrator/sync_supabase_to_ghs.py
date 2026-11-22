#!/usr/bin/env python3
"""
services/ai-orchestrator/sync_supabase_to_ghs.py
Sinkronisasi Kanonik Profil Warga & Pengurus GHS ke RBAC AI Orchestrator.

Perbaikan Arsitektur:
- Menggantikan penarikan tabel Supabase usang ('Arsip Kas 2026-2027' bertarif Rp 150.000)
  dan menghentikan penulisan ke berkas mock `storage/admin_data/ghs_info.json`.
- Membaca langsung dari database kanonik `ghs_keuangan.db` (tabel `warga`, `users`,
  `user_roles`, `roles`, `user_rumah`, `rumah_unit`) secara read-only.
- Menyinkronkan segmen `ghs`, blok rumah, dan peran GHS ke PostgreSQL `public.member_profiles`
  tanpa menimpa segmen `superadmin` atau `kantor`.
"""

import argparse
import sys
from pathlib import Path

_ORCH_DIR = str(Path(__file__).resolve().parent)
if _ORCH_DIR not in sys.path:
    sys.path.insert(0, _ORCH_DIR)

import ghs_data  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Sinkronisasi Profil GHS Kanonik ke RBAC Orchestrator")
    parser.add_argument("--dry-run", action="store_true", help="Tampilkan ringkasan tanpa menulis ke PostgreSQL")
    args = parser.parse_args()

    result = ghs_data.sync_ghs_profiles_to_rbac(dry_run=args.dry_run)
    print(result)
    return 0 if not result.startswith("❌") else 1


if __name__ == "__main__":
    sys.exit(main())
