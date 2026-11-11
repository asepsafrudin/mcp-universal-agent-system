#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""clean_bagian_i.py — klasifikasi & pembersihan Bagian I (hibrida + HITL).

Perbaikan TASK-260:
  - label judul di awal (`**Judul:** …`) dilepas sebelum cek cue, sehingga
    rekomendasi seperti "Perlunya komitmen …" tidak lagi jatuh ke `ambigu`;
  - rujukan "Pasal X/ayat (Y)" saja TIDAK lagi dianggap normatif — hanya cue draf
    atau kata deontik yang menandai norma;
  - kategori baru `instruksi` untuk perintah penyusunan ("Tambahkan ayat …") yang
    tidak merumuskan klausul;
  - kategori baru `restatement-kandidat` untuk baris yang mengulang teks pasal
    eksisting (dibandingkan dengan `uu23_2014_naskah_asli.json`). Kategori ini
    HANYA sinyal telaah manusia, tidak pernah dipindah otomatis.

Alur `main()`: default DRY-RUN (hanya mencetak rencana). `--apply` membackup peta
strict lebih dulu, lalu memindahkan rekomendasi/deskriptif/instruksi ke K2.

Pemakaian:
    python3 clean_bagian_i.py            # dry-run
    python3 clean_bagian_i.py --apply    # terapkan
"""

import argparse
import json
import re
import shutil
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
STRICT = BASE / "workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl"
MASTER = BASE / "storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
BASELINE = BASE / "storage/reports/uu23_2014_naskah_asli.json"
REPORT_DIR = BASE / "storage/reports"

PASAL = re.compile(r"\bPasal\s+\d+[A-Z]?\b", re.I)
AYAT = re.compile(r"\bayat\s*\(?\d+\)?", re.I)
DRAFT = re.compile(r"diubah menjadi|diubah sehingga|berbunyi|sebagai berikut|ditambahkan|ditambah|disisipkan|dihapus|diganti|dibaca", re.I)
REC_CUE = re.compile(r"^(sebaiknya|perlu|perlunya|disarankan|agar|usul|usulan|saran|mohon|diharapkan|diperlukan)\b", re.I)
IMPERATIF = re.compile(
    r"^(perjelas|perkuat|perluas|tetapkan|tegaskan|evaluasi|tingkatkan|berikan|kaji|tinjau|dorong|dukung|"
    r"mengatur|menyederhanakan|memberikan|menggabungkan|memperkuat|memperluas|menegaskan|menetapkan)\b",
    re.I)
INSTRUKSI = re.compile(
    r"^(tambahkan|menambahkan|menambah|penambahan|sisipkan|menyisipkan|revisi|merevisi|mengubah|ubah|hapus|menghapus)\b",
    re.I)
# Instruksi yang sekaligus memuat teks rumusan (mis. "Mengubah ayat (2) menjadi: (2) …",
# "Tambahkan angka 51 … Angka (51) X adalah …"). Bila ada, baris diperlakukan normatif.
TEKS_DALAM_INSTRUKSI = re.compile(
    r'["“”]|\(\d+\)|\bmenjadi\s*:|\bberbunyi\b|\bsebagai berikut\b|\badalah\b|'
    r'\bangka\s*\(\d+\)|\bpenjelasan\s+pasal\b|(?:^|\s)[a-z]\.\s',
    re.I)
NORM = re.compile(r"\b(wajib|dapat|harus|berwenang|dilarang|ditetapkan|dilakukan|dianggap|berlaku|sebagaimana dimaksud|paling sedikit|paling lama|berhak)\b", re.I)
META = re.compile(r"^(perubahan|lebih|menegaskan|mempertegas|membatasi|mendorong|penguatan|penyesuaian|penambahan|penyempurnaan|harmonisasi)\b", re.I)
JUDUL = re.compile(r"^[^:\n]{3,80}:\s+")
# Kepala yang diakhiri pengantar isi BUKAN judul: "… meliputi:" diikuti daftar adalah norma.
JUDUL_KONTEN = re.compile(
    r"(meliputi|adalah|yaitu|yakni|terdiri atas|berbunyi|sebagai berikut|mencakup|antara lain)\s*$",
    re.I)
LIST_ITEM = re.compile(r"(?:^|\s)([a-z])\.\s*([^;]+)")

RESTATEMENT_JACCARD = 0.35
RESTATEMENT_CONTAIN = 0.70
STOPWORDS = {
    "dan", "atau", "yang", "di", "ke", "dari", "dalam", "pada", "untuk", "dengan", "oleh",
    "tidak", "ini", "itu", "a", "b", "c", "sebagaimana", "dimaksud", "ayat", "huruf",
}

LABEL_PATTERNS = [
    re.compile(r"^\s*Pasal\s+\d+[A-Z]?\s*(?:ayat\s*\(?\d+\)?)?\s*(?:diubah(?:\s+redaksionalnya)?\s+menjadi|diubah\s+sehingga|dibaca|berbunyi)\s*[:\-]?\s*", re.I),
    re.compile(r"^\s*Pasal\s+\d+[A-Z]?\s*(?:ayat\s*\(?\d+\)?)?\s*(?:setelah|sebelum)?\s*(?:ayat\s*\(?\d+\)?)?\s*(?:disisipkan|ditambahkan|diubah(?:\s+dan\s+dibaca)?|diberi tambahan|dibaca)\b[^:]{0,120}:\s*", re.I),
    re.compile(r"^\s*Ayat\s*\(?\d+\)?(?:\s*(?:dan|s\.d\.)?\s*ayat\s*\(?\d+\)?)*\s*(?:diubah|diberi tambahan|dibaca)\b[^:]{0,80}:\s*", re.I),
    re.compile(r"^\s*(?:Mengubah|Diubah|Disisipkan|Ditambahkan|Ditambah|Menambahkan|Penambahan)\b[^:]{0,180}:\s*", re.I),
    re.compile(r"^\s*Penambahan\s+Ayat\s*\(?\d+\)?\s*", re.I),
    re.compile(r"^\s*Pasal\s+\d+[A-Z]?\s*(?:ayat\s*\(?\d+\)?)?\s*[:\-]\s*", re.I),
    re.compile(r"^\s*Pasal\s+\d+[A-Z]?\s*(?:ayat\s*\(?\d+\)?)?\s+(?=[A-Z0-9])"),
]


def plain(text):
    t = re.sub(r"<\s*br\s*/?\s*>", " ", str(text or ""), flags=re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    t = t.replace("**", "").replace("*", "").replace("`", "")
    return re.sub(r"\s+", " ", t).strip()


def strip_label(text):
    """Lepas label judul pendek di awal ("Judul: …") agar cue berjangkar bekerja."""
    t = plain(text)
    m = JUDUL.match(t)
    if not m:
        return t
    head = m.group(0)[:-1].strip()
    if len(head.split()) > 10 or re.search(r"[.;!?]$", head):
        return t
    if re.match(r"(?i)(pasal|ayat|huruf)\b", head) or JUDUL_KONTEN.search(head):
        return t
    rest = t[m.end():].lstrip()
    if re.match(r"(?i)(\(?\d+\)?|[a-z])\.?\s", rest):
        return t
    return rest or t


def clean_label(text):
    t = plain(text)
    for rx in LABEL_PATTERNS:
        new = rx.sub("", t, count=1).strip()
        # Tolak hasil yang menyisakan pecahan angka ("Pasal 11-14 …" -> "14 …").
        if new != t and len(new) >= 25 and not re.match(r"^\d+\s", new):
            t = new
    return t


def _norm(text):
    t = str(text or "").lower()
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _tokens(text):
    return set(_norm(text).split()) - STOPWORDS


def pasal_number(rujukan):
    m = re.search(r"pasal\s*(\d+)", str(rujukan or ""), re.I)
    return m.group(1) if m else None


def load_baseline(path=BASELINE):
    """Peta nomor pasal -> daftar teks (teks lengkap + tiap ayat)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out = {}
    for bab in data.get("bab_list", []):
        for p in (bab.get("pasal_list") or bab.get("pasal") or []):
            teks = [p.get("teks_lengkap", "")] + list(p.get("ayat") or [])
            out[str(p.get("nomor"))] = [t for t in teks if t]
    return out


def restatement_score(text, baseline, pasal):
    """Skor kemiripan terhadap teks pasal eksisting: (jaccard, containment)."""
    if not baseline or not pasal:
        return None
    a = _tokens(text)
    if len(a) < 4:
        return None
    best = (0.0, 0.0)
    for cand in baseline.get(str(pasal), []):
        b = _tokens(cand)
        if not b:
            continue
        inter = len(a & b)
        best = max(best, (inter / len(a | b), inter / len(a)))
    return best


def has_new_list_item(text, baseline_texts):
    """True bila daftar berhuruf memuat butir yang tidak ada di teks pasal eksisting.

    Mengutip naskah asli lalu menambah butir baru adalah metode redline yang sah;
    baris seperti itu tidak boleh ditandai sebagai restatement.
    """
    items = [m.group(2).strip() for m in LIST_ITEM.finditer(str(text or ""))]
    if len(items) < 2 or not baseline_texts:
        return False
    base = set()
    for t in baseline_texts:
        base |= _tokens(t)
    for item in items:
        toks = _tokens(item)
        if len(toks) < 2:
            continue
        if len(toks & base) / len(toks) < 0.5:
            return True
    return False


def classify(text, baseline=None, pasal=None):
    raw = plain(text)
    t = strip_label(raw)
    if not t:
        return "ambigu"
    # Awalan instruksi penyusunan dinilai lebih dulu: "Menambahkan …:" bukan imbauan.
    if INSTRUKSI.search(raw):
        if TEKS_DALAM_INSTRUKSI.search(raw):
            return "normatif"
        return "instruksi"
    if REC_CUE.search(t) or IMPERATIF.search(t):
        return "rekomendasi"
    if DRAFT.search(t) or NORM.search(t):
        return "normatif"
    score = restatement_score(t, baseline, pasal)
    if score and score[0] >= RESTATEMENT_JACCARD and score[1] >= RESTATEMENT_CONTAIN:
        if not has_new_list_item(t, (baseline or {}).get(str(pasal), [])):
            return "restatement-kandidat"
    if META.search(t):
        return "deskriptif"
    return "ambigu"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--apply", action="store_true", help="Terapkan perubahan (default DRY-RUN)")
    args = ap.parse_args()

    rows = [json.loads(line) for line in STRICT.read_text(encoding="utf-8").splitlines() if line.strip()]
    master = {r["id_usulan"]: r for r in json.loads(MASTER.read_text(encoding="utf-8"))}
    baseline = load_baseline()

    i_rows = [r for r in rows if r["section"] == "I_REDLINE_BATANG"]
    moved, cleaned, review, hitl = [], [], [], []
    for row in i_rows:
        rid = row["id_usulan"]
        rec = master[rid]
        text = plain(rec.get("usulan_norma_baru"))
        kind = classify(text, baseline, pasal_number(rec.get("rujukan_pasal")))
        if kind in ("rekomendasi", "deskriptif", "instruksi"):
            row.update({"section": "K2_KAJIAN_PERMASALAHAN",
                        "presentasi": "K2_KAJIAN_PERMASALAHAN",
                        "reason": "REKOMENDASI", "alasan": "REKOMENDASI"})
            moved.append((rid, kind))
            continue
        if kind == "normatif":
            new = clean_label(text)
            if new != text and new:
                row["teks_bersih"] = new
                cleaned.append(rid)
            continue
        if kind == "restatement-kandidat":
            review.append((rid, row.get("lokus", ""), text[:300]))
            continue
        hitl.append((rid, row.get("lokus", ""), text[:300]))

    from collections import Counter
    print(f"Bagian I: {len(i_rows)} baris · rekomendasi/instruksi→K2: {len(moved)} · "
          f"dibersihkan: {len(cleaned)} · restatement-kandidat: {len(review)} · ambigu: {len(hitl)}")
    for rid, kind in moved:
        print(f"  → K2 [{kind}] {rid}")
    for rid, lok, text in review:
        print(f"  ! restatement-kandidat {rid} · {lok} · {text[:110]}")

    if not args.apply:
        print("DRY-RUN: tidak ada berkas yang ditulis. Gunakan --apply untuk menerapkan.")
        return

    backup = BASE / "storage/backups" / f"task-260-bagian-i-{datetime.now():%Y%m%d_%H%M%S}"
    backup.mkdir(parents=True, exist_ok=True)
    shutil.copy2(STRICT, backup / STRICT.name)
    STRICT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")

    counts = Counter(r["section"] for r in rows)
    (REPORT_DIR / "task-260-bagian-i-map.json").write_text(json.dumps({
        "moved": moved, "cleaned": cleaned,
        "restatement_kandidat": [{"id": a, "lokus": b, "text": c} for a, b, c in review],
        "hitl": [{"id": a, "lokus": b, "text": c} for a, b, c in hitl],
        "sections": dict(counts), "total": len(rows)}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Backup:", backup)
    print("Seksi:", dict(counts), "| total:", len(rows))


if __name__ == "__main__":
    main()
