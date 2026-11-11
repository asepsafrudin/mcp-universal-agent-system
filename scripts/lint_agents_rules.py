#!/usr/bin/env python3
"""
scripts/lint_agents_rules.py — Linter & Verifier Aturan Agent (AGENTS.md & Skills)

Fungsi:
1. Memeriksa panjang baris .agents/AGENTS.md (harus tetap ringkas <= 120 baris).
2. Memverifikasi seluruh tautan berkas di dalam .agents/AGENTS.md benar-benar ada di disk.
3. Memverifikasi konsistensi nama folder skill vs 'name' di frontmatter SKILL.md.
4. Memverifikasi seluruh skill di tabel Peta Skill AGENTS.md terdaftar dan valid.
"""

import sys
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
AGENTS_MD = REPO_ROOT / ".agents" / "AGENTS.md"
SKILLS_DIR = REPO_ROOT / ".agents" / "skills"

MAX_CORE_LINES = 120

def lint_agents_rules() -> int:
    errors = 0
    print("=" * 60)
    print("🔍 Menjalankan Linter Aturan Agent (AGENTS.md v4.x)...")
    print("=" * 60)

    if not AGENTS_MD.exists():
        print(f"❌ FATAL: {AGENTS_MD} tidak ditemukan!")
        return 1

    content = AGENTS_MD.read_text(encoding="utf-8")
    lines = content.splitlines()

    # 1. Periksa batas panjang baris
    total_lines = len(lines)
    if total_lines > MAX_CORE_LINES:
        print(f"❌ [GAGAL] Panjang .agents/AGENTS.md ({total_lines} baris) melebihi batas {MAX_CORE_LINES} baris!")
        errors += 1
    else:
        print(f"✅ [OK] Panjang .agents/AGENTS.md: {total_lines} baris (batas: <= {MAX_CORE_LINES})")

    # 2. Periksa tautan berkas markdown
    # Match markdown links: [label](path)
    links = re.findall(r'\[([^\]]+)\]\(([^)]+)\)', content)
    for label, link in links:
        if link.startswith("http://") or link.startswith("https://") or link.startswith("#"):
            continue
        # Bersihkan anchors atau path
        clean_path = link.split("#")[0].strip()
        target = (REPO_ROOT / clean_path).resolve()
        if not target.exists():
            print(f"❌ [GAGAL] Tautan rusak: [{label}]({link}) -> {target} tidak ada!")
            errors += 1
        else:
            print(f"✅ [OK] Tautan valid: [{label}]({clean_path})")

    # 3. Periksa konsistensi Skill Folder vs name di SKILL.md
    if SKILLS_DIR.exists():
        for skill_folder in sorted(SKILLS_DIR.iterdir()):
            if not skill_folder.is_dir():
                continue
            skill_md = skill_folder / "SKILL.md"
            if not skill_md.exists():
                print(f"⚠️ [PERINGATAN] Folder skill {skill_folder.name} tidak memiliki SKILL.md")
                continue
            sk_text = skill_md.read_text(encoding="utf-8")
            name_match = re.search(r'^name:\s*([^\s\n\r]+)', sk_text, re.MULTILINE)
            if not name_match:
                print(f"❌ [GAGAL] {skill_md} tidak memiliki field 'name:' di frontmatter!")
                errors += 1
            else:
                sk_name = name_match.group(1).strip()
                if sk_name != skill_folder.name:
                    print(f"❌ [GAGAL] Ketidakcocokan nama skill: folder '{skill_folder.name}' != frontmatter '{sk_name}'")
                    errors += 1
        print("✅ [OK] Verifikasi konsistensi nama folder skill selesai.")

    # 4. Periksa apakah semua skill di Peta Skill AGENTS.md benar-benar ada
    # Match table rows: | `skill-name` | `.agents/skills/...` | ... |
    skill_rows = re.findall(r'\|\s*`([a-z0-9_-]+)`\s*\|\s*`([^`]+)`\s*\|', content)
    for sk_name, sk_dir in skill_rows:
        target_dir = REPO_ROOT / sk_dir
        if not target_dir.exists():
            print(f"❌ [GAGAL] Direktori skill di tabel Peta Skill tidak ditemukan: {target_dir}")
            errors += 1
        else:
            sk_file = target_dir / "SKILL.md"
            if not sk_file.exists():
                print(f"❌ [GAGAL] Berkas SKILL.md tidak ada di {target_dir}")
                errors += 1

    print("=" * 60)
    if errors == 0:
        print("🎉 SEMUA PEMERIKSAAN ATURAN LINT BERHASIL! (0 Error)")
        return 0
    else:
        print(f"❌ Ditemukan {errors} kesalahan pada aturan. Silakan perbaiki.")
        return 1

if __name__ == "__main__":
    sys.exit(lint_agents_rules())
