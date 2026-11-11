#!/usr/bin/env python3
"""Bangun registry sumber L6 (TASK-279) dari manifest + hasil L0/L3/L4.

Keputusan owner (D1–D9 = A, 2026-10-25) yang diterapkan:
- D1: registry sumber (berkas ini) + outline kandidat slide (`build_deck_outline.py`).
- D2: ID `SRC-001`…`SRC-017` urut slug manifest, dipatok `sha256`.
- D3: pemilik = **kandidat** dari halaman 1; selalu `terverifikasi: false`.
- D4: bagian spesifik memakai halaman + `card_path` + region/role (di outline).
- D9: kredit per sumber + disclaimer lisensi.

Prinsip:
- Tidak menambah klaim. Nama/institusi hanya diambil dari teks halaman 1 yang benar-benar
  ada; bila halaman 1 berupa citra, teks Lampiran OCR dipakai dengan label eksplisit
  `l0_lampiran_ocr_halaman_1` dan tetap `terverifikasi: false`.
- PPTX: `pages` manifest bernilai 0, sehingga jumlah slide diambil dari `total_halaman`
  frontmatter dan selisihnya terhadap `model_cards` dilaporkan.
- Deterministik: tanpa timestamp; dua kali `--apply` menghasilkan sha256 identik.
- Mode aman: `--dry-run` default; berkas hanya ditulis dengan `--apply`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

import common

MANIFEST = common.MANIFEST
EXTRACT_DIR = common.EXTRACT_DIR
SEMANTIC_DIR = common.PROJECT / "storage" / "semantic"
POINTER_DIR = common.PROJECT / "storage" / "pointers"
DEFAULT_OUT = common.REPORT_DIR / "sumber-paparan.json"

EVIDENCE_STATUS = ("OK", "NO_REGION", "ESTIMATED")
RESIDUAL_ORDER = (
    "L0_GAP", "L0_TERPOTONG", "NO_QUOTE", "TIDAK_LITERAL", "PARAFRASE",
    "TURUNAN", "HUMAN_VERIFIED", "AMBIGU",
)
SRC_RE = re.compile(r"^SRC-(\d{3})$")

# Institusi kanonik: pola paling spesifik lebih dulu.
INSTITUTIONS = (
    (r"Kementerian\s+Koordinator\s+Bidang\s+Politik\s+dan\s+Keamanan",
     "Kementerian Koordinator Bidang Politik dan Keamanan"),
    (r"Kementerian\s+PPN\s*/\s*Bappenas", "Kementerian PPN / Bappenas"),
    (r"Direktorat\s+Pemerintahan,\s+Keuangan\s+Daerah,\s+dan\s+Transfer\s+ke\s+Daerah",
     "Direktorat Pemerintahan, Keuangan Daerah, dan Transfer ke Daerah"),
    (r"Direktorat\s+Jenderal\s+Peraturan\s+Perundang-undangan",
     "Direktorat Jenderal Peraturan Perundang-undangan"),
    (r"(?:Direktorat\s+Jenderal|Ditjen)\s+Otonomi\s+Daerah",
     "Direktorat Jenderal Otonomi Daerah"),
    (r"Kementerian\s+Dalam\s+Negeri", "Kementerian Dalam Negeri"),
    (r"Indonesian\s+Institute\s+for\s+Public\s+Governance\s*\(IIPG\)",
     "Indonesian Institute for Public Governance (IIPG)"),
    (r"Seknas\s+FITRA", "Seknas FITRA"),
    (r"Universitas\s+Padjadjaran", "Universitas Padjadjaran"),
)

# Jabatan: literal berloma lebih dulu, lalu pola umum yang berhenti di koma.
ROLES = (
    r"(Direktur\s+Pemerintahan,\s+Keuangan\s+Daerah,\s+dan\s+Transfer\s+ke\s+Daerah)",
    r"(Asisten\s+Deputi\s+Bidang\s+Koordinasi\s+Desentralisasi\s+dan\s+Otda)",
    r"(Sekretaris\s+Ditjen\s+Otonomi\s+Daerah)",
    r"(Managing\s+Director)",
    r"(Analis\s+Kebijakan)",
    r"(Direktur\s+[A-Z][A-Za-z \-]{2,80}?)(?=\s*(?:,|\.|Jakarta|$))",
    r"(Dosen\s+[A-Z][A-Za-z \-]{2,80}?)(?=\s*(?:,|\.|$))",
)

ACADEMIC_TAIL_RE = re.compile(
    r",\s*(?:S\.H\.|S\.Sos\.|S\.Si\.|M\.H\.|M\.Si\.|M\.Sc\.|M\.A\.|Ph\.D\.|PhD\.)"
    r"(?:[,\s]*(?:S\.H\.|M\.H\.|M\.Si\.|M\.Sc\.|M\.A\.|Ph\.D\.|PhD\.))*\.?"
)
UPPER_ACADEMIC_RE = re.compile(
    r"([A-Z][A-Z]{1,}(?:\s+[A-Z][A-Z]{1,}){1,3})\s+Mso?c\.sc"
)
ROLE_NAME_KEYWORDS_RE = re.compile(
    r"\b(?:Managing\s+Director|Direktur|Dosen|Analis\s+Kebijakan|Asisten\s+Deputi)\b"
)
TRAILING_WORDS_RE = re.compile(
    r"([A-Za-zÀ-ÿ.'’\-]+(?:\s+[A-Za-zÀ-ÿ.'’\-]+){0,4})\s*$"
)
OLEH_RE = re.compile(
    r"Oleh\s*:?\s*(.{0,80}?)"
    r"(?=\s*(?:Seknas|Direktur|Direktorat|Kementerian|Universitas|Jakarta|Dalam\s+acara|"
    r"HP|EMAIL|Msoc|M\.Sc|Ph\.D|PhD|$))",
    re.IGNORECASE,
)
NAME_STOP = {
    "sekretaris", "direktur", "direktorat", "kementerian", "jakarta", "rapat",
    "koordinasi", "nomor", "tahun", "undang", "pemerintahan", "daerah", "oleh",
    "dalam", "acara", "analis", "kebijakan", "managing", "director", "dosen",
    "asisten", "deputi", "kepala", "badan", "lembaga", "universitas", "fakultas",
    "strategi", "revisi", "evaluasi", "paparan", "bahan", "pengantar", "diskusi",
    "materi", "tentang", "konsep", "ideal", "penguatan", "urusan", "keuangan",
    "pemerintah", "pusat", "otonomi", "otda", "kegiatan", "hasil", "laporan",
    "hubungan", "menata", "kembali", "desain", "pembagian", "kewenangan",
    "asimetris", "fiskal", "kritik", "terkait", "perubahan", "implementasi",
    "rekomendasi", "analisis", "tindak", "lanjut", "teknis", "masukan",
    "dan", "atau", "serta", "pada", "untuk", "dengan", "dari", "di", "ke",
    "yang", "ini", "itu", "sebagai", "melalui", "terhadap", "antara",
}


def clean_text(text: str | None) -> str:
    text = re.sub(r"<[^>]+>", " ", str(text or ""))
    text = text.replace("\u00ad", "").replace("**", " ")
    return re.sub(r"\s+", " ", text).strip()


def frontmatter_value(frontmatter: str, key: str) -> str | None:
    match = re.search(rf"^{re.escape(key)}:\s*(.*)$", frontmatter, re.MULTILINE)
    if not match:
        return None
    value = match.group(1).strip().strip("'\"")
    return value or None


def ocr_page(body: str, page: int) -> str:
    match = re.search(
        rf"### Halaman {page} \(OCR.*?\n\n```text\n(.*?)\n```", body, re.DOTALL
    )
    return clean_text(match.group(1)) if match else ""


def page_one_text(slug: str) -> tuple[str, str]:
    """Teks halaman 1 + label sumbernya (`l0_teks_halaman_1`/`l0_lampiran_ocr_halaman_1`)."""
    path = EXTRACT_DIR / f"{slug}.md"
    if not path.exists():
        return "", "tidak_ada"
    text = path.read_text(encoding="utf-8", errors="replace")
    frontmatter, body = common.strip_frontmatter(text)
    first = clean_text(common.page_segments(body).get(1, ""))
    if first:
        return first, "l0_teks_halaman_1"
    fallback = ocr_page(body, 1)
    if fallback:
        return fallback, "l0_lampiran_ocr_halaman_1"
    return "", "tidak_ada"


def snippet(text: str, start: int, end: int, width: int = 220) -> str:
    left = max(0, start - width // 2)
    right = min(len(text), end + width // 2)
    while left > 0 and not text[left - 1].isspace():
        left -= 1
    while right < len(text) and not text[right].isspace():
        right += 1
    prefix = "…" if left > 0 else ""
    suffix = "…" if right < len(text) else ""
    return prefix + text[left:right].strip() + suffix


def _is_stopword(word: str) -> bool:
    return any(part.lower() in NAME_STOP for part in re.split(r"-", word.strip(".,;:")))


def valid_name(raw: str | None) -> str | None:
    if not raw:
        return None
    candidate = raw.strip(" ,;:-")
    words = candidate.split()
    if not 2 <= len(words) <= 4:
        return None
    if any(_is_stopword(word) for word in words):
        return None
    if not all(re.fullmatch(r"[A-Za-zÀ-ÿ.'’\-]+", word) for word in words):
        return None
    if candidate.isupper():
        return " ".join(word.capitalize() for word in words)
    return candidate


def name_from_trailing(before: str) -> tuple[str, int, int] | None:
    match = TRAILING_WORDS_RE.search(before)
    if not match:
        return None
    raw = match.group(1)
    words = raw.split()
    while words and _is_stopword(words[0]):
        words.pop(0)
    if not 2 <= len(words) <= 4:
        return None
    candidate = " ".join(words)
    name = valid_name(candidate)
    if not name:
        return None
    end = match.start(1) + len(raw)
    start = end - len(candidate)
    return name, start, end


def find_name(text: str) -> tuple[str, int, int] | None:
    for match in OLEH_RE.finditer(text):
        name = valid_name(match.group(1))
        if name:
            start = match.start(1)
            return name, start, start + len(name)
    academic = ACADEMIC_TAIL_RE.search(text)
    if academic:
        base = name_from_trailing(text[: academic.start()])
        if base:
            titles = academic.group(0).strip()
            full = f"{base[0]}{titles}"
            return full, base[1], academic.end()
    keyword = ROLE_NAME_KEYWORDS_RE.search(text)
    if keyword:
        trailing = name_from_trailing(text[: keyword.start()])
        if trailing:
            return trailing
    upper = UPPER_ACADEMIC_RE.search(text)
    if upper:
        raw = upper.group(1)
        name = " ".join(word.capitalize() for word in raw.split())
        return name, upper.start(1), upper.end(1)
    return None


def _gap(anchor: tuple[int, int] | None, span: tuple[int, int]) -> int:
    if not anchor:
        return 0
    a_start, a_end = anchor
    b_start, b_end = span
    if b_end <= a_start:
        return a_start - b_end
    if b_start >= a_end:
        return b_start - a_end
    return 0


def find_institution(
    text: str, anchor: tuple[int, int] | None = None
) -> tuple[str, int, int] | None:
    found: dict[str, tuple[int, int]] = {}
    for pattern, canonical in INSTITUTIONS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match and canonical not in found:
            found[canonical] = (match.start(), match.end())
    if not found:
        return None

    kemendagri = found.get("Kementerian Dalam Negeri")
    otda = found.get("Direktorat Jenderal Otonomi Daerah")
    if kemendagri and otda:
        span = (min(kemendagri[0], otda[0]), max(kemendagri[1], otda[1]))
        return "Kementerian Dalam Negeri — Direktorat Jenderal Otonomi Daerah", *span

    bappenas = found.get("Kementerian PPN / Bappenas")
    pkdtkd = found.get("Direktorat Pemerintahan, Keuangan Daerah, dan Transfer ke Daerah")
    if bappenas and pkdtkd:
        span = (min(bappenas[0], pkdtkd[0]), max(bappenas[1], pkdtkd[1]))
        return (
            "Direktorat Pemerintahan, Keuangan Daerah, dan Transfer ke Daerah — "
            "Kementerian PPN / Bappenas",
            *span,
        )

    priority = {canonical: index for index, (_, canonical) in enumerate(INSTITUTIONS)}
    canonical, span = min(
        found.items(), key=lambda item: (_gap(anchor, item[1]), priority[item[0]])
    )
    return canonical, *span


def find_role(text: str) -> tuple[str, int, int] | None:
    for pattern in ROLES:
        match = re.search(pattern, text)
        if match:
            return match.group(1).strip(" .,;:-"), match.start(1), match.end(1)
    return None


def owner_candidate(slug: str) -> dict:
    text, source = page_one_text(slug)
    base = {
        "nama": None,
        "institusi": None,
        "jabatan": None,
        "bukti_halaman": 1 if text else None,
        "kutipan": None,
        "sumber_bukti": source,
        "terverifikasi": False,
        "status": "halaman_1_tanpa_teks",
        "catatan": "Halaman 1 tidak memuat teks; pemilik perlu diisi owner.",
    }
    if not text:
        return base

    name = find_name(text)
    role = find_role(text)
    anchor_span = (name[1], name[2]) if name else ((role[1], role[2]) if role else None)
    institution = find_institution(text, anchor_span)
    anchor = name or role or institution
    if not anchor:
        base["status"] = "tidak_teridentifikasi"
        base["kutipan"] = snippet(text, 0, min(len(text), 80))
        base["catatan"] = (
            "Halaman 1 tidak memuat nama/jabatan/institusi yang dapat dikenali; "
            "pemilik perlu dikonfirmasi owner."
        )
        return base

    base.update(
        {
            "nama": name[0] if name else None,
            "institusi": institution[0] if institution else None,
            "jabatan": role[0] if role else None,
            "kutipan": snippet(text, anchor[1], anchor[2]),
            "status": "kandidat",
        }
    )
    if source == "l0_lampiran_ocr_halaman_1":
        base["catatan"] = (
            "Teks berasal dari Lampiran OCR L0 (belum diverifikasi manusia); "
            "jangan dipakai sebagai kredit final sebelum owner mengonfirmasi."
        )
    else:
        base["catatan"] = (
            "Kandidat dari teks halaman 1; wajib dikonfirmasi owner sebelum dipakai "
            "sebagai kredit."
        )
    return base


def load_pointer_stats(slug: str) -> Counter:
    path = POINTER_DIR / f"{slug}.jsonl"
    if not path.exists():
        raise SystemExit(f"❌ pointer tidak ditemukan: {path}")
    records = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    counter: Counter = Counter(record["status"] for record in records)
    counter["_pages_berbukti"] = len(
        {record["page"] for record in records if record["status"] in EVIDENCE_STATUS}
    )
    return counter


def load_card_count(slug: str) -> int:
    path = SEMANTIC_DIR / f"{slug}.json"
    if not path.exists():
        raise SystemExit(f"❌ kartu L3 tidak ditemukan: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    return len(payload.get("model_cards") or {})


def build_source(index: int, document: dict) -> dict:
    slug = document["slug"]
    extract_path = EXTRACT_DIR / f"{slug}.md"
    if not extract_path.exists():
        raise SystemExit(f"❌ hasil L0 tidak ditemukan: {extract_path}")
    frontmatter, _ = common.strip_frontmatter(
        extract_path.read_text(encoding="utf-8", errors="replace")
    )
    total_halaman = frontmatter_value(frontmatter, "total_halaman")
    perihal = frontmatter_value(frontmatter, "perihal") or Path(document["file"]).stem
    cards = load_card_count(slug)
    stats = load_pointer_stats(slug)
    slide_count = int(total_halaman) if total_halaman else document["pages"]
    evidence = sum(stats.get(status, 0) for status in EVIDENCE_STATUS)
    residual = sum(stats.get(status, 0) for status in RESIDUAL_ORDER)
    return {
        "source_id": f"SRC-{index:03d}",
        "slug": slug,
        "berkas": document["file"],
        "format": document["ext"],
        "sha256": document["sha256"],
        "halaman_atau_slide": slide_count,
        "halaman_manifest": document["pages"],
        "jumlah_kartu": cards,
        "selisih_kartu_halaman": slide_count - cards,
        "halaman_berbukti": stats["_pages_berbukti"],
        "jumlah_bukti": evidence,
        "jumlah_ok": stats.get("OK", 0),
        "jumlah_no_region": stats.get("NO_REGION", 0),
        "jumlah_residual": residual,
        "perihal": perihal,
        "pemilik_kandidat": owner_candidate(slug),
    }


def build_registry(manifest_path: Path = MANIFEST) -> dict:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    documents = manifest.get("documents") or []
    sources = [build_source(index, document) for index, document in enumerate(documents, 1)]
    for index, source in enumerate(sources, 1):
        if source["source_id"] != f"SRC-{index:03d}":
            raise SystemExit("❌ ID sumber tidak berurutan")
    return {
        "schema_version": "1.0.0",
        "generated_from": "manifests/sumber.json",
        "manifest_sha256": common.sha256_file(manifest_path),
        "count": len(sources),
        "policy": {
            "id": "SRC-001…SRC-017 urut slug manifest, dipatok sha256",
            "pemilik": "kandidat halaman 1; wajib terverifikasi:false",
            "halaman_pptx": "jumlah slide dari total_halaman frontmatter; selisih kartu dilaporkan",
        },
        "total_halaman_atau_slide": sum(source["halaman_atau_slide"] for source in sources),
        "total_bukti": sum(source["jumlah_bukti"] for source in sources),
        "total_residual": sum(source["jumlah_residual"] for source in sources),
        "sources": sources,
    }


def owner_label(candidate: dict) -> str:
    parts = [
        value
        for value in (candidate.get("nama"), candidate.get("jabatan"), candidate.get("institusi"))
        if value
    ]
    if not parts:
        return f"– ({candidate.get('status')})"
    return " — ".join(parts)


def summary_lines(registry: dict) -> list[str]:
    lines = [
        f"{'SRC':7s} {'fmt':5s} {'hlm':>4s} {'kartu':>5s} {'bukti':>5s} {'res':>4s}  pemilik kandidat",
        "-" * 110,
    ]
    for source in registry["sources"]:
        lines.append(
            f"{source['source_id']:7s} {source['format']:5s} {source['halaman_atau_slide']:4d} "
            f"{source['jumlah_kartu']:5d} {source['jumlah_bukti']:5d} "
            f"{source['jumlah_residual']:4d}  {owner_label(source['pemilik_kandidat'])}"
        )
    return lines


def apply_registry(registry: dict, out: Path) -> str:
    text = json.dumps(registry, ensure_ascii=False, indent=2) + "\n"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Bangun registry sumber L6 (SRC-001…).")
    parser.add_argument("--manifest", default=str(MANIFEST))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--apply", action="store_true", help="tulis berkas (default: dry-run)")
    parser.add_argument("--dry-run", action="store_true", help="tidak menulis berkas (default)")
    parser.add_argument("--preview", type=int, default=0, help="cetak N baris ringkasan")
    args = parser.parse_args()

    if args.apply and args.dry_run:
        parser.error("--apply dan --dry-run tidak dapat digabung")

    registry = build_registry(Path(args.manifest))
    owners = Counter(source["pemilik_kandidat"]["status"] for source in registry["sources"])
    verified = sum(1 for source in registry["sources"] if source["pemilik_kandidat"]["terverifikasi"])

    print(
        f"📚 {registry['count']} sumber · {registry['total_halaman_atau_slide']} halaman/slide · "
        f"bukti {registry['total_bukti']} · residual {registry['total_residual']}"
    )
    print(
        "👤 pemilik: "
        + " · ".join(f"{status} {owners[status]}" for status in sorted(owners))
        + f" · terverifikasi {verified}/{registry['count']}"
    )
    if args.preview:
        print("-" * 110)
        print("\n".join(summary_lines(registry)[: args.preview]))

    if args.apply:
        digest = apply_registry(registry, Path(args.out))
        print(f"🔑 sha256: {digest}")
        print(f"✅ {args.out}")
    else:
        probe = json.dumps(registry, ensure_ascii=False, indent=2) + "\n"
        print(f"🔑 sha256 (kandidat): {hashlib.sha256(probe.encode('utf-8')).hexdigest()}")
        print("🔎 dry-run: tidak ada berkas ditulis (pakai --apply untuk menulis)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
