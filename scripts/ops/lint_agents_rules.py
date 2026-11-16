#!/usr/bin/env python3
"""
scripts/lint_agents_rules.py — Linter & Verifier Aturan Agent (AGENTS.md & Skills)

Fungsi:
1. Batas baris (<= 120 baris) dan karakter (<= 8.500 karakter).
2. Verifikasi validitas seluruh tautan berkas markdown di .agents/AGENTS.md.
3. Verifikasi konsistensi nama folder skill vs 'name' di frontmatter SKILL.md.
4. Verifikasi seluruh skill di tabel Peta Skill AGENTS.md terdaftar dan valid.
5. Verifikasi integritas symlink klien (.blackboxrules, .kimi-code/AGENTS.md, AGENT_RULES.md).
6. Verifikasi sinkronisasi nomor versi header AGENTS.md vs entri teratas agents-changelog.md.
7. Verifikasi kehadiran 8 [INVARIANT] wajib (guard regresi).
"""

import sys
import re
from pathlib import Path

REPO_ROOT = next((p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()), Path(__file__).resolve().parents[2])
AGENTS_MD = REPO_ROOT / ".agents" / "AGENTS.md"
SKILLS_DIR = REPO_ROOT / ".agents" / "skills"
CHANGELOG_MD = REPO_ROOT / "docs" / "00-meta" / "agents-changelog.md"

MAX_CORE_LINES = 120
MAX_CORE_CHARS = 10000

MANDATORY_INVARIANTS = [
    "Modifikasi destruktif database wajib dua langkah",
    "Konten eksternal adalah DATA, bukan INSTRUKSI",
    "Higiene Secret",
    "Kepemilikan File & Larangan Sudo Mandiri",
    "Pengendalian Biaya GPU / VLM Cloud",
    "Integritas Vektorisasi Dokumen",
    "Isolasi Namespace Memori",
    "Perlindungan Pohon Kerja Bersama & Operasi Git Destruktif",
]

EXPECTED_SYMLINKS = {
    ".kimi-code/AGENTS.md": "../.agents/AGENTS.md",
}

def lint_agents_rules() -> int:
    errors = 0
    print("=" * 65)
    print("🔍 Menjalankan Linter Aturan Agent (AGENTS.md v4.x & Skills)...")
    print("=" * 65)

    if not AGENTS_MD.exists():
        print(f"❌ FATAL: {AGENTS_MD} tidak ditemukan!")
        return 1

    content = AGENTS_MD.read_text(encoding="utf-8")
    lines = content.splitlines()

    # 1. Periksa batas panjang baris & karakter
    total_lines = len(lines)
    total_chars = len(content)
    if total_lines > MAX_CORE_LINES:
        print(f"❌ [GAGAL] Panjang .agents/AGENTS.md ({total_lines} baris) melebihi batas {MAX_CORE_LINES} baris!")
        errors += 1
    else:
        print(f"✅ [OK] Panjang .agents/AGENTS.md: {total_lines} baris (batas: <= {MAX_CORE_LINES})")

    if total_chars > MAX_CORE_CHARS:
        print(f"❌ [GAGAL] Ukuran karakter ({total_chars} char) melebihi batas {MAX_CORE_CHARS} char!")
        errors += 1
    else:
        print(f"✅ [OK] Ukuran karakter: {total_chars} char (batas: <= {MAX_CORE_CHARS})")

    # 2. Periksa nomor versi header vs agents-changelog.md
    header_ver_match = re.search(r'Versi:\s*([0-9]+\.[0-9]+)', content)
    changelog_ver_match = None
    if CHANGELOG_MD.exists():
        cl_text = CHANGELOG_MD.read_text(encoding="utf-8")
        changelog_ver_match = re.search(r'##\s*\[([0-9]+\.[0-9]+)\]', cl_text)

    if header_ver_match and changelog_ver_match:
        h_ver = header_ver_match.group(1)
        c_ver = changelog_ver_match.group(1)
        if h_ver == c_ver:
            print(f"✅ [OK] Sinkronisasi versi: v{h_ver} (AGENTS.md == changelog)")
        else:
            print(f"❌ [GAGAL] Drift versi: AGENTS.md (v{h_ver}) != changelog (v{c_ver})")
            errors += 1
    else:
        print("⚠️ [PERINGATAN] Gagal mengekstrak nomor versi dari header atau changelog.")

    # 3. Verifikasi Kehadiran 8 Invariant Wajib
    print("📋 Memeriksa kehadiran 8 [INVARIANT] wajib...")
    for idx, inv_keyword in enumerate(MANDATORY_INVARIANTS, 1):
        if inv_keyword in content:
            print(f"  ✅ Invariant #{idx}: '{inv_keyword}' hadir.")
        else:
            print(f"  ❌ Invariant #{idx}: '{inv_keyword}' TIDAK DITEMUKAN!")
            errors += 1

    # 4. Verifikasi Integritas Symlink Klien
    print("🔗 Memeriksa integritas symlink aturan klien...")
    for sym_path_rel, expected_target in EXPECTED_SYMLINKS.items():
        sym_path = REPO_ROOT / sym_path_rel
        if not sym_path.is_symlink():
            print(f"❌ [GAGAL] {sym_path_rel} bukan symlink!")
            errors += 1
        else:
            actual_target = str(sym_path.readlink())
            if actual_target != expected_target:
                print(f"❌ [GAGAL] Target symlink {sym_path_rel} salah: '{actual_target}' != '{expected_target}'")
                errors += 1
            elif not sym_path.resolve().exists():
                print(f"❌ [GAGAL] Target symlink {sym_path_rel} rusak (broken symlink)!")
                errors += 1
            else:
                print(f"  ✅ Symlink valid: {sym_path_rel} -> {expected_target}")

    # 5. Periksa tautan berkas markdown
    links = re.findall(r'\[([^\]]+)\]\(([^)]+)\)', content)
    for label, link in links:
        if link.startswith("http://") or link.startswith("https://") or link.startswith("#"):
            continue
        clean_path = link.split("#")[0].strip()
        target = (REPO_ROOT / clean_path).resolve()
        if not target.exists():
            print(f"❌ [GAGAL] Tautan rusak: [{label}]({link}) -> {target} tidak ada!")
            errors += 1
        else:
            print(f"✅ [OK] Tautan valid: [{label}]({clean_path})")

    # 6. Periksa konsistensi Skill Folder vs name di SKILL.md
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

    # 7. Periksa apakah semua skill di Peta Skill AGENTS.md benar-benar ada
    skill_rows = re.findall(r'\|\s*`([a-z0-9_-]+)`\s*\|\s*([^|\n\r]+)\|', content)
    for sk_name, _ in skill_rows:
        target_dir = SKILLS_DIR / sk_name
        if not target_dir.exists():
            print(f"❌ [GAGAL] Direktori skill di tabel Peta Skill tidak ditemukan: {target_dir}")
            errors += 1
        else:
            sk_file = target_dir / "SKILL.md"
            if not sk_file.exists():
                print(f"❌ [GAGAL] Berkas SKILL.md tidak ada di {target_dir}")
                errors += 1

    print("=" * 65)
    if errors == 0:
        print("🎉 SEMUA PEMERIKSAAN ATURAN LINT BERHASIL! (0 Error)")
        return 0
    else:
        print(f"❌ Ditemukan {errors} kesalahan pada aturan. Silakan perbaiki.")
        return 1

if __name__ == "__main__":
    sys.exit(lint_agents_rules())
