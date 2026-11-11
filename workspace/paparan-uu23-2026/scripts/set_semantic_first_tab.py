#!/usr/bin/env python3
"""
Skrip untuk menata ulang urutan tab:
Menempatkan '✨ Sintesis Semantik' di posisi pertama (default aktif),
diikuti oleh 'Teks ekstraksi', 'Bukti L4', dst.
"""

import sys
import re
from pathlib import Path

def main():
    target_file = Path("/home/aseps/MCP/workspace/paparan-uu23-2026/storage/diff/pengantar-diskusi-uu-23.html")
    if not target_file.exists():
        print(f"Error: {target_file} tidak ditemukan.")
        return 1

    content = target_file.read_text(encoding="utf-8")

    # 1. Update tombol tab pada Halaman 3 (#pg3):
    # Pastikan tab-3-semantic berada di paling depan dengan aria-selected='true' dan tabindex='0'
    # Tab-3-text menjadi aria-selected='false' dan tabindex='-1'
    btn_semantic_active = "<button class='tab' id='tab-3-semantic' role='tab' data-tab='semantic' aria-controls='pane-3-semantic' aria-selected='true' tabindex='0' style='color:#0d652d;font-weight:700;'>✨ Sintesis Semantik</button>"
    btn_text_inactive = "<button class='tab' id='tab-3-text' role='tab' data-tab='text' aria-controls='pane-3-text' aria-selected='false' tabindex='-1'>Teks ekstraksi</button>"

    # Hapus button semantic yang lama jika ada
    content = re.sub(r"<button class='tab' id='tab-3-semantic'[^>]*>.*?</button>", "", content)
    
    # Gantikan tab text lama dengan pasangan baru (semantic duluan, baru text)
    old_text_btn_regex = r"<button class='tab' id='tab-3-text'[^>]*>Teks ekstraksi</button>"
    if not re.search(old_text_btn_regex, content):
        print("Error: Button tab-3-text tidak ditemukan.")
        return 1
    content = re.sub(old_text_btn_regex, btn_semantic_active + btn_text_inactive, content, count=1)

    # 2. Update status visibility tabpane:
    # Pane-3-semantic menjadi aktif (tanpa atribut hidden)
    # Pane-3-text menjadi tersembunyi (dengan atribut hidden)
    pane_text_regex = r"(<section class='tabpane' id='pane-3-text' data-pane='text' role='tabpanel' aria-labelledby='tab-3-text' tabindex='0')( >| hidden>)"
    content = re.sub(pane_text_regex, r"\1 hidden>", content, count=1)

    pane_sem_regex = r"(<section class='tabpane' id='pane-3-semantic' data-pane='semantic' role='tabpanel' aria-labelledby='tab-3-semantic' tabindex='0')( hidden|)"
    content = re.sub(pane_sem_regex, r"\1", content, count=1)

    target_file.write_text(content, encoding="utf-8")
    print("✅ Berhasil menempatkan '✨ Sintesis Semantik' di kolom pertama dan menjadikannya default view aktif pada halaman 3!")
    return 0

if __name__ == "__main__":
    sys.exit(main())
