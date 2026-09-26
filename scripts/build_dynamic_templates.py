#!/usr/bin/env python3
"""
build_dynamic_templates.py — Menghasilkan template docx dinamis ber-placeholder
dari master naskah dinas resmi Ditjen Bina Bangda Kemendagri.
Mempertahankan 100% Kop Surat Vektor, Margin, Font Arial 11pt, dan Spasi Permendagri 1/2023.
"""

import os
import copy
import docx
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from pathlib import Path

BASE_DIR = Path("/home/aseps/MCP/storage/templates/naskah_dinas")
ND_DIR = BASE_DIR / "nota_dinas"
SD_DIR = BASE_DIR / "surat_dinas"

def set_cell_text_preserve_format(cell, new_text):
    """Mengganti teks di sel tabel sambil mempertahankan font style dari run pertama."""
    if not cell.paragraphs:
        cell.text = new_text
        return
    p = cell.paragraphs[0]
    font_name = "Arial"
    font_size = Pt(11)
    bold = False
    if p.runs:
        font_name = p.runs[0].font.name or "Arial"
        font_size = p.runs[0].font.size or Pt(11)
        bold = p.runs[0].bold
    p.text = new_text
    if p.runs:
        p.runs[0].font.name = font_name
        p.runs[0].font.size = font_size
        p.runs[0].bold = bold

def build_template_nd_laporan():
    src = ND_DIR / "master_nd_laporan_kegiatan.docx"
    dst = ND_DIR / "template_nd_laporan_kegiatan.docx"
    doc = docx.Document(str(src))
    
    # 1. Update Table 0 (Header Table)
    tbl = doc.tables[0]
    set_cell_text_preserve_format(tbl.rows[0].cells[2], "{{ YTH }}")
    set_cell_text_preserve_format(tbl.rows[1].cells[2], "{{ DARI }}")
    set_cell_text_preserve_format(tbl.rows[2].cells[2], "{{ TEMBUSAN }}")
    set_cell_text_preserve_format(tbl.rows[3].cells[2], "{{ TANGGAL_ND }}")
    set_cell_text_preserve_format(tbl.rows[4].cells[2], "{{ NOMOR_ND }}")
    set_cell_text_preserve_format(tbl.rows[5].cells[2], "{{ SIFAT }}")
    set_cell_text_preserve_format(tbl.rows[6].cells[2], "{{ LAMPIRAN }}")
    set_cell_text_preserve_format(tbl.rows[7].cells[2], "{{ HAL }}")
    
    # Simpan template
    doc.save(str(dst))
    print(f"✅ Template berhasil dibuat: {dst.name}")

def build_template_nd_pengantar():
    src = ND_DIR / "master_nd_pengantar_ke_sesditjen.docx"
    dst = ND_DIR / "template_nd_pengantar_ke_sesditjen.docx"
    doc = docx.Document(str(src))
    
    # Update Table 0
    tbl = doc.tables[0]
    set_cell_text_preserve_format(tbl.rows[0].cells[2], "{{ YTH }}")
    set_cell_text_preserve_format(tbl.rows[1].cells[2], "{{ DARI }}")
    set_cell_text_preserve_format(tbl.rows[2].cells[2], "{{ TEMBUSAN }}")
    set_cell_text_preserve_format(tbl.rows[3].cells[2], "{{ TANGGAL_ND }}")
    set_cell_text_preserve_format(tbl.rows[4].cells[2], "{{ NOMOR_ND }}")
    set_cell_text_preserve_format(tbl.rows[5].cells[2], "{{ SIFAT }}")
    set_cell_text_preserve_format(tbl.rows[6].cells[2], "{{ LAMPIRAN }}")
    set_cell_text_preserve_format(tbl.rows[7].cells[2], "{{ HAL }}")
    
    doc.save(str(dst))
    print(f"✅ Template berhasil dibuat: {dst.name}")

def build_template_nd_sesditjen():
    src = ND_DIR / "master_nd_sesditjen_ke_dirjen.docx"
    dst = ND_DIR / "template_nd_sesditjen_ke_dirjen.docx"
    doc = docx.Document(str(src))
    
    tbl = doc.tables[0]
    set_cell_text_preserve_format(tbl.rows[0].cells[2], "{{ YTH }}")
    set_cell_text_preserve_format(tbl.rows[1].cells[2], "{{ DARI }}")
    set_cell_text_preserve_format(tbl.rows[2].cells[2], "{{ TANGGAL_ND }}")
    set_cell_text_preserve_format(tbl.rows[3].cells[2], "{{ NOMOR_ND }}")
    set_cell_text_preserve_format(tbl.rows[4].cells[2], "{{ SIFAT }}")
    set_cell_text_preserve_format(tbl.rows[5].cells[2], "{{ LAMPIRAN }}")
    set_cell_text_preserve_format(tbl.rows[6].cells[2], "{{ HAL }}")
    
    doc.save(str(dst))
    print(f"✅ Template berhasil dibuat: {dst.name}")

def build_template_surat_dinas():
    src = SD_DIR / "master_surat_dinas_eksternal.docx"
    dst = SD_DIR / "template_surat_dinas_eksternal.docx"
    doc = docx.Document(str(src))
    doc.save(str(dst))
    print(f"✅ Template berhasil dibuat: {dst.name}")

if __name__ == "__main__":
    build_template_nd_laporan()
    build_template_nd_pengantar()
    build_template_nd_sesditjen()
    build_template_surat_dinas()
    print("All dynamic templates generated successfully.")
