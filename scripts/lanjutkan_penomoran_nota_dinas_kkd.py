#!/usr/bin/env python3
"""
Melanjutkan penyelesaian tata letak dan penomoran otomatis Nota Dinas Telaahan
RKepmendagri Pedoman Peningkatan KKD (revisi pengguna 30 November 2026).

Pola yang dipertahankan dari hasil perbaikan pengguna:
- Label nomor dihapus dari teks paragraf dan diganti daftar bernomor otomatis.
- Tingkat 0 decimal "%1.", tingkat 1 lowerLetter "%2.".
- Setiap bagian memakai numId tersendiri agar penomoran dimulai dari 1.

Yang diselesaikan skrip ini:
1. Memperbaiki butir 3-5 bagian II yang memakai numId bagian I.
2. Menyeragamkan indentasi daftar pada bagian I sampai IV.
3. Mengonversi bagian V sampai VIII yang masih memakai label manual.
"""

import pathlib
import re
import shutil
import subprocess

import docx
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "storage" / "naskah_dinas_output" / "revisi_pengguna" / "R01_salinan_pengguna_1532.docx"
OUT = ROOT / "storage" / "naskah_dinas_output" / "revisi_pengguna" / "R02_final_penomoran.docx"
NAMA_FINAL = "Nota_Dinas_PUU_Telaahan_RKepmendagri_KKD_2026.docx"
ONEDRIVE_DIR = pathlib.Path(
    "/mnt/c/Users/aseps/OneDrive/PUU BANGDA/PUU 2026/Desember/Supd II"
    "/kepmendagri kawasan konservasi daerah"
)

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
LEFT0 = 482   # 0,85 cm
LEFT1 = 964   # 1,70 cm
HANG = 482    # 0,85 cm

# (nama bagian, indeks judul bagian, numId baru)
SECTION_PLAN = [
    ("I", 26, 101),
    ("II", 31, 102),
    ("III", 38, 103),
    ("IV", 44, 104),
    ("V", 55, 105),
    ("VI", 86, 106),
    ("VII", 91, 107),
    ("VIII", 98, 108),
]

LABEL_DEC = re.compile(r"^(\d{1,2})\.\s+")
LABEL_LET = re.compile(r"^([a-z])\.\s+")
JUDUL = re.compile(r"^(I|II|III|IV|V|VI|VII|VIII)\.\s+[A-Z][A-Z\s,]+$")


def buat_abstract_num(numbering, abs_id: int):
    """Membuat definisi daftar bertingkat Arial 12 dengan indentasi baku."""

    def lvl(ilvl: int, fmt: str, text: str, left: int) -> str:
        return (
            f'<w:lvl {nsdecls("w")} w:ilvl="{ilvl}">'
            f'<w:start w:val="1"/>'
            f'<w:numFmt w:val="{fmt}"/>'
            f'<w:lvlText w:val="{text}"/>'
            f'<w:lvlJc w:val="left"/>'
            f'<w:pPr><w:tabs><w:tab w:val="num" w:pos="{left}"/></w:tabs>'
            f'<w:ind w:left="{left}" w:hanging="{HANG}"/></w:pPr>'
            f'<w:rPr><w:rFonts w:ascii="Arial" w:hAnsi="Arial" w:cs="Arial"/>'
            f'<w:b w:val="0"/><w:sz w:val="24"/></w:rPr>'
            f'</w:lvl>'
        )

    abs_xml = (
        f'<w:abstractNum {nsdecls("w")} w:abstractNumId="{abs_id}">'
        f'<w:multiLevelType w:val="multilevel"/>'
        + lvl(0, "decimal", "%1.", LEFT0)
        + lvl(1, "lowerLetter", "%2.", LEFT1)
        + lvl(2, "lowerRoman", "%3.", 1446)
        + "</w:abstractNum>"
    )
    element = parse_xml(abs_xml)
    first_num = numbering.find(W + "num")
    if first_num is not None:
        first_num.addprevious(element)
    else:
        numbering.append(element)
    return element


def tambah_num(numbering, num_id: int, abs_id: int):
    numbering.append(parse_xml(
        f'<w:num {nsdecls("w")} w:numId="{num_id}">'
        f'<w:abstractNumId w:val="{abs_id}"/>'
        f'<w:lvlOverride w:ilvl="0"><w:startOverride w:val="1"/></w:lvlOverride>'
        f'<w:lvlOverride w:ilvl="1"><w:startOverride w:val="1"/></w:lvlOverride>'
        f'</w:num>'
    ))


def set_numbering(p, num_id: int, ilvl: int, left: int):
    pPr = p._p.get_or_add_pPr()
    for el in pPr.xpath("./w:numPr"):
        pPr.remove(el)
    numPr = parse_xml(
        f'<w:numPr {nsdecls("w")}><w:ilvl w:val="{ilvl}"/>'
        f'<w:numId w:val="{num_id}"/></w:numPr>'
    )
    pStyle = pPr.find(W + "pStyle")
    if pStyle is not None:
        pStyle.addnext(numPr)
    else:
        pPr.insert(0, numPr)

    ind = pPr.find(W + "ind")
    if ind is None:
        ind = OxmlElement("w:ind")
        pPr.append(ind)
    for attr in ("leftChars", "firstLineChars", "firstLine", "right", "rightChars"):
        ind.attrib.pop(W + attr, None)
    ind.set(W + "left", str(left))
    ind.set(W + "hanging", str(HANG))


def hapus_label(p, pola) -> bool:
    """Menghapus awalan label pada teks paragraf, termasuk lintas run."""
    m = pola.match(p.text)
    if not m:
        return False
    sisa = m.end()
    for run in p.runs:
        if sisa <= 0:
            break
        n = len(run.text)
        if n <= sisa:
            sisa -= n
            run.text = ""
        else:
            run.text = run.text[sisa:]
            sisa = 0
    return True


def main():
    doc = docx.Document(str(SRC))
    numbering = doc.part.numbering_part.element

    abs_ids = [int(a.get(W + "abstractNumId")) for a in numbering.findall(W + "abstractNum")]
    abs_id = max(abs_ids) + 1
    buat_abstract_num(numbering, abs_id)
    for _, _, num_id in SECTION_PLAN:
        tambah_num(numbering, num_id, abs_id)

    paragraf = doc.paragraphs
    batas = [awal for _, awal, _ in SECTION_PLAN] + [len(paragraf)]
    laporan = []

    for idx, (nama, awal, num_id) in enumerate(SECTION_PLAN):
        akhir = batas[idx + 1]
        n0 = n1 = 0
        for i in range(awal + 1, akhir):
            p = paragraf[i]
            teks = p.text.strip()
            if not teks or JUDUL.match(teks):
                continue
            sudah_num = p._p.pPr is not None and p._p.pPr.numPr is not None
            if hapus_label(p, LABEL_DEC):
                set_numbering(p, num_id, 0, LEFT0)
                n0 += 1
            elif hapus_label(p, LABEL_LET):
                set_numbering(p, num_id, 1, LEFT1)
                n1 += 1
            elif sudah_num:
                lvl = p._p.pPr.numPr.ilvl.val if p._p.pPr.numPr.ilvl is not None else 0
                if lvl == 0:
                    set_numbering(p, num_id, 0, LEFT0)
                    n0 += 1
                else:
                    set_numbering(p, num_id, 1, LEFT1)
                    n1 += 1
        laporan.append((nama, n0, n1))

    gaya = None
    for s in doc.styles:
        if getattr(s, "style_id", None) == "ListParagraph":
            gaya = s
            break
    if gaya is not None:
        for idx, (_, awal, _) in enumerate(SECTION_PLAN):
            akhir = batas[idx + 1]
            for i in range(awal + 1, akhir):
                p = paragraf[i]
                if p._p.pPr is not None and p._p.pPr.numPr is not None:
                    p.style = gaya

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(OUT))
    print(f"Tersimpan: {OUT}")
    for nama, n0, n1 in laporan:
        print(f"  bagian {nama:4s}: butir angka {n0:2d}, sub-butir huruf {n1:2d}")

    if ONEDRIVE_DIR.is_dir():
        target = ONEDRIVE_DIR / NAMA_FINAL
        shutil.copy2(str(OUT), str(target))
        print(f"Disalin ke OneDrive: {target}")

        pdf = OUT.with_suffix(".pdf")
        proc = subprocess.run(
            ["soffice", "--headless", "--convert-to", "pdf",
             "--outdir", str(OUT.parent), str(OUT)],
            capture_output=True, text=True, timeout=180,
        )
        if proc.returncode == 0 and pdf.is_file():
            tujuan_pdf = ONEDRIVE_DIR / (pathlib.Path(NAMA_FINAL).stem + ".pdf")
            shutil.copy2(str(pdf), str(tujuan_pdf))
            print(f"PDF: {pdf}")
            print(f"PDF disalin ke OneDrive: {tujuan_pdf}")
        else:
            print(f"Konversi PDF gagal: {proc.stderr.strip() or proc.stdout.strip()}")


if __name__ == "__main__":
    main()
