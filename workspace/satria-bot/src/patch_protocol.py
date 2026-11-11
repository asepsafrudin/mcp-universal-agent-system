"""
Patch protocol Web Studio: asisten MAF mengusulkan perubahan teks naskah sebagai blok
<patch>{"original","replacement","rationale"}</patch>. Server hanya memvalidasi dan meneruskan;
penerapan selalu lewat persetujuan pengguna (Terima/Tolak) di canvas, dengan undo.

Aturan keselamatan:
- patch hanya diminta bila pengguna menyorot teks (selection) — model tidak mengedit sembarang bagian;
- `original` harus berada di dalam sorotan DAN ditemukan unik di naskah, jika tidak status ditandai;
- teks patch adalah DATA, dirender memakai textContent di UI.

Env: SATRIA_STUDIO_PATCHES=1 (default aktif; 0/false/off menonaktifkan)
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Optional

MAX_PATCHES = 3
MAX_ORIGINAL = 4000
MAX_REPLACEMENT = 8000
MAX_RATIONALE = 300

PATCH_INSTRUCTION = (
    "\n\n[INSTRUKSI PATCH — jangan disebut ke pengguna] Jika pengguna meminta MENGUBAH/MERUMUSKAN ULANG/"
    "MEMPERBAIKI teks sorotan, sertakan usulan perubahan sebagai blok terpisah (maks 3) di akhir jawaban, "
    "setelah penjelasan singkat: "
    '<patch>{"original":"<salinan PERSIS potongan dari teks sorotan>","replacement":"<teks pengganti>",'
    '"rationale":"<alasan singkat>"}</patch>. '
    "`original` WAJIB salinan persis dari <selected_text> (boleh sebagian), jangan mengubah bagian di luar sorotan. "
    "Jangan sertakan blok patch bila pengguna hanya bertanya/menganalisis."
)

_BLOCK_RE = re.compile(r"<patch>(.*?)</patch>", re.DOTALL | re.IGNORECASE)
_OPEN_TAIL_RE = re.compile(r"<patch>.*\Z", re.DOTALL | re.IGNORECASE)


def studio_patches_enabled() -> bool:
    return os.environ.get("SATRIA_STUDIO_PATCHES", "1").strip().lower() not in {"0", "false", "off"}


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _balance_markers(document: str, start: int, end: int) -> tuple[int, int]:
    """Bila span memuat penanda markdown (*, _, `) berjumlah ganjil, perluas ke pasangannya
    agar penggantian tidak meninggalkan penanda yatim (mis. sorotan 'urusan *konkuren' dari '*konkuren*')."""
    for ch in "*_`":
        if document[start:end].count(ch) % 2 == 1:
            j = end
            while j < len(document) and document[j] == ch:
                j += 1
            if j > end:
                end = j
                continue
            i = start
            while i > 0 and document[i - 1] == ch:
                i -= 1
            start = i
    return start, end


def find_unique_span(original: str, document: str) -> dict[str, Any]:
    """Cari `original` di `document`. Exact dulu; lalu toleran spasi & penanda markdown antar-kata.

    Return {status: ok|not_found|ambiguous, start, end}. Offset hanya bila status ok.
    """
    if not original or not document:
        return {"status": "not_found"}
    n = document.count(original)
    if n == 1:
        i = document.index(original)
        return {"status": "ok", "start": i, "end": i + len(original)}
    if n > 1:
        return {"status": "ambiguous"}
    tokens = original.split()
    if not tokens:
        return {"status": "not_found"}
    sep = r"[*_`]*\s+[*_`]*"
    pattern = sep.join(re.escape(t) for t in tokens)
    matches = list(re.finditer(pattern, document))
    if len(matches) == 1:
        m = matches[0]
        start, end = _balance_markers(document, m.start(), m.end())
        return {"status": "ok", "start": start, "end": end}
    return {"status": "ambiguous" if matches else "not_found"}


def extract_patches(
    text: str,
    document: str = "",
    selection_text: Optional[str] = None,
) -> tuple[str, list[dict[str, Any]]]:
    """Kembalikan (teks_bersih, patches). Tidak pernah melempar exception."""
    if not text:
        return "", []
    patches: list[dict[str, Any]] = []
    for m in _BLOCK_RE.finditer(text):
        if len(patches) >= MAX_PATCHES:
            break
        try:
            obj = json.loads(m.group(1).strip())
        except (ValueError, TypeError):
            continue
        if not isinstance(obj, dict):
            continue
        original, replacement = obj.get("original"), obj.get("replacement")
        if not isinstance(original, str) or not isinstance(replacement, str):
            continue
        if not original.strip() or original == replacement:
            continue
        if len(original) > MAX_ORIGINAL or len(replacement) > MAX_REPLACEMENT:
            continue
        rationale = obj.get("rationale")
        rationale = _norm(rationale)[:MAX_RATIONALE] if isinstance(rationale, str) else ""

        check = find_unique_span(original, document)
        status = check["status"]
        if status == "ok" and selection_text is not None and _norm(original) not in _norm(selection_text):
            status = "out_of_selection"
        patches.append({
            "id": f"p{len(patches) + 1}",
            "original": original,
            "replacement": replacement,
            "rationale": rationale,
            "status": status,
        })
    clean = _BLOCK_RE.sub("", text)
    clean = _OPEN_TAIL_RE.sub("", clean)
    return clean.rstrip(), patches
