#!/usr/bin/env python3
"""Parser pasal generik + pembacaan klausa pencabutan (tanpa dependensi proyek).

Modul ini adalah sumber kebenaran skill `legal-source-registry`. Tidak mengimpor
`common` atau path proyek mana pun; pemanggil memberi path eksplisit.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

GENERIC_BAB_RE = re.compile(r"^BAB\s+([IVXLC]+)$", re.IGNORECASE)
GENERIC_PASAL_RE = re.compile(r"^(?:pasal|pasa[1li\]])\s*(.+)$", re.IGNORECASE)
OCR_DIGIT_MAP = str.maketrans({
    "l": "1", "L": "1", "I": "1", "|": "1", "]": "1",
    "T": "7", "O": "0", "o": "0", "Z": "2", "S": "5", "B": "8",
})

STOP_MARKERS = {"PENJELASAN", "ATURAN PERALIHAN", "ATURAN TAMBAHAN"}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def strip_frontmatter(text: str) -> tuple[str, str]:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.DOTALL)
    if not match:
        return "", text
    return match.group(1), text[match.end():]


def normalize_line(line: str) -> str:
    line = line.replace("\u00a0", " ").replace("\u00ad", "").replace("\u200b", "")
    return re.sub(r"\s+", " ", line).strip()


def meaningful_text(text: str) -> str:
    """Buang penanda halaman dan nomor halaman; sisakan teks pasal yang sebenarnya."""
    cleaned = re.sub(r"<!--\s*halaman\s+\d+\s*-->", "", text or "")
    cleaned = re.sub(r"(?m)^\s*-?\s*\d+\s*-?\s*$", "", cleaned)
    return cleaned.strip()


def roman_to_int(token: str) -> int:
    values = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
    total = 0
    previous = 0
    for char in reversed(token.upper()):
        value = values.get(char, 0)
        if not value:
            return 0
        total += -value if value < previous else value
        previous = max(previous, value)
    return total


def heading_number(line: str) -> tuple[str, str] | None:
    """Kembalikan (pasal, baris_terdeteksi) untuk heading pasal, termasuk varian OCR."""
    normalized = normalize_line(line)
    stripped = re.sub(r"[\s.]+$", "", normalized)
    match = GENERIC_PASAL_RE.match(stripped)
    if not match:
        return None
    token = re.sub(r"\s+", "", match.group(1)).upper()
    if not token or len(token) > 6 or not re.fullmatch(r"[0-9A-Z|\[\]]+", token):
        return None
    if re.fullmatch(r"[IVXLC]+", token):
        value = roman_to_int(token)
        return (str(value), normalized) if 0 < value <= 999 else None
    parts = re.fullmatch(r"([0-9LIT|\[\]]+?)([A-J])", token)
    if parts and parts.group(1).translate(OCR_DIGIT_MAP).isdigit():
        digits = parts.group(1).translate(OCR_DIGIT_MAP)
        return digits + parts.group(2), normalized
    digits = token.translate(OCR_DIGIT_MAP)
    if not digits.isdigit():
        return None
    return digits, normalized


def _heading_from_pattern(pattern: re.Pattern, normalized: str) -> tuple[str, str] | None:
    """Cocokkan heading dengan pola spec, lalu normalisasi token lewat heading_number."""
    match = pattern.match(normalized)
    if not match or not match.groups():
        return None
    detected = heading_number(f"Pasal {match.group(1)}")
    return (detected[0], normalized) if detected else None


def parse_law_markdown(path: Path, *, law_id: str, jenis: str, nomor: str, tahun: str, judul: str,
                       status: str = "berlaku", heading_pattern: str | None = None,
                       stop_markers: list[str] | None = None) -> dict:
    """Baca batang tubuh menjadi pasal-level; berhenti di Penjelasan/Aturan Peralihan.

    `heading_pattern` dan `stop_markers` berasal dari spec. Untuk UU perubahan,
    pola dapat dibatasi ke angka Romawi agar pasal kutipan (mis. “Pasal 9”) tidak
    dianggap pasal UU perubahan itu sendiri.
    """
    text = Path(path).read_text(encoding="utf-8")
    _, body = strip_frontmatter(text)
    lines = body.splitlines()
    stops = {marker.upper() for marker in (stop_markers or STOP_MARKERS)}
    pattern = re.compile(heading_pattern, re.IGNORECASE) if heading_pattern else None

    cut = len(lines)
    for index, line in enumerate(lines):
        normalized = normalize_line(line)
        upper = normalized.upper()
        if normalized.isupper() and (upper in stops or upper.startswith("PENJELASAN ATAS UNDANG-UNDANG")):
            cut = index
            break

    pasal: dict[str, dict] = {}
    current_bab = ""
    bab_title = ""
    pending_bab_title = False
    current_pasal: str | None = None
    buffer: list[str] = []
    audit_variants: list[dict] = []

    def flush():
        nonlocal current_pasal, buffer
        if current_pasal:
            pasal[current_pasal] = {
                "bab": current_bab,
                "bab_judul": bab_title,
                "teks": "\n".join(buffer).strip()[:6000],
            }
        current_pasal, buffer = None, []

    for line in lines[:cut]:
        normalized = normalize_line(line)
        pasal_heading = _heading_from_pattern(pattern, normalized) if pattern else heading_number(line)
        if pasal_heading:
            detected, raw_line = pasal_heading
            flush()
            if re.sub(r"[\s.]+$", "", raw_line) != f"Pasal {detected}":
                audit_variants.append({"terdeteksi": detected, "baris": raw_line[:80]})
            if detected in pasal and meaningful_text(pasal[detected].get("teks", "")):
                continue
            current_pasal = detected
            buffer = []
            continue

        bab_match = GENERIC_BAB_RE.match(normalized)
        if bab_match:
            flush()
            current_bab = bab_match.group(1).upper()
            bab_title = ""
            pending_bab_title = True
            continue
        if pending_bab_title and normalized:
            bab_title = normalized
            pending_bab_title = False
            continue
        if current_pasal:
            buffer.append(line)
    flush()

    numeric = sorted(int(key) for key in pasal if key.isdigit())
    missing = [str(number) for number in range(1, (numeric[-1] if numeric else 0) + 1) if str(number) not in pasal]
    letters = sorted(key for key in pasal if not key.isdigit())

    return {
        "law_id": law_id,
        "jenis": jenis,
        "nomor": nomor,
        "tahun": tahun,
        "judul": judul,
        "status": status,
        "source": {"path": str(path), "sha256": sha256_file(Path(path))},
        "pasal_count": len(pasal),
        "pasal": pasal,
        "parse_audit": {
            "heading_ocr_variants": audit_variants,
            "missing_numeric": missing,
            "lettered_pasal": letters,
            "body_stop_line": cut,
        },
    }


UU23_BAB_RE = re.compile(r"^##\s+BAB\s+([IVXLC]+)\s*(.*)$")
UU23_PASAL_RE = re.compile(r"^####\s+Pasal\s+([0-9]+[A-Z]?)\s*$")
UU23_HEADING_RE = re.compile(r"^#{2,4}\s+(Pasal|BAB|DAFTAR|PENJELASAN)\b")


def parse_uu23(path: Path, *, law_id: str = "UU-23-2014", jenis: str = "UU", nomor: str = "23",
               tahun: str = "2014", judul: str = "Pemerintahan Daerah",
               status: str = "berlaku") -> dict:
    """Parser naskah markdown dengan heading `#### Pasal N` (format markdown-uu23)."""
    text = Path(path).read_text(encoding="utf-8")
    lines = text.splitlines()
    pasal: dict[str, dict] = {}
    current_bab = ""
    bab_title = ""
    pending_bab_title = False
    current_pasal = None
    buffer: list[str] = []

    def flush():
        nonlocal current_pasal, buffer
        if current_pasal:
            body = "\n".join(buffer).strip()
            pasal[current_pasal] = {"bab": current_bab, "bab_judul": bab_title, "teks": body[:6000]}
        current_pasal, buffer = None, []

    for line in lines:
        bab_match = UU23_BAB_RE.match(line)
        if bab_match:
            flush()
            current_bab, bab_title = bab_match.group(1), bab_match.group(2).strip()
            pending_bab_title = not bab_title
            continue
        if pending_bab_title and line.strip():
            if line.startswith("### "):
                bab_title = line[4:].strip()
                pending_bab_title = False
                continue
            if not line.startswith("#"):
                bab_title = line.strip()
                pending_bab_title = False
                continue
        pasal_match = UU23_PASAL_RE.match(line)
        if pasal_match:
            flush()
            current_pasal = pasal_match.group(1)
            buffer = []
            continue
        if current_pasal and UU23_HEADING_RE.match(line):
            flush()
            continue
        if current_pasal:
            buffer.append(line)
    flush()

    return {
        "law_id": law_id,
        "jenis": jenis,
        "nomor": nomor,
        "tahun": tahun,
        "judul": judul,
        "status": status,
        "source": {"path": str(path), "sha256": sha256_file(Path(path))},
        "pasal_count": len(pasal),
        "pasal": pasal,
    }


def fix_reference_ocr(text: str) -> str:
    """Normalisasi glyph OCR hanya untuk nomor rujukan, bukan untuk teks yang disimpan."""
    fixed = re.sub(r"(?<=\d)[Oo](?=\d)", "0", text)
    fixed = re.sub(r"(?<=\d)[lLI](?=\d)", "1", fixed)
    fixed = re.sub(r"(?<=\d)T(?=\d)", "7", fixed)
    fixed = re.sub(r"(?<=\d)[Oo]\b", "0", fixed)
    fixed = re.sub(r"(?<=\d)[lLI]\b", "1", fixed)
    fixed = re.sub(r"Undang[-\u2010-\u2015]\s*Undang", "Undang-Undang", fixed)
    fixed = re.sub(r"\bPasal\s+[lLI|](?=\s|,|$)", "Pasal 1", fixed)
    fixed = re.sub(r"\b([12])O(\d{2})\b", r"\g<1>0\2", fixed)
    return fixed


def parse_article_list(segment: str) -> list[dict]:
    items: list[dict] = []
    for chunk in re.split(r",\s*(?:dan\s+)?(?=Pasal\b)|\s+dan\s+(?=Pasal\b)", segment):
        chunk = chunk.strip(" ;,.")
        match = re.match(r"Pasal\s+(\d{1,3})(.*)$", chunk)
        if not match:
            continue
        pasal = match.group(1)
        rest = match.group(2).strip(" ,;.")
        range_match = re.search(r"sampai\s+dengan\s+Pasal\s+(\d{1,3})", rest)
        if range_match:
            start, end = int(pasal), int(range_match.group(1))
            dampak = [str(number) for number in range(start, end + 1)]
            items.append({
                "rujukan": f"Pasal {pasal} sampai dengan Pasal {end}",
                "pasal": pasal,
                "sampai": str(end),
                "cakupan": "seluruh pasal dalam rentang",
                "sebagian": False,
                "pasal_terdampak": dampak,
            })
            continue
        items.append({
            "rujukan": f"Pasal {pasal}{(' ' + rest) if rest else ''}".strip(),
            "pasal": pasal,
            "cakupan": rest or "seluruh pasal",
            "sebagian": bool(rest),
            "pasal_terdampak": [pasal],
        })
    return items


def parse_revocations(law: dict, config: dict) -> dict:
    """Baca klausa pencabutan berdasarkan konfigurasi spec (tanpa hardcode nomor UU)."""
    source_pasal = str(config.get("source_pasal") or "")
    phrase = config.get("phrase") or ""
    if not source_pasal or not phrase:
        raise ValueError("konfigurasi revocations wajib memuat source_pasal dan phrase")
    entry = (law.get("pasal") or {}).get(source_pasal)
    if not entry:
        raise ValueError(f"hukum tidak memuat Pasal {source_pasal}; pencabutan tidak dapat diverifikasi")
    quote = entry["teks"]
    normalized = fix_reference_ocr(re.sub(r"\s+", " ", quote))
    if phrase not in normalized:
        raise ValueError(f"Pasal {source_pasal} tidak memuat frasa pencabutan: {phrase!r}")

    affects: list[dict] = []
    pasal_map: dict[str, list[str]] = {}

    for whole in config.get("whole_laws") or []:
        nomor, tahun = str(whole["nomor"]), str(whole["tahun"])
        label = str(whole.get("jenis_label") or "Undang-Undang")
        if not re.search(rf"{re.escape(label)}\s+Nomor {nomor}\s+Tahun {tahun}", normalized):
            raise ValueError(f"rujukan {label} {nomor}/{tahun} tidak ditemukan di Pasal {source_pasal}")
        law_key = str(whole.get("law_id") or f"UU-{int(nomor)}-{tahun}")
        affects.append({
            "law_id": law_key,
            "lingkup": "seluruh_undang_undang",
            "rujukan": str(whole.get("rujukan") or f"{label} Nomor {nomor} Tahun {tahun}"),
        })

    for target in config.get("article_targets") or []:
        nomor, tahun = str(target["nomor"]), str(target["tahun"])
        marker = re.escape(str(target["marker"]))
        pattern = rf"{marker}\s*(Pasal\s+.*?)\s*Undang-Undang Nomor {nomor} Tahun {tahun}"
        match = re.search(pattern, normalized, re.DOTALL | re.IGNORECASE)
        if not match:
            raise ValueError(f"daftar pasal {target['law_id']} tidak terbaca di Pasal {source_pasal}")
        items = parse_article_list(match.group(1))
        if not items:
            raise ValueError(f"daftar pasal {target['law_id']} kosong di Pasal {source_pasal}")
        dampak = sorted({key for item in items for key in item["pasal_terdampak"]}, key=int)
        expected = {str(value) for value in target.get("expected_pasal") or []}
        if expected and set(dampak) != expected:
            raise ValueError(f"daftar pasal {target['law_id']} tidak cocok dengan spec: {dampak}")
        affect = {
            "law_id": target["law_id"],
            "lingkup": "pasal_tertentu",
            "pasal": items,
            "pasal_terdampak": dampak,
        }
        if target.get("perlu_tinjau_manual"):
            affect["perlu_tinjau_manual"] = True
        affects.append(affect)
        pasal_map[target["law_id"]] = dampak

    result = {
        "pasal": source_pasal,
        "ayat": str(config.get("ayat") or ""),
        "frasa": phrase,
        "kutipan_verbatim": quote,
        "affects": affects,
        "pasal_terdampak": pasal_map,
        "catatan": "Glyph OCR pada nomor rujukan dinormalisasi hanya untuk pembacaan; "
                   "kutipan verbatim dipertahankan apa adanya.",
    }
    if "UU-23-2014" in pasal_map:
        result["pasal_uu23_terdampak"] = pasal_map["UU-23-2014"]
    return result
