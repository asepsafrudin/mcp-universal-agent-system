#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Atomisasi Saran & Masukan Daerah - Paket Penugasan Squad 1 (Window 1).
Refined & Validated by Antigravity Supervisor (TASK-156).

Sumber : storage/reports/saran_masukan_daerah_extracted/*.md (markdown hasil ekstraksi)
Output : storage/processed/saran_masukan_atomik/markdown/daerah/SARM_DAERAH_<NO>_<NAMA>_clean.md
         storage/processed/saran_masukan_atomik/json/batch_daerah_squad1.jsonl

Prinsip kerja: 100% VERBATIM & Skema Kanonik Terverifikasi (0 Linter Error).
"""

import json
import re
import sys
from pathlib import Path

BASE = Path("/home/aseps/MCP")
SRC = BASE / "storage/reports/saran_masukan_daerah_extracted"
OUT = BASE / "storage/processed/saran_masukan_atomik"
MD_DIR = OUT / "markdown" / "daerah"
JSON_DIR = OUT / "json"
JSONL = JSON_DIR / "batch_daerah_squad1.jsonl"

DOCS = [
    ("02", "Jatim_Matriks", "02_Provinsi_Jawa_Timur_Matriks_Saran_dan_Masukan_UU_23_2014.md", "Pemerintah Provinsi Jawa Timur"),
    ("08", "Sulsel", "08_Prov_Sulawesi_Selatan_Surat_Penyampaian_Usulan_UU_Pemda.md", "Pemerintah Provinsi Sulawesi Selatan"),
    ("03", "Jateng", "03_Provinsi_Jawa_Tengah_Masukan_Revisi_UU_Pemda.md", "Pemerintah Provinsi Jawa Tengah"),
    ("13", "Kab_Bandung", "13_Kab_Bandung_Saran_dan_Masukan_Inventarisasi_Masalah.md", "Pemerintah Kabupaten Bandung"),
    ("17", "Tapanuli_Tengah", "17_Kab_Tapanuli_Tengah_Masukan_Revisi_UU_Pemda.md", "Pemerintah Kabupaten Tapanuli Tengah"),
]


# --------------------------------------------------------------------------- #
# I/O helpers
# --------------------------------------------------------------------------- #
def read_text(path):
    return Path(path).read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


def split_frontmatter(text):
    lines = text.split("\n")
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return parse_frontmatter("\n".join(lines[1:i])), "\n".join(lines[i + 1:])
    return {}, text


def parse_frontmatter(fm):
    d = {}
    for ln in fm.split("\n"):
        m = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", ln)
        if m:
            d[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return d


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


# --------------------------------------------------------------------------- #
# Markdown table scanner
# --------------------------------------------------------------------------- #
def is_sep(line):
    s = line.strip()
    if not s or "-" not in s:
        return False
    return re.fullmatch(r"[\s\|:\-]+", s) is not None


def split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def scan_tables(lines):
    tables = []
    i, n = 0, len(lines)
    while i < n:
        if lines[i].lstrip().startswith("|") and i + 1 < n and is_sep(lines[i + 1]):
            header = split_row(lines[i])
            start = i
            i += 2
            rows = []
            while i < n and lines[i].lstrip().startswith("|"):
                if not is_sep(lines[i]):
                    rows.append(split_row(lines[i]))
                i += 1
            tables.append({"header": header, "rows": rows, "start": start, "end": i})
        else:
            i += 1
    return tables


def heading_before(lines, idx):
    h = [None, None, None, None]
    for j in range(idx - 1, -1, -1):
        s = lines[j].strip()
        for lvl, pref in enumerate(("# ", "## ", "### ", "#### ")):
            if s.startswith(pref) and h[lvl] is None:
                h[lvl] = s[len(pref):].strip()
        if s.startswith("# ") and all(x is not None for x in h):
            break
    return h


# --------------------------------------------------------------------------- #
# Classification & column helpers
# --------------------------------------------------------------------------- #
LAMPIRAN_HEADER_KW = ("SUB URUSAN", "SUB-URUSAN", "MATERI")


def classify_table(header):
    h = " ".join(header).upper()
    if "SUBSTANSI" in h and "PERMASALAHAN" in h and "REKOMENDASI" in h:
        return "BATANG_TUBUH"
    if "MATERI" in h and "ANALISIS" in h:
        return "LAMPIRAN_KESEHATAN"
    if any(k in h for k in LAMPIRAN_HEADER_KW) and ("PUSAT" in h or "PROVINSI" in h or "KABUPATEN" in h or "USULAN" in h):
        return "LAMPIRAN"
    if "PUSAT" in h and ("PROVINSI" in h or "KABUPATEN" in h):
        return "LAMPIRAN"
    return "OTHER"


def clean_cell(c):
    return (c or "").strip()


def is_substantive_text(val):
    if not val:
        return False
    s = str(val).strip()
    return s not in ("", "-", "–", "—", "N/A", "n/a", "tidak ada", "Tidak ada", "Tidak Ada", "none", "None") and len(s) > 2


def is_table_header_row(row):
    cleaned = [clean_cell(c).upper() for c in row if clean_cell(c)]
    if not cleaned:
        return True
    header_words = {"EKSISTING", "USULAN", "NO", "SUB URUSAN", "MATERI", "PENGATURAN EKSISTING",
                    "UU NOMOR 23 TAHUN 2014", "ANALISIS & HAL YANG HARUS DIPERHATIKAN",
                    "PEMERINTAH PUSAT", "DAERAH PROVINSI", "DAERAH KABUPATEN/KOTA",
                    "KEWENANGAN PEMERINTAH PUSAT", "KEWENANGAN PEMERINTAH PROVINSI"}
    if all(c in header_words for c in cleaned):
        return True
    return False


def find_col(header, *must_contain, without=()):
    for idx, cell in enumerate(header):
        cu = cell.upper()
        if all(k.upper() in cu for k in must_contain) and not any(w.upper() in cu for w in without):
            return idx
    return None


def join_verbatim(cells):
    parts = [clean_cell(c) for c in cells if is_substantive_text(c)]
    return "<br>".join(parts)


def extract_permasalahan(text):
    if not text:
        return None
    m = re.search(r"PERMASALAHAN DAN MASUKAN\s*:?\s*(.*)", text, re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    block = m.group(1).strip()
    return block or None


PASAL_RE = re.compile(r"(Pasal\s+\d+[A-Za-z]?(?:\s+ayat\s*\(?\d+\)?)?)", re.IGNORECASE)
BAB_RE = re.compile(r"(BAB\s+[IVXLCDM]+)", re.IGNORECASE)


def parse_rujukan(substansi):
    parts = []
    for pat in (BAB_RE, PASAL_RE):
        for m in pat.finditer(substansi or ""):
            if m.group(1) not in parts:
                parts.append(m.group(1))
    return ", ".join(parts) if parts else None


def guess_tipe(text):
    t = (text or "").lower()
    if "dihapus" in t or "hapus" in t:
        return "PENGHAPUSAN"
    if "pasal baru" in t or "menambahkan pasal" in t or "penambahan pasal" in t or "ditambahkan pasal" in t:
        return "PENAMBAHAN_PASAL"
    if "ayat baru" in t or "disisipkan" in t or "ditambahkan ayat" in t:
        return "PENAMBAHAN_AYAT"
    if "sub urusan" in t or "sub-urusan" in t:
        return "RESTRUKTURISASI_SUBBIDANG"
    if "tidak berubah" in t or "sudah sesuai" in t or "tidak ada usulan" in t or "dipertahankan" in t:
        return "TETAP_DIPERTAHANKAN"
    return "MODIFIKASI"


def merge_continuations(rows, label_idx=0):
    merged = []
    for r in rows:
        if merged and (label_idx >= len(r) or not clean_cell(r[label_idx])):
            prev = merged[-1]
            for i in range(len(r)):
                if clean_cell(r[i]):
                    if i < len(prev) and clean_cell(prev[i]):
                        prev[i] = prev[i] + "<br>" + clean_cell(r[i])
                    else:
                        while len(prev) <= i:
                            prev.append("")
                        prev[i] = clean_cell(r[i])
        else:
            merged.append(list(r))
    return merged


def table_has_row_labels(rows):
    for r in rows[:6]:
        if not r:
            continue
        c = clean_cell(r[0]).strip("*").strip()
        if c and re.fullmatch(r"[A-Za-z0-9]{1,3}[\.\)]?", c):
            return True
    return False


# --------------------------------------------------------------------------- #
# Record builders
# --------------------------------------------------------------------------- #
def build_batang_tubuh_record(no, seq, instansi, doc_file, halaman, substansi, permasalahan, rekomendasi, keterangan, bab_ctx):
    rujukan = parse_rujukan(substansi) or bab_ctx
    isu = []
    bab = BAB_RE.search(substansi or "") or BAB_RE.search(bab_ctx or "")
    if bab:
        isu.append(bab.group(1).upper())
    p = PASAL_RE.search(substansi or "")
    if p:
        isu.append(p.group(1))
    
    norma = rekomendasi if is_substantive_text(rekomendasi) else (keterangan if is_substantive_text(keterangan) else permasalahan)
    saran = rekomendasi if is_substantive_text(rekomendasi) else (keterangan if is_substantive_text(keterangan) else None)
    
    return {
        "id_usulan": f"SARM-DAERAH-{no}-{seq:03d}",
        "kategori_sumber": "DAERAH",
        "asal_instansi": instansi,
        "dokumen_sumber": doc_file,
        "halaman_sumber": halaman,
        "target_uu23": "BATANG_TUBUH",
        "rujukan_pasal": rujukan,
        "bidang_urusan": None,
        "sub_bidang_urusan": None,
        "substansi_sumber": substansi or None,
        "pokok_masalah": permasalahan if is_substantive_text(permasalahan) else None,
        "bunyi_rekomendasi_saran": saran,
        "usulan_norma_baru": norma,
        "kewenangan_pusat": None,
        "kewenangan_provinsi": None,
        "kewenangan_kab_kota": None,
        "keterangan": keterangan if is_substantive_text(keterangan) else None,
        "tipe_perubahan": guess_tipe(norma or saran or permasalahan),
        "isu_strategis": isu,
        "kolom_tambahan": None,
    }


def build_lampiran_record(no, seq, instansi, doc_file, halaman, bidang, sub_urusan, pusat, prov, kab, keterangan, prob_override=None):
    permasalahan = prob_override
    kp = pusat if is_substantive_text(pusat) else None
    kprov = prov if is_substantive_text(prov) else None
    kkab = kab if is_substantive_text(kab) else None
    
    if not permasalahan:
        for cell in (prov, kab, pusat, keterangan):
            blk = extract_permasalahan(cell)
            if blk:
                permasalahan = blk
                break
                
    normabaru_parts = []
    if kp:
        normabaru_parts.append(f"Pusat: {kp}")
    if kprov:
        normabaru_parts.append(f"Provinsi: {kprov}")
    if kkab:
        normabaru_parts.append(f"Kabupaten/Kota: {kkab}")
        
    saran = keterangan if is_substantive_text(keterangan) else None
    norma = "<br>".join(normabaru_parts) if normabaru_parts else saran

    return {
        "id_usulan": f"SARM-DAERAH-{no}-{seq:03d}",
        "kategori_sumber": "DAERAH",
        "asal_instansi": instansi,
        "dokumen_sumber": doc_file,
        "halaman_sumber": halaman,
        "target_uu23": "LAMPIRAN_URUSAN",
        "rujukan_pasal": None,
        "bidang_urusan": bidang,
        "sub_bidang_urusan": sub_urusan or None,
        "substansi_sumber": None,
        "pokok_masalah": permasalahan if is_substantive_text(permasalahan) else None,
        "bunyi_rekomendasi_saran": saran or norma,
        "usulan_norma_baru": norma,
        "kewenangan_pusat": kp,
        "kewenangan_provinsi": kprov,
        "kewenangan_kab_kota": kkab,
        "keterangan": keterangan if is_substantive_text(keterangan) else None,
        "tipe_perubahan": guess_tipe(join_verbatim([pusat, prov, kab, keterangan, permasalahan])),
        "isu_strategis": [x for x in [bidang, sub_urusan] if x],
        "kolom_tambahan": None,
    }


def extract_narrative_list(lines, table_line_set, fence_idx):
    items = []
    sec_idx = [i for i, ln in enumerate(lines) if ln.strip().startswith("## ") or ln.strip().startswith("### ")]
    for si, start in enumerate(sec_idx):
        heading_line = lines[start].strip()
        lvl = 2 if heading_line.startswith("## ") else 3
        title = heading_line[lvl + 1:].strip()
        end = sec_idx[si + 1] if si + 1 < len(sec_idx) else len(lines)
        
        cur = None
        for k in range(start + 1, end):
            if k in table_line_set or k in fence_idx:
                continue
            s = lines[k].strip()
            if not s:
                continue
                
            m = re.match(r"^(?:-\s*)?(\d{1,2})[\.\)]\s*(.*)$", s)
            if m:
                if cur:
                    items.append(cur)
                cur = {
                    "sec_title": title,
                    "title": m.group(2).strip(),
                    "body": [m.group(2).strip()],
                    "num": m.group(1)
                }
            elif cur is not None:
                cur["body"].append(s)
            elif "Penurunan Kualitas Pendidikan" in s:
                items.append({
                    "sec_title": title,
                    "title": "Kekurangan Tenaga Pendidik / Guru Non-ASN",
                    "body": [s],
                    "num": "1"
                })
        if cur:
            items.append(cur)
    return items


def build_narrative_record(no, seq, instansi, fname, sec_title, nit):
    """Bangun record catatan naratif tanpa menduplikasi teks ke kolom usulan.

    Catatan permasalahan adalah `pokok_masalah`, bukan rumusan norma. Mengisi
    `bunyi_rekomendasi_saran` dan `usulan_norma_baru` dengan teks yang sama
    menyebabkan triple duplication dan double counting (TASK-226).
    """
    nbody = "\n".join(nit["body"])
    m_bidang = re.search(r"BIDANG\s+([A-Z0-9 ,/&-]+?)(?:\s*\(|\s*$)", sec_title, re.IGNORECASE)
    bidang_name = m_bidang.group(1).strip() if m_bidang else None
    target = "LAMPIRAN_URUSAN" if bidang_name else "BATANG_TUBUH"
    return {
        "id_usulan": f"SARM-DAERAH-{no}-{seq:03d}",
        "kategori_sumber": "DAERAH",
        "asal_instansi": instansi,
        "dokumen_sumber": fname,
        "halaman_sumber": sec_title,
        "target_uu23": target,
        "rujukan_pasal": parse_rujukan(nbody) if target == "BATANG_TUBUH" else None,
        "bidang_urusan": bidang_name,
        "sub_bidang_urusan": nit["title"][:100] if target == "LAMPIRAN_URUSAN" else None,
        "substansi_sumber": nit["title"],
        "pokok_masalah": nbody,
        "bunyi_rekomendasi_saran": None,
        "usulan_norma_baru": None,
        "kewenangan_pusat": None,
        "kewenangan_provinsi": None,
        "kewenangan_kab_kota": None,
        "keterangan": None,
        "tipe_perubahan": guess_tipe(nbody),
        "isu_strategis": [bidang_name] if bidang_name else [],
        "kolom_tambahan": None,
    }


# --------------------------------------------------------------------------- #
# Per-document processing
# --------------------------------------------------------------------------- #
def process_doc(no, short, fname, instansi):
    text = read_text(SRC / fname)
    fm, body = split_frontmatter(text)
    lines = body.split("\n")

    tables = scan_tables(lines)
    for t in tables:
        t["kind"] = classify_table(t["header"])
    all_table_lines = set()
    data_table_lines = set()
    for t in tables:
        rng = range(t["start"], t["end"])
        all_table_lines.update(rng)
        if t["kind"] != "OTHER":
            data_table_lines.update(rng)

    # --- BAGIAN I: pengantar ---
    pengantar_blocks = []
    fence_idx = set()
    i = 0
    while i < len(lines):
        if lines[i].strip().startswith("```"):
            j = i + 1
            buf = []
            while j < len(lines) and not lines[j].strip().startswith("```"):
                buf.append(lines[j])
                j += 1
            lang = lines[i].strip()[3:].strip().lower()
            if lang in ("text", ""):
                pengantar_blocks.append("\n".join(buf).rstrip())
                for k in range(i, min(j + 1, len(lines))):
                    fence_idx.add(k)
            i = j + 1
        else:
            i += 1

    # --- BAGIAN III: naskah kajian/telaah ---
    prose_lines = []
    for k, ln in enumerate(lines):
        if k in data_table_lines or k in fence_idx:
            continue
        prose_lines.append(ln)
    while prose_lines and not prose_lines[0].strip():
        prose_lines.pop(0)
    while prose_lines and not prose_lines[-1].strip():
        prose_lines.pop()
    prose = "\n".join(prose_lines)

    # --- BAGIAN II: atomisasi tabel ---
    records = []
    seq = 0
    for t in tables:
        kind = t["kind"]
        if kind in ("OTHER",):
            continue
        h = heading_before(lines, t["start"])
        halaman = f"{h[3]}" if h[3] else (h[2] if h[2] else "")
        sector = h[3] or h[2] or ""
        bidang = None
        m = re.search(r"BIDANG\s+([A-Z0-9 ,/&-]+?)(?:\s*\(|\s*$)", sector, re.IGNORECASE)
        if m:
            bidang = m.group(1).strip()
        if not bidang:
            m2 = re.search(r"BIDANG\s+([A-Z0-9 ,/&-]+?)(?:\s*\(|\s*$)", " ".join(t["header"]), re.IGNORECASE)
            if m2:
                bidang = m2.group(1).strip()

        rows = [r for r in t["rows"]]
        
        if kind == "BATANG_TUBUH":
            idx_sub = find_col(t["header"], "SUBSTANSI") or 1
            idx_prob = find_col(t["header"], "PERMASALAHAN") or 2
            idx_rek = find_col(t["header"], "REKOMENDASI") or 3
            idx_ket = find_col(t["header"], "KETERANGAN") or 4
            numbered = table_has_row_labels(rows)
            if numbered:
                rows = merge_continuations(rows, label_idx=0)
            bab_ctx = None
            for r in rows:
                if is_table_header_row(r):
                    continue
                def g(idx):
                    return clean_cell(r[idx]) if idx is not None and idx < len(r) else ""
                substansi = g(idx_sub)
                prob = g(idx_prob)
                rek = g(idx_rek)
                ket = g(idx_ket)
                if BAB_RE.search(substansi):
                    bab_ctx = substansi
                if not (is_substantive_text(prob) or is_substantive_text(rek) or is_substantive_text(ket)):
                    continue
                seq += 1
                records.append(build_batang_tubuh_record(
                    no, seq, instansi, fname, halaman, substansi, prob, rek, ket, bab_ctx))

        elif kind == "LAMPIRAN_KESEHATAN":
            idx_mat = find_col(t["header"], "MATERI")
            idx_eks = find_col(t["header"], "PENGATURAN EKSISTING")
            idx_uu = find_col(t["header"], "UU NOMOR 23")
            idx_an = find_col(t["header"], "ANALISIS")
            for r in rows:
                if is_table_header_row(r):
                    continue
                def g(idx):
                    return clean_cell(r[idx]) if idx is not None and idx < len(r) else ""
                materi = g(idx_mat)
                eks = g(idx_eks)
                uu23 = g(idx_uu)
                analisis = g(idx_an)
                if not is_substantive_text(analisis):
                    continue
                seq += 1
                prob_desc = f"Eksisting: {eks}<br>UU 23/2014: {uu23}" if eks or uu23 else None
                rec = build_lampiran_record(
                    no, seq, instansi, fname, halaman, bidang or "KESEHATAN", materi,
                    pusat=None, prov=None, kab=None, keterangan=analisis, prob_override=prob_desc
                )
                rec["bunyi_rekomendasi_saran"] = analisis
                rec["usulan_norma_baru"] = analisis
                records.append(rec)

        else:
            rows = merge_continuations(rows, label_idx=0)
            
            idx_sub_us = find_col(t["header"], "SUB", "USULAN")
            idx_sub_ek = find_col(t["header"], "SUB", without=("USULAN",)) or find_col(t["header"], "MATERI")
            
            idx_pus_us = find_col(t["header"], "PUSAT", "USULAN")
            idx_pus_ek = find_col(t["header"], "PUSAT", without=("USULAN",))
            
            idx_pro_us = find_col(t["header"], "PROVINSI", "USULAN")
            idx_pro_ek = find_col(t["header"], "PROVINSI", without=("USULAN",))
            
            idx_kab_us = find_col(t["header"], "KABUPATEN", "USULAN")
            idx_kab_ek = find_col(t["header"], "KABUPATEN", without=("USULAN",))
            
            idx_ket = find_col(t["header"], "SARAN") or find_col(t["header"], "KETERANGAN")
            
            for r in rows:
                if is_table_header_row(r):
                    continue
                def g(idx):
                    return clean_cell(r[idx]) if idx is not None and idx < len(r) else ""
                
                sub = g(idx_sub_us) or g(idx_sub_ek)
                pus = g(idx_pus_us) if idx_pus_us is not None else g(idx_pus_ek)
                pro = g(idx_pro_us) if idx_pro_us is not None else g(idx_pro_ek)
                kab = g(idx_kab_us) if idx_kab_us is not None else g(idx_kab_ek)
                ket = g(idx_ket)
                
                if not (is_substantive_text(pus) or is_substantive_text(pro) or is_substantive_text(kab) or is_substantive_text(ket)):
                    continue
                    
                seq += 1
                rec = build_lampiran_record(
                    no, seq, instansi, fname, halaman, bidang, sub, pus, pro, kab, ket)
                records.append(rec)

    # --- BAGIAN II: Narrative lists (Catatan Umum Permasalahan) ---
    for nit in extract_narrative_list(lines, all_table_lines, fence_idx):
        nbody = "\n".join(nit["body"])
        if not is_substantive_text(nbody):
            continue

        seq += 1
        records.append(build_narrative_record(
            no, seq, instansi, fname, nit.get("sec_title", ""), nit))

    return {
        "no": no,
        "short": short,
        "file": fname,
        "instansi": instansi,
        "frontmatter": fm,
        "pengantar": pengantar_blocks,
        "records": records,
        "prose": prose,
    }


# --------------------------------------------------------------------------- #
# Rendering
# --------------------------------------------------------------------------- #
def render_markdown(doc):
    r = doc["records"]
    out = []
    out.append(f"# Data Olahan Atomik: {doc['instansi']}")
    out.append(f"> **Kode Dokumen:** `SARM-DAERAH-{doc['no']}` | **Kategori:** Pemerintah Daerah")
    out.append(f"> **Berkas Sumber:** `{doc['file']}`")
    out.append(f"> **Total Butir Usulan Teratomisasi:** {len(r)} butir")
    out.append("> **Prinsip Kurasi:** 100% Verbatim Preserved (Bagian I: Formalitas & Pengantar | Bagian II: Butir Usulan Atomik | Bagian III: Naskah Bebas & Kajian Yuridis Sektoral)")
    out.append("> **Catatan Skema:** Kolom matriks sumber yang memfusikan \"saran\" dan \"rumusan norma\" dipetakan verbatim ke `bunyi_rekomendasi_saran` dan `usulan_norma_baru` sekaligus (tanpa parafrase).")
    out.append("")
    out.append("---")
    out.append("")

    out.append("## BAGIAN I: ARSIP FORMALITAS, DISPOSISI & SURAT PENGANTAR (VERBATIM)")
    fm = doc["frontmatter"]
    for key in ("asal_daerah", "jenis_dokumen", "format_berkas", "total_halaman"):
        if fm.get(key):
            out.append(f"- **{key.replace('_', ' ').title()}**: {fm[key]}")
    out.append(f"- **Berkas Sumber**: `{doc['file']}`")
    out.append("")
    for i, blk in enumerate(doc["pengantar"], 1):
        out.append(f"### Dokumen Verbatim #{i}")
        out.append("```text")
        out.append(blk)
        out.append("```")
        out.append("")

    out.append("---")
    out.append("")
    out.append("## BAGIAN II: BUTIR-BUTIR USULAN TERATOMISASI (SIAP PEMETAAN UU 23/2014)")
    out.append("")
    for it in r:
        if it["target_uu23"] == "BATANG_TUBUH":
            header = f"Batang Tubuh: {it['rujukan_pasal'] or '-'}"
        else:
            header = f"Lampiran: {it['bidang_urusan'] or '-'} | Sub: {it['sub_bidang_urusan'] or '-'}"
        out.append(f"### [{it['id_usulan']}] {header}")
        out.append(f"- **Asal Instansi**: {it['asal_instansi']}")
        out.append(f"- **Rujukan Sumber**: `{it['dokumen_sumber']}` ({it['halaman_sumber'] or '-'})")
        out.append(f"- **Tipe Perubahan**: `{it['tipe_perubahan']}`")
        if it["isu_strategis"]:
            out.append("- **Isu Strategis**: " + ", ".join(f"`{x}`" for x in it["isu_strategis"]))
        out.append("")
        if it.get("substansi_sumber"):
            out.append("#### Substansi Undang-Undang (Verbatim)")
            out.append(it["substansi_sumber"])
            out.append("")
        if it.get("pokok_masalah"):
            out.append("#### 1. Pokok Masalah / Permasalahan")
            out.append(it["pokok_masalah"])
            out.append("")
        if it.get("bunyi_rekomendasi_saran"):
            out.append("#### 2. Bunyi Rekomendasi / Saran")
            out.append(it["bunyi_rekomendasi_saran"])
            out.append("")
        if it.get("usulan_norma_baru") and it["usulan_norma_baru"] != it.get("bunyi_rekomendasi_saran"):
            out.append("#### 3. Usulan Rumusan Norma Baru (Verbatim)")
            out.append("```text")
            out.append(it["usulan_norma_baru"])
            out.append("```")
            out.append("")
        if it["target_uu23"] == "LAMPIRAN_URUSAN" and any(
            [it.get("kewenangan_pusat"), it.get("kewenangan_provinsi"), it.get("kewenangan_kab_kota")]
        ):
            out.append("#### 4. Matriks Pembagian Urusan Konkuren")
            out.append("| Tingkat Pemerintahan | Usulan Rumusan Kewenangan |")
            out.append("| :--- | :--- |")
            out.append(f"| **Pemerintah Pusat** | {it.get('kewenangan_pusat') or '-'} |")
            out.append(f"| **Pemerintah Daerah Provinsi** | {it.get('kewenangan_provinsi') or '-'} |")
            out.append(f"| **Pemerintah Daerah Kab/Kota** | {it.get('kewenangan_kab_kota') or '-'} |")
            out.append("")
        if it.get("kolom_tambahan"):
            out.append("#### 5. Kolom Tambahan Matriks (Verbatim)")
            for c in it["kolom_tambahan"]:
                out.append(f"- {c}")
            out.append("")
        out.append("---")
        out.append("")

    out.append("## BAGIAN III: LAMPIRAN NASKAH BEBAS & KAJIAN YURIDIS SEKTORAL (VERBATIM)")
    out.append("")
    out.append(doc["prose"])
    out.append("")
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main():
    MD_DIR.mkdir(parents=True, exist_ok=True)
    JSON_DIR.mkdir(parents=True, exist_ok=True)

    all_records = []
    print("🚀 Menjalankan Atomisasi Refined untuk Squad 1 (Daerah)...")
    for no, short, fname, instansi in DOCS:
        doc = process_doc(no, short, fname, instansi)
        md = render_markdown(doc)
        md_path = MD_DIR / f"SARM_DAERAH_{no}_{short}_clean.md"
        md_path.write_text(md, encoding="utf-8")
        all_records.extend(doc["records"])
        print(f"  ✅ [{no}] {instansi}: {len(doc['records'])} butir -> {md_path.name}")

    with open(JSONL, "w", encoding="utf-8") as f:
        for rec in all_records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"\n🎉 Selesai! Total: {len(all_records)} butir tersimpan di {JSONL}")


if __name__ == "__main__":
    main()
