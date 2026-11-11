#!/usr/bin/env python3
"""Utilitas bersama L3: ekstraksi angka, parser JSON, prompt, dan verifikasi kartu.

Prinsip: model hanya boleh menyebut angka/rujukan yang ada di halaman (atau hasil
hitungan daftar), dan kutipan harus verbatim. Pelanggaran dicatat, bukan dibuang diam-diam.
"""

from __future__ import annotations

import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher

SCHEMA_VERSION = "1.1.0"

NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")
URL_RE = re.compile(
    r"\b(?:https?://|www\.)?[\w.-]+\.(?:com|co\.id|go\.id|or\.id|ac\.id|net|org|id)/\S+",
    re.IGNORECASE,
)
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
LEGAL_RE = re.compile(r"\bUU\s+(?:Nomor|No\.?)\s*\d{1,3}\s+Tahun\s+\d{4}", re.IGNORECASE)
LEGAL_ENTITY_RE = re.compile(
    r"\b(?:(?:Perubahan\s+(?:atas\s+|ke-?\d+\s+atas\s+)?)?"
    r"(?:UU|Undang-Undang|Perppu|PP|Perpres|Permenko(?:\s+Polkam)?)\s*"
    r"(?:Nomor|No\.?)?\s*(\d{1,3})\s*"
    r"(?:Tahun\s*(\d{4})|/\s*(\d{4})))",
    re.IGNORECASE,
)
PASAL_RE = re.compile(r"\bPasal\s+\d{1,3}[A-Z]?(?:\s+ayat\s*\(\d+\))?", re.IGNORECASE)
PASAL_RANGE_RE = re.compile(
    r"\b(?:Pasal|Ps\.|Psl\.)\s*(\d{1,3}[A-Z]?)\s*(?:s\.d\.|sd|sampai(?:\s+dengan)?|[–\-])\s*(\d{1,3}[A-Z]?)",
    re.IGNORECASE,
)
LEGAL_REF_RE = re.compile(
    r"\b(?:(?:Perubahan\s+(?:atas\s+|ke-?\d+\s+atas\s+)?)?"
    r"(?:UU|Undang-Undang|Perppu|PP|Perpres|Permenko(?:\s+Polkam)?)\s*"
    r"(?:No\.?|Nomor)?\s*\d{1,3}\s*"
    r"(?:Tahun\s*\d{4}|/\s*\d{4}))",
    re.IGNORECASE,
)
PASAL_CITE_RE = re.compile(r"\bPasal\s+\d{1,3}[A-Z]?", re.IGNORECASE)
DOCNUM_RE = re.compile(r"\b(?:[A-Z]{1,5}[-.]?\d{1,4}|\d{1,4}(?:\.\d{1,4}){1,4})/[A-Za-z0-9][\w./-]{3,}")
LIST_RE = re.compile(r"^\s*(\d{1,2})\.\s+\S")
QUOTE_ARTIFACT_RE = re.compile(r"[|*#<>]")
REPAIR_THRESHOLD = 0.95

CARD_KEYS = ("judul", "inti_pesan", "poin", "data", "anomali", "confidence")


def _strict(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip().lower()


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def _unicode_norm(text: str) -> str:
    """Normalisasi tipografi: NFKC, tanda hubung, kutip, soft hyphen."""
    text = unicodedata.normalize("NFKC", text or "")
    text = text.replace("\u00ad", "")
    for dash in ("\u2010", "\u2011", "\u2012", "\u2013", "\u2014", "\u2015"):
        text = text.replace(dash, "-")
    for quote in ("\u2018", "\u2019", "\u201a", "\u201b", "\u2032"):
        text = text.replace(quote, "'")
    for quote in ("\u201c", "\u201d", "\u201e", "\u201f", "\u2033"):
        text = text.replace(quote, '"')
    return re.sub(r"\s+", " ", text).strip().lower()


def _markdown_norm(text: str) -> str:
    """Normalisasi tipografi + buang penanda markdown/HTML (tanpa mengubah kata)."""
    text = _unicode_norm(text)
    text = re.sub(r"<br\s*/?>", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[*_`#]+", "", text)
    return re.sub(r"\s+", " ", text).strip()


def quote_is_verbatim(quote: str, page_text: str) -> bool:
    if not quote or len(quote.strip()) < 8:
        return False
    if _strict(quote) in _strict(page_text):
        return True
    if _unicode_norm(quote) in _unicode_norm(page_text):
        return True
    normalized = _markdown_norm(quote)
    return bool(normalized) and normalized in _markdown_norm(page_text)


def _page_sentences(page_text: str) -> list[str]:
    """Gabung baris terbungkus dahulu agar kalimat tidak terpotong di tengah.

    Titik hanya dianggap akhir kalimat bila diikuti huruf kapital/kutip, sehingga
    singkatan seperti “No.” atau “hal.” tidak memecah kalimat.
    """
    flat = re.sub(r"<br\s*/?>", " ", page_text or "")
    flat = re.sub(r"(?<!\n)\n(?!\n)", " ", flat)
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z\u201c\"'(])|\n{2,}", flat)
    return [part.strip() for part in parts if len(part.strip()) >= 12]


def repair_quotes(card: dict, page_text: str, threshold: float = REPAIR_THRESHOLD) -> list[dict]:
    """Satukan `kutipan`/`parafrase`: verbatim → kutipan, mirip → verbatim, sisanya parafrase.

    Proses ini konvergen: parafrase yang ternyata ada di halaman dipromosikan kembali.
    Kutipan asli setiap penggantian dicatat agar dapat diaudit.
    """
    pool: list[str] = []
    seen: set[str] = set()
    for key in ("kutipan", "parafrase"):
        for item in card.get(key) or []:
            if isinstance(item, str) and item not in seen:
                seen.add(item)
                pool.append(item)
        card.pop(key, None)
    if not pool:
        return []
    kept: list[str] = []
    moved: list[str] = []
    repairs: list[dict] = []
    candidates: list[str] | None = None
    for quote in pool:
        if len(quote.strip()) < 8:
            kept.append(quote)
            continue
        if quote_is_verbatim(quote, page_text):
            kept.append(_squash(quote))
            continue
        if candidates is None:
            candidates = _page_sentences(page_text)
        best, ratio = "", 0.0
        for candidate in candidates:
            score = SequenceMatcher(None, _unicode_norm(quote), _unicode_norm(candidate)).ratio()
            if score > ratio:
                best, ratio = candidate, score
        length_ratio = len(_strict(best)) / max(1, len(_strict(quote)))
        clean = (
            bool(best)
            and not QUOTE_ARTIFACT_RE.search(best)
            and 0.7 <= length_ratio <= 1.4
        )
        if clean and ratio >= threshold:
            verbatim = _squash(best)
            kept.append(verbatim)
            repairs.append({"asli": quote, "verbatim": verbatim, "kemiripan": round(ratio, 3)})
        else:
            moved.append(quote)
    if kept:
        card["kutipan"] = kept
    if moved:
        card["parafrase"] = moved
    return repairs


def normalize_number(token: str) -> str:
    """Kanonik angka Indonesia/Inggris tanpa kehilangan presisi.

    - Dua jenis pemisah: pemisah terakhir desimal, sisanya ribuan
      (`506.560,74` -> `506560.74`).
    - Satu jenis berulang: semuanya ribuan (`11.682.353` -> `11682353`).
    - Satu pemisah: 1-2 digit atau >3 digit di belakang -> desimal; 3 digit
      -> ribuan kecuali bagian depan `0` (`0.379` tetap desimal).
    """
    token = token.strip()
    if not token:
        return token
    if "." in token and "," in token:
        decimal_sep = "." if token.rfind(".") > token.rfind(",") else ","
        thousand_sep = "," if decimal_sep == "." else "."
        cleaned = token.replace(thousand_sep, "").replace(decimal_sep, ".")
    elif "." in token or "," in token:
        sep = "." if "." in token else ","
        if token.count(sep) > 1:
            cleaned = token.replace(sep, "")
        else:
            head, _, tail = token.partition(sep)
            if len(tail) == 3 and head.lstrip("0"):
                cleaned = head + tail
            else:
                cleaned = f"{head}.{tail}"
    else:
        cleaned = token
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return token
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def extract_numbers(text: str) -> set[str]:
    cleaned = URL_RE.sub(" ", text or "")
    return {normalize_number(m.group(0)) for m in NUMBER_RE.finditer(cleaned)}


def parse_article_range(text: str) -> list[dict]:
    """Ekstraksi rentang pasal atomik (mis. 'Ps.31 sd 56', 'Pasal 10–15')."""
    ranges: list[dict] = []
    for match in PASAL_RANGE_RE.finditer(text or ""):
        raw = match.group(0)
        start_str, end_str = match.group(1), match.group(2)
        try:
            start_num = int(re.sub(r"[A-Za-z]", "", start_str))
            end_num = int(re.sub(r"[A-Za-z]", "", end_str))
        except (ValueError, TypeError):
            start_num, end_num = None, None
        ranges.append({
            "type": "article_range",
            "start": start_num,
            "end": end_num,
            "start_str": start_str,
            "end_str": end_str,
            "raw": raw,
        })
    return ranges


def extract_content_numbers(text: str) -> set[str]:
    """Angka isi kartu: rentang pasal, rujukan hukum (UU/Pasal) dan nomor dokumen tidak dihitung."""
    cleaned = URL_RE.sub(" ", text or "")
    cleaned = DOCNUM_RE.sub(" ", cleaned)
    cleaned = PASAL_RANGE_RE.sub(" ", cleaned)
    cleaned = LEGAL_REF_RE.sub(" ", cleaned)
    cleaned = PASAL_CITE_RE.sub(" ", cleaned)
    return {normalize_number(m.group(0)) for m in NUMBER_RE.finditer(cleaned)}


def list_lengths(page_text: str) -> list[int]:
    lengths: list[int] = []
    current = 0
    expected = 1
    for line in page_text.splitlines():
        match = LIST_RE.match(line)
        if match:
            number = int(match.group(1))
            if number == expected:
                current += 1
                expected += 1
            elif number == 1:
                if current:
                    lengths.append(current)
                current, expected = 1, 2
            else:
                if current:
                    lengths.append(current)
                current, expected = 0, 1
        else:
            if current:
                lengths.append(current)
            current, expected = 0, 1
    if current:
        lengths.append(current)
    return lengths


def allowed_numbers(page_text: str) -> set[str]:
    allowed = extract_numbers(page_text)
    lengths = list_lengths(page_text)
    allowed |= {str(n) for n in lengths}
    if lengths:
        allowed.add(str(sum(lengths)))
    return allowed


def canonical_legal_id(jenis: str, nomor: str | int, tahun: str | int) -> str:
    """Format ID kanonik: {jenis}:{nomor}:{tahun} (huruf kecil)."""
    j = (jenis or "uu").strip().lower()
    if j in ("undang-undang", "uu"):
        j = "uu"
    elif j in ("peraturan pemerintah", "pp"):
        j = "pp"
    elif j in ("peraturan presiden", "perpres"):
        j = "perpres"
    elif j in ("peraturan pemerintah pengganti undang-undang", "perppu", "perpu"):
        j = "perppu"
    return f"{j}:{str(nomor).strip()}:{str(tahun).strip()}"


def extract_legal_entities(text: str) -> dict[str, dict]:
    """Ekstraksi entitas hukum terstruktur dengan ID kanonik dan daftar varian mentah."""
    entities: dict[str, dict] = {}
    for match in LEGAL_ENTITY_RE.finditer(text or ""):
        raw = match.group(0)
        # Tentukan jenis dari awal frasa
        raw_lower = raw.lower()
        if "perppu" in raw_lower or "perpu" in raw_lower:
            jenis = "perppu"
        elif "perpres" in raw_lower:
            jenis = "perpres"
        elif "pp " in raw_lower or "peraturan pemerintah" in raw_lower:
            jenis = "pp"
        elif "permenko" in raw_lower:
            jenis = "permenko"
        else:
            jenis = "uu"
        nomor = match.group(1)
        tahun = match.group(2) or match.group(3)
        if not nomor or not tahun:
            continue
        cid = canonical_legal_id(jenis, nomor, tahun)
        if cid not in entities:
            entities[cid] = {
                "id": cid,
                "jenis": jenis.upper(),
                "nomor": str(nomor),
                "tahun": str(tahun),
                "raw_variants": [raw],
            }
        else:
            if raw not in entities[cid]["raw_variants"]:
                entities[cid]["raw_variants"].append(raw)
    return entities


def extract_refs(text: str) -> dict[str, list]:
    legal_ents = extract_legal_entities(text)
    return {
        "legal": sorted({m.group(0) for m in LEGAL_RE.finditer(text or "")} | {v for e in legal_ents.values() for v in e["raw_variants"]}),
        "legal_entities": legal_ents,
        "pasal": sorted({m.group(0) for m in PASAL_RE.finditer(text or "")}),
        "document": sorted({m.group(0) for m in DOCNUM_RE.finditer(text or "")}),
        "temporal": sorted(set(YEAR_RE.findall(text or ""))),
    }


def parse_json_block(raw: str) -> dict | None:
    if not raw:
        return None
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, re.DOTALL)
    candidate = fenced.group(1) if fenced else None
    if candidate is None:
        start = raw.find("{")
        end = raw.rfind("}")
        candidate = raw[start:end + 1] if start != -1 and end > start else None
    if not candidate:
        return None
    try:
        data = json.loads(candidate)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def card_text(card: dict) -> str:
    parts = [str(card.get("judul", "")), str(card.get("inti_pesan", ""))]
    parts += [str(item) for item in card.get("poin", []) or []]
    for item in card.get("data", []) or []:
        if isinstance(item, dict):
            parts.append(str(item.get("nilai", "")))
            parts.append(str(item.get("konteks", "")))
    for item in card.get("anomali", []) or []:
        if isinstance(item, dict):
            parts.append(str(item.get("deskripsi", "")))
    parts += [str(quote) for quote in card.get("kutipan", []) or []]
    parts += [str(quote) for quote in card.get("parafrase", []) or []]
    return "\n".join(parts)


def verify_card(card: dict, page_text: str, slug: str | None = None,
                page: int | None = None) -> list[dict]:
    findings: list[dict] = []
    allowed = allowed_numbers(page_text)
    page_refs = extract_refs(page_text)
    text = card_text(card)

    for number in extract_content_numbers(text):
        if number not in allowed:
            findings.append({"gate": "semantic_number", "severity": "WARNING",
                             "message": f"angka '{number}' tidak ada di halaman/daftar"})

    # Verifikasi rentang pasal atomik (baik dari teks maupun metadata rentang pada data[])
    detected_ranges = parse_article_range(text)
    for item in card.get("data") or []:
        if isinstance(item, dict) and item.get("rentang"):
            r_obj = item["rentang"]
            if isinstance(r_obj, dict) and r_obj.get("raw"):
                detected_ranges.append(r_obj)

    # Deduplikasi detected_ranges berdasarkan (start_str, end_str) atau raw
    unique_ranges: list[dict] = []
    seen_ranges: set[str] = set()
    for r in detected_ranges:
        key = _unicode_norm(r.get("raw") or f"{r.get('start_str')}-{r.get('end_str')}")
        if key not in seen_ranges:
            seen_ranges.add(key)
            unique_ranges.append(r)
    detected_ranges = unique_ranges

    page_ranges = parse_article_range(page_text)
    for r in detected_ranges:
        raw_val = r.get("raw") or ""
        s_str, e_str = str(r.get("start_str") or r.get("start") or ""), str(r.get("end_str") or r.get("end") or "")
        # Verifikasi: literal raw ada di teks halaman, ATAU start dan end keduanya ada pada rentang halaman
        literal_match = quote_is_verbatim(raw_val, page_text) or (_unicode_norm(raw_val) in _unicode_norm(page_text))
        endpoints_in_page = False
        if not literal_match:
            for pr in page_ranges:
                if pr.get("start_str") == s_str and pr.get("end_str") == e_str:
                    endpoints_in_page = True
                    break
        if literal_match or endpoints_in_page:
            findings.append({"gate": "semantic_range", "severity": "INFO", "code": "RANGE_VERIFIED",
                             "message": f"rentang pasal '{raw_val}' terverifikasi di halaman"})
        else:
            findings.append({"gate": "semantic_range", "severity": "WARNING", "code": "RANGE_UNVERIFIED",
                             "message": f"rentang pasal '{raw_val}' tidak ditemukan di halaman"})

    # Verifikasi rujukan hukum menggunakan ID kanonik
    card_legal_ents = extract_legal_entities(text)
    page_legal_ents = page_refs.get("legal_entities") or extract_legal_entities(page_text)
    for cid, ent in card_legal_ents.items():
        if cid not in page_legal_ents:
            # Fallback jika varian mentah muncul di teks halaman
            raw_matched = any(
                quote_is_verbatim(v, page_text) or (_unicode_norm(v) in _unicode_norm(page_text))
                for v in ent.get("raw_variants", [])
            )
            if not raw_matched:
                rep_var = ent["raw_variants"][0] if ent.get("raw_variants") else cid
                findings.append({"gate": "semantic_legal", "severity": "WARNING",
                                 "message": f"rujukan hukum tidak ada di halaman: {rep_var} (ID kanonik: {cid})"})

    try:
        import legal_registry

        registry = legal_registry.load()
        if registry:
            findings.extend(legal_registry.check_card_text(registry, text, slug or "", page))
    except ImportError:
        pass

    for quote in card.get("kutipan", []) or []:
        if not isinstance(quote, str) or len(quote.strip()) < 8:
            continue
        if not quote_is_verbatim(quote, page_text):
            findings.append({"gate": "semantic_quote", "severity": "ERROR",
                             "message": f"kutipan tidak verbatim: {quote[:60]}"})

    for quote in card.get("parafrase", []) or []:
        if not isinstance(quote, str) or len(quote.strip()) < 8:
            continue
        findings.append({"gate": "semantic_quote", "severity": "INFO", "code": "KUTIPAN_PARAFRASE",
                         "message": f"parafrase (bukan kutipan verbatim): {quote[:60]}"})
    return findings


def verification_status(findings: list[dict]) -> str:
    """Draft bila ada ERROR/WARNING atau kutipan yang masih parafrase."""
    for item in findings:
        if item.get("severity") in ("ERROR", "WARNING"):
            return "draft"
        if item.get("code") == "KUTIPAN_PARAFRASE":
            return "draft"
    return "terverifikasi"


def build_prompt(seed: dict, page_text: str, has_image: bool) -> str:
    refs = extract_refs(page_text)
    numbers = sorted(allowed_numbers(page_text))
    schema = (
        '{"judul": str, "inti_pesan": str, "poin": [str], "data": [{"nilai": str, "konteks": str}], '
        '"anomali": [{"jenis": str, "deskripsi": str}], "kutipan": [str], "confidence": number}'
    )
    context = page_text if len(page_text) <= 2600 else page_text[:2600] + "…"
    layout = seed.get("layout_archetype")
    layout_note = (f" (bentuk visual: {layout}; urutan: {seed.get('order_mode')})"
                   if layout else "")
    return (
        "Anda menyusun KARTU SEMANTIK untuk SATU halaman paparan pemerintah. "
        "Balas HANYA JSON valid (tanpa penjelasan) dengan bentuk:\n" + schema + "\n\n"
        f"Arketipe halaman: {seed.get('archetype')}{layout_note}. "
        f"Judul kandidat: {seed.get('title_hint')}.\n"
        f"Angka yang boleh disebut (dari halaman/daftar): {', '.join(numbers)}.\n"
        f"Rujukan yang ada: legal={refs['legal']}; nomor_dokumen={refs['document']}.\n"
        + ("Gambar halaman terlampir: gunakan untuk membaca bagan/grafik, jangan mengarang label.\n" if has_image else "")
        + ("Gunakan bentuk visual (kolom/baris/kartu) untuk memahami hubungan antarbagian; "
           "kutipan tetap harus verbatim dari teks halaman.\n" if layout else "")
        + "Aturan: jangan menambah angka/rujukan di luar daftar; isi 'kutipan' hanya potongan verbatim; "
        "maksimal 6 poin dan 5 item data; jangan memakai nomor halaman sebagai data; untuk tabel, "
        "ringkas maksimal 5 baris dan jangan mendaftar semua angka; "
        "bila tidak terbaca tulis '[tidak terbaca]'.\n\n"
        "TEKS HALAMAN:\n" + context
    )