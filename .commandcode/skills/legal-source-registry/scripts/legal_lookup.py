#!/usr/bin/env python3
"""Lookup hukum deterministik (exact match), tanpa dependensi proyek.

Status:
- `PASAL_LEVEL`     : hukum ada di registry dan pasal-pasalnya terindeks.
- `TERDAFTAR`       : hukum ada di katalog, teks pasal belum diindeks.
- `TIDAK_TERDAFTAR` : tidak ada di sumber mana pun (belum tentu tidak sah).
"""

from __future__ import annotations

import json
import re
from pathlib import Path

REF_RE = re.compile(
    r"\b(Permenko(?:\s+Polkam)?|"
    r"Peraturan\s+Menteri\s+Koordinator(?:\s+Bidang\s+Politik\s+dan\s+Keamanan)?|"
    r"Perppu|Peraturan\s+Pemerintah\s+Pengganti\s+Undang\s*[-\u2013\u2014]?\s*Undang|"
    r"UU|(?<!Pengganti )Undang\s*[-\u2013\u2014]?\s*Undang|PP|Peraturan\s+Pemerintah|Perpres|Peraturan\s+Presiden)"
    r"\s+(?:No\.?|Nomor)\s*(\d{1,3})\s+Tahun\s+(\d{4})",
    re.IGNORECASE,
)
PASAL_RE = re.compile(r"\bPasal\s+(\d{1,3}[A-Z]?)", re.IGNORECASE)
UUD_RE = re.compile(r"UUD\s*(?:Negara\s*Republik\s*Indonesia\s*)?(?:Tahun\s*)?1945", re.IGNORECASE)

LAW_FORWARD_WINDOW = 40
LAW_BACKWARD_WINDOW = 40
UUD_WINDOW = 120

JENIS_MAP = {
    "uu": "UU",
    "undang-undang": "UU",
    "undang undang": "UU",
    "pp": "PP",
    "peraturan pemerintah": "PP",
    "perppu": "Perppu",
    "peraturan pemerintah pengganti undang-undang": "Perppu",
    "perpres": "Perpres",
    "peraturan presiden": "Perpres",
    "permenko": "Permenko",
    "permenko polkam": "Permenko",
    "peraturan menteri koordinator": "Permenko",
    "peraturan menteri koordinator bidang politik dan keamanan": "Permenko",
}


def load(path: Path) -> dict | None:
    target = Path(path)
    if not target.exists():
        return None
    return json.loads(target.read_text(encoding="utf-8"))


def normalize_jenis(raw: str) -> str:
    """Normalisasi jenis hukum, termasuk varian OCR “Undang- Undang”."""
    key = re.sub(r"\s*[-\u2013\u2014]\s*", "-", raw.strip().lower())
    key = re.sub(r"\s+", " ", key)
    return JENIS_MAP.get(key, raw.strip())


def law_id(jenis: str, nomor: str, tahun: str) -> str:
    return f"{normalize_jenis(jenis).upper()}-{int(nomor)}-{int(tahun)}"


def law_status(registry: dict, jenis: str, nomor: str, tahun: str) -> dict:
    key = law_id(jenis, nomor, tahun)
    if key in (registry.get("laws") or {}):
        return {"law_id": key, "status": "PASAL_LEVEL"}
    registered = {item["law_id"] for item in registry.get("catalog", [])}
    if key in registered:
        return {"law_id": key, "status": "TERDAFTAR"}
    return {"law_id": key, "status": "TIDAK_TERDAFTAR"}


def pasal_status(registry: dict, key: str, pasal: str) -> str:
    law = (registry.get("laws") or {}).get(key)
    if not law:
        return "TIDAK_CAKUP"
    if pasal.upper() in law.get("pasal", {}):
        return "ADA"
    if pasal.upper() in (law.get("insertions") or {}):
        return "SISIPAN"
    return "TIDAK_ADA"


def constitutional_status(registry: dict, pasal: str) -> str:
    law = (registry.get("laws") or {}).get("UUD-1945")
    allowed = set((law or {}).get("pasal", {}))
    if not allowed:
        allowed = set((registry.get("constitutional") or {}).get("pasal", []))
    if not allowed:
        return "TIDAK_CAKUP"
    return "ADA" if pasal.upper() in allowed else "TIDAK_ADA"


def revoked_articles(registry: dict) -> dict[str, dict[str, bool]]:
    """Peta law_id -> {pasal: sebagian?} dari seluruh klausa pencabutan di registry."""
    mapping: dict[str, dict[str, bool]] = {}
    for law_id, table in revocation_entries(registry).items():
        row: dict[str, bool] = {}
        for pasal, items in table.items():
            row[pasal] = False if items is None else any(bool(item.get("sebagian")) for item in items)
        mapping[law_id] = row
    return mapping


def revocation_entries(registry: dict) -> dict[str, dict[str, list[dict] | None]]:
    """Peta law_id -> pasal -> klausa pencabutan (None berarti seluruh undang-undang)."""
    mapping: dict[str, dict[str, list[dict] | None]] = {}
    for law in (registry.get("laws") or {}).values():
        revocations = law.get("revocations") or {}
        for affect in revocations.get("affects", []):
            target = affect.get("law_id")
            if not target:
                continue
            table = mapping.setdefault(target, {})
            if affect.get("lingkup") == "seluruh_undang_undang":
                table["*"] = None
            for item in affect.get("pasal", []):
                pasal = str(item.get("pasal") or "").upper()
                if not pasal:
                    continue
                for affected in item.get("pasal_terdampak", []):
                    table.setdefault(str(affected).upper(), []).append(item)
    return mapping


def revocation_scopes(registry: dict, target_law: str, pasal: str) -> list[str]:
    """Daftar cakupan klausa pencabutan sebagian untuk satu pasal."""
    items = (revocation_entries(registry).get(target_law) or {}).get(str(pasal).upper()) or []
    scopes: list[str] = []
    for item in items:
        if not item.get("sebagian"):
            continue
        scope = str(item.get("cakupan") or "").strip()
        if scope and scope not in scopes:
            scopes.append(scope)
    return scopes


def _scope_matches(scope: str, ayat: str | None, huruf: str | None, angka: str | None) -> bool:
    """Apakah cakupan pencabutan menyentuh bagian pasal yang dirujuk."""
    text = re.sub(r"\s+", " ", scope.lower()).strip()
    if not text or "seluruh" in text or "sepanjang" in text:
        return True
    ayat_match = re.search(r"ayat\s*\((\d+)\)", text)
    if ayat_match:
        if ayat is None:
            return True
        if str(ayat) != ayat_match.group(1):
            return False
    huruf_match = re.search(r"huruf\s+([a-z])\b", text)
    if huruf_match:
        if huruf is None:
            return True
        if huruf.lower() != huruf_match.group(1):
            return False
    angka_match = re.search(r"angka\s*(\d+)(?:[^0-9]*sampai\s+dengan\s+angka\s*(\d+))?", text)
    if angka_match:
        if angka is None:
            return not (ayat is not None and "ayat" not in text)
        low = int(angka_match.group(1))
        high = int(angka_match.group(2) or angka_match.group(1))
        return low <= int(angka) <= high
    return True


def law_relations(registry: dict, law_id: str) -> dict:
    """Relasi tercatat untuk satu hukum (amends/amended_by/revokes/revoked_by/alias)."""
    by_law = (registry.get("relations") or {}).get("by_law") or {}
    return by_law.get(law_id) or {}


def revocation_status(registry: dict, target_law: str, pasal: str,
                      ayat: str | None = None, huruf: str | None = None,
                      angka: str | None = None) -> str:
    mapping = revocation_entries(registry)
    if not mapping:
        return "TIDAK_CAKUP"
    table = mapping.get(target_law)
    if not table:
        return "TIDAK_DICABUT"
    if "*" in table:
        return "DICABUT"
    items = table.get(str(pasal).upper())
    if not items:
        return "TIDAK_DICABUT"
    if any(not item.get("sebagian") for item in items):
        return "DICABUT"
    if any(_scope_matches(str(item.get("cakupan") or ""), ayat, huruf, angka) for item in items):
        return "SEBAGIAN"
    return "TIDAK_DICABUT"


AYAT_MARK_RE = re.compile(r"(?m)^\s*\((\d+)\)")


def pasal_ayats(registry: dict, law_id: str, pasal: str) -> list[int]:
    """Nomor ayat yang terlihat pada teks pasal registry (kosong bila tak terurai)."""
    law = (registry.get("laws") or {}).get(law_id) or {}
    entry = (law.get("pasal") or {}).get(str(pasal).upper()) or {}
    text = str(entry.get("teks") or "") if isinstance(entry, dict) else ""
    return [int(number) for number in AYAT_MARK_RE.findall(text)]


def _law_refs(registry: dict, text: str) -> list[dict]:
    refs: list[dict] = []
    for match in REF_RE.finditer(text):
        status = law_status(registry, match.group(1), match.group(2), match.group(3))
        refs.append({"start": match.start(), "end": match.end(), "text": match.group(0), "status": status})
    return refs


def _attribute_pasal(position: int, refs: list[dict], uud_refs: list[re.Match],
                     previous_pasal: int = -1, next_pasal: int | None = None) -> str | None:
    """Pilih UU terdekat untuk satu rujukan pasal, atau 'UUD' untuk konstitusi.

    Atribusi maju hanya sah bila tidak ada rujukan pasal lain di antara UU dan pasal ini.
    Atribusi mundur dipakai untuk pola "Pasal N Perpres X", juga tanpa pasal lain di antaranya.
    """
    best: tuple[int, str] | None = None
    for ref in refs:
        if (ref["start"] <= position and position - ref["end"] <= LAW_FORWARD_WINDOW
                and ref["end"] > previous_pasal):
            distance = position - ref["end"]
            if best is None or distance <= best[0]:
                best = (distance, ref["status"]["law_id"])
        elif (ref["start"] >= position and ref["start"] - position <= LAW_BACKWARD_WINDOW
                and (next_pasal is None or ref["start"] <= next_pasal)):
            distance = ref["start"] - position
            if best is None or distance < best[0]:
                best = (distance, ref["status"]["law_id"])
    for match in uud_refs:
        distance = min(abs(position - match.start()), abs(position - match.end()))
        if distance <= UUD_WINDOW and (best is None or distance < best[0]):
            best = (distance, "UUD")
    return best[1] if best else None


def check_text(registry: dict, text: str) -> list[dict]:
    """Periksa rujukan hukum dalam satu teks (halaman/kartu)."""
    findings: list[dict] = []
    refs = _law_refs(registry, text or "")
    for ref in refs:
        if ref["status"]["status"] == "TIDAK_TERDAFTAR":
            findings.append({
                "gate": "legal_registry",
                "severity": "WARNING",
                "message": f"{ref['text']} tidak terdaftar di katalog/pasal registry (belum terverifikasi)",
            })

    uud_refs = list(UUD_RE.finditer(text or ""))
    levels = {ref["status"]["law_id"] for ref in refs if ref["status"]["status"] == "PASAL_LEVEL"}
    single_law = next(iter(levels)) if len(levels) == 1 else None
    previous_pasal = -1

    pasal_matches = list(PASAL_RE.finditer(text or ""))
    for index, match in enumerate(pasal_matches):
        pasal = match.group(1).upper()
        next_pasal = pasal_matches[index + 1].start() if index + 1 < len(pasal_matches) else None
        owner = _attribute_pasal(match.start(), refs, uud_refs, previous_pasal, next_pasal)
        previous_pasal = match.start()
        if owner == "UUD":
            if constitutional_status(registry, pasal) == "TIDAK_ADA":
                findings.append({
                    "gate": "legal_registry",
                    "severity": "ERROR",
                    "message": f"Pasal {pasal} tidak ada pada UUD 1945 (registry konstitusional)",
                })
            continue
        owner_id = owner or single_law
        if not owner_id:
            continue
        if pasal_status(registry, owner_id, pasal) == "TIDAK_ADA":
            findings.append({
                "gate": "legal_registry",
                "severity": "ERROR",
                "message": f"Pasal {pasal} tidak ada pada {owner_id} (registry pasal-level)",
            })
    unique: list[dict] = []
    seen: set[tuple] = set()
    for finding in findings:
        key = (finding.get("gate"), finding.get("severity"), finding.get("message"))
        if key in seen:
            continue
        seen.add(key)
        unique.append(finding)
    return unique
