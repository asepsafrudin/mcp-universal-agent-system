#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Enrichment `bidang_urusan` pada dataset atomik saran & masukan UU 23/2014.

Latar belakang: 184 dari 383 record LAMPIRAN_URUSAN pada master atomik memiliki
`bidang_urusan` KOSONG (bidang hilang saat ekstraksi). Skrip ini menurunkan kembali
bidang secara deterministik bertingkat dari berkas sumber bersih + baseline UU 23/2014:

    Tier 1  sub-baseline     : sub_bidang_urusan -> sub-urusan resmi UU 23/2014 (baseline).
    Tier 2  sub-section      : sub_bidang_urusan ditemukan di dalam teks seksi "BIDANG X" sumber.
    Tier 3  doc-single       : dokumen hanya menyinggung satu bidang (dari heading seksi).
    Tier 4  keyword          : kata kunci substantif (pokok_masalah/usulan/sub).
    Tier 5  instansi         : kata kunci nama instansi/dokumen (mis. "Perumahan" -> D).

Idempoten: hanya mengisi record yang `bidang_urusan`-nya kosong. Menulis kembali master
kanonik (dengan cadangan .bak) + laporan audit.

Pemakaian:
    python3 scripts/enrich_sarmak_bidang.py
"""

import json
import os
import re
import shutil
from collections import Counter, defaultdict
from difflib import SequenceMatcher

BASE = "/home/aseps/MCP"
MASTER_JSON = f"{BASE}/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
MASTER_JSONL = f"{BASE}/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl"
LAMPIRAN_BASELINE = f"{BASE}/storage/reports/matriks_komparasi_lampiran_uu23.json"
DAERAH_DIR = f"{BASE}/storage/reports/saran_masukan_daerah_extracted"
KL_DIR = f"{BASE}/storage/reports/saran_masukan_kl_extracted"
REPORT_MD = f"{BASE}/storage/reports/audit_derivasi_bidang_v4.md"


# ---------- normalisasi ----------
def strip_html(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", str(s or ""))).strip()


def norm(s):
    t = re.sub(r"[^A-Z0-9 ]", " ", strip_html(s).upper()).strip()
    t = re.sub(r"^(SUB\s*URUSAN|SUB\s*BIDANG|SUB)\s+", "", t)
    t = re.split(r"\s*CATATAN\b", t)[0]
    return re.sub(r"\s+", " ", t).strip()


def display_name(name):
    return " ".join(w if w in {"DAN", "ATAU", "DI", "KE"} and False else w.capitalize()
                    for w in str(name).split())


# Alias bidang tak-standar -> kode huruf.
ALIAS = {
    "EKONOMI KREATIF": "Z", "KESEHATAN HEWAN DAN KESEHATAN MASYARAKAT VETERINER": "AA",
    "KEAMANAN SIBER DAN SANDI": "U", "KEAMANAN SIBER DAN PERSANDIAN": "U",
    "KOMUNIKASI DAN INFORMASI": "P", "PERUMAHAN RAKYAT DAN KAWASAN PERMUKIMAN": "D",
    "PEMUDA DAN OLAHRAGA": "S", "KEOLAHRAGAAN": "S", "KEPEMUDAAN": "S", "KEPRAMUKAAN": "S",
    "PEMAJUAN MASYARAKAT ADAT": "K", "PENANGGULANGAN BENCANA": "E",
    "PENYELENGGARAAN PENATAAN RUANG": "C",
}

# Override instansi (otoritatif): instansi yang mendeklarasikan bidang di luar 32 urusan UU 23/2014.
# KP2MI (bidang usulan "Pekerja Migran Indonesia") -> disauhkan ke Tenaga Kerja (G).
INSTANSI_BIDANG_OVERRIDE = [
    (r"pelindungan pekerja migran|pekerja migran indonesia|\bp2mi\b|\bbp2mi\b", "G"),
]

# Kata kunci substantif -> kode (Tier keyword).
KEYWORDS = [
    (r"kehutanan|kawasan hutan|perhutanan|\bkph\b|hasil hutan|hutan\b", "BB"),
    (r"sampah|limbah|pencemaran|iklim|lingkungan|amdal|pplh|\bb3\b|karhutla|gambut|ekosistem esensial", "K"),
    (r"perumahan|permukiman|rumah\b|mbr|kumuh|\bpsu\b", "D"),
    (r"pertanahan|tanah\b|agraria|ulayat|redistribusi", "J"),
    (r"tenaga kerja|pekerja|migran|\bpmi\b|p2mi|upah\b|vokasi|satu atap|pelatihan kerja", "G"),
    (r"pertanian|peternakan|tanaman|hortikultura|veteriner|karantina|\bpangan\b", "AA"),
    (r"perdagangan|ekspor|impor|konsumen|metrologi|tera ulang|niaga", "DD"),
    (r"perikanan|kelautan|nelayan|laut|pesisir|pulau", "Y"),
    (r"pariwisata|ekonomi kreatif|\bfilm\b|kriya|kuliner", "Z"),
    (r"kependudukan|keluarga berencana|stunting|bkkbn", "N"),
    (r"pendidikan|sekolah|dikdasmen|kurikulum|\bguru\b", "A"),
    (r"kesehatan|rumah sakit|puskesmas|farmasi|\bbpom\b", "B"),
    (r"komunikasi|informatika|digital|spbe|\bsipd\b|\bpdn\b", "P"),
    (r"perhubungan|perkeretaapian|angkutan|pelabuhan|bandara", "O"),
    (r"pekerjaan umum|penataan ruang|irigasi|\bjalan\b|\bdas\b|sumber daya air", "C"),
    (r"kepemudaan|olahraga|pramuka", "S"),
    (r"kebudayaan|cagar budaya|kesenian|museum", "V"),
    (r"statistik|satu data|regsosek", "T"),
    (r"kearsipan|arsip|\banri\b", "X"),
    (r"perpustakaan|pustakawan|literasi", "W"),
    (r"persandian|\bsandi\b|siber|\bbssn\b", "U"),
    (r"penanaman modal|investasi|perizinan berusaha|\boss\b|dpmptsp", "R"),
    (r"koperasi|\bukm\b|umkm", "Q"),
    (r"energi|mineral|batubara|tambang|ketenagalistrikan|listrik|migas|esdm|panas bumi|geotermal", "CC"),
    (r"perindustrian|\bindustri\b", "EE"),
    (r"transmigrasi", "FF"),
    (r"sosial|bansos|kemiskinan|disabilitas|ppks", "F"),
    (r"pemberdayaan masyarakat|\bdesa\b|apbdes", "M"),
    (r"perempuan|perlindungan anak", "H"),
]

# Kata kunci nama instansi/dokumen -> kode (Tier instansi).
AGENCY = [
    (r"perumahan|kawasan permukiman", "D"), (r"ketenagakerjaan|pekerja migran|\bpmi\b|\bp2mi\b", "G"),
    (r"kelautan|perikanan|\bkkp\b", "Y"), (r"pertanian|\bpangan\b", "AA"),
    (r"perdagangan|konsumen", "DD"), (r"ekonomi kreatif|pariwisata", "Z"),
    (r"kependudukan|keluarga berencana|bkkbn", "N"), (r"komunikasi|digital|kominfo|komdigi", "P"),
    (r"pendidikan|dikdasmen", "A"), (r"kesehatan|\bbpom\b", "B"), (r"sosial|kemensos", "F"),
    (r"arsip|anri", "X"), (r"perhubungan|kemenhub", "O"), (r"pemuda|olahraga|kemenpora", "S"),
    (r"agraria|pertanahan", "J"), (r"lingkungan hidup|kehutanan", "K"),
    (r"bappenas|perencanaan pembangunan", "R"), (r"pertahanan|kemhan", "E"),
]


def load_baseline():
    with open(LAMPIRAN_BASELINE, "r", encoding="utf-8") as f:
        data = json.load(f)
    canon, sub2kode, kode2name = {}, {}, {}
    for b in data.get("data_komparasi", []):
        if b.get("is_new_bidang"):
            continue
        kode = (b.get("kode") or "").upper().strip()
        nama = (b.get("nama_bidang") or "").strip()
        canon[norm(nama)] = kode
        kode2name[kode] = nama
        for s in b.get("sub_urusan_list", []):
            sub2kode.setdefault(norm(s.get("nama_sub_urusan")), kode)
    return canon, sub2kode, kode2name


def name_to_kode(nm, canon):
    n = norm(nm)
    n = re.sub(r"^(KEWENANGAN|URUSAN|PEMBAGIAN URUSAN PEMERINTAHAN|PEMERINTAHAN)\s+", "", n).strip()
    if not n:
        return None
    if n in canon:
        return canon[n]
    if n in ALIAS:
        return ALIAS[n]
    parts = re.split(r"\s+DAN\s+", n)
    if len(parts) > 1:
        ks = {name_to_kode(p, canon) for p in parts if p.strip()}
        ks.discard(None)
        return ks.pop() if len(ks) == 1 else None
    best, bs = None, 0.0
    for k, v in canon.items():
        sc = SequenceMatcher(None, n, k).ratio()
        if sc > bs:
            bs, best = sc, v
    return best if bs >= 0.85 else None


def sections_with_text(raw, canon):
    offs, off = [], 0
    for ln in raw.splitlines(keepends=True):
        m = re.match(r"^\s*#{1,6}\s*(.*)$", ln)
        if m and re.search(r"\bBIDANG\b", m.group(1), re.I):
            seg = re.split(r"\bBIDANG\b", m.group(1), flags=re.I)[-1]
            seg = re.sub(r"\(.*?\)", " ", seg)
            seg = re.sub(r"[*#:]", " ", seg).strip()
            offs.append((off, name_to_kode(seg, canon), seg))
        off += len(ln)
    secs = []
    for i, (o, k, nm) in enumerate(offs):
        end = offs[i + 1][0] if i + 1 < len(offs) else len(raw)
        secs.append({"kode": k, "name": nm, "norm": norm(raw[o:end])})
    return secs


def kw_from(text, table):
    t = text.lower()
    for pat, k in table:
        if re.search(pat, t):
            return k
    return None


def derive(rec, secs, doc_kode, sub2kode):
    sv = norm(rec.get("sub_bidang_urusan"))
    if sv and sv in sub2kode:
        return sub2kode[sv], "sub-baseline"
    if sv:
        for s in secs:
            if s["kode"] and sv[:30] in s["norm"]:
                return s["kode"], "sub-section"
    if doc_kode:
        return doc_kode, "doc-single"
    # Keyword: utamakan TOPIK (pokok_masalah + sub) agar tidak tertipu sebutan instansi di teks usulan.
    topic = strip_html(rec.get("pokok_masalah")) + " " + strip_html(rec.get("sub_bidang_urusan"))
    k = kw_from(topic, KEYWORDS)
    if not k:
        blob = topic + " " + strip_html(rec.get("bunyi_rekomendasi_saran")) + " " + strip_html(rec.get("usulan_norma_baru"))
        k = kw_from(blob, KEYWORDS)
    if k:
        return k, "keyword"
    k = kw_from(strip_html(rec.get("asal_instansi")) + " " + (rec.get("dokumen_sumber") or ""), AGENCY)
    if k:
        return k, "instansi"
    return None, "unresolved"


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Enrichment bidang_urusan dataset atomik UU 23/2014.")
    ap.add_argument("--dry-run", action="store_true", help="Hitung & tampilkan tanpa menulis master.")
    args = ap.parse_args()

    with open(MASTER_JSON, "r", encoding="utf-8") as f:
        records = json.load(f)
    canon, sub2kode, kode2name = load_baseline()

    # Section index per dokumen_sumber (dimuat malas).
    secs_cache = {}

    def get_secs(doc):
        if doc not in secs_cache:
            p = os.path.join(DAERAH_DIR, doc)
            if not os.path.exists(p):
                p = os.path.join(KL_DIR, doc)
            raw = open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""
            secs_cache[doc] = sections_with_text(raw, canon)
        return secs_cache[doc]

    stats = Counter()
    unresolved = []
    per_doc = defaultdict(Counter)

    # Override instansi (otoritatif) — mendahului semua tier.
    for rec in records:
        if (rec.get("target_uu23") or "").upper() not in ("LAMPIRAN_URUSAN", "KAJIAN_NARATIF"):
            continue
        inst = strip_html(rec.get("asal_instansi")).lower()
        for pat, kode in INSTANSI_BIDANG_OVERRIDE:
            if re.search(pat, inst):
                rec["bidang_urusan"] = display_name(kode2name.get(kode, kode))
                rec["bidang_derivation"] = "doc-override"
                break

    for rec in records:
        if (rec.get("bidang_urusan") or "").strip():
            continue
        if (rec.get("target_uu23") or "").upper() != "LAMPIRAN_URUSAN":
            continue
        secs = get_secs(rec.get("dokumen_sumber"))
        distinct = {s["kode"] for s in secs if s["kode"]}
        doc_kode = next(iter(distinct)) if len(distinct) == 1 else None
        kode, method = derive(rec, secs, doc_kode, sub2kode)
        if kode:
            rec["bidang_urusan"] = display_name(kode2name.get(kode, kode))
            rec["bidang_derivation"] = method
            if kode not in kode2name:  # kode hasil alias yang tak ada di baseline?
                rec["bidang_urusan"] = display_name(kode)
            stats[method] += 1
            per_doc[rec.get("dokumen_sumber")][(kode, method)] += 1
        else:
            stats["unresolved"] += 1
            unresolved.append((rec.get("id_usulan"), rec.get("dokumen_sumber"),
                               strip_html(rec.get("sub_bidang_urusan")), strip_html(rec.get("pokok_masalah"))))

    # Tulis kembali master (dengan cadangan) + jsonl.
    if not args.dry_run:
        if not os.path.exists(MASTER_JSON + ".bak"):
            shutil.copy2(MASTER_JSON, MASTER_JSON + ".bak")
        with open(MASTER_JSON, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        with open(MASTER_JSONL, "w", encoding="utf-8") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Laporan audit — dihitung dari field `bidang_derivation` agar akurat walau idempoten.
    report_stats = Counter(r["bidang_derivation"] for r in records if r.get("bidang_derivation"))
    if unresolved:
        report_stats["unresolved"] = len(unresolved)
    report_per_doc = defaultdict(Counter)
    for r in records:
        if r.get("bidang_derivation"):
            report_per_doc[r.get("dokumen_sumber")][(r.get("bidang_urusan"), r["bidang_derivation"])] += 1

    lines = ["# Audit Derivasi Bidang — Dataset Atomik UU 23/2014", "",
             f"> **Sumber master:** `{MASTER_JSON}`", f"> **Baseline:** `{LAMPIRAN_BASELINE}`", "",
             "## Rekapitulasi Metode Derivasi", "",
             "| Tier Metode | Jumlah Record |", "| :--- | :---: |"]
    for m, c in report_stats.most_common():
        lines.append(f"| `{m}` | {c} |")
    lines += ["", "## Sebaran per Dokumen Sumber", ""]
    for doc, c in sorted(report_per_doc.items()):
        dist = ", ".join(f"{k}({m})={v}" for (k, m), v in c.most_common())
        lines.append(f"- **`{doc}`**: {dist}")
    if unresolved:
        lines += ["", "## Record Belum Terpetakan (perlu telaah manual)", "",
                  "| id_usulan | dokumen | sub_bidang | pokok_masalah |", "| :--- | :--- | :--- | :--- |"]
        for uid, doc, sub, pk in unresolved:
            lines.append(f"| `{uid}` | {doc} | {sub or '—'} | {(pk or '—')[:80]} |")
    if not args.dry_run:
        with open(REPORT_MD, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))

    total_filled = sum(v for k, v in report_stats.items() if k != "unresolved")
    print(f"✅ Total bidang terderivasi (kumulatif): {total_filled} | unresolved: {report_stats.get('unresolved', 0)}")
    print(f"   Metode: {dict(report_stats)}")
    print(f"💾 Master diperbarui (bak: {MASTER_JSON}.bak)")
    print(f"📄 Laporan: {REPORT_MD}")


if __name__ == "__main__":
    main()
