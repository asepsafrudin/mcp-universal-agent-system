#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Atomisasi Saran & Masukan K/L - Golden Standard Dual-Format (kl-revision corpus).

Sumber : storage/reports/saran_masukan_kl_extracted/*.md
Output : storage/processed/saran_masukan_atomik/markdown/kl/SARM_KL_<NO>_<SHORT>_clean.md
         storage/processed/saran_masukan_atomik/json/batch_kl_squad<N>.jsonl

Pemakaian:
    /home/aseps/MCP/.venv/bin/python scripts/atomize_saran_kl_squad2.py 3

Konvensi: konsolidasi per instansi (surat -> BAGIAN I, matriks -> BAGIAN II, kajian -> BAGIAN III).
Prinsip: 100% verbatim. Kepatuhan: config/schemas/sarmak_atomik.schema.json + lint_sarmak_atomik.py.
"""

import json
import re
import sys
from pathlib import Path

BASE = Path("/home/aseps/MCP")
SRC = BASE / "storage/reports/saran_masukan_kl_extracted"
OUT = BASE / "storage/processed/saran_masukan_atomik"
MD_DIR = OUT / "markdown" / "kl"
JSON_DIR = OUT / "json"

KODE = "SARM-KL"       # set per-output in build()
KATEGORI = "K/L"

ENUM_TIPE = [
    "MODIFIKASI", "PENAMBAHAN_AYAT", "PENAMBAHAN_PASAL", "PENAMBAHAN_BARU",
    "PENGHAPUSAN", "TETAP_DIPERTAHANKAN", "RESTRUKTURISASI_SUBBIDANG",
    "HARMONISASI_REGULASI", "HARMONISASI_PUTUSAN_MK",
]

# ---- berkas sumber ---------------------------------------------------------
F05 = "05_Kemenko_Pangan_Sarmak_Kemenko_bidang_pangan_pdf.md"
F08 = "08_Badan_Pangan_Nasional_Penyampaian_Saran_dan_Masuka.md"
F09 = "09_Badan_Pangan_Nasional_Matriks_Usulan_Perubahan_UU_.md"
F10 = "10_Kementerian_Agraria_2024_Copy_of_SD_2897_PENY_REVI.md"
F11 = "11_Kementerian_Pertanian_2024_Copy_of_SURAT_PLT_SEKJE.md"
F12 = "12_Kementerian_Perdagangan_2024_Copy_of_Kementerian_P.md"
F13 = "13_Kemenko_perekonomian_kementerian_koordinator_perek.md"
F24 = "24_Kementerian_Kelautan_dan_Perikanan_Bagi_Tanggapan_.md"
F25 = "25_Kementerian_Ekonomi_Kreatif_Bagi_Surat_Penyampaian.md"
F26 = "26_Kementerian_Ekonomi_Kreatif_Bagi_Surat_Penyampaian.md"
# squad 2
G07 = "07_Kementerian_Ketenagakerjaan_Surat_Penyampaian_Usul.md"
G18 = "18_Kementerian_Pelindungan_pekerja_migran_indonesia_M.md"
G30 = "30_Kemendikdasmen_DOC-20250516-WA0003_250516_110828_p.md"
G31 = "31_BPOM_MATRIKS_USULAN_PERUBAHAN_UU_23_TAHUN_2014_BPO.md"
G32 = "32_BPOM_Surat_Masukan_BPOM_terkait_Rekomendasi_Arah_K.md"
G34 = "34_Kementerian_Kependudukan_Kajian_Akademik_Urusan_Ke.md"
G35 = "35_Kementerian_Kependudukan_Gabungan_Lampiran_edit_pd.md"
G36 = "36_Kementerian_Kependudukan_BKKBN_jawaban_surat_ke_ke.md"
# squad 4
H14 = "14_Kementerian_Perhubungan_Surat_Rakomendasi_Arah_Keb.md"
H16 = "16_Bappenas_B-16849_Surat_Penyampaian_Masukan_Revisi_.md"
H17 = "17_Bappenas_Penyampaian_Masukan_UU_Pemda_sign_pdf.md"
H19 = "19_Kementerian_Pemuda_dan_Olahraga_matriks.md"
H20 = "20_Kementerian_Pemuda_dan_Olahraga_matriks.md"
H21 = "21_Kementerian_Pemuda_dan_Olahraga_penyampaian_nama_p.md"
H22 = "22_Kementerian_Pemuda_dan_Olahraga_penyampaian_masuka.md"
H28 = "28_Kementerian_Perumahan_Bagi_HK0102-Sj_632_-_Penyamp.md"
H29 = "29_Kementerian_Perumahan_Copy_of_Bagi_Usulan_Masukan_.md"
# squad 5 (daerah)
D04 = "04_Provinsi_Bali_Matriks_Saran_dan_Masukan_UU_Pemda.md"
D05 = "05_Prov_Kalimantan_Barat_Surat_Sekda_Saran_dan_Masukan.md"
D06 = "06_Prov_Kalimantan_Barat_Matriks_Saran_dan_Masukan.md"
D07 = "07_Prov_Kalimantan_Utara_Usulan_Perubahan_UU_Pemda.md"
D09 = "09_Kota_Samarinda_Saran_Masukan_UU_Pemda.md"
D10 = "10_Kota_Pontianak_Lampiran_Saran_Perubahan_UU23.md"
D11 = "11_Kota_Madiun_Penyampaian_Saran_dan_Masukan_Kebijakan_Otoda.md"
D12 = "12_Kota_Yogyakarta_Masukan_Revisi_UU_Pemda.md"
D14 = "14_Kab_Gunungkidul_Masukan_Saran_Perubahan_UU_23.md"
D15 = "15_Kab_Kulon_Progo_Surat_Pengantar_Masukan.md"
D16 = "16_Kab_Kulon_Progo_Matriks_Usulan_Kewenangan.md"
D18 = "18_Kab_Minahasa_Selatan_Saran_dan_Masukan_Minsel.md"
D19 = "19_Kabupaten_Natuna_Penyampaian_Usulan_dan_Masukan_UU_23.md"

OUTPUTS = {
    "2": ([
        dict(no="07", short="Kemnaker", split=G07),
        dict(no="18", short="PPMI", split=G18),
        dict(no="30", short="Kemendikdasmen", split=G30),
        dict(no="31", short="BPOM", front=[G32], narrative=[G31], atomize=[G31]),
        dict(no="35", short="BKKBN", front=[G36], narrative=[G34, G35], atomize=[G35]),
    ], "batch_kl_squad2.jsonl", "kl"),
    "3": ([
        dict(no="05", short="Kemenko_Pangan", split=F05),
        dict(no="09", short="Bapanas", front=[F08], narrative=[F09], atomize=[F09]),
        dict(no="10", short="ATR_BPN", split=F10),
        dict(no="11", short="Kementan", split=F11),
        dict(no="12", short="Kemendag", split=F12),
        dict(no="13", short="Kemenko_Perekonomian", split=F13),
        dict(no="24", short="KKP", split=F24),
        dict(no="26", short="Kemenekraf", front=[F25], narrative=[F26], atomize=[F26]),
    ], "batch_kl_squad3.jsonl", "kl"),
    "4": ([
        dict(no="14", short="Kemenhub_Suplemen", split=H14),
        dict(no="17", short="Bappenas", front=[H16], narrative=[H17], atomize=[H17]),
        dict(no="19", short="Kemenpora", front=[H21, H22], narrative=[H19, H20], atomize=[H19]),
        dict(no="28", short="Perumahan_Suplemen", front=[H28], narrative=[H29], atomize=[H28, H29]),
    ], "batch_kl_squad4.jsonl", "kl"),
    "5": ([
        dict(no="04", short="Bali", split=D04),
        dict(no="06", short="Kalbar", front=[D05], narrative=[D06], atomize=[D05, D06]),
        dict(no="07", short="Kaltara", split=D07),
        dict(no="09", short="Samarinda", split=D09),
        dict(no="10", short="Pontianak", split=D10),
        dict(no="11", short="Madiun", split=D11),
        dict(no="12", short="Yogyakarta", split=D12),
        dict(no="14", short="Gunungkidul", split=D14),
        dict(no="16", short="Kulon_Progo", front=[D15], narrative=[D16], atomize=[D16]),
        dict(no="18", short="Minahasa_Selatan", split=D18),
        dict(no="19", short="Natuna", split=D19),
    ], "batch_daerah_squad5.jsonl", "daerah"),
}


# ---- helpers ---------------------------------------------------------------
def read_text(p):
    return Path(p).read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


def split_frontmatter(text):
    lines = text.split("\n")
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                return parse_fm("\n".join(lines[1:i])), "\n".join(lines[i + 1:])
    return {}, text


def parse_fm(fm):
    d = {}
    for ln in fm.split("\n"):
        m = re.match(r"^([A-Za-z0-9_]+):\s*(.*)$", ln)
        if m:
            d[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return d


def instansi_from_fm(fm):
    """Nama instansi pengusul dari frontmatter hulu (deterministik, tanpa tambalan hilir).

    Prioritas: `asal_lembaga` (konvensi K/L), lalu `asal_daerah` (konvensi Pemda) yang
    dinormalkan dengan prefiks "Pemerintah " bila belum ada. Nilai ini menjadi
    `asal_instansi` setiap record, sehingga `required` + `minLength: 3` pada skema
    kanonik dipenuhi dari sumber dan bertahan terhadap rebuild.
    """
    lembaga = (fm.get("asal_lembaga") or "").strip()
    if lembaga:
        return lembaga
    daerah = (fm.get("asal_daerah") or "").strip()
    if not daerah:
        return ""
    return daerah if daerah.lower().startswith("pemerintah") else f"Pemerintah {daerah}"


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


FRAGMENT_MIN_CHARS = 20
FRAGMENT_FIELD_MIN = 8


def is_fragment_row(sub, pus, pro, kab, ket):
    """Deteksi baris fragmen OCR (mis. KL-28 lama: satu kata per record).

    Baris dianggap sah bila memiliki salah satu jangkar struktur:
    - label sub-urusan minimal 8 karakter (mis. "PERUMAHAN"),
    - kolom keterangan yang bermakna,
    - minimal dua kolom kewenangan terisi, atau
    - satu kolom kewenangan dengan teks panjang (>= 40 karakter).
    Selain itu (mis. hanya "DAN"/"PERMUKIMAN") dianggap fragmen.
    """
    if norm(ket):
        return False
    if len(norm(sub)) >= FRAGMENT_FIELD_MIN:
        return False
    levels = [norm(x) for x in (pus, pro, kab) if norm(x)]
    if len(levels) >= 2:
        return False
    if levels and len(levels[0]) >= FRAGMENT_MIN_CHARS * 2:
        return False
    return True


def is_sep(line):
    s = line.strip()
    return bool(s) and "-" in s and re.fullmatch(r"[\s\|:\-]+", s) is not None


def split_row(line):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def scan_tables(lines):
    tables, i, n = [], 0, len(lines)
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


def clean_cell(c):
    return (c or "").strip()


def col_index(header, *kws):
    for idx, cell in enumerate(header):
        if all(k in cell.upper() for k in kws):
            return idx
    return None


def first(*vals):
    for v in vals:
        if v is not None:
            return v
    return None


def merge_continuations(rows, label_idx=0):
    merged = []
    for r in rows:
        if merged and (label_idx >= len(r) or not clean_cell(r[label_idx])):
            prev = merged[-1]
            for i in range(len(r)):
                if clean_cell(r[i]):
                    while len(prev) <= i:
                        prev.append("")
                    prev[i] = (prev[i] + "<br>" + clean_cell(r[i])) if clean_cell(prev[i]) else clean_cell(r[i])
        else:
            merged.append(list(r))
    return merged


def join_verbatim(cells):
    return "<br>".join(clean_cell(c) for c in cells if clean_cell(c))


def guess_tipe(text):
    t = (text or "").lower()
    if "putusan mk" in t or "mahkamah konstitusi" in t:
        return "HARMONISASI_PUTUSAN_MK"
    if "dihapus" in t or "dihapuskan" in t or "hapus" in t:
        return "PENGHAPUSAN"
    if ("tidak ada usulan" in t or "tetap dipertahankan" in t or "tidak berubah" in t
            or "sudah sesuai" in t or t.strip() == "tetap"):
        return "TETAP_DIPERTAHANKAN"
    if "sub urusan" in t or "sub-urusan" in t or "restrukturisasi" in t or "dipecah" in t:
        return "RESTRUKTURISASI_SUBBIDANG"
    if "pasal baru" in t or "menambahkan pasal" in t or "penambahan pasal" in t or "ditambahkan pasal" in t:
        return "PENAMBAHAN_PASAL"
    if "ayat baru" in t or "disisipkan" in t or "ditambahkan ayat" in t or "penambahan ayat" in t:
        return "PENAMBAHAN_AYAT"
    if "harmoni" in t or "sinkron" in t or "selaras" in t or "disesuaikan" in t:
        return "HARMONISASI_REGULASI"
    if "ditambahkan" in t or "penambahan" in t or "usulan baru" in t:
        return "PENAMBAHAN_BARU"
    return "MODIFIKASI"


def halaman_before(lines, idx):
    for j in range(idx - 1, -1, -1):
        m = re.search(r"Halaman\s+([0-9][0-9\u2013\- ]*)", lines[j].strip())
        if m:
            return "Hal. " + m.group(1).strip()
    return None


def heading_context(lines, idx):
    h2 = h3 = None
    for j in range(idx - 1, -1, -1):
        s = lines[j].strip()
        if s.startswith("### ") and h3 is None:
            h3 = s[4:].strip()
        elif s.startswith("## ") and h2 is None:
            h2 = s[3:].strip()
        if s.startswith("## "):
            break
    return h2, h3


def roles(header):
    return {
        "pus": first(col_index(header, "PUSAT")),
        "pro": first(col_index(header, "PROVINSI")),
        "kab": first(col_index(header, "KABUPATEN")),
        "sub": first(col_index(header, "SUB URUSAN"), col_index(header, "SUBBIDANG"), col_index(header, "MATERI")),
        "ting": first(col_index(header, "TINGKAT")),
        "pasal": first(col_index(header, "PASAL")),
        "substansi": first(col_index(header, "SUBSTANSI")),
        "masalah": first(col_index(header, "MASALAH"), col_index(header, "SEMULA"),
                         col_index(header, "SEBELUM"), col_index(header, "EKSISTING"),
                         col_index(header, "SUBSTANSI"), col_index(header, "23/2014"),
                         col_index(header, "UU NO. 23"), col_index(header, "UNDANG-UNDANG NOMOR 23"),
                         col_index(header, "UU 23")),
        "saran": first(col_index(header, "RUMUSAN"), col_index(header, "PENGAJUAN"),
                       col_index(header, "REVISI"), col_index(header, "MENJADI"),
                       col_index(header, "SESUDAH"), col_index(header, "MASUKAN"),
                       col_index(header, "USULAN"), col_index(header, "USUL"),
                       col_index(header, "SARAN"), col_index(header, "REKOMENDASI")),
        "ket": first(col_index(header, "URGENSI"), col_index(header, "CATATAN"),
                     col_index(header, "PERTIMBANGAN"), col_index(header, "ALASAN"),
                     col_index(header, "PENJELASAN"), col_index(header, "KETERANGAN")),
    }


BATANG_HDR = re.compile(r"(SUBSTANSI|PASAL|UU 23|UU NO\.\s*23|23/2014|UNDANG-UNDANG NOMOR 23)", re.IGNORECASE)


def is_atomizable(header):
    if "JUMLAH" in " ".join(header).upper() or "TOTAL BUTIR" in " ".join(header).upper():
        return False
    r = roles(header)
    if r["sub"] is not None and (r["pus"] is not None or r["pro"] is not None):
        return True
    if r["ting"] is not None or r["pasal"] is not None:
        return True
    return r["masalah"] is not None and r["saran"] is not None


def table_target(header, *, is_lamp, is_ting, is_pasal, batang):
    """Target kanonik tabel: rekomendasi naratif bukan matriks lampiran."""
    hdr = " ".join(header).upper()
    narrative = (
        "GAMBARAN MASALAH" in hdr
        or "RUMUSAN PENGUATAN" in hdr
        or "URGENSI KEMENDESAKAN" in hdr
    ) and not (is_lamp or is_ting or is_pasal or batang)
    if narrative:
        return "KAJIAN_NARATIF"
    return "BATANG_TUBUH" if (is_pasal or batang) else "LAMPIRAN_URUSAN"


def rec(no, seq, dokumen, asal, **kw):
    return {
        "id_usulan": f"{KODE}-{no}-{seq:03d}",
        "kategori_sumber": KATEGORI,
        "asal_instansi": asal,
        "dokumen_sumber": dokumen,
        "halaman_sumber": kw.get("halaman"),
        "target_uu23": kw.get("target", "LAMPIRAN_URUSAN"),
        "rujukan_pasal": kw.get("rujukan_pasal"),
        "bidang_urusan": kw.get("bidang"),
        "sub_bidang_urusan": kw.get("sub"),
        "substansi_sumber": kw.get("substansi"),
        "pokok_masalah": kw.get("masalah"),
        "bunyi_rekomendasi_saran": kw.get("saran"),
        "usulan_norma_baru": kw.get("norma"),
        "kewenangan_pusat": kw.get("kp"),
        "kewenangan_provinsi": kw.get("kprov"),
        "kewenangan_kab_kota": kw.get("kkab"),
        "keterangan": kw.get("keterangan"),
        "tipe_perubahan": guess_tipe(join_verbatim([kw.get("saran"), kw.get("norma"), kw.get("keterangan"), kw.get("masalah")])),
        "isu_strategis": [x for x in [kw.get("bidang"), kw.get("sub")] if x][:4],
        "kolom_tambahan": kw.get("kolom_tambahan"),
    }


def atomize_range(no, out, lines, t, f, start_seq):
    r = roles(t["header"])
    hdr = " ".join(t["header"]).upper()
    is_lamp = r["sub"] is not None and (r["pus"] is not None or r["pro"] is not None)
    is_ting = r["ting"] is not None
    is_pasal = r["pasal"] is not None
    batang = bool(BATANG_HDR.search(hdr)) and not is_lamp
    _, h3 = heading_context(lines, t["start"])
    hal = halaman_before(lines, t["start"])
    bidang = None
    if h3:
        m = re.search(r"BIDANG\s+([A-Z0-9 ,/&.\-]+)", h3, re.IGNORECASE)
        if m:
            bidang = m.group(1).strip(" .")
    records, seq, cur_sub = [], start_seq, None
    for row in merge_continuations(t["rows"], 0):
        joined = join_verbatim(row)
        if "colspan" in joined.lower():
            m = re.search(r"\*\*(.+?)\*\*", joined)
            if m:
                cur_sub = re.sub(r"<[^>]+>", "", m.group(1)).strip()
            continue

        def g(i):
            return clean_cell(row[i]) if (i is not None and i < len(row)) else ""

        if is_lamp:
            sub = g(r["sub"]) or cur_sub
            pus, pro, kab, ket = g(r["pus"]), g(r["pro"]), g(r["kab"]), g(r["ket"])
            if is_fragment_row(sub, pus, pro, kab, ket):
                continue
            mapped = {i for i in (r["sub"], r["pus"], r["pro"], r["kab"], r["ket"], r.get("substansi")) if i is not None}
            extras = [clean_cell(row[i]) for i in range(len(row)) if i not in mapped and clean_cell(row[i])]
            extras = [e for e in extras if len(norm(e)) >= 3 and not re.fullmatch(r"\d+[\.\)]?", e.strip())]
            parts = []
            if pus:
                parts.append("Pusat: " + pus)
            if pro:
                parts.append("Provinsi: " + pro)
            if kab:
                parts.append("Kabupaten/Kota: " + kab)
            norma = ("<br>".join(parts) or None)
            saran_val = ((g(r["masalah"]) if len(norm(g(r["masalah"]))) >= 3 else None)
                         or (ket if len(norm(ket)) >= 3 else None)
                         or ("<br>".join(extras) or None))
            if not (saran_val or norma):
                continue
            seq += 1
            records.append(rec(no, seq, f, out["instansi"], halaman=hal, target="LAMPIRAN_URUSAN",
                               bidang=bidang, sub=(sub or None), masalah=(g(r["masalah"]) or None),
                               saran=saran_val, norma=norma,
                               kp=(pus or None), kprov=(pro or None), kkab=(kab or None),
                               keterangan=(ket or None), kolom_tambahan=("<br>".join(extras) or None)))
        elif is_ting or is_pasal or batang:
            tingkat, semula, usulan, ket = g(r["ting"]), g(r["masalah"]), g(r["saran"]), g(r["ket"])
            substansi_val = g(r.get("substansi"))
            mapped = {i for i in (r["ting"], r["pasal"], r["masalah"], r["saran"], r["ket"], r.get("substansi")) if i is not None}
            extras = [clean_cell(row[i]) for i in range(len(row)) if i not in mapped and clean_cell(row[i])]
            extras = [e for e in extras if len(norm(e)) >= 3 and not re.fullmatch(r"\d+[\.\)]?", e.strip())]
            saran_val = usulan if len(norm(usulan)) >= 3 else None
            if not (saran_val or len(norm(semula)) >= 3):
                saran_val = (ket if len(norm(ket)) >= 3 else None) or ("<br>".join(extras) or None)
                if not saran_val:
                    continue
            kp = kprov = kkab = None
            tl = tingkat.lower()
            if "pusat" in tl:
                kp = usulan or None
            elif "provinsi" in tl:
                kprov = usulan or None
            elif "kabupaten" in tl or "kota" in tl:
                kkab = usulan or None
            seq += 1
            records.append(rec(no, seq, f, out["instansi"], halaman=hal,
                               target="BATANG_TUBUH" if (is_pasal or batang) else "LAMPIRAN_URUSAN",
                               bidang=bidang, sub=cur_sub,
                               rujukan_pasal=((substansi_val or g(r["pasal"]) or "") + " " + (semula or "")).strip() or None,
                               substansi=(tingkat or substansi_val or semula or None),
                               masalah=(semula or None), saran=saran_val, norma=saran_val,
                               kp=kp, kprov=kprov, kkab=kkab, keterangan=(ket or None),
                               kolom_tambahan=("<br>".join(extras) or None)))
        else:
            masalah, usulan, ket = g(r["masalah"]), g(r["saran"]), g(r["ket"])
            substansi_val = g(r.get("substansi"))
            mapped = {i for i in (r["masalah"], r["saran"], r["ket"], r.get("substansi")) if i is not None}
            extras = [clean_cell(row[i]) for i in range(len(row)) if i not in mapped and clean_cell(row[i])]
            extras = [e for e in extras if len(norm(e)) >= 3 and not re.fullmatch(r"\d+[\.\)]?", e.strip())]
            saran_val = usulan if len(norm(usulan)) >= 3 else None
            if not (saran_val or len(norm(masalah)) >= 3):
                saran_val = (ket if len(norm(ket)) >= 3 else None) or ("<br>".join(extras) or None)
                if not saran_val:
                    continue
            seq += 1
            records.append(rec(no, seq, f, out["instansi"], halaman=hal,
                               target=table_target(t["header"], is_lamp=is_lamp, is_ting=is_ting,
                                                   is_pasal=is_pasal, batang=batang),
                               bidang=bidang, sub=cur_sub,
                               rujukan_pasal=((substansi_val or masalah or "").strip() or None) if batang else None,
                               substansi=(substansi_val or cur_sub),
                               masalah=(masalah or None), saran=saran_val, norma=saran_val,
                               keterangan=(ket or None), kolom_tambahan=("<br>".join(extras) or None)))
    return records


# ---- build -----------------------------------------------------------------
def atomize_numbered(no, out, lines, f, start_seq):
    """Sections '#### N. Title' carrying 'Kondisi Semula' + 'Usulan Perubahan' (mis. Kemendikdasmen)."""
    recs, seq = [], start_seq
    idx = [i for i, ln in enumerate(lines) if re.match(r"^####\s+\d+\.\s", ln.strip())]
    for k, i in enumerate(idx):
        end = idx[k + 1] if k + 1 < len(idx) else len(lines)
        block = "\n".join(lines[i:end])
        if "kondisi semula" not in block.lower() and "usulan perubahan" not in block.lower():
            continue
        title = re.sub(r"^\d+\.\s*", "", lines[i].strip()[5:].strip())

        def grab(marker):
            m = re.search(marker + r"[^\n]*\n(.*?)(?=\n\s*(?:#####|\*\*[A-C]\.|###)|$)", block, re.IGNORECASE | re.DOTALL)
            return m.group(1).strip() if m else None

        semula = grab(r"#####\s*A\.\s*Kondisi Semula")
        usulan = grab(r"#####\s*B\.\s*Usulan Perubahan")
        if not (semula or usulan):
            continue
        seq += 1
        recs.append(rec(no, seq, f, out["instansi"], halaman=halaman_before(lines, i),
                        target="LAMPIRAN_URUSAN", bidang=None, sub=title,
                        masalah=(semula or None), saran=(usulan or None), norma=(usulan or None)))
    return recs


def atomize_narrative_numbered(no, out, lines, f, start_seq):
    """Fallback: atomize a narrative numbered recommendation list (mis. 3 usulan Kemenekraf)."""
    recs, seq = [], start_seq
    idx = [i for i, ln in enumerate(lines) if re.match(r"^\s{0,3}\d{1,2}\.\s+\*\*", ln)]
    for k, i in enumerate(idx):
        end = idx[k + 1] if k + 1 < len(idx) else len(lines)
        body = "\n".join(lines[i:end]).strip().rstrip("-").strip()
        if len(norm(body)) < 20:
            continue
        title = re.sub(r"^\s{0,3}\d{1,2}\.\s*", "", lines[i].strip())
        seq += 1
        recs.append(rec(no, seq, f, out["instansi"], halaman=halaman_before(lines, i),
                        target="LAMPIRAN_URUSAN", bidang=None, sub=None,
                        substansi=title, masalah=None, saran=body, norma=body))
    return recs


def atomize_sections(no, out, lines, f, start_seq):
    """Fallback: atomize narrative '## N. Title' recommendation sections (mis. Bappenas)."""
    recs, seq = [], start_seq
    idx = [i for i, ln in enumerate(lines) if re.match(r"^##\s+\d+\.\s", ln.strip())]
    for k, i in enumerate(idx):
        end = idx[k + 1] if k + 1 < len(idx) else len(lines)
        title = lines[i].strip()[3:].strip()
        body = "\n".join(lines[i + 1:end]).strip()
        if len(norm(body)) < 20:
            continue
        seq += 1
        recs.append(rec(no, seq, f, out["instansi"], halaman=halaman_before(lines, i),
                        target="BATANG_TUBUH", bidang=None, sub=None,
                        rujukan_pasal=title, substansi=title,
                        masalah=None, saran=body, norma=body))
    return recs


def build(cfg):
    global KODE, KATEGORI
    KODE = cfg.get("kode", "SARM-KL")
    KATEGORI = cfg.get("kategori", "K/L")
    out = {"no": cfg["no"], "short": cfg["short"], "kode": KODE}
    out["front"] = cfg.get("front", [])
    out["narrative"] = cfg.get("narrative", [])
    out["atomize"] = cfg.get("atomize", [cfg["split"]] if cfg.get("split") else [])
    out["split"] = cfg.get("split")
    files = sorted(set(out["front"] + out["narrative"] + out["atomize"]))
    lines_of, excl = {}, {}
    out["instansi"] = ""
    for f in files:
        fm, body = split_frontmatter(read_text(SRC / f))
        lines_of[f] = body.split("\n")
        excl[f] = set()
        if not out["instansi"]:
            out["instansi"] = instansi_from_fm(fm)
    for f in out["atomize"]:
        for t in scan_tables(lines_of[f]):
            if is_atomizable(t["header"]):
                excl[f].update(range(t["start"], t["end"]))

    records, seq = [], 0
    for f in out["atomize"]:
        for t in scan_tables(lines_of[f]):
            if not is_atomizable(t["header"]):
                continue
            rr = atomize_range(out["no"], out, lines_of[f], t, f, seq)
            seq += len(rr)
            records.extend(rr)
        nn = atomize_numbered(out["no"], out, lines_of[f], f, seq)
        seq += len(nn)
        records.extend(nn)

    fallback_files = list(dict.fromkeys(out["atomize"] + out["narrative"]))
    if not records:
        for f in fallback_files:
            nr = atomize_narrative_numbered(out["no"], out, lines_of[f], f, seq)
            seq += len(nr)
            records.extend(nr)
    if not records:
        for f in fallback_files:
            sr = atomize_sections(out["no"], out, lines_of[f], f, seq)
            seq += len(sr)
            records.extend(sr)

    def clean_prose(f):
        return "\n".join(ln for i, ln in enumerate(lines_of[f]) if i not in excl[f] and ln.strip())

    if out["split"]:
        f = out["split"]
        data_starts = sorted({s for s in excl[f] if (s - 1) not in excl[f]})
        first_tab = min(data_starts, default=len(lines_of[f]))
        first_narr = min([i for i, ln in enumerate(lines_of[f])
                          if ln.strip().startswith("### ") and re.search(r"(LAMPIRAN|MATRIKS|REKOMENDASI|RINGKASAN|IKHTISAR|KAJIAN)", ln, re.I)],
                         default=len(lines_of[f]))
        split_idx = min(first_tab, first_narr)
        p1, p3 = [], []
        for i, ln in enumerate(lines_of[f]):
            if i in excl[f] or not ln.strip():
                continue
            (p1 if i < split_idx else p3).append(ln)
        bagian1, bagian3 = "\n".join(p1).strip(), "\n".join(p3).strip()
    else:
        bagian1 = "\n".join(clean_prose(f) for f in out["front"]).strip()
        bagian3 = "\n".join(clean_prose(f) for f in out["narrative"]).strip()

    out["records"], out["bagian1"], out["bagian3"], out["source_files"] = records, bagian1, bagian3, files
    return out


# ---- render ----------------------------------------------------------------
def render(out):
    r = out["records"]
    L = [f"# Data Olahan Atomik: {out['instansi']}",
         f"> **Kode Dokumen:** `{out['kode']}-{out['no']}` | **Kategori:** {'Pemerintah Daerah' if KATEGORI == 'DAERAH' else 'Kementerian / Lembaga (K/L)'}",
         "> **Berkas Sumber:** " + ", ".join(f"`{f}`" for f in out["source_files"]),
         f"> **Total Butir Usulan Teratomisasi:** {len(r)} butir",
         "> **Prinsip Kurasi:** 100% Verbatim Preserved (Bagian I: Formalitas & Pengantar | Bagian II: Butir Usulan Atomik | Bagian III: Naskah Kajian & Narasi Bebas)",
         "", "---", "",
         "## BAGIAN I: ARSIP FORMALITAS, DISPOSISI & SURAT PENGANTAR (VERBATIM)", "",
         out["bagian1"], "", "---", "",
         "## BAGIAN II: BUTIR-BUTIR USULAN TERATOMISASI (SIAP PEMETAAN UU 23/2014)", ""]
    for it in r:
        hd = (f"Batang Tubuh: {it['rujukan_pasal'] or '-'}" if it["target_uu23"] == "BATANG_TUBUH"
              else f"Lampiran: {it['bidang_urusan'] or '-'} | Sub: {it['sub_bidang_urusan'] or '-'}")
        L.append(f"### 📌 [{it['id_usulan']}] {hd}")
        L.append(f"- **Asal Instansi**: {it['asal_instansi']}")
        L.append(f"- **Rujukan Sumber**: `{it['dokumen_sumber']}` ({it['halaman_sumber'] or '-'})")
        L.append(f"- **Tipe Perubahan**: `{it['tipe_perubahan']}`")
        if it.get("pindah_ke"):
            L.append(f"- **Arah Pindah**: {it['pindah_ke']}")
        if it["isu_strategis"]:
            L.append("- **Isu Strategis**: " + ", ".join(f"`{x}`" for x in it["isu_strategis"]))
        L.append("")
        if it.get("substansi_sumber"):
            L += ["#### Substansi Sumber (Verbatim)", it["substansi_sumber"], ""]
        if it.get("pokok_masalah"):
            L += ["#### 1. Pokok Permasalahan & Urgensi", it["pokok_masalah"], ""]
        if it.get("bunyi_rekomendasi_saran"):
            L += ["#### 2. Bunyi Rekomendasi / Saran Kebijakan", it["bunyi_rekomendasi_saran"], ""]
        if it.get("usulan_norma_baru") and it["usulan_norma_baru"] != it.get("bunyi_rekomendasi_saran"):
            L += ["#### 3. Usulan Rumusan Norma Baru (Verbatim Legal Text)", "```text", it["usulan_norma_baru"], "```", ""]
        if any([it.get("kewenangan_pusat"), it.get("kewenangan_provinsi"), it.get("kewenangan_kab_kota")]):
            L += ["#### 4. Matriks Pembagian Urusan Konkuren",
                  "| Tingkat Pemerintahan | Usulan Rumusan Kewenangan |", "| :--- | :--- |",
                  f"| **Pemerintah Pusat** | {it.get('kewenangan_pusat') or '-'} |",
                  f"| **Pemerintah Daerah Provinsi** | {it.get('kewenangan_provinsi') or '-'} |",
                  f"| **Pemerintah Daerah Kab/Kota** | {it.get('kewenangan_kab_kota') or '-'} |", ""]
        if it.get("kolom_tambahan"):
            L += ["#### 5. Kolom Tambahan Matriks (Verbatim)", it["kolom_tambahan"], ""]
        L += ["---", ""]
    L += ["## BAGIAN III: NASKAH KAJIAN, TELAAH YURIDIS & NARASI BEBAS (VERBATIM)", "", out["bagian3"], ""]
    return "\n".join(L)


def validate(src_text, rendered, jsonl_text, lines):
    out_norm = norm(rendered) + norm(jsonl_text)
    ml = [ln.strip()[:90] for ln in src_text.split("\n")
          if len(norm(ln.strip())) >= 20 and not ln.strip().startswith("|")
          and not (set(ln.strip()) <= set("-: ")) and norm(ln.strip()) not in out_norm]
    hdr = {norm(c) for t in scan_tables(lines) for c in t["header"] if len(norm(c)) >= 6}
    mc = []
    for ln in src_text.split("\n"):
        if not ln.strip().startswith("|") or is_sep(ln):
            continue
        for c in split_row(ln):
            nc = norm(c)
            if len(nc) >= 12 and nc not in hdr and nc not in out_norm:
                mc.append(c[:90])
    return ml, mc


def main():
    global SRC
    squad = sys.argv[1] if len(sys.argv) > 1 else "2"
    outputs, jsonl_name, md_dir_name = OUTPUTS[squad]
    SRC = BASE / ("storage/reports/saran_masukan_daerah_extracted" if md_dir_name == "daerah"
                  else "storage/reports/saran_masukan_kl_extracted")
    JSONL = JSON_DIR / jsonl_name
    md_dir = OUT / "markdown" / md_dir_name
    md_dir.mkdir(parents=True, exist_ok=True)
    JSON_DIR.mkdir(parents=True, exist_ok=True)
    all_records, summary = [], []
    for cfg in outputs:
        if md_dir_name == "daerah":
            cfg.setdefault("kode", "SARM-DAERAH")
            cfg.setdefault("kategori", "DAERAH")
        out = build(cfg)
        md = render(out)
        fname = f"{cfg.get('kode', 'SARM-KL').replace('-', '_')}_{cfg['no']}_{cfg['short']}_clean.md"
        (md_dir / fname).write_text(md, encoding="utf-8")
        all_records.extend(out["records"])
        jt = "\n".join(json.dumps(r, ensure_ascii=False) for r in out["records"])
        ml = mc = 0
        for f in out["source_files"]:
            st = read_text(SRC / f)
            _, b = split_frontmatter(st)
            a, c = validate(st, md, jt, b.split("\n"))
            ml += len(a)
            mc += len(c)
        summary.append((cfg["no"], cfg["short"], len(out["records"]), ml, mc))

    with open(JSONL, "w", encoding="utf-8") as f:
        for r in all_records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"=== REKAP ATOMISASI SQUAD {squad} ({md_dir_name.upper()}) ===")
    print(f"{'NO':>3} | {'NAMA':<20} | {'BUTIR':>6} | {'LIN':>5} | {'SEL':>5}")
    for no, sh, n, ml, mc in summary:
        print(f"{no:>3} | {sh:<20} | {n:>6} | {ml:>5} | {mc:>5}")
    print(f"TOTAL BUTIR: {len(all_records)}")
    print(f"JSONL: {JSONL} ({JSONL.stat().st_size} bytes)")
    print("ENUM guard:", "OK" if all(r["tipe_perubahan"] in ENUM_TIPE for r in all_records) else "VIOLATION")
    print("ID guard  :", "OK" if all(re.fullmatch(r"SARM-(DAERAH|KL)-\d{2}-\d{3}", r["id_usulan"]) for r in all_records) else "VIOLATION")
    return 0


if __name__ == "__main__":
    sys.exit(main())
