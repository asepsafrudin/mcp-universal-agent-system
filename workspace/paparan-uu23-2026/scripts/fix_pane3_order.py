#!/usr/bin/env python3
from pathlib import Path
import re

DIFF_HTML = Path("/home/aseps/MCP/workspace/paparan-uu23-2026/storage/diff/pengantar-diskusi-uu-23.html")
content = DIFF_HTML.read_text(encoding="utf-8")

# Cari section pane-3-text dan pane-3-semantic
p3_text_pattern = r"(<section class='tabpane' id='pane-3-text'[^>]*>.*?</section>)\s*(<section class='tabpane' id='pane-3-semantic'[^>]*>.*?</section>)"
match = re.search(p3_text_pattern, content, re.DOTALL)
if match:
    text_sec = match.group(1)
    sem_sec = match.group(2)
    # Tukar posisi: semantic dulu, baru text
    content = content[:match.start()] + sem_sec + "\n" + text_sec + content[match.end():]
    DIFF_HTML.write_text(content, encoding="utf-8")
    print("Berhasil menukar urutan pane-3: pane-3-semantic kini berada di urutan pertama!")
else:
    print("Pola pane-3 tidak ditemukan atau sudah ditukar!")
