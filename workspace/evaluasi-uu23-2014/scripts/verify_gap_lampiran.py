#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""verify_gap_lampiran.py — Fase 2 TASK-220 (read-only).

Untuk setiap sub-urusan baseline tanpa record pada hasil rekonsiliasi Fase 1,
pindai markdown hulu (daerah + K/L) untuk mencari bukti masukan yang mungkin
belum teratomisasi atau tersegmentasi. Juga pindai bidang yang kosong total.

Keluaran BELUM menetapkan status final; ia menyajikan bukti untuk adjudikasi.
Status final ditulis di storage/reports/gap_lampiran_uu23_status_sub.json.

Pemakaian:
    .venv/bin/python workspace/evaluasi-uu23-2014/scripts/verify_gap_lampiran.py
Output:
    storage/reports/verifikasi_gap_lampiran_uu23_hulu.json
    storage/reports/verifikasi_gap_lampiran_uu23_hulu.md
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
REKONSILIASI = ROOT / "storage/reports/rekonsiliasi_gap_lampiran_uu23.json"
DAERAH_DIR = ROOT / "storage/reports/saran_masukan_daerah_extracted"
KL_DIR = ROOT / "storage/reports/saran_masukan_kl_extracted"
OUT_JSON = ROOT / "storage/reports/verifikasi_gap_lampiran_uu23_hulu.json"
OUT_MD = ROOT / "storage/reports/verifikasi_gap_lampiran_uu23_hulu.md"

STOPWORDS = {
    "dan", "atau", "yang", "untuk", "dalam", "pada", "serta", "dengan", "dari",
    "ke", "di", "oleh", "secara", "sesuai", "terkait", "bagi", "antara", "serta",
    "bidang", "urusan", "pemerintahan", "pemerintah", "daerah", "penyelenggaraan",
    "pengelolaan", "pengembangan", "pembinaan", "pengawasan", "pelayanan",
    "sistem", "data", "informasi", "program", "kegiatan", "tingkat", "nasional",
    "provinsi", "kabupaten", "kota", "masyarakat", "umum", "lain", "lainnya",
    "pemerintahan", "negara", "serta", "sarana", "prasarana", "usaha", "hasil",
    "bidangnya", "terhadap", "sebagai", "agar", "dapat", "tidak", "belum", "juga",
    "akan", "telah", "sudah", "masih", "hanya", "lebih", "sangat", "setiap",
}

BIDANG_KOSONG_QUERY = {
    "H": [
        "pemberdayaan perempuan", "perlindungan perempuan", "perlindungan anak",
        "pemenuhan hak anak", "perlindungan khusus anak", "kualitas hidup perempuan",
        "kualitas keluarga", "sistem data gender", "gender dan anak", "ppa", "pha",
    ],
    "I": [
        "pangan", "ketahanan pangan", "kerawanan pangan", "keamanan pangan",
        "kedaulatan pangan", "kemandirian pangan", "cadangan pangan",
    ],
    "R": [
        "penanaman modal", "investasi", "promosi investasi", "iklim penanaman modal",
        "pelayanan penanaman modal", "pengendalian pelaksanaan penanaman modal",
        "data dan sistem informasi penanaman modal", "dpmptsp", "perizinan berusaha",
    ],
}


def clean(text):
    text = re.sub(r"<br\s*/?>", " ", text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def norm(text):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", clean(text).lower())).strip()


def tokens(name):
    out = []
    for t in norm(name).split():
        if len(t) >= 4 and t not in STOPWORDS:
            out.append(t)
    return out


def is_listing(line):
    """Baris tabel baseline dengan banyak sel kosong, mis. '| 2 | Kurikulum | | | |'."""
    if not line.lstrip().startswith("|"):
        return False
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    empty = sum(1 for c in cells if not c)
    return len(cells) >= 4 and empty >= max(2, len(cells) - 2)


def load_corpus():
    docs = []
    for base in (DAERAH_DIR, KL_DIR):
        for p in sorted(base.glob("*.md")):
            text = p.read_text(encoding="utf-8", errors="replace")
            lines = [clean(x) for x in text.splitlines()]
            docs.append({
                "path": str(p),
                "sumber": "DAERAH" if base == DAERAH_DIR else "KL",
                "nama": p.name,
                "lines": lines,
                "norm_lines": [norm(x) for x in lines],
                "norm_all": norm(text),
            })
    return docs


def scan(docs, phrase, kws):
    phrase_n = norm(phrase)
    kw_n = [norm(k) for k in kws if norm(k)]
    result = {"phrase": phrase, "kata_kunci": kws, "n_dokumen": 0,
              "n_baris": 0, "bukti": []}
    for d in docs:
        found = []
        for i, ln in enumerate(d["norm_lines"]):
            if not ln or is_listing(d["lines"][i]):
                continue
            line_tokens = set(ln.split())
            score = 0
            hit_kw = []
            if phrase_n and phrase_n in ln:
                score += 10
            for k in kw_n:
                kt = set(k.split())
                if kt and kt.issubset(line_tokens):
                    score += 5
                    hit_kw.append(k)
            if score > 0:
                found.append((score, i, hit_kw))
        if not found:
            continue
        result["n_dokumen"] += 1
        result["n_baris"] += len(found)
        found.sort(key=lambda x: (-x[0], x[1]))
        for score, i, hit_kw in found[:3]:
            snippet = d["lines"][max(0, i - 1): i + 2]
            result["bukti"].append({
                "dokumen": d["nama"],
                "sumber": d["sumber"],
                "baris": i + 1,
                "skor": score,
                "kata_kunci": hit_kw,
                "kutipan": " ".join(snippet)[:600],
            })
    result["bukti"] = result["bukti"][:8]
    result["ada_kandidat"] = bool(result["bukti"])
    return result


def main():
    rek = json.loads(REKONSILIASI.read_text(encoding="utf-8"))
    docs = load_corpus()

    empty_subs = []
    empty_bidang = []
    for b in rek["bidang"]:
        if b["n_sub_urusan"] == 0:
            continue
        if b["n_record"] == 0:
            empty_bidang.append({"kode": b["kode"], "nama_bidang": b["nama_bidang"],
                                 "n_sub": b["n_sub_urusan"]})
        for s in b["sub_tanpa_record"]:
            empty_subs.append({"kode": b["kode"], "bidang": b["nama_bidang"], "sub": s})

    hasil_sub = []
    for row in empty_subs:
        kws = tokens(row["sub"])
        if not kws:
            kws = [norm(row["sub"])]
        scan_res = scan(docs, row["sub"], kws)
        row = dict(row)
        row["pemindaian"] = scan_res
        row["usulan_status_otomatis"] = "KANDIDAT_BUKTI_HULU" if scan_res["ada_kandidat"] else "TIDAK_DITEMUKAN"
        hasil_sub.append(row)

    hasil_bidang = []
    for b in empty_bidang:
        kws = BIDANG_KOSONG_QUERY.get(b["kode"], [b["nama_bidang"]])
        scan_res = scan(docs, b["nama_bidang"], kws)
        b = dict(b)
        b["pemindaian"] = scan_res
        b["usulan_status_otomatis"] = "KANDIDAT_BUKTI_HULU" if scan_res["ada_kandidat"] else "TIDAK_DITEMUKAN"
        hasil_bidang.append(b)

    payload = {
        "sumber_rekonsiliasi": str(REKONSILIASI),
        "catatan": "Pemindaian kandidat. Status final ada di status_sub_urusan_uu23.json; "
                   "kandidat di sini belum melalui adjudikasi manual.",
        "korpus": {"n_dokumen": len(docs),
                   "daerah": sum(1 for d in docs if d["sumber"] == "DAERAH"),
                   "kl": sum(1 for d in docs if d["sumber"] == "KL")},
        "ringkasan": {
            "n_sub_kosong": len(hasil_sub),
            "n_sub_kandidat": sum(1 for x in hasil_sub if x["pemindaian"]["ada_kandidat"]),
            "n_sub_tidak_ditemukan": sum(1 for x in hasil_sub if not x["pemindaian"]["ada_kandidat"]),
            "n_bidang_kosong": len(hasil_bidang),
            "bidang_kosong": [b["kode"] for b in hasil_bidang],
        },
        "sub": hasil_sub,
        "bidang": hasil_bidang,
    }
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    lines = ["# Verifikasi Bukti Hulu — Gap Lampiran UU 23/2014 (Fase 2 TASK-220)", "",
             f"**Korpus:** {payload['korpus']['daerah']} dokumen daerah + "
             f"{payload['korpus']['kl']} dokumen K/L  ",
             f"**Sumber rekonsiliasi:** `{REKONSILIASI}`", "",
             "> Pemindaian kandidat; bukan status final. Status final dan adjudikasi manual ada di "
             "`storage/reports/status_sub_urusan_uu23.{json,md}`.", "",
             "## 1. Ringkasan", "",
             "| Metrik | Nilai |", "| :--- | ---: |",
             f"| Sub-urusan tanpa record | {payload['ringkasan']['n_sub_kosong']} |",
             f"| Kandidat bukti hulu (perlu telaah) | {payload['ringkasan']['n_sub_kandidat']} |",
             f"| Tidak ditemukan kandidat | {payload['ringkasan']['n_sub_tidak_ditemukan']} |",
             f"| Bidang kosong | {', '.join(payload['ringkasan']['bidang_kosong'])} |", ""]

    lines += ["## 2. Bidang kosong", ""]
    for b in hasil_bidang:
        lines += [f"### [{b['kode']}] {b['nama_bidang']}", "",
                  f"Usulan otomatis: **{b['usulan_status_otomatis']}** · "
                  f"{b['pemindaian']['n_dokumen']} dokumen, {b['pemindaian']['n_baris']} baris", ""]
        for e in b["pemindaian"]["bukti"][:5]:
            lines.append(f"- `{e['dokumen']}` baris {e['baris']} (skor {e['skor']}): {e['kutipan']}")
        lines.append("")

    lines += ["## 3. Sub-urusan tanpa record", ""]
    for x in hasil_sub:
        p = x["pemindaian"]
        lines += [f"### [{x['kode']}] {x['bidang']} — {x['sub']}", "",
                  f"Usulan otomatis: **{x['usulan_status_otomatis']}** · "
                  f"{p['n_dokumen']} dokumen, {p['n_baris']} baris", ""]
        for e in p["bukti"][:3]:
            lines.append(f"- `{e['dokumen']}` baris {e['baris']} (skor {e['skor']}): {e['kutipan']}")
        lines.append("")

    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")

    s = payload["ringkasan"]
    print(f"korpus: {payload['korpus']}")
    print(f"sub kosong: {s['n_sub_kosong']} | kandidat bukti hulu: {s['n_sub_kandidat']} | tidak ditemukan: {s['n_sub_tidak_ditemukan']}")
    print(f"bidang kosong: {s['bidang_kosong']}")
    print(f"artefak: {OUT_JSON} · {OUT_MD}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
