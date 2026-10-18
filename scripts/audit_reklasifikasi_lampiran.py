#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Audit & klasifikasi ulang kandidat record LAMPIRAN_URUSAN dataset atomik UU 23/2014.

Latar: sebagian record LAMPIRAN_URUSAN tidak berasal dari tabel pembagian sub-urusan,
melainkan dari blok "catatan permasalahan" naratif. Field `sub_bidang_urusan`-nya berisi
label masalah, bukan nomenklatur sub-urusan resmi (mis. "Kekurangan Tenaga Pendidik /
Guru Non-ASN"). Skrip ini mengklasifikasi tiap record dan menuliskan usulan reklasifikasi.

Kelas keluaran:
  - LAMPIRAN_VALID   : sub cocok nomenklatur resmi UU 23/2014 (baseline).
  - USULAN_SUB_BARU  : sub tak cocok baseline tetapi berasal dari tabel (usulan sub baru) — tetap lampiran.
  - KAJIAN_NARATIF   : sub tak cocok & sumbernya naratif (catatan/kajian) — usul pindah target.
  - REVIEW           : tak dapat diputuskan otomatis.

Pemakaian:
    python3 scripts/audit_reklasifikasi_lampiran.py
"""
import importlib.util
import json
import os
import re
from collections import Counter, defaultdict

RANK = {"LAMPIRAN_VALID": 0, "USULAN_SUB_BARU": 1, "KAJIAN_NARATIF": 2, "REVIEW": 3}
RP = "/home/aseps/MCP"
DA = f"{RP}/storage/reports/saran_masukan_daerah_extracted"
KL = f"{RP}/storage/reports/saran_masukan_kl_extracted"
OUT_JSON = f"{RP}/storage/reports/kandidat_reklasifikasi_lampiran_v4.json"
OUT_MD = f"{RP}/storage/reports/kandidat_reklasifikasi_lampiran_v4.md"
ATOMIK_JSON = f"{RP}/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
ATOMIK_JSONL = f"{RP}/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.jsonl"

_spec = importlib.util.spec_from_file_location(
    "gm", f"{RP}/workspace/korespondensi-server/scripts/generate_matriks_komparasi_redline_v4.py")
gm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gm)


def strip(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", str(s or ""))).strip()


def parse_sections(raw):
    marks, off = [], 0
    for ln in raw.splitlines(keepends=True):
        m = re.match(r"^\s*#{1,6}\s*(.*)$", ln)
        if m:
            marks.append((off, strip(m.group(1))))
        off += len(ln)
    return [(h, raw[o:(marks[i + 1][0] if i + 1 < len(marks) else len(raw))]) for i, (o, h) in enumerate(marks)]


def has_subtable(body):
    lines = body.splitlines()
    for i in range(len(lines) - 1):
        if lines[i].lstrip().startswith("|") and re.fullmatch(r"[\s\|:\-]+", (lines[i + 1].strip() or "x")):
            hdr = re.sub(r"[^a-z ]", " ", lines[i].lower())
            if ("sub urusan" in hdr or "sub-urusan" in hdr) and ("pusat" in hdr or "provinsi" in hdr or "no" in hdr):
                return True
    return False


def page_of(s):
    m = re.search(r"(?:hal|halaman)\.?\s*(\d+)", s or "", re.I)
    return int(m.group(1)) if m else None


def locate(rec, secs):
    hs = gm.norm_key(rec.get("halaman_sumber"))
    if hs:
        for h, body in secs:
            hn = gm.norm_key(h)
            if hn and (hn in hs or hs in hn):
                return body
    p = page_of(rec.get("halaman_sumber"))
    if p is not None:
        for h, body in secs:
            if page_of(h) == p:
                return body
    for key in ("sub_bidang_urusan", "pokok_masalah", "usulan_norma_baru"):
        t = strip(rec.get(key))
        for L in (50, 35, 20):
            if len(t) >= L:
                for h, body in secs:
                    if t[:L] in body:
                        return body
    return None


def classify(rec, secs, bmap, cn):
    kode, _ = gm.resolve_bidang(rec, cn, bmap)
    sub = gm.lookup_sub(rec, kode or "", bmap)
    if sub:
        return "LAMPIRAN_VALID", kode, sub["nama"], ["sub_cocok_baseline"]
    raw_sub = strip(rec.get("sub_bidang_urusan"))
    body = locate(rec, secs)
    if body is None:
        return "REVIEW", kode, raw_sub, ["seksi_tak_terlacak"]
    has_tbl = has_subtable(body)
    narratif = bool(re.search(r"catatan permasalahan|kajian sektoral|tidak ada usulan tabel matriks",
                              strip(body), re.I))
    if has_tbl and raw_sub:
        return "USULAN_SUB_BARU", kode, raw_sub, ["seksi_punya_tabel_sub_urusan"]
    reasons = []
    if not raw_sub:
        reasons.append("sub_kosong")
    if narratif:
        reasons.append("sumber_catatan_permasalahan")
    if not has_tbl:
        reasons.append("seksi_tanpa_tabel_sub_urusan")
    # Opsi (a): reklasifikasi hanya bila confidence tinggi (sub_kosong ATAU sumber catatan).
    high_conf = ("sub_kosong" in reasons) or ("sumber_catatan_permasalahan" in reasons)
    return ("KAJIAN_NARATIF" if high_conf else "REVIEW"), kode, raw_sub, reasons or ["tak_diputuskan"]


def main():
    import argparse
    import shutil
    ap = argparse.ArgumentParser(description="Audit & (opsional) terapkan reklasifikasi lampiran atomik.")
    ap.add_argument("--apply", action="store_true",
                    help="Terapkan: tulis kelas_lampiran + geser KAJIAN_NARATIF ke dataset atomik (dengan .bak).")
    args = ap.parse_args()

    records = gm.load_atomik()
    bmap, cn, _ = gm.load_lampiran_baseline()
    lamp = [r for r in records if r.get("target_uu23") == "LAMPIRAN_URUSAN"]

    secs_cache = {}
    rows = []
    for r in lamp:
        doc = r.get("dokumen_sumber")
        if doc not in secs_cache:
            p = os.path.join(DA, doc)
            if not os.path.exists(p):
                p = os.path.join(KL, doc)
            raw = open(p, encoding="utf-8", errors="replace").read() if os.path.exists(p) else ""
            secs_cache[doc] = parse_sections(raw)
        cls, kode, sub, reasons = classify(r, secs_cache[doc], bmap, cn)
        rows.append({"id_usulan": r["id_usulan"], "dokumen_sumber": doc, "bidang": kode,
                     "sub": sub, "kelas_usulan": cls, "alasan": reasons,
                     "halaman_sumber": r.get("halaman_sumber")})

    counts = Counter(row["kelas_usulan"] for row in rows)

    # Terapkan ke dataset atomik (opsi a).
    if args.apply:
        by_id = {r["id_usulan"]: r for r in records}
        moved = 0
        for row in rows:
            rec = by_id[row["id_usulan"]]
            rec["kelas_lampiran"] = row["kelas_usulan"]
            if row["kelas_usulan"] == "KAJIAN_NARATIF":
                rec["target_uu23"] = "KAJIAN_NARATIF"
                moved += 1
        bak = ATOMIK_JSON + ".reklas.bak"
        if not os.path.exists(bak):
            shutil.copy2(ATOMIK_JSON, bak)
        with open(ATOMIK_JSON, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        with open(ATOMIK_JSONL, "w", encoding="utf-8") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print(f"✅ Diterapkan ke dataset atomik: {moved} record → KAJIAN_NARATIF (bak: {bak})")

    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump({"ringkasan": dict(counts), "butir": rows}, f, ensure_ascii=False, indent=2)

    per_doc = defaultdict(Counter)
    for row in rows:
        per_doc[row["dokumen_sumber"]][row["kelas_usulan"]] += 1

    lines = ["# Kandidat Reklasifikasi Record Lampiran — UU 23/2014", "",
             f"> Total record `LAMPIRAN_URUSAN` dianalisis: **{len(rows)}**",
             "> Kebijakan: Opsi (a) — reklasifikasi hanya kandidat *confidence* tinggi "
             "(`sub_kosong` ATAU `sumber_catatan_permasalahan`); sisanya ke REVIEW.", "",
             "## Ringkasan Kelas", "", "| Kelas Usulan | Jumlah |", "| :--- | :---: |"]
    for k in sorted(counts, key=lambda x: RANK.get(x, 9)):
        lines.append(f"| `{k}` | {counts[k]} |")
    lines += ["", "## Sebaran per Dokumen Sumber", "", "| Dokumen | " + " | ".join(RANK) + " |",
              "| :--- | " + " | ".join(":---:" for _ in RANK) + " |"]
    for doc, c in sorted(per_doc.items()):
        lines.append("| `%s` | %s |" % (doc, " | ".join(str(c.get(k, 0)) for k in RANK)))
    kk = [r for r in rows if r["kelas_usulan"] == "KAJIAN_NARATIF"]
    lines += ["", "## Kandidat `KAJIAN_NARATIF` (dipindah)", "",
              "| id_usulan | bidang | sub (label sumber) | alasan |", "| :--- | :---: | :--- | :--- |"]
    for r in kk[:60]:
        lines.append(f"| `{r['id_usulan']}` | {r['bidang']} | {r['sub'][:55] or '—'} | {', '.join(r['alasan'])} |")
    rv = [r for r in rows if r["kelas_usulan"] == "REVIEW"]
    lines += ["", "## Perlu Telaah Manual (`REVIEW`)", "",
              "| id_usulan | bidang | sub | alasan |", "| :--- | :---: | :--- | :--- |"]
    for r in rv[:60]:
        lines.append(f"| `{r['id_usulan']}` | {r['bidang']} | {r['sub'][:50] or '—'} | {', '.join(r['alasan'])} |")
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"Total LAMPIRAN_URUSAN: {len(rows)}")
    for k in sorted(counts, key=lambda x: RANK.get(x, 9)):
        print(f"  {k:16} {counts[k]}")
    print(f"\n💾 {OUT_JSON}\n📄 {OUT_MD}")


if __name__ == "__main__":
    main()
