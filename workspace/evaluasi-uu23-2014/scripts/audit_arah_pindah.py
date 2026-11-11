#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_arah_pindah.py — inventaris read-only "kandidat arah pindah" pada dataset kanonik.

Memindai `sarmak_master_atomik.json` untuk record yang memuat petunjuk **perpindahan
substantif** (relokasi) — terlepas dari label `tipe_perubahan` yang ada sekarang.

Tiga kelas kandidat:
  A. `relokasi-eksplisit`  — tujuan ter-resolve ke alamat UU 23/2014, baik lewat
                             redline (coret + sisip) maupun prosa bertarget
                             ("diserap/dipindah/diintegrasikan ke <alamat>").
  B. `tipe-bergerak`       — tipe perubahannya bersifat perpindahan/restrukturisasi
                             (mis. RESTRUKTURISASI_SUBBIDANG) TANPA tujuan eksplisit
                             -> tujuan perlu di-derivasi dari struktur tabel.
  C. `verba-tanpa-alamat`  — memuat verba pindah tetapi targetnya bukan alamat UU 23
                             (mis. menuju instrumen/kebijakan lain) -> tinjauan manual.

Keluaran: laporan Markdown + JSON ke `storage/reports/`. **Read-only** — tidak mengubah dataset.

Pemakaian:
    .venv/bin/python scripts/audit_arah_pindah.py
    .venv/bin/python scripts/audit_arah_pindah.py --out-dir storage/reports
"""

import argparse
import json
import re
from pathlib import Path

ROOT = Path("/home/aseps/MCP/workspace/evaluasi-uu23-2014")
HUB = Path("/home/aseps/MCP")
MASTER = HUB / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"

TEXT_FIELDS = (
    "substansi_sumber", "pokok_masalah", "bunyi_rekomendasi_saran",
    "usulan_norma_baru", "keterangan", "rujukan_pasal", "kolom_tambahan",
)

# Tipe perubahan yang secara semantik berarti "berpindah/berstruktur ulang".
MOVEMENT_TIPE = ("RESTRUKTURISASI_SUBBIDANG",)

STRIKE_RE = re.compile(r"<span[^>]*line-through[^>]*>(.*?)</span>", re.S | re.I)
INS_RE = re.compile(r"<span(?![^>]*line-through)[^>]*background-color[^>]*>(.*?)</span>", re.S | re.I)
TAG_RE = re.compile(r"<[^>]+>")
MD_RE = re.compile(r"[*_~`]")

# Konstruksi arah **bertarget** (verb + ke/dari + target) — bukan sekadar kata kunci lepas,
# agar record naratif yang memuat "dipindah/dihilangkan" insidental tidak ikut tertangkap.
MOVE_RE = re.compile(
    r"(diserap\w*|diintegrasikan|memindah\w*|dipindah\w*|dialihkan|dimasukkan|dikeluarkan|dihilangkan)"
    r"[\s,:]*(?:dan\s+diintegrasikan\s+)?(?:ke\s+dalam|kedalam|ke|dari)\s+"
    r"([^.;)\n]{2,90})",
    re.I,
)

# Pola "perubahan status urusan" (wajib dasar <-> non-dasar) — sering tanpa verb pindah eksplisit
# (mis. "menjadikan X sebagai urusan wajib dan pelayanan dasar", "mengubah status ... menjadi ... dasar").
STATUS_RE = re.compile(
    r"(mengubah|diubah|mengalihkan|dialihkan|memindah\w*|dipindah\w*|menaikkan|dinaikkan"
    r"|meningkatkan|ditingkatkan|menjadikan|dari semula)"
    r"[^.]{0,120}?urusan (?:pemerintahan )?wajib[^.]{0,60}?pelayanan dasar",
    re.I,
)
STATUS_BECOMES_RE = re.compile(
    r"menjadi[^.]{0,70}?(berkaitan dengan pelayanan dasar|urusan wajib yang berkaitan)", re.I
)

# Alamat tujuan dalam ruang UU 23/2014.
DEST_SUB_RE = re.compile(r"Sub\s?Bidang\s+(\d+)", re.I)
DEST_SUBURUSAN_RE = re.compile(r"Sub\s?Urusan\s+([A-Z][A-Za-z]+(?:\s+[A-Za-z]+){0,5})")
DEST_PASAL_RE = re.compile(r"Pasal\s+(\d+)(?:\s+ayat\s+\(?(\d+)\)?)?(?:\s+huruf\s+([a-z]))?", re.I)
DEST_LAMP_RE = re.compile(r"Lampiran\s+(?:huruf\s+)?([A-Z])\b")
PASAL_REF_RE = re.compile(r"Pasal\s+\d+(?:\s+ayat\s+\(\d+\))?")


def clean(value: str) -> str:
    return re.sub(r"\s+", " ", MD_RE.sub("", TAG_RE.sub("", value or ""))).strip()


def clip(text: str, n: int) -> str:
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + "…"


def blob(rec: dict) -> str:
    return " ".join(str(rec.get(k) or "") for k in TEXT_FIELDS)


def spans(pattern, text):
    return [clean(m.group(1)) for m in pattern.finditer(text or "")]


def dedupe(items):
    seen, out = set(), []
    for x in items:
        if x and x not in seen:
            seen.add(x)
            out.append(x)
    return out


def extract_targets(text: str):
    """Ambil alamat UU 23/2014 dari sebuah potongan teks target."""
    ke = []
    for m in DEST_SUB_RE.finditer(text):
        ke.append(f"Sub Bidang {m.group(1)}")
    for m in DEST_SUBURUSAN_RE.finditer(text):
        ke.append(f"Sub Urusan {m.group(1)}")
    for m in DEST_PASAL_RE.finditer(text):
        parts = [f"Pasal {m.group(1)}"]
        if m.group(2):
            parts.append(f"ayat ({m.group(2)})")
        if m.group(3):
            parts.append(f"huruf {m.group(3)}")
        ke.append(" ".join(parts))
    for m in DEST_LAMP_RE.finditer(text):
        ke.append(f"Lampiran {m.group(1)}")
    return dedupe(ke)


def origin_label(rec: dict) -> str:
    """Label slot asal yang ringkas (sub-urusan -> bidang -> pasal)."""
    sub = clean(str(rec.get("substansi_sumber") or ""))
    m = re.search(r"SUB\s?URUSAN:\s*(.{3,70}?)(?:PEMERINTAH|DAERAH|$)", sub, re.S)
    if m:
        return clean(m.group(1))[:70]
    for key in ("sub_bidang_urusan", "bidang_urusan"):
        if rec.get(key):
            return clean(str(rec[key]))[:70]
    ref = PASAL_REF_RE.search(clean(str(rec.get("rujukan_pasal") or "")))
    return ref.group(0) if ref else "(tak terdeteksi)"


def base_row(rec: dict) -> dict:
    return {
        "id_usulan": rec.get("id_usulan"),
        "tipe_perubahan": rec.get("tipe_perubahan"),
        "dokumen_sumber": rec.get("dokumen_sumber"),
        "halaman_sumber": rec.get("halaman_sumber"),
        "asal_instansi": rec.get("asal_instansi"),
    }


def analyze(rec: dict):
    """Kembalikan (tier, row) atau (None, None)."""
    text = blob(rec)
    struck = dedupe(spans(STRIKE_RE, text))
    inserted = dedupe(spans(INS_RE, text))[:3]
    has_redline = bool(struck) and bool(inserted)

    resolved, verb_tokens = [], []
    for m in MOVE_RE.finditer(text):
        verb_tokens.append(m.group(1).lower())
        resolved.extend(extract_targets(clean(m.group(2))))
    resolved = dedupe(resolved)

    if has_redline:
        ref = PASAL_REF_RE.search(clean(str(rec.get("rujukan_pasal") or "")))
        row = base_row(rec) | {
            "signal": "redline",
            "dari": f"{(ref.group(0) if ref else origin_label(rec))} :: coret[{' ; '.join(struck[:3])}]",
            "ke": " / ".join([f"sisip: {clip(s, 45)}" for s in inserted] + resolved) or "(tak terdeteksi)",
            "verb": dedupe(verb_tokens),
        }
        return "A", row
    if resolved:
        row = base_row(rec) | {
            "signal": "prosa-bertarget",
            "dari": origin_label(rec),
            "ke": " / ".join(resolved),
            "verb": dedupe(verb_tokens),
        }
        return "A", row
    if rec.get("tipe_perubahan") in MOVEMENT_TIPE:
        return "B", base_row(rec) | {
            "signal": "tipe-bergerak",
            "dari": origin_label(rec),
            "ke": "(tujuan belum eksplisit — perlu derivasi struktur)",
            "verb": [],
        }
    if STATUS_RE.search(text):
        becomes = bool(STATUS_BECOMES_RE.search(text))
        ke = ("Pasal 12 ayat (1) — Wajib berkaitan Pelayanan Dasar" if becomes
              else "(Pasal 12 ayat (1)/(2) — tinjau arah status)")
        return "D", base_row(rec) | {
            "signal": "perubahan-status",
            "dari": f"{origin_label(rec)} (non-pelayanan-dasar)",
            "ke": ke,
            "verb": ["ubah-status"],
        }
    if verb_tokens:
        return "C", base_row(rec) | {
            "signal": "verba-tanpa-alamat",
            "dari": origin_label(rec),
            "ke": "(verba pindah, target bukan alamat UU 23)",
            "verb": dedupe(verb_tokens),
        }
    return None, None


def main():
    ap = argparse.ArgumentParser(description="Inventaris read-only kandidat arah pindah.")
    ap.add_argument("--out-dir", default="storage/reports", help="direktori keluaran (relatif proyek)")
    args = ap.parse_args()

    master = json.loads(MASTER.read_text(encoding="utf-8"))
    tiers = {"A": [], "B": [], "C": [], "D": []}
    for rec in master:
        tier, row = analyze(rec)
        if tier:
            tiers[tier].append(row)

    out_dir = ROOT / args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "audit_arah_pindah.json").write_text(
        json.dumps(tiers, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    lines = [
        "# Inventaris Kandidat Arah Pindah (read-only)",
        "",
        f"- Total record dipindai: **{len(master)}**",
        f"- **A. relokasi-eksplisit**: **{len(tiers['A'])}** · "
        f"**B. tipe-bergerak tanpa tujuan eksplisit**: **{len(tiers['B'])}** · "
        f"**D. perubahan-status dasar/non-dasar**: **{len(tiers['D'])}** · "
        f"**C. verba-pindah tanpa alamat**: **{len(tiers['C'])}**",
        "",
        "> Definisi: `A` = tujuan ter-resolve ke alamat UU 23/2014 (dapat langsung menjawab "
        '"pindah kemana"); `B` = tipe perpindahan tanpa tujuan eksplisit (perlu derivasi struktur);',
        "> `D` = perubahan status urusan wajib (dasar <-> non-dasar) yang dinyatakan sebagai "
        '"diubah ... menjadi ..."; `C` = memuat verba pindah namun target bukan alamat UU 23.',
        "> Inventaris ini **batas bawah** (berbasis pola teks), bukan daftar lengkap.",
        "",
        "## A. Relokasi eksplisit (target ter-resolve)",
        "",
        "| # | id | tipe | sinyal | dari | ke (ruang UU 23) | hal |",
        "|--:|:--|:--|:--|:--|:--|:--|",
    ]
    for i, r in enumerate(tiers["A"], 1):
        lines.append(
            f"| {i} | `{r['id_usulan']}` | {r['tipe_perubahan']} | {r['signal']} | "
            f"{r['dari']} | {r['ke']} | {r['halaman_sumber'] or '-'} |"
        )
    lines += [
        "",
        "## B. Tipe bergerak tanpa tujuan eksplisit (perlu derivasi struktur)",
        "",
        "| # | id | tipe | dari | ke | hal |",
        "|--:|:--|:--|:--|:--|:--|",
    ]
    for i, r in enumerate(tiers["B"], 1):
        lines.append(
            f"| {i} | `{r['id_usulan']}` | {r['tipe_perubahan']} | {r['dari']} | {r['ke']} | "
            f"{r['halaman_sumber'] or '-'} |"
        )
    lines += [
        "",
        "## C. Verba pindah tanpa alamat (tinjauan manual)",
        "",
        "| # | id | tipe | verba | dari | hal |",
        "|--:|:--|:--|:--|:--|:--|",
    ]
    for i, r in enumerate(tiers["C"], 1):
        lines.append(
            f"| {i} | `{r['id_usulan']}` | {r['tipe_perubahan']} | {', '.join(r['verb'])} | "
            f"{r['dari']} | {r['halaman_sumber'] or '-'} |"
        )
    lines += [
        "",
        "## D. Perubahan status urusan wajib (dasar <-> non-dasar)",
        "",
        "| # | id | tipe | dari | ke | hal |",
        "|--:|:--|:--|:--|:--|:--|",
    ]
    for i, r in enumerate(tiers["D"], 1):
        lines.append(
            f"| {i} | `{r['id_usulan']}` | {r['tipe_perubahan']} | {r['dari']} | {r['ke']} | "
            f"{r['halaman_sumber'] or '-'} |"
        )
    lines.append("")

    (out_dir / "audit_arah_pindah.md").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"\nJSON: {out_dir / 'audit_arah_pindah.json'}")
    print(f"MD  : {out_dir / 'audit_arah_pindah.md'}")


if __name__ == "__main__":
    main()
