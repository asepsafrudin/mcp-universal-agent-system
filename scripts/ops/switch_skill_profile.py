#!/usr/bin/env python3
"""Utilitas pengalih profil domain skill Antigravity (.agents/skills.json).

Memungkinkan pemilihan profil domain spesifik (core, legal, ops, automation, dev, full)
untuk meminimalkan konsumsi context window turn pertama.

Pemakaian:
    python3 scripts/ops/switch_skill_profile.py --list
    python3 scripts/ops/switch_skill_profile.py --status
    python3 scripts/ops/switch_skill_profile.py --set <profile_name>
    python3 scripts/ops/switch_skill_profile.py --set <profile_name> --dry-run
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
PROFILES_DIR = BASE_DIR / "config" / "profiles" / "skills"
TARGET_SKILLS_JSON = BASE_DIR / ".agents" / "skills.json"
SKILLS_DIR = BASE_DIR / ".agents" / "skills"

# Estimasi konsumsi rata-rata token per skill pada prompt catalog
# Berdasarkan audit kalibrasi Gemini: ~310 karakter / 2.83 chars per token = ~110 tokens/skill
# Ditambah header overhead ~200 tokens
TOKENS_PER_SKILL = 110
HEADER_OVERHEAD_TOKENS = 200


def get_all_workspace_skills() -> list[str]:
    """Mengambil seluruh direktori skill di .agents/skills/."""
    if not SKILLS_DIR.exists():
        return []
    return sorted([
        d.name for d in SKILLS_DIR.iterdir()
        if d.is_dir() and (d / "SKILL.md").exists()
    ])


def load_profiles() -> dict[str, dict]:
    """Memuat seluruh preset profil dari config/profiles/skills/*.json."""
    profiles: dict[str, dict] = {}
    if not PROFILES_DIR.exists():
        return profiles

    for file_path in sorted(PROFILES_DIR.glob("*.json")):
        name = file_path.stem
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                profiles[name] = data
        except Exception as e:
            print(f"[WARN] Gagal membaca profil {file_path}: {e}", file=sys.stderr)
    return profiles


def get_active_profile_info(profiles: dict[str, dict]) -> tuple[str, list[str], list[str]]:
    """Mendeteksi profil aktif di .agents/skills.json."""
    if not TARGET_SKILLS_JSON.exists():
        return "none", [], []

    try:
        with open(TARGET_SKILLS_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"[ERR] Gagal membaca {TARGET_SKILLS_JSON}: {e}", file=sys.stderr)
        return "invalid", [], []

    current_excludes = set(data.get("exclude", []))
    all_skills = set(get_all_workspace_skills())
    active_skills = sorted(list(all_skills - current_excludes))
    excluded_skills = sorted(list(current_excludes))

    # Cocokkan dengan preset
    matched_name = "custom"
    for name, pdata in profiles.items():
        if set(pdata.get("exclude", [])) == current_excludes:
            matched_name = name
            break

    return matched_name, active_skills, excluded_skills


def estimate_tokens(active_count: int) -> int:
    """Estimasi jumlah token untuk sejumlah skill aktif."""
    return HEADER_OVERHEAD_TOKENS + (active_count * TOKENS_PER_SKILL)


def cmd_list(profiles: dict[str, dict]) -> int:
    """Menampilkan tabel profil yang tersedia."""
    active_name, _, _ = get_active_profile_info(profiles)
    full_active_count = len(profiles.get("full", {}).get("active_skills", [])) or 28
    full_tokens = estimate_tokens(full_active_count)

    print("\n=== DAFTAR PROFIL SKILL ANTIGRAVITY ===")
    print(f"{'Profil':<12} | {'Status':<8} | {'Skill Aktif':<12} | {'Est. Tokens':<12} | {'Penghematan':<14} | Deskripsi")
    print("-" * 115)

    for name, data in profiles.items():
        is_active = "[AKTIF]" if name == active_name else ""
        active_cnt = len(data.get("active_skills", []))
        tokens = estimate_tokens(active_cnt)
        diff = full_tokens - tokens
        pct = (diff / full_tokens) * 100 if full_tokens > 0 else 0
        savings = f"-{diff} ({pct:.0f}%)" if diff > 0 else "Baseline"
        desc = data.get("description", "")
        print(f"{name:<12} | {is_active:<8} | {active_cnt:<12} | ~{tokens:<11} | {savings:<14} | {desc}")
    print("-" * 115)
    print("Gunakan: python3 scripts/ops/switch_skill_profile.py --set <nama_profil>\n")
    return 0


def cmd_status(profiles: dict[str, dict]) -> int:
    """Menampilkan status mendalam konfigurasi .agents/skills.json saat ini."""
    active_name, active_skills, excluded_skills = get_active_profile_info(profiles)
    full_tokens = estimate_tokens(28)
    curr_tokens = estimate_tokens(len(active_skills))
    saved_tokens = max(0, full_tokens - curr_tokens)
    saved_pct = (saved_tokens / full_tokens) * 100 if full_tokens > 0 else 0

    print("\n=== STATUS PROFIL SKILL AKTIF ===")
    print(f"Target Berkas       : {TARGET_SKILLS_JSON}")
    print(f"Profil Terdeteksi   : {active_name.upper()}")
    if active_name in profiles:
        print(f"Deskripsi Profil    : {profiles[active_name].get('description')}")
    print(f"Jumlah Skill Aktif  : {len(active_skills)} skill")
    print(f"Jumlah Di-exclude   : {len(excluded_skills)} skill")
    print(f"Estimasi Footprint  : ~{curr_tokens:,} tokens (Penghematan: ~{saved_tokens:,} tokens / {saved_pct:.1f}% vs baseline)")
    print("\nSkill Aktif:")
    for s in active_skills:
        print(f"  [+] {s}")

    print("\nSkill Di-exclude (Teratas 10):")
    for s in excluded_skills[:10]:
        print(f"  [-] {s}")
    if len(excluded_skills) > 10:
        print(f"  ... dan {len(excluded_skills) - 10} skill lainnya.")
    print()
    return 0


def cmd_set(profile_name: str, profiles: dict[str, dict], dry_run: bool = False) -> int:
    """Mengaktifkan profil domain tertentu."""
    if profile_name not in profiles:
        print(f"[ERR] Profil '{profile_name}' tidak ditemukan di {PROFILES_DIR}!", file=sys.stderr)
        print(f"Profil yang tersedia: {', '.join(profiles.keys())}", file=sys.stderr)
        return 1

    target_profile = profiles[profile_name]
    new_exclude = target_profile.get("exclude", [])
    active_skills = target_profile.get("active_skills", [])

    current_name, curr_active, _ = get_active_profile_info(profiles)
    old_tokens = estimate_tokens(len(curr_active))
    new_tokens = estimate_tokens(len(active_skills))

    print("\n[INFO] Mengalihkan profil skill:")
    print(f"  Profil Sebelum : {current_name} ({len(curr_active)} skill aktif, ~{old_tokens} tokens)")
    print(f"  Profil Baru    : {profile_name} ({len(active_skills)} skill aktif, ~{new_tokens} tokens)")

    diff_tokens = old_tokens - new_tokens
    if diff_tokens > 0:
        print(f"  Dampak         : Hemat ~{diff_tokens} tokens pada turn pertama!")
    elif diff_tokens < 0:
        print(f"  Dampak         : Tambah ~{abs(diff_tokens)} tokens untuk cakupan lebih luas.")
    else:
        print("  Dampak         : Ukuran context window tidak berubah.")

    if dry_run:
        print("\n[DRY-RUN] Tidak ada perubahan berkas yang ditulis.")
        return 0

    # Tulis atomik ke .agents/skills.json
    payload = {
        "exclude": new_exclude
    }
    tmp_file = TARGET_SKILLS_JSON.with_suffix(".tmp")
    try:
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
            f.write("\n")
        tmp_file.replace(TARGET_SKILLS_JSON)
        print(f"\n[SUKSES] Konfigurasi profil '{profile_name}' berhasil diaplikasikan ke {TARGET_SKILLS_JSON}.")
        print("Sesi Antigravity berikutnya akan langsung memuat profil ini.")
    except Exception as e:
        print(f"[ERR] Gagal menulis ke {TARGET_SKILLS_JSON}: {e}", file=sys.stderr)
        if tmp_file.exists():
            tmp_file.unlink()
        return 1

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="Tampilkan daftar semua profil yang tersedia")
    parser.add_argument("--status", action="store_true", help="Tampilkan status profil yang sedang aktif saat ini")
    parser.add_argument("--set", type=str, metavar="PROFIL", help="Aktifkan profil tertentu (core, legal, ops, automation, dev, full)")
    parser.add_argument("--dry-run", action="store_true", help="Simulasikan perpindahan tanpa mengubah berkas")

    args = parser.parse_args()
    profiles = load_profiles()

    if not profiles:
        print(f"[ERR] Tidak ada profil yang ditemukan di {PROFILES_DIR}", file=sys.stderr)
        return 1

    if args.list:
        return cmd_list(profiles)
    if args.status:
        return cmd_status(profiles)
    if args.set:
        return cmd_set(args.set, profiles, dry_run=args.dry_run)

    # Default jika tanpa argumen
    cmd_status(profiles)
    print("Tip: Jalankan dengan --list untuk melihat opsi lain atau --set <profil> untuk mengganti.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
