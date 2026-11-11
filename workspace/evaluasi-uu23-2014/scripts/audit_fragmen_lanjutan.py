#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit_fragmen_lanjutan.py — audit read-only fragmen record master (lanjutan TASK-218).

Latar: audit TASK-218 hanya memeriksa 13 record. Skrip ini memindai **seluruh 802
record** master SARM untuk kelas cacat fragmen yang sama, lalu mengklasifikasikan
**asal** cacat: introduced di master (bisa dipatch) atau sudah ada di markdown hulu
(perlu re-ekstraksi dari PDF).

Sinyal yang dipakai (terkalibrasi terhadap 13 record audit TASK-218):
  TRUNC_TAIL      teks berakhir di kata sambung / koma tanpa penutup kalimat
  TRUNC_HEAD      teks dimulai huruf kecil (potongan kalimat sebelumnya)
  DUPLIKASI_EKOR  ekor teks mengulang awalnya (prefix-function)
  PLACEHOLDER     satu field hanya placeholder padahal field lain berisi
  SEMUA_KOSONG    tidak ada field substantif terisi
  PIPA_TABEL      karakter '|' bocor ke dalam nilai field
  KURUNG_TIMBANG  tanda kurung tidak seimbang
  SPLIT_RECORD    record terpotong & record berikutnya melanjutkan kalimatnya

Klasifikasi asal (untuk TRUNC_*):
  HULU    teks sudah berhenti di markdown sumber (baris/sel selesai di situ)
  MASTER  teks berlanjut di markdown sumber tetapi terpotong di master

Pemakaian:
    .venv/bin/python workspace/evaluasi-uu23-2014/scripts/audit_fragmen_lanjutan.py
    .venv/bin/python .../audit_fragmen_lanjutan.py --strict   # exit 1 bila ada P1

Read-only: tidak menulis apa pun selain artefak laporan di storage/reports/.
"""

import argparse
import collections
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path("/home/aseps/MCP")
MASTER = ROOT / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
OUT_JSON = ROOT / "storage/reports/audit_fragmen_lanjutan.json"
OUT_CSV = ROOT / "storage/reports/audit_fragmen_lanjutan.csv"
SOURCE_DIRS = [
    ROOT / "storage/reports/saran_masukan_daerah_extracted",
    ROOT / "storage/reports/saran_masukan_kl_extracted",
]

sys.path.insert(0, str(ROOT / "scripts"))
from lint_sarmak_atomik import _is_separator, _norm_header, _split_row  # noqa: E402

FIELDS = ("pokok_masalah", "bunyi_rekomendasi_saran", "usulan_norma_baru")
QUOTE_FIELDS = ("bunyi_rekomendasi_saran", "usulan_norma_baru")

PLACEHOLDER_RE = re.compile(
    r"^\s*(?:[-—–]|\(?\s*tidak\s+(?:diatur|mengatur|ada)\s*\)?|"
    r"sda\.?|idem|nihil|kosong|\(\.\.\.\)|\(…\)|\.{3,}|…|"
    r"tidak\s+ada\s+usulan[^.]*)\s*$",
    re.IGNORECASE,
)
TRUNC_TAIL_RE = re.compile(
    r"\b(?:dan|atau|yang|untuk|dengan|serta|pada|dari|di|ke|sebagai|yaitu|yakni|"
    r"agar|supaya|oleh|dalam|secara|terhadap|bagi|kepada|antara|meliputi|adalah)\s*$",
    re.IGNORECASE,
)
# Koma di ekor hampir selalu potongan; titik-koma/titik-dua sah menutup butir daftar.
TRUNC_COMMA_RE = re.compile(r",\s*$")
DRAFT_STARTERS = {
    "setelah", "pada", "dalam", "ayat", "terhadap", "sebelum", "di", "ke", "dari",
    "yang", "untuk", "dengan", "serta", "dan", "atau", "agar", "supaya", "oleh",
    "pasal", "huruf", "angka", "bagian", "paragraf", "kepada", "bagi", "secara",
}
DANGLING_MAX = 60  # field lebih pendek dari ini tidak dinilai (mis. label)

# Penanda daftar: bukan awal kalimat yang hilang.
BULLET_RE = re.compile(r"^(?:[a-z]|\d{1,2})[.)]$|^[•·▪◦‣※oO\-–—]$")

SEVERITY = {
    "DUPLIKASI_EKOR": "P1",
    "PIPA_TABEL": "P1",
    "SPLIT_RECORD": "P1",
    "TRUNC_TAIL_HULU": "P1",
    "TRUNC_TAIL_MASTER": "P1",
    "TRUNC_HEAD_HULU": "P1",
    "TRUNC_HEAD_MASTER": "P1",
    "SEMUA_KOSONG": "P1",
    "KURUNG_TIMBANG": "P3",
    "PLACEHOLDER": "P3",
    "PLACEHOLDER_FAITHFUL": "P3",
    "LABEL_BARIS_KOSONG": "P2",
}

# Truncation yang sudah diverifikasi: teksnya TIDAK hilang, hanya terpecah ke record
# bersebelahan (dokumen sumber memecah kalimat antar-baris/antar-halaman).
# Diturunkan ke P2 dan dicatat sebagai pekerjaan re-segmentasi, bukan data loss.
VERIFIED_SPLITS = {
    "SARM-DAERAH-06-020": "lanjutan di 06-021 (baris Pasal 251 ayat (2) dokumen sumber)",
    "SARM-DAERAH-06-091": "lanjutan di 06-092 (baris Pasal 251 ayat (2) dokumen sumber)",
    "SARM-KL-12-013": "rantai halaman Kemendag 011-014",
    "SARM-KL-12-014": "rantai halaman Kemendag 011-014",
    "SARM-KL-12-018": "rantai halaman Kemendag 016-018",
}
LOSS_SIGNALS = {"DUPLIKASI_EKOR", "PIPA_TABEL", "SEMUA_KOSONG"}


def flat(text):
    text = unicodedata.normalize("NFC", text or "")
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"[*_#>`]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def lined(text):
    """Pertahankan batas baris/sel: '|' dan newline menjadi pemisah."""
    text = unicodedata.normalize("NFC", text or "")
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"[*_#`>]+", " ", text)
    text = re.sub(r"\|", "\n", text)
    return "\n".join(re.sub(r"[ \t]+", " ", ln).strip() for ln in text.split("\n"))


def prefix_function(s):
    pi = [0] * len(s)
    for i in range(1, len(s)):
        j = pi[i - 1]
        while j and s[i] != s[j]:
            j = pi[j - 1]
        if s[i] == s[j]:
            j += 1
        pi[i] = j
    return pi


def dup_tail(text):
    norm = flat(text).lower()
    if len(norm) < 90:
        return 0
    k = prefix_function(norm)[-1]
    return k if k >= 60 and k >= 0.25 * len(norm) else 0


def bracket_imbalance(text):
    """Kurung tidak seimbang setelah penanda daftar '1)' / 'a)' dinetralkan."""
    norm = flat(text)
    norm = re.sub(r"(?<![\w(])(?:\d{1,2}|[a-z])\)", " ", norm)
    return norm.count("(") - norm.count(")")


STOPWORDS = set(
    "yang dan atau untuk dari dengan pada dalam ini itu tidak adalah akan dapat oleh sebagai "
    "juga telah sudah agar supaya serta kepada bagi secara antara terhadap hal tersebut yaitu "
    "yakni sebagaimana berdasarkan sesuai tanpa melalui adanya menjadi ada bila jika maka "
    "karena sehingga namun tetapi sedangkan".split()
)


def tokens(text):
    return {w for w in re.findall(r"[a-z0-9]+", flat(text).lower())
            if len(w) >= 4 and w not in STOPWORDS}


def role_of(header):
    """Peran kolom; urutan prioritas mencegah 'Rumusan Eksisting' dianggap usulan."""
    roles = {}
    for idx, cell in enumerate(header):
        norm = _norm_header(cell)
        if not norm or norm in ("no", "nomor"):
            continue
        if any(k in norm for k in ("keterangan", "catatan", "penjelasan", "argumen",
                                   "dasar", "tujuan", "manfaat", "inti")):
            role = "keterangan"
        elif any(k in norm for k in ("eksisting", "existing", "semula", "saatini", "sebelum")):
            role = "eksisting"
        elif any(k in norm for k in ("masalah", "permasalahan", "inventarisasi", "kondisi", "urgensi")):
            role = "masalah"
        elif any(k in norm for k in ("usulan", "rekomendasi", "rumusan", "saran", "masukan",
                                     "perubahan", "menjadi", "sesudah")):
            role = "usulan"
        elif any(k in norm for k in ("substansi", "pasal", "ketentuan", "bab", "materi",
                                     "suburusan", "tingkat")):
            role = "substansi"
        else:
            continue
        roles.setdefault(role, idx)
    return roles


def parse_tables(path):
    lines = path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n").split("\n")
    tables, i = [], 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|") and i + 1 < len(lines) and _is_separator(lines[i + 1]):
            header = _split_row(lines[i])
            rows, i = [], i + 2
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                if not _is_separator(lines[i]):
                    cells = _split_row(lines[i])
                    if len(cells) >= 3 and any(flat(c) for c in cells[1:]):
                        rows.append(cells)
                i += 1
            if rows:
                tables.append({"header": header, "roles": role_of(header), "rows": rows})
        else:
            i += 1
    return tables


class SourceIndex:
    """Cache teks markdown sumber: bentuk flat (token) & lined (batas baris)."""

    def __init__(self):
        self._cache = {}
        self._tables = {}

    def get(self, name):
        if name in self._cache:
            return self._cache[name]
        raw = ""
        for base in SOURCE_DIRS:
            path = base / (name or "")
            if name and path.exists():
                raw = path.read_text(encoding="utf-8", errors="replace")
                break
        self._cache[name] = (flat(raw).lower(), lined(raw).lower())
        return self._cache[name]

    def origin(self, name, tail):
        """HULU bila teks berhenti di sumber; MASTER bila sumber masih berlanjut."""
        if not tail:
            return "TIDAK_DIKETAHUI"
        _, lines = self.get(name)
        pos = lines.find(tail.lower())
        if pos < 0:
            return "TIDAK_DITEMUKAN"
        after = lines[pos + len(tail):pos + len(tail) + 1]
        return "HULU" if after in ("", "\n") else "MASTER"

    def origin_head(self, name, head, window=100):
        """HULU bila teks sebelum potongan tidak berakhir di batas kalimat."""
        if not head:
            return "TIDAK_DIKETAHUI"
        _, lines = self.get(name)
        pos = lines.find(head.lower())
        if pos < 0:
            return "TIDAK_DITEMUKAN"
        before = lines[max(0, pos - window):pos].rstrip()
        if not before:
            return "HULU"
        return "MASTER" if before[-1] in ".!?:" else "HULU"

    def label_rows(self, name):
        """Baris tabel berlabel (Substansi/Pasal) + label kosong di sekitarnya.

        Merged-cell di dokumen sumber membuat baris lanjutan berlabel kosong;
        label pasal baris semacam itu rawan diwarisi dari baris tetangga.
        """
        if name in self._tables:
            return self._tables[name]
        path = next((base / (name or "") for base in SOURCE_DIRS
                     if name and (base / name).exists()), None)
        rows = []
        if path:
            for table in parse_tables(path):
                label_idx = table["roles"].get("substansi")
                if label_idx is None:
                    continue
                prev_label = ""
                for row in table["rows"]:
                    label = row[label_idx].strip() if label_idx < len(row) else ""
                    rows.append({"label": label, "prev": prev_label, "cells": row})
                    if label:
                        prev_label = label
        self._tables[name] = rows
        return rows


def is_placeholder(value):
    return bool(value) and bool(PLACEHOLDER_RE.match(value))


def record_text(rec):
    """Gabungan field kutipan yang tidak kosong (untuk sinyal level record)."""
    return " ".join(flat(rec.get(f)) for f in QUOTE_FIELDS if flat(rec.get(f)))


def audit(records):
    idx = SourceIndex()
    by_doc = collections.defaultdict(list)
    for rec in records:
        by_doc[rec.get("dokumen_sumber")].append(rec)

    findings = []
    for rec in records:
        rid = rec.get("id_usulan")
        doc = rec.get("dokumen_sumber")
        values = {f: flat(rec.get(f)) for f in FIELDS}
        filled = {f: v for f, v in values.items() if v}
        signals = []

        if not filled:
            signals.append("SEMUA_KOSONG")

        for field, value in filled.items():
            if len(value) < DANGLING_MAX:
                if is_placeholder(value):
                    signals.append(f"PLACEHOLDER:{field}")
                continue

            if is_placeholder(value):
                signals.append(f"PLACEHOLDER:{field}")

            if "|" in (rec.get(field) or ""):
                signals.append(f"PIPA_TABEL:{field}")

            if dup_tail(value):
                signals.append(f"DUPLIKASI_EKOR:{field}")

            if bracket_imbalance(value):
                signals.append(f"KURUNG_TIMBANG:{field}")

            tail_hit = TRUNC_TAIL_RE.search(value)
            if tail_hit:
                origin = idx.origin(doc, value[-40:])
                signals.append(f"TRUNC_TAIL_{origin}:{field}")
            elif TRUNC_COMMA_RE.search(value):
                origin = idx.origin(doc, value[-40:])
                signals.append(f"TRUNC_TAIL_{origin}:{field}")

            head_token = value.split()[0]
            head = head_token.rstrip(".,;:").lower()
            if value[0].islower() and not BULLET_RE.match(head_token) and head not in DRAFT_STARTERS:
                origin = idx.origin_head(doc, value[:40])
                signals.append(f"TRUNC_HEAD_{origin}:{field}")

        # Baris lanjutan (label kosong) pada tabel batang tubuh: pasal bisa terwarisi salah.
        if rec.get("target_uu23") == "BATANG_TUBUH":
            rows = idx.label_rows(doc)
            probe = tokens(record_text(rec))
            if probe and rows:
                best = (0.0, None, -1)
                for pos, row in enumerate(rows):
                    row_tokens = tokens(" ".join(row["cells"]))
                    if not row_tokens:
                        continue
                    score = len(probe & row_tokens) / len(probe)
                    if score > best[0]:
                        best = (score, row, pos)
                score, row, pos = best
                rujukan = _norm_header(rec.get("rujukan_pasal") or "")
                if score >= 0.80 and row is not None and not row["label"]:
                    nxt = next((r["label"] for r in rows[pos + 1:] if r["label"]), "")
                    prev_norm, next_norm = _norm_header(row["prev"]), _norm_header(nxt)
                    # Curiga hanya bila pasal terwarisi dari baris BERIKUTNYA, bukan sebelumnya.
                    if next_norm and next_norm in rujukan and prev_norm not in rujukan:
                        signals.append(
                            f"LABEL_BARIS_KOSONG:{row['prev'][:24]} -> {nxt[:24]}")

        # Placeholder pada field kutipan hanya berbahaya bila field pasangannya berisi.
        quote_values = {f: values[f] for f in QUOTE_FIELDS if values.get(f)}
        if any(s.startswith("PLACEHOLDER:") for s in signals):
            placeholder_fields = {s.split(":")[1] for s in signals if s.startswith("PLACEHOLDER:")}
            substantive = [v for f, v in quote_values.items()
                           if f not in placeholder_fields and len(v) >= DANGLING_MAX]
            has_bad_quote = bool(placeholder_fields & set(QUOTE_FIELDS))
            if not (has_bad_quote and substantive):
                signals = [s for s in signals if not s.startswith("PLACEHOLDER:")] or ["PLACEHOLDER_FAITHFUL"]

        if signals:
            bases = {s.split(":")[0] for s in signals}
            severity = min((SEVERITY.get(b, "P3") for b in bases), default="P3")
            if rid in VERIFIED_SPLITS and not (bases & LOSS_SIGNALS):
                severity = "P2"
                signals.append(f"DIVERIFIKASI:{VERIFIED_SPLITS[rid]}")
            findings.append({
                "id_usulan": rid,
                "instansi": rec.get("asal_instansi"),
                "dokumen_sumber": doc,
                "target_uu23": rec.get("target_uu23"),
                "rujukan_pasal": rec.get("rujukan_pasal"),
                "signals": signals,
                "severity": severity,
                "bukti": {f: (v[:240] + "…" if len(v) > 240 else v) for f, v in filled.items()},
            })

    # split record: ekor record terpotong & record berikutnya melanjutkan kalimat
    by_id = {f["id_usulan"]: f for f in findings}
    for doc, recs in by_doc.items():
        for cur, nxt in zip(recs, recs[1:]):
            cur_f = by_id.get(cur.get("id_usulan"))
            if not cur_f or not any(s.startswith("TRUNC_TAIL") for s in cur_f["signals"]):
                continue
            nxt_text = record_text(nxt)
            if not nxt_text or not nxt_text[0].islower():
                continue
            cur_text = record_text(cur)
            if cur_text[-40:] and cur_text[-40:].lower() not in nxt_text.lower():
                cur_f["signals"].append("SPLIT_RECORD")
                cur_f["split_ke"] = nxt.get("id_usulan")

    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--strict", action="store_true", help="exit 1 bila ada temuan P1")
    parser.add_argument("--json-out", default=str(OUT_JSON))
    parser.add_argument("--csv-out", default=str(OUT_CSV))
    args = parser.parse_args()

    records = json.loads(MASTER.read_text(encoding="utf-8"))
    findings = audit(records)

    counter = collections.Counter(s.split(":")[0] for f in findings for s in f["signals"])
    per_field = collections.Counter(
        s.split(":")[1] for f in findings for s in f["signals"]
        if ":" in s and s.split(":")[1] in FIELDS
    )
    p1 = [f for f in findings if f["severity"] == "P1"]

    args.json_out_path = Path(args.json_out)
    args.json_out_path.parent.mkdir(parents=True, exist_ok=True)
    args.json_out_path.write_text(
        json.dumps({"total_record": len(records), "total_temuan": len(findings),
                    "ringkasan_sinyal": dict(counter), "temuan": findings},
                   ensure_ascii=False, indent=1), encoding="utf-8")

    lines = ["id_usulan,severity,target_uu23,dokumen_sumber,signals,rujukan_pasal"]
    for f in findings:
        lines.append(",".join([
            f["id_usulan"], f["severity"], f.get("target_uu23") or "",
            '"%s"' % (f.get("dokumen_sumber") or "").replace('"', "'"),
            '"%s"' % ";".join(f["signals"]),
            '"%s"' % (f.get("rujukan_pasal") or "").replace('"', "'"),
        ]))
    Path(args.csv_out).write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"record diperiksa : {len(records)}")
    sev = collections.Counter(f["severity"] for f in findings)
    print(f"record bertemuan: {len(findings)} "
          f"(P1 {sev['P1']} · P2 {sev['P2']} · P3 {sev['P3']})")
    print("\nsebaran sinyal:")
    for k, v in counter.most_common():
        print(f"  {k:24s} {v:4d}")
    print("\nsebaran field:", dict(per_field))
    print(f"\nartefak: {args.json_out} · {args.csv_out}")

    if p1:
        print("\nP1 teratas:")
        for f in p1[:15]:
            print(f"  {f['id_usulan']:22s} " + "; ".join(f["signals"]))
    if args.strict and p1:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
