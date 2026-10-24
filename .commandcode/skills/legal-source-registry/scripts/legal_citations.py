#!/usr/bin/env python3
"""Mesin validasi rujukan hukum: ekstraksi sitasi, atribusi, dan resolusi.

Perbedaan dengan pemeriksa lama:
- menghasilkan sitasi terstruktur (hukum, pasal, ayat, huruf, angka, span);
- membedakan atribusi eksplisit, paragraf, warisan konteks, dan ambigu;
- memisahkan ERROR (pasal tidak ada pada hukum yang pasti) dari WARNING
  (hukum belum terdaftar, pasal tidak dapat divalidasi, konteks lemah).
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Iterable

from legal_core import fix_reference_ocr, heading_number
from legal_lookup import (
    REF_RE,
    UUD_RE,
    constitutional_status,
    law_id,
    law_relations,
    law_status,
    normalize_jenis,
    pasal_ayats,
    pasal_status,
    revocation_scopes,
    revocation_status,
)

SHORT_REF_RE = re.compile(
    r"\b(Permenko(?:\s+Polkam)?|Perppu|UU|PP|Perpres)\s+(?:No\.?\s*)?(\d{1,3})\s*/\s*(\d{4})\b",
    re.IGNORECASE,
)
PASAL_REF_RE = re.compile(
    r"\bPasal\s+([0-9]{1,3}[A-Z]?|[IVXLC]+)"
    r"(?:\s+ayat\s*\(?(\d+)\)?)?"
    r"(?:\s+huruf\s+([a-zA-Z]))?"
    r"(?:\s+angka\s+(\d+))?",
    re.IGNORECASE,
)
REVOCATION_PHRASE = "dicabut dan dinyatakan tidak berlaku"
AMBIGUITY_GAP = 40
FORWARD_WINDOW = 400
BACKWARD_WINDOW = 160
UUD_WINDOW = 120


@dataclass
class LawRef:
    start: int
    end: int
    raw: str
    jenis: str
    nomor: str
    tahun: str
    law_id: str


@dataclass
class PasalRef:
    start: int
    end: int
    raw: str
    pasal: str
    ayat: str | None = None
    huruf: str | None = None
    angka: str | None = None


def _clean_digits(value: str) -> str:
    fixed = fix_reference_ocr(value)
    return re.sub(r"\D", "", fixed)


def _law_ref(match: re.Match) -> LawRef:
    jenis = normalize_jenis(match.group(1))
    nomor = _clean_digits(match.group(2))
    tahun = _clean_digits(match.group(3))
    return LawRef(
        start=match.start(),
        end=match.end(),
        raw=match.group(0),
        jenis=jenis,
        nomor=nomor,
        tahun=tahun,
        law_id=law_id(jenis, nomor, tahun),
    )


def extract_law_refs(text: str) -> list[LawRef]:
    refs: list[LawRef] = []
    seen: set[tuple[int, int]] = set()
    for match in REF_RE.finditer(text):
        ref = _law_ref(match)
        refs.append(ref)
        seen.add((ref.start, ref.end))
    for match in SHORT_REF_RE.finditer(text):
        if any(start <= match.start() and match.end() <= end for start, end in seen):
            continue
        refs.append(_law_ref(match))
    return sorted(refs, key=lambda item: item.start)


def extract_pasal_refs(text: str) -> list[PasalRef]:
    refs: list[PasalRef] = []
    for match in PASAL_REF_RE.finditer(text):
        token = match.group(1)
        fixed = fix_reference_ocr(f"Pasal {token}")
        detected = heading_number(fixed)
        pasal = detected[0] if detected else token.upper()
        refs.append(PasalRef(
            start=match.start(),
            end=match.end(),
            raw=match.group(0),
            pasal=pasal,
            ayat=match.group(2),
            huruf=match.group(3),
            angka=match.group(4),
        ))
    return refs


def _paragraphs(text: str) -> Iterable[tuple[int, str]]:
    offset = 0
    for part in re.split(r"(\n\s*\n)", text or ""):
        if part and not part.isspace():
            yield offset, part
        offset += len(part)


def _distance(pasal: PasalRef, law: LawRef) -> int:
    if law.end <= pasal.start:
        return pasal.start - law.end
    if law.start >= pasal.end:
        return law.start - pasal.end
    return 0


def _nearest_law(pasal: PasalRef, laws: list[LawRef]) -> tuple[LawRef | None, str, bool]:
    before = [law for law in laws if law.end <= pasal.start and pasal.start - law.end <= AMBIGUITY_GAP]
    if before:
        return max(before, key=lambda law: law.end), "nearest", True
    after = [law for law in laws if law.start >= pasal.end and law.start - pasal.end <= AMBIGUITY_GAP]
    if after:
        return min(after, key=lambda law: law.start), "nearest", True

    ranked = sorted(((_distance(pasal, law), law) for law in laws), key=lambda item: item[0])
    if not ranked:
        return None, "none", False
    distance, law = ranked[0]
    if distance > max(FORWARD_WINDOW, BACKWARD_WINDOW):
        return None, "none", False
    if len(ranked) > 1 and ranked[1][0] - distance < AMBIGUITY_GAP:
        return None, "ambiguous", False
    return law, "nearest", True


def _revocation_actor(registry: dict, law_id: str, pasal: str) -> str:
    for entry in law_relations(registry, law_id).get("revoked_by") or []:
        scope = entry.get("pasal")
        if not scope or pasal in scope:
            return str(entry.get("sumber") or entry.get("from") or "")
    return ""


def _resolve_pasal(registry: dict, pasal: PasalRef, law: LawRef | None, attribution: str) -> dict | None:
    if law is None:
        return _finding(
            "RUJUKAN_AMBIGU" if attribution == "ambiguous" else "RUJUKAN_TANPA_KONTEKS",
            "WARNING",
            f"Rujukan '{pasal.raw}' tidak dapat dipastikan hukumnya",
            pasal,
            None,
            attribution,
        )

    status = law_status(registry, law.jenis, law.nomor, law.tahun)
    if status["status"] == "TIDAK_TERDAFTAR":
        return _finding(
            "HUKUM_TIDAK_TERDAFTAR",
            "WARNING",
            f"{law.raw} tidak terdaftar di katalog/registry (belum terverifikasi)",
            pasal,
            law,
            attribution,
        )
    if status["status"] == "TERDAFTAR":
        return _finding(
            "PASAL_TIDAK_DAPAT_DIVALIDASI",
            "WARNING",
            f"Pasal {pasal.pasal} pada {law.law_id} belum dapat divalidasi (teks pasal belum diindeks)",
            pasal,
            law,
            attribution,
        )

    state = pasal_status(registry, law.law_id, pasal.pasal)
    if state == "SISIPAN":
        insertion = ((registry.get("laws") or {}).get(law.law_id, {}).get("insertions") or {}).get(pasal.pasal, {})
        return _finding(
            "PASAL_SISIPAN",
            "INFO",
            f"Pasal {pasal.pasal} pada {law.law_id} adalah sisipan oleh {insertion.get('oleh', 'hukum lain')}",
            pasal,
            law,
            attribution,
        )
    if state == "TIDAK_ADA":
        severity = "ERROR" if attribution in {"paragraph", "nearest"} else "WARNING"
        code = "PASAL_TIDAK_ADA" if severity == "ERROR" else "PASAL_TIDAK_ADA_KONTEKS_DIINFERENSI"
        return _finding(
            code,
            severity,
            f"Pasal {pasal.pasal} tidak ada pada {law.law_id}",
            pasal,
            law,
            attribution,
        )

    ayats = pasal_ayats(registry, law.law_id, pasal.pasal)
    if pasal.ayat and ayats and int(pasal.ayat) > max(ayats):
        return _finding(
            "AYAT_TIDAK_ADA",
            "WARNING",
            f"Ayat ({pasal.ayat}) tidak ditemukan pada {law.law_id} Pasal {pasal.pasal} "
            f"(teks registry berhenti di ayat ({max(ayats)}))",
            pasal,
            law,
            attribution,
        )

    revoked = revocation_status(registry, law.law_id, pasal.pasal,
                                pasal.ayat, pasal.huruf, pasal.angka)
    if revoked in {"DICABUT", "SEBAGIAN"}:
        actor = _revocation_actor(registry, law.law_id, pasal.pasal)
        detail = f" — dicabut oleh {actor}" if actor else ""
        if revoked == "SEBAGIAN":
            scopes = revocation_scopes(registry, law.law_id, pasal.pasal)
            if scopes:
                detail += f" (cakupan: {'; '.join(scopes)})"
        return _finding(
            "PASAL_DICABUT" if revoked == "DICABUT" else "PASAL_SEBAGIAN_DICABUT",
            "WARNING",
            f"Pasal {pasal.pasal} pada {law.law_id} berstatus {revoked}{detail}",
            pasal,
            law,
            attribution,
        )
    return None


def _resolve_uud(registry: dict, pasal: PasalRef, attribution: str = "explicit") -> dict | None:
    state = constitutional_status(registry, pasal.pasal)
    if state == "TIDAK_ADA":
        inferred = attribution not in {"explicit", "paragraph", "nearest"}
        return _finding(
            "PASAL_UUD_TIDAK_ADA_KONTEKS_DIINFERENSI" if inferred else "PASAL_UUD_TIDAK_ADA",
            "WARNING" if inferred else "ERROR",
            f"Pasal {pasal.pasal} tidak ada pada UUD 1945",
            pasal,
            LawRef(0, 0, "UUD 1945", "UUD", "-", "1945", "UUD-1945"),
            attribution,
        )
    return None


def _finding(code: str, severity: str, message: str, pasal: PasalRef,
             law: LawRef | None, attribution: str) -> dict:
    citation = {
        "raw": pasal.raw,
        "pasal": pasal.pasal,
        "ayat": pasal.ayat,
        "huruf": pasal.huruf,
        "angka": pasal.angka,
        "span": [pasal.start, pasal.end],
        "attribution": attribution,
    }
    if law:
        citation.update({
            "law_id": law.law_id,
            "jenis": law.jenis,
            "nomor": law.nomor,
            "tahun": law.tahun,
            "law_raw": law.raw,
        })
    return {
        "gate": "legal_citation",
        "severity": severity,
        "code": code,
        "message": message,
        "citation": citation,
    }


def _resolve_law_ref(registry: dict, law: LawRef) -> dict | None:
    status = law_status(registry, law.jenis, law.nomor, law.tahun)
    if status["status"] == "TIDAK_TERDAFTAR":
        return {
            "gate": "legal_citation",
            "severity": "WARNING",
            "code": "HUKUM_TIDAK_TERDAFTAR",
            "message": f"{law.raw} tidak terdaftar di katalog/registry (belum terverifikasi)",
            "citation": {
                "raw": law.raw,
                "law_id": law.law_id,
                "jenis": law.jenis,
                "nomor": law.nomor,
                "tahun": law.tahun,
                "span": [law.start, law.end],
                "attribution": "explicit",
            },
        }
    return None


def _law_from_id(registry: dict, key: str) -> LawRef | None:
    law = (registry.get("laws") or {}).get(key)
    if law:
        return LawRef(0, 0, key, law.get("jenis", ""), str(law.get("nomor", "")),
                      str(law.get("tahun", "")), key)
    for entry in registry.get("catalog") or []:
        if entry.get("law_id") == key and entry.get("nomor") and entry.get("tahun"):
            return LawRef(0, 0, key, entry.get("jenis", ""), str(entry["nomor"]),
                          str(entry["tahun"]), key)
    return None


def _shift_spans(findings: list[dict], start: int, offset: int) -> None:
    """Ubah span temuan paragraf menjadi koordinat teks utuh (halaman/kartu)."""
    if not offset:
        return
    for finding in findings[start:]:
        citation = finding.get("citation") or {}
        span = citation.get("span")
        if span and len(span) == 2:
            citation["span"] = [span[0] + offset, span[1] + offset]


def validate_text(registry: dict, text: str, default_law: str | None = None,
                  pasal_map: dict[str, str] | None = None) -> list[dict]:
    findings: list[dict] = []
    all_laws = extract_law_refs(text)
    pasal_level = {
        law.law_id for law in all_laws
        if law_status(registry, law.jenis, law.nomor, law.tahun)["status"] == "PASAL_LEVEL"
    }
    inferred_default = next(iter(pasal_level)) if len(pasal_level) == 1 else None
    current_law: str | None = default_law or inferred_default
    for offset, paragraph in _paragraphs(text):
        first = len(findings)
        laws = extract_law_refs(paragraph)
        pasals = extract_pasal_refs(paragraph)
        uud_refs = list(UUD_RE.finditer(paragraph))

        for law in laws:
            finding = _resolve_law_ref(registry, law)
            if finding:
                findings.append(finding)

        if not pasals:
            if laws:
                current_law = laws[-1].law_id
            _shift_spans(findings, first, offset)
            continue

        revocation_paragraph = bool(re.search(r"\bdicabut\b", paragraph, re.IGNORECASE))
        for pasal in pasals:
            # UUD disebut dekat pasal (biasanya setelah pasal).
            if any(min(abs(pasal.start - ref.start()), abs(pasal.end - ref.end())) <= UUD_WINDOW for ref in uud_refs):
                finding = _resolve_uud(registry, pasal)
                if finding:
                    findings.append(finding)
                continue

            if len(laws) == 1:
                owner, attribution = laws[0], "paragraph"
            elif len(laws) > 1:
                if revocation_paragraph and len(laws) == 2 and laws[-1].start > pasals[-1].end:
                    owner, attribution = laws[-1], "paragraph"
                elif revocation_paragraph:
                    owner, attribution = None, "ambiguous"
                else:
                    owner, attribution, _ = _nearest_law(pasal, laws)
                    attribution = attribution if owner else "ambiguous"
            else:
                owner = _law_from_id(registry, current_law) if current_law else None
                attribution = "inherited" if owner else "none"

            forced = (pasal_map or {}).get(pasal.pasal)
            if forced:
                forced_law = _law_from_id(registry, forced)
                if forced_law:
                    owner, attribution = forced_law, "context"
            elif default_law and attribution in {"ambiguous", "inherited", "none"}:
                default = _law_from_id(registry, default_law)
                if default:
                    owner, attribution = default, "default"

            if owner is not None and owner.law_id == "UUD-1945":
                finding = _resolve_uud(registry, pasal, attribution)
            elif owner is not None:
                finding = _resolve_pasal(registry, pasal, owner, attribution)
            elif attribution == "inherited":
                finding = _finding(
                    "RUJUKAN_TANPA_KONTEKS",
                    "WARNING",
                    f"Rujukan '{pasal.raw}' memakai konteks halaman yang tidak pasti",
                    pasal,
                    None,
                    attribution,
                )
            else:
                finding = _resolve_pasal(registry, pasal, None, attribution)
            if finding:
                findings.append(finding)

        if laws:
            current_law = laws[-1].law_id

        _shift_spans(findings, first, offset)

    unique: list[dict] = []
    seen: set[tuple] = set()
    for finding in findings:
        citation = finding.get("citation") or {}
        key = (finding.get("code"), finding.get("severity"), citation.get("law_id"),
               citation.get("pasal"), citation.get("raw"))
        if key in seen:
            continue
        seen.add(key)
        unique.append(finding)
    return unique


def citations_as_dicts(text: str) -> list[dict]:
    return [asdict(ref) for ref in extract_law_refs(text)] + [asdict(ref) for ref in extract_pasal_refs(text)]
