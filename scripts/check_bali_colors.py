import docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

doc = docx.Document("/home/aseps/MCP/workspace/Gdrive-sync/saran-masukan-daerah/output/processed/Provinsi_Bali__Matriks_Saran_dan_Masukan_UU_Pemda_(BALI).docx")

print("=== CHECKING RED TEXT IN PARAGRAPHS ===")
for p_idx, p in enumerate(doc.paragraphs):
    for r_idx, r in enumerate(p.runs):
        color = r.font.color.rgb if r.font.color else None
        # Also check xml for w:color
        rPr = r._r.rPr
        xml_color = None
        if rPr is not None:
            c_elem = rPr.find(qn('w:color'))
            if c_elem is not None:
                xml_color = c_elem.get(qn('w:val'))
        if color or xml_color:
            text = r.text.strip()
            if text:
                print(f"P{p_idx} R{r_idx} [color={color}, xml={xml_color}]: {text}")

print("\n=== CHECKING RED TEXT IN TABLES ===")
for t_idx, tbl in enumerate(doc.tables):
    for r_idx, row in enumerate(tbl.rows):
        for c_idx, cell in enumerate(row.cells):
            for p in cell.paragraphs:
                for r in p.runs:
                    color = r.font.color.rgb if r.font.color else None
                    xml_color = None
                    rPr = r._r.rPr
                    if rPr is not None:
                        c_elem = rPr.find(qn('w:color'))
                        if c_elem is not None:
                            xml_color = c_elem.get(qn('w:val'))
                    if color or xml_color:
                        text = r.text.strip()
                        if text:
                            # Check if red-ish (e.g. FF0000, red, etc)
                            print(f"T{t_idx} R{r_idx} C{c_idx} [color={color}, xml={xml_color}]: {text}")
