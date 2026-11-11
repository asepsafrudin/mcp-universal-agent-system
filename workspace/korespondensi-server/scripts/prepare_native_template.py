#!/usr/bin/env python3
import os
import docx

SRC_PATH = "/home/aseps/MCP/workspace/korespondensi-server/Disposisi master.docx"
DST_PATH = "/home/aseps/MCP/workspace/korespondensi-server/templates_doc/template_disposisi_native.docx"

print(f"Loading {SRC_PATH}...")
doc = docx.Document(SRC_PATH)

REPLACEMENTS = {
    "<<Surat Dari>>": "{{ surat_dari }}",
    "<<Nomor Surat>>": "{{ nomor_surat }}",
    "<<Tgl Surat>>": "{{ tanggal_surat }}",
    "<<Tgl Diterima PUU>>": "{{ tgl_diterima }}",
    "<<No Agenda Ses>>": "{{ no_agenda_ses }}",
    "<<Agenda PUU>>": "{{ agenda_puu }}",
    "<<Perihal>>": "{{ perihal }}",
}

def replace_in_paragraph(p):
    for k, v in REPLACEMENTS.items():
        if k in p.text:
            # Simple text replace across runs if full match in text
            # To preserve styling as much as possible:
            for r in p.runs:
                if k in r.text:
                    r.text = r.text.replace(k, v)
            if k in p.text: # If split across runs
                p.text = p.text.replace(k, v)

for p in doc.paragraphs:
    replace_in_paragraph(p)

for table in doc.tables:
    for row in table.rows:
        for cell in row.cells:
            for p in cell.paragraphs:
                replace_in_paragraph(p)

os.makedirs(os.path.dirname(DST_PATH), exist_ok=True)
doc.save(DST_PATH)
print(f"Saved native docxtpl template to {DST_PATH}")

# Verify with docxtpl
from docxtpl import DocxTemplate
tpl = DocxTemplate(DST_PATH)
context = {
    "surat_dari": "Kementerian Sekretariat Negara",
    "nomor_surat": "B-1234/Setneg/08/2026",
    "tanggal_surat": "20 Agustus 2026",
    "tgl_diterima": "27 Agustus 2026",
    "no_agenda_ses": "1349/L",
    "agenda_puu": "001-L",
    "perihal": "Undangan Rapat Koordinasi Penyusunan RPP tentang Tata Kelola Pemerintahan Daerah"
}
tpl.render(context)
test_out = "/tmp/test_disposisi_render.docx"
tpl.save(test_out)
print(f"Test render successful: {test_out}")
