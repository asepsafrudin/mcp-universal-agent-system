#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""peta_data.py — penyusun payload statistik untuk halaman /peta (pengguna akhir).

Satu sumber logika untuk dua pemakai:
  - `serve/serve_reports.py`  → menyuntik payload saat permintaan (data live)
  - `scripts/build_landing_enduser.py` → menyuntik ke berkas (pratinjau statis)

Payload dihitung dari snapshot `inputs/` yang sudah diproduksi `stage_inputs.py`.
Cache berbasis mtime: berkas berubah → payload dihitung ulang.

Keputusan pemetaan (dokumentasi):
  ALIAS           penggabungan nama bidang yang penulisannya berbeda.
  DISPLAY_BIDANG  nama tampil mengikuti ejaan naskah UU ("pelindungan").
  AMBIGU          nama yang sengaja dibiarkan terbuka, tidak dipetakan.
  TANPA_RECORD_TERMS  kata kunci untuk memeriksa bidang tanpa record.
"""

import html
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
INPUTS = PROJECT / "inputs"
DASHBOARD = PROJECT / "storage/reports/dashboard_status.json"

PASAL_MIN, PASAL_MAX = 1, 411

ALIAS = {
    "KEPEMUDAAN": "KEPEMUDAAN DAN OLAHRAGA",
    "KEOLAHRAGAAN": "KEPEMUDAAN DAN OLAHRAGA",
    "KEPRAMUKAAN": "KEPEMUDAAN DAN OLAHRAGA",
    "KEAMANAN SIBER DAN SANDI": "PERSANDIAN",
    "KEAMANAN SIBER DAN PERSANDIAN": "PERSANDIAN",
    "KOMUNIKASI DAN INFORMASI": "KOMUNIKASI DAN INFORMATIKA",
    "PERUMAHAN RAKYAT DAN KAWASAN PERMUKIMAN": "PERUMAHAN DAN KAWASAN PERMUKIMAN",
    "PENANGGULANGAN BENCANA": "KETENTERAMAN DAN KETERTIBAN UMUM SERTA PERLINDUNGAN MASYARAKAT",
}

AMBIGU = {
    "EKONOMI KREATIF",
    "PEMAJUAN MASYARAKAT ADAT",
    "KESEHATAN HEWAN DAN KESEHATAN MASYARAKAT VETERINER",
}

DISPLAY_BIDANG = {
    "KETENTERAMAN DAN KETERTIBAN UMUM SERTA PERLINDUNGAN MASYARAKAT":
        "KETENTERAMAN DAN KETERTIBAN UMUM SERTA PELINDUNGAN MASYARAKAT",
}

TANPA_RECORD_TERMS = {
    "PANGAN": ["pangan"],
    "PEMBERDAYAAN PEREMPUAN DAN PELINDUNGAN ANAK": ["perempuan", "perlindungan anak"],
    "PENANAMAN MODAL": ["penanaman modal", "investasi"],
}

KONJUNGSI = {"dan", "serta", "atau", "di", "ke", "dari", "yang", "untuk"}
TERM_UMUM = {"PEMBERDAYAAN", "PENYELENGGARAAN", "URUSAN", "PEMERINTAHAN", "BIDANG",
             "DAN", "SERTA", "LAIN", "KEPALA", "DAERAH"}

_CACHE = {"key": None, "payload": None}


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").strip()).upper()


def _clean(s):
    s = re.sub(r"\*+", "", str(s or ""))
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"\([^)]*\)", " ", s)
    s = s.replace("/", " ").replace("-", " ").replace("&", " dan ")
    s = re.sub(r"[^A-Za-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def _canon_instansi(n):
    s = (n or "").lower().strip()
    s = re.sub(r"\s*\([^)]*\)", "", s)
    s = re.sub(r"[,\s]+(?:republik indonesia|ri|r\.i\.)\s*$", "", s)
    return re.sub(r"\s+", " ", s).strip()


_RE_BR = re.compile(r"<br\s*/?>", re.I)
_RE_BLOCK = re.compile(r"</(p|div|li|tr|h[1-6])\s*>", re.I)
_RE_TAG = re.compile(r"<[^>]+>")
_RE_MDLINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_RE_MDBOLD = re.compile(r"(\*\*|__)(.+?)\1", re.S)
_RE_MDITAL = re.compile(r"(?<!\*)\*\s?([^*\n]+?)\s?\*(?!\*)")
_RE_MARKER = re.compile(r"^(?:\u2022|\d+[.)]|[a-zA-Z][.)]|\([a-zA-Z0-9]+\))\s")
_RE_MDHEAD = re.compile(r"(?m)^\s*#{1,6}\s*")
_RE_MDUL = re.compile(r"(?m)^\s*[-*+]\s+")
_RE_MDHR = re.compile(r"(?m)^\s*(?:-{3,}|\*{3,}|_{3,})\s*$")
_RE_MDBQ = re.compile(r"(?m)^\s*>\s?")
_RE_PIPE = re.compile(r"(?m)^\s*\|.*\|\s*$")


def _bersihkan(teks, maks=None):
    """Bersihkan sisa HTML/Markdown agar terbaca sebagai prosa."""
    t = str(teks or "")
    t = _RE_BR.sub("\n", t)
    t = _RE_BLOCK.sub("\n", t)
    t = _RE_TAG.sub("", t)
    t = _RE_MDLINK.sub(r"\1", t)
    t = _RE_MDBOLD.sub(r"\2", t)
    t = _RE_MDITAL.sub(r"\1", t)
    t = _RE_MDHEAD.sub("", t)
    t = _RE_MDHR.sub("", t)
    t = _RE_MDBQ.sub("", t)
    t = _RE_PIPE.sub("", t)
    t = _RE_MDUL.sub("\u2022 ", t)
    t = t.replace("`", "")
    t = html.unescape(t)
    t = t.replace("\u00a0", " ")
    t = re.sub(r"[ \t]+", " ", t)

    # Reflow: gabungkan baris hasil ekstraksi PDF menjadi paragraf utuh.
    # Baris kosong = batas paragraf; penanda daftar (a. / 1. / •) memulai baris baru.
    paras, buf = [], []
    for raw in t.split("\n"):
        baris = raw.strip()
        if not baris:
            if buf:
                paras.append(" ".join(buf)); buf = []
            continue
        if _RE_MARKER.match(baris):
            if buf:
                paras.append(" ".join(buf)); buf = []
            buf = [baris]
        else:
            buf.append(baris)
    if buf:
        paras.append(" ".join(buf))
    t = "\n".join(p for p in paras if p).strip()

    if maks and len(t) > maks:
        t = t[:maks].rstrip() + "…"
    return t


_KOSONG = {"-", "\u2014", "\u2013", "none", "null", "n/a", "tidak ada"}


def _isi(teks, maks=None):
    t = _bersihkan(teks, maks)
    return "" if t.strip().lower() in _KOSONG else t


def _nice(nama):
    kata = []
    for i, w in enumerate(str(nama).split()):
        lw = w.lower()
        kata.append(lw if (i > 0 and lw in KONJUNGSI) else lw.capitalize())
    return " ".join(kata)


def _bidang_label(canon):
    return _nice(DISPLAY_BIDANG.get(canon, canon))


def _sub_label(raw):
    label = re.sub(r"\*+", "", str(raw or ""))
    label = re.sub(r"<[^>]+>", " ", label)
    label = re.sub(r"\s+", " ", label).strip()
    if not label:
        return "(nama tidak tercatat)"
    if label == label.upper():
        return _nice(label)
    return label


def _scope_label(r):
    teks = _norm(" ".join(str(r.get(f) or "") for f in
                         ("pokok_masalah", "usulan_norma_baru", "bunyi_rekomendasi_saran",
                          "substansi_sumber")))
    bid = (r.get("bidang_urusan") or "").strip()
    if "TELAH SELESAI PADA HALAMAN" in teks:
        return "Lanjutan (tanpa substansi baru)"
    if not bid:
        if "NOMENKLATUR" in teks:
            return "Lintas bidang — nomenklatur Lampiran"
        return "Lintas bidang"
    if "SUB URUSAN BARU" in teks or "SUB URUSAN:" in teks:
        return "Seluruh sub-urusan bidang"
    if "PEMBAGIAN URUSAN PEMERINTAHAN BIDANG" in teks:
        return "Tingkat bidang (nama bidang)"
    return "Belum dipetakan ke sub-urusan"


def _display_instansi(nama):
    n = str(nama or "")
    if n and n == n.upper():
        return " / ".join(_nice(seg) for seg in n.split("/") if seg.strip())
    return n


def _terms_for(nama_bidang):
    if nama_bidang in TANPA_RECORD_TERMS:
        return TANPA_RECORD_TERMS[nama_bidang]
    return [w.lower() for w in re.findall(r"[A-Z]{5,}", nama_bidang) if w not in TERM_UMUM]


def _pasal_refs(text):
    return {int(m) for m in re.findall(r"Pasal\s+(\d+)", str(text or ""))
            if PASAL_MIN <= int(m) <= PASAL_MAX}


def _bab_refs(text):
    return set(re.findall(r"BAB\s+([IVXLC]+)", str(text or "")))


def _load_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _sumber():
    return [INPUTS / "master/sarmak_master_atomik.json",
            INPUTS / "master/sarmak_master_atomik.jsonl",
            INPUTS / "naskah/uu23_2014_naskah_asli.json",
            INPUTS / "baseline/matriks_komparasi_lampiran_uu23.json",
            DASHBOARD]


def build():
    semua = _load_jsonl(INPUTS / "master/sarmak_master_atomik.jsonl")
    recs = [r for r in semua if (r.get("status_record") or "AKTIF") == "AKTIF"]
    status = Counter(r.get("status_record") or "AKTIF" for r in semua)
    naskah = json.loads((INPUTS / "naskah/uu23_2014_naskah_asli.json").read_text(encoding="utf-8"))
    baseline = json.loads((INPUTS / "baseline/matriks_komparasi_lampiran_uu23.json")
                          .read_text(encoding="utf-8"))["data_komparasi"]
    lam = [r for r in recs if r.get("target_uu23") == "LAMPIRAN_URUSAN"]

    bab_rows = []
    for b in naskah["bab_list"]:
        nos = [p["nomor"] for p in b["pasal_list"]]
        bab_rows.append({"no": b["nomor"].replace("BAB ", "").strip(),
                         "judul": b["judul"],
                         "n_pasal": b.get("jumlah_pasal") or len(nos),
                         "lo": min(nos) if nos else None,
                         "hi": max(nos) if nos else None})

    per_rec = {r["id_usulan"]: {"ps": _pasal_refs(r.get("rujukan_pasal")),
                                "bs": _bab_refs(r.get("rujukan_pasal"))} for r in recs}

    hist = Counter()
    for v in per_rec.values():
        for p in v["ps"]:
            hist[p] += 1

    for b in bab_rows:
        ids = set()
        for rid, v in per_rec.items():
            if v["bs"] and not v["ps"] and b["no"] in v["bs"]:
                ids.add(rid)
            elif v["ps"] and b["lo"] is not None and any(b["lo"] <= p <= b["hi"] for p in v["ps"]):
                ids.add(rid)
        b["n_usulan"] = len(ids)
        b["n_pasal_tersentuh"] = len([p for p in hist
                                      if b["lo"] is not None and b["lo"] <= p <= b["hi"]])

    det = defaultdict(lambda: {"n": 0, "inst": set(), "tipe": Counter(), "sample": None})
    for r in recs:
        for p in _pasal_refs(r.get("rujukan_pasal")):
            d = det[p]
            d["n"] += 1
            d["inst"].add(r.get("asal_instansi"))
            d["tipe"][r.get("tipe_perubahan")] += 1
            if d["sample"] is None and (r.get("pokok_masalah") or "").strip():
                d["sample"] = {"masalah": _bersihkan(r["pokok_masalah"], 280),
                               "instansi": r.get("asal_instansi"),
                               "sumber": r.get("halaman_sumber")}
    top_pasal = [{"pasal": p, "n": n,
                  "instansi_n": len([x for x in det[p]["inst"] if x]),
                  "tipe": det[p]["tipe"].most_common(1)[0][0] if det[p]["tipe"] else None,
                  "sample": det[p]["sample"]}
                 for p, n in sorted(hist.items(), key=lambda kv: (-kv[1], kv[0]))[:5]]

    grp = defaultdict(lambda: {"n": 0, "docs": set(), "kat": None, "variants": set()})
    for r in recs:
        nm = (r.get("asal_instansi") or "").strip()
        g = grp[_canon_instansi(nm)]
        g["n"] += 1
        g["kat"] = r.get("kategori_sumber")
        g["docs"].add(r.get("dokumen_sumber"))
        g["variants"].add(nm)

    def pack(kat):
        rows = []
        for g in grp.values():
            if g["kat"] != kat:
                continue
            best = sorted(g["variants"], key=lambda s: (len(s), s))[0]
            rows.append({"nama": _display_instansi(best), "n": g["n"],
                         "n_dok": len(g["docs"]), "varian": len(g["variants"])})
        return sorted(rows, key=lambda x: (-x["n"], x["nama"]))

    daerah, kl = pack("DAERAH"), pack("K/L")

    official = {x["nama_bidang"] for x in baseline if x.get("kode") != "LINTAS_BIDANG"}
    official_sub = {_clean(su["nama_sub_urusan"]) for b in baseline
                    for su in (b.get("sub_urusan_list") or []) if su.get("nama_sub_urusan")}

    def bid(rec):
        k = _norm(rec.get("bidang_urusan"))
        return ALIAS.get(k, k)

    bcnt = Counter(bid(r) for r in lam)
    n_tanpa_bidang = bcnt.pop("", 0)
    bidang_rows = sorted(
        [{"nama": k, "label": _bidang_label(k), "n": v,
          "resmi": k in official, "ambigu": k in AMBIGU}
         for k, v in bcnt.items()],
        key=lambda x: (-x["n"], x["nama"]))

    sub_agg = defaultdict(lambda: {"perubahan": 0, "baru": 0, "bidang": None, "label": None})
    for r in lam:
        if _clean(r.get("sub_bidang_urusan")):
            k = _clean(r.get("sub_bidang_urusan"))
            label = _sub_label(r.get("sub_bidang_urusan"))
        else:
            label = _scope_label(r)
            k = "scope::" + label + "::" + (r.get("bidang_urusan") or "")
        a = sub_agg[k]
        if r.get("tipe_perubahan") == "PENAMBAHAN_BARU":
            a["baru"] += 1
        else:
            a["perubahan"] += 1
        if a["label"] is None or len(label) < len(a["label"]):
            a["label"] = label
        a["bidang"] = bid(r)
    sub_rows = [{"key": k, "label": v["label"], "bidang": v["bidang"],
                 "perubahan": v["perubahan"], "baru": v["baru"]} for k, v in sub_agg.items()]

    sub_baru = sorted(
        [{"label": x["label"], "bidang": _bidang_label(x["bidang"]) if x["bidang"] else "",
          "n": x["baru"], "jenis": "penambahan" if x["key"] in official_sub else "baru"}
         for x in sub_rows if x["baru"] > 0],
        key=lambda y: (y["jenis"] != "baru", y["label"]))
    sub_perubahan = sorted(
        [{"label": x["label"], "bidang": _bidang_label(x["bidang"]) if x["bidang"] else "",
          "n": x["perubahan"]}
         for x in sub_rows if x["perubahan"] > 0],
        key=lambda y: (-y["n"], y["label"]))[:10]

    def blob(r):
        return _norm(" ".join(str(r.get(f) or "") for f in
                              ("sub_bidang_urusan", "pokok_masalah", "usulan_norma_baru",
                               "bunyi_rekomendasi_saran")))

    tanpa = []
    for nm in sorted(official):
        n_lam = sum(1 for r in lam if bid(r) == nm)
        if n_lam:
            continue
        terms = _terms_for(nm)
        b = next(x for x in baseline if x["nama_bidang"] == nm)
        items = (b.get("usulan_daerah_bidang") or []) + (b.get("usulan_kl_bidang") or [])
        tanpa.append({
            "nama": _bidang_label(nm),
            "resmi": nm,
            "n_lampiran": n_lam,
            "n_lain": sum(1 for r in recs if bid(r) == nm
                          and r.get("target_uu23") != "LAMPIRAN_URUSAN"),
            "n_lam_teks": sum(1 for r in lam if any(t in blob(r) for t in terms)),
            "n_semua": sum(1 for r in recs if any(
                t in (blob(r) + " " + _norm(" ".join(r.get("isu_strategis") or []))) for t in terms)),
            "n_baseline": len(items),
            "n_baseline_ontopic": sum(1 for u in items
                                      if any(t in (u.get("substansi") or "").lower() for t in terms)),
        })

    n_pasal_ref = sum(1 for v in per_rec.values() if v["ps"])
    n_bab_only = sum(1 for v in per_rec.values() if v["bs"] and not v["ps"])
    lint = {}
    if DASHBOARD.exists():
        kualitas = json.loads(DASHBOARD.read_text(encoding="utf-8")).get("kualitas", {})
        lint = {"ok": bool(kualitas.get("lint_master", {}).get("ok")),
                "pesan": str(kualitas.get("lint_master", {}).get("pesan", "")).strip()}
    import hashlib
    return {
        "generated_at": json.loads(DASHBOARD.read_text(encoding="utf-8"))["generated_at"] if DASHBOARD.exists() else None,
        "master_sha256": hashlib.sha256(
            (INPUTS / "master/sarmak_master_atomik.json").read_bytes()).hexdigest()[:16],
        "total_record": len(semua),
        "total_aktif": len(recs),
        "n_nonaktif": len(semua) - len(recs),
        "n_digabung": status.get("DIGABUNG", 0),
        "n_fragmen": status.get("FRAGMEN", 0),
        "total_dokumen": len({r.get("dokumen_sumber") for r in recs}),
        "total_instansi": len(grp),
        "n_daerah": len(daerah), "n_kl": len(kl),
        "n_daerah_kat": sum(x["n"] for x in daerah),
        "n_kl_kat": sum(x["n"] for x in kl),
        "record_pasal": n_pasal_ref, "record_bab_only": n_bab_only,
        "record_tanpa_rujukan": len(recs) - n_pasal_ref - n_bab_only,
        "pasal_unik": len(hist), "pasal_max": max(hist.values()) if hist else 0,
        "bab_total": len(bab_rows),
        "lapisan": dict(Counter(r.get("target_uu23") for r in recs)),
        "tipe": dict(Counter(r.get("tipe_perubahan") for r in recs).most_common(8)),
        "bab": bab_rows,
        "pasal_hist": {str(k): v for k, v in sorted(hist.items())},
        "top_pasal": top_pasal,
        "instansi_daerah": daerah, "instansi_kl": kl,
        "lampiran": {
            "n": len(lam),
            "n_daerah": sum(1 for r in lam if r.get("kategori_sumber") == "DAERAH"),
            "n_kl": sum(1 for r in lam if r.get("kategori_sumber") == "K/L"),
            "n_instansi": len({r.get("asal_instansi") for r in lam}),
            "n_sub": len({_clean(r.get("sub_bidang_urusan")) for r in lam}),
            "n_bidang": len(bidang_rows),
            "n_resmi": sum(1 for x in bidang_rows if x["resmi"]),
            "n_bidang_resmi_total": len(official),
            "n_bidang_baru": sum(1 for x in bidang_rows if not x["resmi"]),
            "n_usulan_bidang_baru": sum(x["n"] for x in bidang_rows if not x["resmi"]),
            "bidang": bidang_rows,
            "sub_baru": sub_baru,
            "sub_perubahan": sub_perubahan,
            "n_sub_unik": len(sub_rows),
            "n_usulan_perubahan": sum(x["perubahan"] for x in sub_rows),
            "n_usulan_sub_baru": sum(x["baru"] for x in sub_rows),
            "n_scope": sum(x["perubahan"] + x["baru"] for x in sub_rows
                           if x["key"].startswith("scope::")),
            "scope_summary": sorted(
                [{"label": x["label"], "n": x["perubahan"] + x["baru"]}
                 for x in sub_rows if x["key"].startswith("scope::")],
                key=lambda y: (-y["n"], y["label"])),
            "bidang_tanpa_record": tanpa,
            "n_tanpa_bidang": n_tanpa_bidang,
            "resmi_tanpa_usulan": sorted(official - {x["nama"] for x in bidang_rows}),
        },
        "lint": lint,
    }


def get_payload():
    key = tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in _sumber())
    if _CACHE["key"] != key:
        _CACHE["payload"] = build()
        _CACHE["key"] = key
    return _CACHE["payload"]


def render(template):
    data = json.dumps(get_payload(), ensure_ascii=False, separators=(",", ":"))
    pattern = re.compile(r"const DATA = .*?;\n\nconst LAYER_META", re.S)
    if not pattern.search(template):
        raise ValueError("penanda `const DATA = ...` tidak ditemukan pada templat")
    return pattern.sub(lambda m: "const DATA = " + data + ";\n\nconst LAYER_META", template, count=1)


def inject(page):
    page.write_text(render(page.read_text(encoding="utf-8")), encoding="utf-8")
    return len(json.dumps(get_payload(), ensure_ascii=False, separators=(",", ":")))


# ---------------------------------------------------------------------------
# Drill-down: indeks objek -> daftar usulan
# ---------------------------------------------------------------------------

OBJEK = ("bab", "pasal", "bidang", "sub", "instansi", "dokumen")
URUTAN = ("instansi", "tipe", "id")

_IDX = {"key": None, "idx": None}


def _rekap(r):
    bid = _norm(r.get("bidang_urusan"))
    return {
        "id": r.get("id_usulan"),
        "instansi": r.get("__instansi_tampil") or _display_instansi(r.get("asal_instansi")),
        "dokumen": r.get("dokumen_sumber"),
        "halaman": r.get("halaman_sumber"),
        "target": r.get("target_uu23"),
        "bidang": _bidang_label(ALIAS.get(bid, bid)) if bid else "",
        "sub": r.get("__sub_tampil") or (_sub_label(r.get("sub_bidang_urusan"))
                                          if r.get("sub_bidang_urusan") else ""),
        "tipe": r.get("tipe_perubahan"),
        "masalah": _isi(r.get("pokok_masalah"), 220),
        "norma": _isi(r.get("usulan_norma_baru"), 220),
    }


def _indeks():
    key = tuple(p.stat().st_mtime_ns if p.exists() else 0 for p in _sumber())
    if _IDX["key"] == key:
        return _IDX["idx"]

    semua = _load_jsonl(INPUTS / "master/sarmak_master_atomik.jsonl")
    recs = [r for r in semua if (r.get("status_record") or "AKTIF") == "AKTIF"]
    naskah = json.loads((INPUTS / "naskah/uu23_2014_naskah_asli.json").read_text(encoding="utf-8"))

    bab_range = []
    for b in naskah["bab_list"]:
        nos = [p["nomor"] for p in b["pasal_list"]]
        bab_range.append((b["nomor"].replace("BAB ", "").strip(),
                          min(nos) if nos else None, max(nos) if nos else None))

    # nama instansi & sub-urusan mengikuti bentuk tampil yang dipakai tabel
    inst_map = {}
    for r in recs:
        nm = (r.get("asal_instansi") or "").strip()
        inst_map.setdefault(_canon_instansi(nm), set()).add(nm)
    inst_tampil = {k: _display_instansi(sorted(v, key=lambda s: (len(s), s))[0])
                   for k, v in inst_map.items()}

    sub_map = {}
    for r in recs:
        if r.get("sub_bidang_urusan"):
            sub_map.setdefault(_clean(r["sub_bidang_urusan"]), set()).add(
                _sub_label(r["sub_bidang_urusan"]))
    sub_tampil = {k: sorted(v, key=len)[0] for k, v in sub_map.items()}

    idx = {o: defaultdict(list) for o in OBJEK}
    for r in recs:
        rid = r["id_usulan"]
        r["__instansi_tampil"] = inst_tampil.get(_canon_instansi(r.get("asal_instansi")), "")
        if r.get("sub_bidang_urusan"):
            r["__sub_tampil"] = sub_tampil.get(_clean(r["sub_bidang_urusan"]), "")

        ps = _pasal_refs(r.get("rujukan_pasal"))
        bs = _bab_refs(r.get("rujukan_pasal"))
        for p in ps:
            idx["pasal"][str(p)].append(rid)
        for no, lo, hi in bab_range:
            if (bs and not ps and no in bs) or (ps and lo is not None and any(lo <= p <= hi for p in ps)):
                idx["bab"][no].append(rid)
        # bidang & sub hanya dari Lampiran, agar angkanya sama dengan tabel
        if r.get("target_uu23") == "LAMPIRAN_URUSAN":
            bid = _norm(r.get("bidang_urusan"))
            if bid:
                idx["bidang"][ALIAS.get(bid, bid)].append(rid)
            if r.get("__sub_tampil"):
                idx["sub"][r["__sub_tampil"]].append(rid)
        if r["__instansi_tampil"]:
            idx["instansi"][r["__instansi_tampil"]].append(rid)
        if r.get("dokumen_sumber"):
            idx["dokumen"][r["dokumen_sumber"]].append(rid)

    by_id = {r["id_usulan"]: r for r in recs}
    _IDX["idx"] = {o: {k: [by_id[i] for i in v] for k, v in d.items()} for o, d in idx.items()}
    _IDX["by_id"] = by_id
    _IDX["key"] = key
    return _IDX["idx"]


def daftar_usulan(objek, oid, sort="instansi", arah="asc", jenis=""):
    if objek not in OBJEK:
        raise KeyError(f"objek tidak dikenal: {objek}")
    if sort not in URUTAN:
        raise KeyError(f"urutan tidak dikenal: {sort}")
    if arah not in ("asc", "desc"):
        raise KeyError(f"arah tidak dikenal: {arah}")
    if jenis not in ("", "baru", "perubahan"):
        raise KeyError(f"jenis tidak dikenal: {jenis}")

    rows = _indeks()[objek].get(oid, [])
    if jenis:
        rows = [r for r in rows
                if (r.get("tipe_perubahan") == "PENAMBAHAN_BARU") == (jenis == "baru")]
    items = [_rekap(r) for r in rows]

    kunci = {"instansi": lambda x: (x["instansi"] or "", x["id"]),
             "tipe": lambda x: (x["tipe"] or "", x["id"]),
             "id": lambda x: x["id"]}[sort]
    items.sort(key=kunci, reverse=(arah == "desc"))
    return {"objek": objek, "id": oid, "sort": sort, "arah": arah, "jenis": jenis,
            "total": len(items), "items": items}


# ---------------------------------------------------------------------------
# Detail satu usulan + peta dokumen -> halaman HTML teredaksi
# ---------------------------------------------------------------------------

MCP_ROOT = PROJECT.parents[1]
HTML_DIR = MCP_ROOT / "storage/reports/saran_masukan_html_publik"
MANIFEST = PROJECT / "manifests/dokumen_sumber.json"

_DOC = {"key": None, "map": None}


def _dokumen_html():
    key = (MANIFEST.stat().st_mtime_ns if MANIFEST.exists() else 0,
           HTML_DIR.stat().st_mtime_ns if HTML_DIR.exists() else 0)
    if _DOC["key"] == key:
        return _DOC["map"]

    tersedia = {p.stem for p in HTML_DIR.glob("*.html")} if HTML_DIR.is_dir() else set()
    peta = {}
    if MANIFEST.exists():
        for d in json.loads(MANIFEST.read_text(encoding="utf-8")).get("dokumen", []):
            stem = Path(str(d.get("berkas_bersih") or "")).stem.replace("_clean", "")
            if d.get("dokumen_sumber") and stem in tersedia:
                peta[d["dokumen_sumber"]] = stem + ".html"
    _DOC["map"] = peta
    _DOC["key"] = key
    return peta


def _ambil_record(rid):
    _indeks()
    by_id = _IDX.get("by_id")
    if by_id and rid in by_id:
        return by_id[rid]
    for r in _load_jsonl(INPUTS / "master/sarmak_master_atomik.jsonl"):
        if r.get("id_usulan") == rid:
            return r
    raise KeyError(f"usulan tidak ditemukan: {rid}")


def detail_usulan(rid):
    r = _ambil_record(rid)
    bid = _norm(r.get("bidang_urusan"))
    dok = r.get("dokumen_sumber")
    return {
        "id": r.get("id_usulan"),
        "instansi": _display_instansi(r.get("asal_instansi")),
        "kategori": r.get("kategori_sumber"),
        "status": r.get("status_record") or "AKTIF",
        "target": r.get("target_uu23"),
        "tipe": r.get("tipe_perubahan"),
        "bidang": _bidang_label(ALIAS.get(bid, bid)) if bid else "",
        "sub": _sub_label(r.get("sub_bidang_urusan")) if r.get("sub_bidang_urusan") else "",
        "rujukan_pasal": _bersihkan(r.get("rujukan_pasal")),
        "masalah": _isi(r.get("pokok_masalah")),
        "rekomendasi": _isi(r.get("bunyi_rekomendasi_saran")),
        "norma": _isi(r.get("usulan_norma_baru")),
        "kewenangan": {k: _bersihkan(r.get(f"kewenangan_{k}"))
                       for k in ("pusat", "provinsi", "kab_kota")
                       if (r.get(f"kewenangan_{k}") or "").strip()},
        "isu": list(r.get("isu_strategis") or []),
        "keterangan": _isi(r.get("keterangan")),
        "halaman": r.get("halaman_sumber"),
        "dokumen": dok,
        "dokumen_html": _dokumen_html().get(dok),
    }

