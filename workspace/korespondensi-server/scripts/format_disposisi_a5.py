#!/usr/bin/env python3
"""
Script to format Disposisi template to A5 Portrait with minimal compact margins.
"""
import docx
from docx.shared import Mm, Pt
from docx.enum.section import WD_SECTION, WD_ORIENTATION
from docx.enum.text import WD_ALIGN_PARAGRAPH

TEMPLATE_PATH = "/home/aseps/MCP/workspace/korespondensi-server/templates_doc/template_disposisi_native.docx"
A5_OUT_PATH = "/home/aseps/MCP/workspace/korespondensi-server/templates_doc/template_disposisi_a5_compact.docx"

doc = docx.Document(TEMPLATE_PATH)

for section in doc.sections:
    section.orientation = WD_ORIENTATION.PORTRAIT
    # A5 dimensions: 148mm x 210mm
    section.page_width = Mm(148)
    section.page_height = Mm(210)
    # Minimal safe margins for office printers
    section.top_margin = Mm(8)
    section.bottom_margin = Mm(8)
    section.left_margin = Mm(10)
    section.right_margin = Mm(8)

doc.save(A5_OUT_PATH)
print("Saved A5 compact template:", A5_OUT_PATH)
