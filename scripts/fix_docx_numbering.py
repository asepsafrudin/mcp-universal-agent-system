"""Pasca-proses DOCX hasil Pandoc: atur indentasi, hanging, dan bullet semua level list.
Pemakaian: python3 fix_numbering.py in.docx out.docx"""
import re, sys, zipfile

# ---------- KONFIG ----------
STEP_CM   = 1.0          # geser tiap level
HANG_CM   = 1.0          # lebar hanging (jarak penanda -> teks)
BASE_CM   = 1.0          # posisi teks level 0
BULLETS   = ["\u2022", "\u2013", "\u25AA", "\u2022", "\u2013", "\u25AA", "\u2022", "\u2013", "\u25AA"]
# ----------------------------
tw = lambda cm: round(cm * 567)
src, dst = sys.argv[1], sys.argv[2]
zin = zipfile.ZipFile(src)
zout = zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED)
for item in zin.infolist():
    data = zin.read(item.filename)
    if item.filename == "word/numbering.xml":
        x = data.decode("utf8")
        def fix(m):
            lvl = m.group(0)
            i = int(re.search(r'w:ilvl="(\d+)"', lvl).group(1))
            lvl = re.sub(r'<w:ind [^>]*/>',
                         f'<w:ind w:left="{tw(BASE_CM + i*STEP_CM)}" w:hanging="{tw(HANG_CM)}" />', lvl)
            if 'w:val="bullet"' in lvl:
                lvl = re.sub(r'<w:lvlText w:val="[^"]*"\s*/>', f'<w:lvlText w:val="{BULLETS[i % 9]}" />', lvl)
            return lvl
        x = re.sub(r'<w:lvl w:ilvl="\d+".*?</w:lvl>', fix, x, flags=re.S)
        data = x.encode("utf8")
    zout.writestr(item, data)
zout.close()
