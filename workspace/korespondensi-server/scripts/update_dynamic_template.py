#!/usr/bin/env python3
import os
import docx

SRC_PATH = "/home/aseps/MCP/workspace/korespondensi-server/Disposisi master.docx"
DST_PATH = "/home/aseps/MCP/workspace/korespondensi-server/templates_doc/template_disposisi_native.docx"

print("Loading template...")
doc = docx.Document(SRC_PATH)

REPLACEMENTS = {
    "<<Surat Dari>>": "{{ surat_dari }}",
    "<<Nomor Surat>>": "{{ nomor_surat }}",
    "<<Tgl Surat>>": "{{ tanggal_surat }}",
    "<<Tgl Diterima PUU>>": "{{ tgl_diterima }}",
    "<<No Agenda Ses>>": "{{ no_agenda_ses }}",
    "<<Agenda PUU>>": "{{ agenda_puu }}",
    "<<Perihal>>": "{{ perihal }}",
    "FAISAL BAHARUDDIN, SH": "{{ ketua_puu }}",
    "SUKMA ADI NUGROHO, SH": "{{ ketua_dokinfo }}",
    "LUCIA HAPSARI ASRINING RINI, SH., MH": "{{ ketua_advokasi }}",
    "LADY DIANA HANDAYANI, MH": "{{ penanggung_jawab }}",
}

# Also replace in Table 1 row 0 if "-" is present
def replace_in_cell(cell):
    for p in cell.paragraphs:
        for k, v in REPLACEMENTS.items():
            if k in p.text:
                for r in p.runs:
                    if k in r.text:
                        r.text = r.text.replace(k, v)
                if k in p.text:
                    p.text = p.text.replace(k, v)

for p in doc.paragraphs:
    for k, v in REPLACEMENTS.items():
        if k in p.text:
            p.text = p.text.replace(k, v)

for t in doc.tables:
    for row in t.rows:
        for cell in row.cells:
            replace_in_cell(cell)

# Specifically in Table 1 (Ketua Tim cell), let's ensure dynamic tags
# Table 1 row 0 cell 1 has the names
if len(doc.tables) > 1:
    t1_c1 = doc.tables[1].rows[0].cells[1]
    # Set clean dynamic format:
    # {{ ketua_puu }}
    # {{ ketua_dokinfo }}
    # {{ ketua_advokasi }}
    t1_c1.text = "{{ ketua_puu }}\n{{ ketua_dokinfo }}\n{{ ketua_advokasi }}"

# Specifically in Table 2 (Anggota cell), let's make it dynamic {{ list_anggota }}
if len(doc.tables) > 2:
    t2_c1 = doc.tables[2].rows[0].cells[1]
    t2_c1.text = "{{ list_anggota }}"

# Table 4 row 0 cell 1 (Penanggung Jawab)
if len(doc.tables) > 4:
    t4_c1 = doc.tables[4].rows[0].cells[1]
    t4_c1.text = "Penanggung jawab\n\n{{ penanggung_jawab }}"

doc.save(DST_PATH)
print("Updated template_disposisi_native.docx with dynamic personnel tags!")

# Test render with docxtpl
from docxtpl import DocxTemplate
tpl = DocxTemplate(DST_PATH)
context = {
    "surat_dari": "Biro Hukum Kemendagri",
    "nomor_surat": "100.4.3/1633/Biro hukum",
    "tanggal_surat": "05 Agustus 2026",
    "tgl_diterima": "06 Agustus 2026",
    "no_agenda_ses": "1273/L",
    "agenda_puu": "113-L",
    "perihal": "Penyampaian kembali surat masukan atas draft SKB",
    "ketua_puu": "FAISAL BAHARUDDIN, SH",
    "ketua_dokinfo": "SUKMA ADI NUGROHO, SH",
    "ketua_advokasi": "LUCIA HAPSARI ASRINING RINI, SH., MH",
    "list_anggota": "ROMI NUGRAHA, ST., MA\nDENNIS RAHMAT HIMAWAN, S.H\nDEDI KRISTI S. SIMATUPANG, SH\nASEP SAFRUDIN, S.Kom\nFANNIA, A.md\nAMIR SALIM, SE\nAHMAD SUBARJO",
    "penanggung_jawab": "LADY DIANA HANDAYANI, MH"
}
tpl.render(context)
tpl.save("/tmp/test_dynamic_disposisi.docx")
print("Dynamic test render successful: /tmp/test_dynamic_disposisi.docx")
