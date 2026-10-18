#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Re-ekstraksi matriks KL-28 (Kementerian Perumahan) dari PDF scan 18 halaman.

Konteks TASK-217: PDF sumber tidak punya text layer dan halaman 2-18 tersimpan
terbalik 90 derajat. OCR naif membaca kolom tabel sebagai baris sehingga lahir
29 record fragmen. Skrip ini:

1. Merotasi halaman 2-18 ke orientasi tegak.
2. Mendeteksi garis kolom tabel (10 kolom) dan batas header.
3. Menjalankan docTR (word boxes) lalu memetakan kata ke kolom berdasarkan
   koordinat x dan ke baris berdasarkan anchor kolom NO.
4. Menyusun 6 baris matriks (NO 1-6) beserta sel SEMULA/MENJADI.
5. Menulis markdown bersih + JSON audit (raw lines tetap disimpan).

Tidak memutasi dataset kanonik. Artefak ditulis ke storage/reports.
"""

import argparse
import json
import statistics
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

BASE = Path("/home/aseps/MCP")
PDF_DIR = BASE / "storage/raw_documents/gdrive_data/Kementerian Perumahan/Masukan 2025"
PAGE_DIR = PDF_DIR / "BAGIHK~1_processed"
OUT_DIR = BASE / "storage/reports/saran_masukan_kl_extracted"
DOC_STEM = "28_Kementerian_Perumahan_Bagi_HK0102-Sj_632_-_Penyamp"

PAGES = range(2, 18)
COLS = [
    "no",
    "sub_semula",
    "sub_menjadi",
    "pusat_semula",
    "pusat_menjadi",
    "prov_semula",
    "prov_menjadi",
    "kab_semula",
    "kab_menjadi",
    "keterangan",
]
ITEM_MARKERS = ("a.", "b.", "c.", "d.", "e.", "f.", "g.", "h.", "i.", "j.",
                "k.", "l.", "m.", "n.", "o.", "p.", "q.", "r.", "s.", "t.",
                "Pusat:", "Provinsi:", "Kabupaten/Kota:")

FIXES = [
    ("PEMBANGUNA N", "PEMBANGUNAN"),
    ("Penyelenggara an", "Penyelenggaraan"),
    ("menyelenggarak an", "menyelenggarakan"),
    ("menyelenggara kan", "menyelenggarakan"),
    ("Mengoordinasika n", "Mengoordinasikan"),
    ("mengoordinasi kan", "mengoordinasikan"),
    ("nasionallintas", "nasional/lintas"),
    ("provinsilintas", "provinsi/lintas"),
    ("KABUPATENKOTA", "KABUPATEN/KOTA"),
    ("KABUPATENIKOTA", "KABUPATEN/KOTA"),
    ("KabupatenIKota", "Kabupaten/Kota"),
    ("KabupatenKota", "Kabupaten/Kota"),
    ("Provinsil", "Provinsi/"),
    ("ditingkat", "di tingkat"),
    ("hurufi idan", "huruf i dan"),
    ("(DJ KP)", "(DJKP)"),
    ("(DJ perumahan. KP)", "(DJKP)"),
    ("Utiltas", "Utilitas"),
    ("pemukiman", "permukiman"),
]


def prepare_page(page_no: int) -> Image.Image:
    image = Image.open(PAGE_DIR / f"BAGIHK~1_page_{page_no:04d}.png").convert("L")
    if page_no > 1:
        image = image.transpose(Image.ROTATE_270)
    return image


def detect_grid(image: Image.Image):
    arr = np.array(image)
    height, width = arr.shape
    binary = cv2.adaptiveThreshold(
        arr, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 31, 15
    )
    vertical_kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT, (1, max(30, height // 40))
    )
    horizontal_kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT, (max(30, width // 25), 1)
    )
    vertical = cv2.morphologyEx(binary, cv2.MORPH_OPEN, vertical_kernel)
    horizontal = cv2.morphologyEx(binary, cv2.MORPH_OPEN, horizontal_kernel)

    def centres(mask, axis, fraction, gap=6):
        counts = (mask > 0).sum(axis=axis)
        indices = np.where(counts >= max(counts.max() * fraction, 1))[0]
        if len(indices) == 0:
            return []
        groups = []
        start = prev = indices[0]
        for value in indices[1:]:
            if value - prev > gap:
                groups.append((start, prev))
                start = value
            prev = value
        groups.append((start, prev))
        return [int((start + end) / 2) for start, end in groups]

    xs = centres(vertical, 0, 0.20)
    merged = []
    for x in xs:
        if merged and abs(x - merged[-1]) <= 25:
            merged[-1] = int((merged[-1] + x) / 2)
        else:
            merged.append(x)
    xs = [x for x in merged if 100 < x < width - 40]
    return xs, centres(horizontal, 1, 0.35), (height, width)


def row_bands(page_no, words, xs, height, header_bottom):
    """Kembalikan daftar (row_no, y0, y1, extra_columns_shift) untuk satu halaman."""
    bottom = height - 30
    if page_no <= 13:
        return [(1, header_bottom, bottom)]
    if page_no == 14:
        anchors = sorted(
            ((q[1] + q[3]) / 2 * height, int(q[4].rstrip(".")))
            for q in words
            if (q[0] + q[2]) / 2 < xs[1]
            and q[4].strip().rstrip(".").isdigit()
            and 1 <= int(q[4].strip().rstrip(".")) <= 6
        )
        starts = [anchors[0][0] - 15] + [a[0] - 15 for a in anchors[1:]] + [bottom]
        return [
            (no, starts[i], starts[i + 1]) for i, (_, no) in enumerate(anchors)
        ]
    if page_no == 15:
        anchor = [
            q for q in words
            if (q[0] + q[2]) / 2 < xs[1] and q[4].strip().rstrip(".") == "5"
        ][0]
        y5 = (anchor[1] + anchor[3]) / 2 * height - 15
        return [(4, header_bottom, y5), (5, y5, bottom)]
    if page_no == 16:
        return [(5, header_bottom, bottom)]
    if page_no == 17:
        return [(6, header_bottom, bottom)]
    return []


def extract_cells(words, xs, width, y0, y1):
    result = {name: [] for name in COLS}
    for index, name in enumerate(COLS):
        x0, x1 = xs[index] / width, xs[index + 1] / width
        selected = [
            q for q in words
            if x0 <= (q[0] + q[2]) / 2 < x1
            and y0 <= (q[1] + q[3]) / 2 < y1
            and any(ch.isalnum() for ch in q[4])
        ]
        selected.sort(key=lambda q: ((q[1] + q[3]) / 2, q[0]))
        lines, current, last_y = [], [], None
        for q in selected:
            yc = (q[1] + q[3]) / 2
            if last_y is None or abs(yc - last_y) <= 0.006:
                current.append(q)
            else:
                lines.append(current)
                current = [q]
            last_y = yc
        if current:
            lines.append(current)
        result[name] = [
            " ".join(w[4] for w in sorted(line, key=lambda q: q[0]))
            for line in lines
        ]
    return result


def normalise(lines):
    """Gabungkan baris sel menjadi paragraf; pertahankan penanda butir."""
    paragraphs, current = [], []
    for raw in lines:
        text = raw.strip()
        if not text:
            continue
        if any(text.startswith(marker) for marker in ITEM_MARKERS) and current:
            paragraphs.append(" ".join(current))
            current = [text]
        else:
            current.append(text)
    if current:
        paragraphs.append(" ".join(current))
    text = "\n\n".join(paragraphs)
    for old, new in FIXES:
        text = text.replace(old, new)
    return text


def extract_lampiran_ii(result, xs, ys, height, width):
    """Rekonstruksi tabel Tim Penyusun (Lampiran II) sebagai entitas terpisah.

    Berbeda dari matriks Lampiran D, tabel ini punya garis baris lengkap dan
    empat kolom: No. | Jabatan | Nama Pejabat | Unit Organisasi.
    """
    items = []
    pre = []
    for line_idx, block in enumerate(result.pages[0].blocks):
        for line in block.lines:
            y = (line.geometry[0][1] + line.geometry[1][1]) / 2
            text = " ".join(word.value for word in line.words)
            if y < ys[0] / height:
                pre.append((y, text))
            for word in line.words:
                x = (word.geometry[0][0] + word.geometry[1][0]) / 2
                items.append((line_idx, y, x, word.value))

    def cell(y0, y1, column):
        x0, x1 = xs[column] / width, xs[column + 1] / width
        selected = [
            item for item in items
            if x0 <= item[2] < x1 and y0 / height <= item[1] < y1 / height
        ]
        groups = {}
        for line_idx, y, x, value in selected:
            groups.setdefault((line_idx, y), []).append((x, value))
        text = " ".join(
            " ".join(value for _, value in sorted(groups[key], key=lambda t: t[0]))
            for key in sorted(groups, key=lambda k: (k[1], k[0]))
        )
        for old, new in FIXES:
            text = text.replace(old, new)
        return text

    header = [cell(ys[0], ys[1], column) for column in range(4)]
    rows = []
    for index in range(1, len(ys) - 1):
        values = [cell(ys[index], ys[index + 1], column) for column in range(4)]
        rows.append(dict(zip(("no", "jabatan", "nama", "unit"), values)))

    title_lines = [
        text for _, text in sorted(pre)
        if "Tim Penyusun" in text or "dalam Perubahan" in text
    ]
    return {
        "judul": " ".join(title_lines),
        "kepala": [text for _, text in sorted(pre)],
        "header": header,
        "baris": rows,
    }


def run(args):
    from doctr.io import DocumentFile
    from doctr.models import ocr_predictor

    model = ocr_predictor(pretrained=True)
    grid_cache = {}

    # Template kolom dari halaman yang garis vertikalnya lengkap.
    templates = []
    for page_no in PAGES:
        image = prepare_page(page_no)
        xs, ys, (height, width) = detect_grid(image)
        grid_cache[page_no] = (xs, ys, height, width)
        if len(xs) >= 11:
            templates.append([x / width for x in xs[:11]])
    template = [statistics.median(t[i] for t in templates) for i in range(11)]

    rows = {i: {name: [] for name in COLS} for i in range(1, 7)}
    pages_audit = {}
    lampiran_ii = None

    for page_no in list(PAGES) + [1, 18]:
        image = prepare_page(page_no)
        tmp = args.scratch_dir / f"p{page_no}_rectified.png"
        image.save(tmp)
        result = model(DocumentFile.from_images([str(tmp)]))
        words = []
        for block in result.pages[0].blocks:
            for line in block.lines:
                for word in line.words:
                    (x0, y0), (x1, y1) = word.geometry
                    words.append((x0, y0, x1, y1, word.value))

        if page_no not in PAGES:
            pages_audit[str(page_no)] = {
                "narrative": [
                    " ".join(w.value for w in line.words)
                    for block in result.pages[0].blocks
                    for line in block.lines
                ]
            }
            if page_no == 18:
                xs18, ys18, (height18, width18) = detect_grid(image)
                lampiran_ii = extract_lampiran_ii(
                    result, xs18, ys18, height18, width18
                )
                pages_audit["18"]["lampiran_ii"] = lampiran_ii
            continue

        xs, ys, height, width = grid_cache[page_no]
        if len(xs) < 11:
            xs = [int(t * width) for t in template]
        # Header tabel selalu terdiri dari 3 garis: atas grup, bawah grup,
        # dan bawah sub-header SEMULA/MENJADI. Garis ke-4 dan seterusnya
        # adalah pemisah baris data dan tidak boleh dipakai sebagai batas.
        header_bottom = sorted(ys)[2] if len(ys) >= 3 else (
            max([y for y in ys if y < 950] or [0])
        )
        pages_audit[str(page_no)] = {
            "xs": xs,
            "header_bottom": header_bottom,
            "height": height,
            "words": len(words),
        }
        for row_no, y0, y1 in row_bands(
            page_no, words, xs, height, header_bottom
        ):
            cells = extract_cells(words, xs, width, y0 / height, y1 / height)
            for name in COLS:
                rows[row_no][name].extend(cells[name])
            pages_audit[str(page_no)].setdefault("rows", []).append(row_no)

    row_payload = []
    for row_no in sorted(rows):
        raw = rows[row_no]
        row_payload.append({
            "no": row_no,
            "columns_raw": raw,
            "columns": {name: normalise(raw[name]) for name in COLS},
        })

    payload = {
        "sumber_pdf": str(PDF_DIR / "BAGIHK~1.PDF"),
        "sumber_halaman_png": str(PAGE_DIR),
        "metode": "rotasi ortogonal (ROTATE_270) + deteksi grid OpenCV + docTR word boxes",
        "catatan": (
            "Halaman 2-18 tersimpan miring 90 derajat. Baris ditentukan dari "
            "anchor kolom NO; kolom dari garis tabel 10 kolom."
        ),
        "jumlah_halaman": 18,
        "jumlah_baris_matriks": len(row_payload),
        "baris": row_payload,
        "lampiran_ii": lampiran_ii,
        "halaman": pages_audit,
        "normalisasi": [{"dari": a, "menjadi": b} for a, b in FIXES],
    }
    return payload


def write_markdown(payload, path):
    frontmatter = """---
index: 28
nama_file_asli: Kementerian Perumahan/Masukan 2025/Bagi HK0102-Sj.632 - Penyampaian Rekomendasi Arah Kebijakan Penyelenggaraan Otonomi Daerah dalam Perubahan Undang-Undang Nomor 23 Tahun 2014 tentang Pemerintah Daerah.pdf
asal_lembaga: Kementerian Perumahan dan Kawasan Permukiman
subfolder_gdrive: Kementerian Perumahan
nomor_surat: HK.01.02-Sj/632
tanggal_surat: '2025-05-19'
perihal: Penyampaian Rekomendasi Arah Kebijakan Penyelenggaraan Otonomi Daerah dalam Perubahan UU Nomor 23 Tahun 2014 (Usulan Fase Konsolidasi Awal 2025)
penandatangan: Sekretaris Jenderal Kementerian Perumahan dan Kawasan Permukiman, Didyk Choiroel, S.Sos., M.Si.
tujuan_surat: Sekretaris Jenderal Kementerian Dalam Negeri
total_halaman: 18
halaman_digital: 0
halaman_scanned_ocr: 18
link_gdrive: https://drive.google.com/file/d/1dLtyrvqkLEwXvBNwoyNAp1odT_EnPATu/view
engine_ekstraksi: doctr-word-boxes + koreksi rotasi 90 derajat
status_ekstraksi: REEXTRAKSI_TASK-217 (2026-10-17)
---

"""
    lines = [frontmatter]
    lines.append("# Hasil Ekstraksi Ulang: Kementerian Perumahan dan Kawasan Permukiman\n")
    lines.append(
        "> **Nomor Surat:** `HK.01.02-Sj/632` · **Tanggal:** `2025-05-19`  \n"
        "> **Metode:** koreksi rotasi halaman 2–18, deteksi grid 10 kolom, OCR docTR per sel.  \n"
        "> **Status:** re-ekstraksi TASK-217; menggantikan ekstraksi lama yang memecah tabel per kata.\n"
    )
    lines.append("## Peta Halaman → Baris\n")
    lines.append("| Halaman | Baris NO | Kelompok |")
    lines.append("| :---: | :---: | :--- |")
    mapping = {
        "2": "1", "3": "1", "4": "1", "5": "1", "6": "1", "7": "1",
        "8": "1", "9": "1", "10": "1", "11": "1", "12": "1", "13": "1",
        "14": "2, 3, 4", "15": "4 (lanjutan), 5", "16": "5 (lanjutan)",
        "17": "6", "18": "Lampiran II (tim penyusun)",
    }
    for page in [str(i) for i in range(1, 19)]:
        group = (
            "surat pengantar" if page == "1"
            else "entitas terpisah (Lampiran II)" if page == "18"
            else "matriks Lampiran D"
        )
        lines.append(f"| {page} | {mapping.get(page, '—')} | {group} |")

    lines.append("\n## Matriks Rekonstruksi\n")
    for row in payload["baris"]:
        c = row["columns"]
        lines.append(f"### Baris NO {row['no']}\n")
        lines.append("| Kolom | Isi |")
        lines.append("| :--- | :--- |")
        labels = [
            ("SUB URUSAN — SEMULA", "sub_semula"),
            ("SUB URUSAN — MENJADI", "sub_menjadi"),
            ("PUSAT — SEMULA", "pusat_semula"),
            ("PUSAT — MENJADI", "pusat_menjadi"),
            ("PROVINSI — SEMULA", "prov_semula"),
            ("PROVINSI — MENJADI", "prov_menjadi"),
            ("KAB/KOTA — SEMULA", "kab_semula"),
            ("KAB/KOTA — MENJADI", "kab_menjadi"),
            ("KETERANGAN", "keterangan"),
        ]
        for label, key in labels:
            value = c.get(key, "").replace("\n\n", "<br><br>").replace("|", "\\|")
            lines.append(f"| **{label}** | {value or '—'} |")
        lines.append("")

    lines.append("## Catatan Normalisasi\n")
    lines.append(
        "Teks verbatim OCR dinormalisasi terbatas: penggabungan kata yang terpotong "
        "batas kolom dan koreksi salah baca yang konsisten. Daftar lengkap:\n"
    )
    for fix in payload["normalisasi"]:
        lines.append(f"- `{fix['dari']}` → `{fix['menjadi']}`")
    lines.append("")

    lampiran = payload.get("lampiran_ii")
    narrative = payload["halaman"].get("18", {}).get("narrative", [])
    if lampiran:
        lines.append("## Lampiran II — Tim Penyusun (entitas terpisah)\n")
        if lampiran.get("judul"):
            lines.append(f"> **Judul:** {lampiran['judul']}  ")
        lines.append(
            "> **Posisi:** Lampiran II — bukan bagian dari matriks Lampiran D "
            "(baris NO 1–6); tidak diatomisasi sebagai record usulan.\n"
        )
        lines.append("| No. | Jabatan | Nama Pejabat | Unit Organisasi |")
        lines.append("| :---: | :--- | :--- | :--- |")
        for row in lampiran["baris"]:
            values = [
                (row.get(key) or "").replace("|", "\\|")
                for key in ("no", "jabatan", "nama", "unit")
            ]
            lines.append("| " + " | ".join(values) + " |")
        lines.append("")
        if narrative:
            lines.append("<details><summary>Teks OCR mentah halaman 18</summary>\n")
            lines.extend(narrative)
            lines.append("\n</details>\n")
    elif narrative:
        lines.append("## Lampiran II — Tim Penyusun\n")
        lines.extend(narrative)
        lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    parser.add_argument("--scratch-dir", type=Path, default=BASE / "storage/tmp")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--md", type=Path)
    args = parser.parse_args()
    args.scratch_dir.mkdir(parents=True, exist_ok=True)
    args.out_dir.mkdir(parents=True, exist_ok=True)

    payload = run(args)
    json_path = args.json or (args.out_dir / f"{DOC_STEM}_reextract.json")
    md_path = args.md or (args.out_dir / f"{DOC_STEM}_reextract.md")
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    write_markdown(payload, md_path)
    print(f"✅ JSON: {json_path}")
    print(f"✅ MD  : {md_path}")
    print(f"   baris matriks: {payload['jumlah_baris_matriks']}")
    for row in payload["baris"]:
        filled = sum(1 for k, v in row["columns"].items() if v)
        print(f"   NO {row['no']}: {filled}/10 kolom terisi")


if __name__ == "__main__":
    main()
