#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Normalizer naskah hukum untuk matriks komparasi UU 23/2014.

Fungsi utama:
- Menyambung kembali baris yang terpotong akibat *soft-wrap* ekstraksi PDF/DOCX
  (``a. batasan pengertian atau<br>definisi;`` -> satu kalimat utuh).
- Menjaga markup redline (``<span style="color:red">``, strikethrough) tetap utuh,
  termasuk ketika span menyeberangi batas baris.
- Mengklasifikasikan hierarki naskah (BAB, Pasal, ayat, huruf, angka, butir) agar
  renderer dapat memberi indentasi menggantung bertingkat.
- Menghasilkan fragmen HTML inline (``<span class="nk ...">``) yang aman dipakai di
  dalam sel tabel Markdown.

Tidak mengubah substansi: teks tidak ditulis ulang, hanya pemenggalan baris dan
penataan struktur yang dirapikan.
"""

from __future__ import annotations

import html
import re

BR_RE = re.compile(r"<\s*br\s*/?\s*>", re.I)
TAG_RE = re.compile(r"<\s*/?\s*[A-Za-z][^>]*>")
END_RE = re.compile(r"[.;:?!]\s*$")

CARRY_TAGS = {"span", "b", "strong", "em", "i", "u", "s", "del", "sub", "sup"}
ALLOWED_TAGS = CARRY_TAGS | {"a"}
ALLOWED_ATTRS = {"style", "class", "title", "href", "id", "data-ref"}
CONJ_RE = re.compile(r"^(?:dan|atau|dan/atau|serta|maupun)\b", re.I)
NOMOR_RE = re.compile(r"(?:Nomor(?:\s+Surat)?|No\.?)\s*:", re.I)
NOMOR_END_RE = re.compile(r"(?:Nomor(?:\s+Surat)?|No\.?)\s*:$", re.I)
LABEL_MARKER_RE = re.compile(
    r"^([A-Z][\w/\-]*(?:\s+[A-Za-z][\w/.\-]*){0,2}:)\s+"
    r"(?=(?:\*\*|__)?(?:\(\d+\)|\d+[.)]|[a-z][.)]|[\u2022\-\u2013\u2014])(?:\*\*|__)?\s)"
)
LABEL_PROSE_RE = re.compile(
    r"^([A-Z][\w/\-]*(?:\s+[A-Za-z][\w/.\-]*){0,2}:)\s+(.+)$", re.S
)
PLACEHOLDERS = {"", "-", "—", "–", "tidak ada", "n/a", "none", "nil"}
# Wingdings/Symbol private-use bullets -> bullet Unicode yang punya glyph.
SYMBOL_MAP = str.maketrans({"\uf0b7": "•", "\uf0a7": "•"})
AKTOR_RE = re.compile(
    r"^(Pemerintah\s+Daerah\s+Kabupaten/Kota|"
    r"Pemerintah\s+Daerah\s+Provinsi|"
    r"Pemerintah\s+Daerah\s+Kabupaten|"
    r"Pemerintah\s+Daerah\s+Kota|"
    r"Pemerintah\s+Kabupaten/Kota|"
    r"Pemerintah\s+Provinsi|"
    r"Pemerintah\s+Pusat|"
    r"Pemerintah\s+Daerah|"
    r"Kabupaten/Kota|Kab/Kota|Provinsi|Pusat|Kabupaten|Kota|Daerah)"
    r"\b(?=\s+[a-z])"
)

STRUCT_RE = re.compile(
    r"""^(?:
        BAB\s+[IVXLCDM]+
      | Bagian\s+\S+
      | Paragraf\s+\d+
      | Pasal\s+\d+[A-Z]?
      | \(\d+\)
      | \d+(?:\.(?=\s|$)|\)(?=\s|$))
      | [a-z][.)]
      | [\u2022\-\u2013\u2014]
      | (?:Menimbang|Mengingat|Memutuskan|Menetapkan|Memerintahkan)\s*:
      | [A-Z][\w/\-]*(?:\s+[A-Za-z][\w/.\-]*){0,2}:(?:\s|$)
    )""",
    re.X,
)

JUDUL_RE = re.compile(r"^[A-Z][A-Z0-9\s,.'()\-]{3,}:$")


def _sanitize_tag(tag: str) -> str:
    """Izinkan hanya tag inline yang aman; buang atribut berbahaya."""
    m = re.match(r"<\s*(/?)\s*([A-Za-z][\w:-]*)(.*?)\s*/?>$", tag, re.S)
    if not m:
        return ""
    closing, name, attrs = m.group(1), m.group(2).lower(), m.group(3)
    if name not in ALLOWED_TAGS:
        return ""
    if closing:
        return f"</{name}>"
    kept = []
    for am in re.finditer(r"""([\w:-]+)\s*=\s*("([^"]*)"|'([^']*)'|([^\s>]+))""", attrs):
        key = am.group(1).lower()
        value = am.group(3) or am.group(4) or am.group(5) or ""
        if key not in ALLOWED_ATTRS or key.startswith("on"):
            continue
        if key == "style" and re.search(r"expression|javascript:|url\s*\(", value, re.I):
            continue
        kept.append(f'{key}="{html.escape(value, quote=True)}"')
    suffix = (" " + " ".join(kept)) if kept else ""
    return f"<{name}{suffix}>"


def _escape_text(text: str, *, keep_separators: bool = True) -> str:
    """Bersihkan penanda markdown, normalisasi spasi, lalu escape HTML."""
    text = html.unescape(text).replace("\xa0", " ")
    text = text.replace("**", "").replace("`", "")
    text = re.sub(r"(?<!\*)\*(?!\*)", "", text)
    text = re.sub(r"(?<=[A-Za-z])\s+-(?=[A-Za-z])", "-", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    if keep_separators:
        text = re.sub(r"\s+([,.;:!?])", r"\1", text)
    return html.escape(text, quote=False)


def _visible(raw: str) -> str:
    text = TAG_RE.sub("", raw)
    text = html.unescape(text).replace("\xa0", " ")
    text = text.replace("**", "").replace("`", "")
    text = re.sub(r"(?<!\*)\*(?!\*)", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _separator(prev: str, nxt: str) -> str:
    if not prev or not nxt:
        return ""
    if prev.endswith("-") and nxt[:1].isalpha():
        return ""
    if prev.endswith("/") or nxt.startswith("/"):
        return ""
    if nxt[:1] in ",.;:)]}":
        return ""
    return " "


def _join_plain(prev: str, nxt: str) -> str:
    return prev + _separator(prev, nxt) + nxt if prev else nxt


def _join_raw(parts: list[str]) -> str:
    out = parts[0].strip()
    plain = _visible(parts[0])
    for raw in parts[1:]:
        nxt = raw.strip()
        nxt_plain = _visible(nxt)
        out += _separator(plain, nxt_plain) + nxt
        plain = _join_plain(plain, nxt_plain)
    return out


def _is_paragraph_break(prev: str, nxt: str) -> bool:
    if not prev or not nxt or CONJ_RE.match(nxt):
        return False
    if NOMOR_END_RE.search(prev):
        return False
    if prev.rstrip().endswith(":"):
        return bool(re.match(r"^[\"'“(\[]?[A-Z]", nxt))
    if not END_RE.search(prev):
        return False
    return bool(re.match(r"^[\"'“(\[]?[A-Z0-9]", nxt))


def _render_raw(raw: str) -> str:
    out = []
    pos = 0
    for m in TAG_RE.finditer(raw):
        out.append(_escape_text(raw[pos:m.start()]))
        out.append(_sanitize_tag(m.group(0)))
        pos = m.end()
    out.append(_escape_text(raw[pos:]))
    return "".join(out)


def _balance(fragment: str, carry: list[str]) -> tuple[str, list[str]]:
    """Tutup tag formatif di akhir blok dan buka kembali di blok berikutnya."""
    if carry:
        fragment = "".join(carry) + fragment
    stack: list[tuple[str, str]] = []
    for m in TAG_RE.finditer(fragment):
        tag = m.group(0)
        if tag.startswith("</"):
            name = re.match(r"</\s*([A-Za-z][\w:-]*)", tag)
            if name and any(n == name.group(1).lower() for n, _ in stack):
                target = name.group(1).lower()
                while stack:
                    n, _ = stack.pop()
                    if n == target:
                        break
        else:
            name = re.match(r"<\s*([A-Za-z][\w:-]*)", tag)
            if name and name.group(1).lower() in CARRY_TAGS:
                stack.append((name.group(1).lower(), tag))
    closes = "".join(f"</{name}>" for name, _ in reversed(stack))
    return fragment + closes, [tag for _, tag in stack]


RANK = {"ayat": 0, "huruf": 1, "butir": 1, "angka": 2, "huruf-kurung": 3, "angka-kurung": 4}


def _classify(plain: str, prev_type: str | None) -> tuple[str, str]:
    text = plain.strip()

    if re.match(r"^BAB\s+[IVXLCDM]+\b", text):
        return "bab", ""
    if re.match(r"^Bagian\s+\S+", text, re.I):
        return "bagian", ""
    if re.match(r"^Paragraf\s+\d+", text, re.I):
        return "paragraf", ""
    if re.match(r"^Pasal\s+\d+[A-Z]?\s*$", text, re.I):
        return "pasal", ""
    if re.match(r"^(?:Menimbang|Mengingat|Memutuskan|Menetapkan|Memerintahkan)\s*:", text, re.I):
        return "judul", ""
    if re.match(r"^[A-Z][\w/\-]*(?:\s+[A-Za-z][\w/.\-]*){0,2}:(?:\s|$)", text):
        return "label", ""
    actor = AKTOR_RE.match(text)
    if actor:
        return "aktor", actor.group(1)

    m = re.match(r"^(\((\d+)\))", text)
    if m:
        number = int(m.group(2))
        if prev_type in {"angka", "huruf-kurung", "angka-kurung"}:
            return "angka-kurung", m.group(1)
        if prev_type == "huruf" and number == 1:
            return "angka-kurung", m.group(1)
        return "ayat", m.group(1)

    m = re.match(r"^(\d+\.)(?=\s|$)", text)
    if m:
        return "angka", m.group(1)

    m = re.match(r"^([a-z]\.)\s", text)
    if m:
        return "huruf", m.group(1)

    m = re.match(r"^([a-z]\))(?=\s|$)", text)
    if m:
        return "huruf-kurung", m.group(1)

    m = re.match(r"^(\d+\))(?=\s|$)", text)
    if m:
        return "angka-kurung", m.group(1)

    if re.match(r"^[\u2022\-\u2013\u2014]\s", text):
        return "butir", text[0]

    if JUDUL_RE.match(text) and len(text) <= 110:
        return "judul", ""

    return "teks", ""


def _group_lines(text: str) -> list[list[str]]:
    raw = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    raw = BR_RE.sub("\n", raw)
    groups: list[list[str]] = []
    current: list[str] = []
    prev_plain = ""
    new_para = True

    for line in raw.split("\n"):
        visible = _visible(line)
        if not visible:
            if current:
                groups.append(current)
                current = []
            prev_plain = ""
            new_para = True
            continue
        is_nomor = bool(NOMOR_RE.search(visible))
        struct_hit = bool(STRUCT_RE.match(visible)) and not is_nomor
        if current and (new_para or struct_hit
                        or _is_paragraph_break(prev_plain, visible)):
            groups.append(current)
            current = []
        current.append(line)
        prev_plain = _join_plain(prev_plain, visible) if prev_plain else visible
        new_para = False

    if current:
        groups.append(current)
    return groups


def _split_top_level(raw: str) -> list[str]:
    """Pecah pada ';' tingkat atas; abaikan tag HTML, entitas, dan tanda kurung."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    i = 0
    while i < len(raw):
        if raw[i] == "<":
            end = raw.find(">", i)
            if end != -1:
                buf.append(raw[i:end + 1])
                i = end + 1
                continue
        if raw[i] == "&":
            entity = re.match(r"&[A-Za-z#0-9]+;", raw[i:])
            if entity:
                buf.append(entity.group(0))
                i += len(entity.group(0))
                continue
        char = raw[i]
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth = max(0, depth - 1)
        if char == "•" and depth == 0:
            piece = "".join(buf).strip()
            if piece:
                parts.append(piece)
            buf = [char]
            i += 1
            continue
        if char == ";" and depth == 0:
            buf.append(char)
            piece = "".join(buf).strip()
            if piece:
                parts.append(piece)
            buf = []
            i += 1
            continue
        buf.append(char)
        i += 1
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def parse_blocks(text: str) -> list[dict]:
    """Urai teks menjadi blok logis ber-hierarki."""
    text = str(text or "").translate(SYMBOL_MAP)
    blocks: list[dict] = []
    carry: list[str] = []
    prev_type: str | None = None
    stack: list[int] = []

    def emit(fragment: str) -> None:
        nonlocal prev_type
        visible = _visible(fragment)
        if not visible:
            return
        kind, prefix = _classify(visible, prev_type)
        if kind in RANK:
            rank = RANK[kind]
            while stack and stack[-1] >= rank:
                stack.pop()
            level = 0 if rank == 0 else min(rank, len(stack) + 1)
            stack.append(rank)
        else:
            stack.clear()
            level = 0
        fragment, carry[:] = _balance(_render_raw(fragment), carry)
        blocks.append({
            "type": kind,
            "level": level,
            "prefix": prefix,
            "text": visible,
            "html": fragment,
        })
        prev_type = kind

    for group in _group_lines(text):
        joined = _join_raw(group)
        pieces: list[str] = []
        for piece in _split_top_level(joined):
            if pieces and re.fullmatch(r"(?:dan|atau|dan/atau|serta|maupun)[\s.;]*",
                                        _visible(piece), re.I):
                pieces[-1] = pieces[-1].rstrip() + " " + piece.strip()
            else:
                pieces.append(piece)
        for piece in pieces:
            label = LABEL_MARKER_RE.match(piece)
            if label:
                emit(label.group(1))
                emit(piece[label.end():].lstrip())
                continue
            prose = LABEL_PROSE_RE.match(piece)
            if prose and _visible(prose.group(2)).lower() not in PLACEHOLDERS:
                emit(prose.group(1))
                emit(prose.group(2))
            else:
                emit(piece)
    return blocks


LIST_TYPES = {"ayat", "huruf", "angka", "huruf-kurung", "angka-kurung", "butir", "aktor"}


def _render_block(block: dict) -> str:
    inner = block["html"]
    if block["type"] == "label" and ":" in inner:
        cut = inner.index(":") + 1
        inner = f"<strong>{inner[:cut]}</strong>{inner[cut:]}"

    prefix = block.get("prefix") or ""
    if block["type"] in LIST_TYPES and prefix:
        cut = inner.find(prefix)
        head = inner[:cut] if cut != -1 else ""
        if cut != -1 and "<" not in head:
            body = inner[cut + len(prefix):].lstrip()
            inner = (f'<span class="nk-marker">{prefix}</span>'
                     f'<span class="nk-body">{body}</span>')
            extra = " nk-aktor-long" if block["type"] == "aktor" and " " in prefix else ""
            return (f'<span class="nk nk-list nk-{block["type"]}{extra} '
                    f'nk-l{block["level"]}">{inner}</span>')

    return f'<span class="nk nk-{block["type"]} nk-l{block["level"]}">{inner}</span>'


def normalize_html(text: str, limit: int | None = None) -> str:
    """Teks sumber -> fragmen HTML naskah yang sudah dirapikan."""
    if 'class="nk ' in str(text or ""):
        return str(text)
    blocks = parse_blocks(text)
    if not blocks:
        return ""
    full = "".join(_render_block(b) for b in blocks)
    if not limit:
        return full

    visible_len = sum(len(b["text"]) + 1 for b in blocks)
    if visible_len <= limit:
        return full

    head: list[str] = []
    used = 0
    for block in blocks:
        if used >= max(limit - 40, 1):
            break
        head.append(_render_block(block))
        used += len(block["text"]) + 1
    if not head:
        head.append(_render_block(blocks[0]))
    return (
        f'<details class="kutipan"><summary>{"".join(head)} '
        f'<em>(kutipan dipadatkan — klik untuk membuka)</em></summary>'
        f'<span class="kutipan-full">{full}</span></details>'
    )


def md_cell(text: str, empty: str = "—", limit: int | None = None) -> str:
    """Fragmen untuk sel tabel Markdown (pipa di-escape, tanpa newline)."""
    out = normalize_html(text, limit=limit)
    if not out:
        return empty
    return out.replace("|", "\\|").replace("\n", " ")


def plain_text(text: str) -> str:
    """Teks polos hasil normalisasi (untuk pembanding/validasi)."""
    return " ".join(block["text"] for block in parse_blocks(text))
