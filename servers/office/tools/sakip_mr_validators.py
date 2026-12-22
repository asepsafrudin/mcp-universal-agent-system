"""
Validator Deterministik Domain SAKIP/LKjIP, Manajemen Risiko (SPIP), dan Fraud Risk.

Menyediakan 3 tool MCP untuk ``servers/office`` berbasis skema referensi JSON
terkurasi di ``config/schemas/``:
1. ``validate_lkjip_document`` — audit kepatuhan & kelengkapan LKjIP/LAPKIN.
2. ``audit_mr_consistency`` — audit konsistensi Manajemen Risiko Formulir 1–9.
3. ``audit_fraud_risk_workbook`` — audit workbook/baris Fraud Risk Permendagri 9/2025.
"""

from __future__ import annotations

import asyncio
from functools import lru_cache
import json
import pathlib
import re
from typing import Any, Dict, List, Optional, Tuple

import openpyxl
from pydantic import BaseModel, Field, ValidationError

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.office.tools.path_guard import is_safe_path, validate_extension

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]
_SCHEMAS_DIR = _REPO_ROOT / "config" / "schemas"

_XLSX_EXTENSIONS = frozenset({".xlsx"})
_REFERENCE_SHEET_NAMES = frozenset({"maprisklevel", "contoh", "referensi", "panduan"})


@lru_cache(maxsize=8)
def _load_schema(filename: str) -> Dict[str, Any]:
    """Memuat berkas skema JSON dari ``config/schemas/`` secara ter-cache."""
    path = _SCHEMAS_DIR / filename
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


# ---------------------------------------------------------------------------
# Helper Parsing Angka Terbilang Bahasa Indonesia
# ---------------------------------------------------------------------------

_SATUAN_MAP: Dict[str, int] = {
    "nol": 0,
    "satu": 1,
    "dua": 2,
    "tiga": 3,
    "empat": 4,
    "lima": 5,
    "enam": 6,
    "tujuh": 7,
    "delapan": 8,
    "sembilan": 9,
    "sepuluh": 10,
    "sebelas": 11,
}


def parse_terbilang_id(phrase: str) -> Optional[int]:
    """Mengonversi frasa terbilang Bahasa Indonesia sederhana (0–9999) ke integer.

    Mengembalikan ``None`` bila frasa tidak dikenali sebagai bilangan valid.
    """
    cleaned = re.sub(r"[^a-zA-Z\s-]", " ", phrase).lower().replace("-", " ")
    tokens = [tok for tok in cleaned.split() if tok]
    if not tokens:
        return None

    total = 0
    current = 0
    recognized = False
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in _SATUAN_MAP:
            current += _SATUAN_MAP[tok]
            recognized = True
        elif tok == "belas":
            if current == 0:
                return None
            current += 10
            recognized = True
        elif tok == "puluh":
            if current == 0:
                return None
            current *= 10
            recognized = True
        elif tok == "seratus":
            current += 100
            recognized = True
        elif tok == "ratus":
            if current == 0:
                return None
            current *= 100
            recognized = True
        elif tok == "seribu":
            total += 1000
            current = 0
            recognized = True
        elif tok == "ribu":
            if current == 0:
                return None
            total += current * 1000
            current = 0
            recognized = True
        else:
            return None
        i += 1

    if not recognized:
        return None
    return total + current


# ---------------------------------------------------------------------------
# Tool 1: Validasi LKjIP / LAPKIN
# ---------------------------------------------------------------------------


class ValidateLkjipInput(BaseModel):
    """Skema input untuk validasi dokumen LKjIP."""

    content: str = Field(..., min_length=1, description="Teks atau markdown dokumen LKjIP.")
    tahun_anggaran: Optional[int] = Field(
        default=None,
        ge=2000,
        le=2100,
        description="Tahun anggaran laporan (opsional) untuk mendeteksi tahun tertinggal.",
    )
    check_gates: bool = Field(
        default=True,
        description="Aktifkan pemeriksaan 6 completeness gates LKjIP.",
    )


def run_validate_lkjip_document(
    content: str,
    tahun_anggaran: Optional[int] = None,
    check_gates: bool = True,
) -> Dict[str, Any]:
    """Fungsi deterministik untuk memvalidasi teks LKjIP terhadap taksonomi SAKIP."""
    schema = _load_schema("sakip_lkjip_taxonomy_v1.json")
    findings: List[Dict[str, Any]] = []

    # 1. Negative terms check
    negative_terms_found: List[Dict[str, Any]] = []
    for entry in schema.get("negative_terms", []):
        term = entry["term"]
        flags = 0 if entry.get("case_sensitive", False) else re.IGNORECASE
        pattern = re.compile(rf"\b{re.escape(term)}\b", flags)
        matches = pattern.findall(content)
        if matches:
            item = {
                "term": term,
                "count": len(matches),
                "replacement": entry["replacement"],
                "severity": entry.get("severity", "error"),
                "alasan": entry.get("alasan", ""),
            }
            negative_terms_found.append(item)
            findings.append({
                "rule": "NEGATIVE_TERMS_CHECK",
                "severity": item["severity"],
                "message": (
                    f"Istilah/regulasi usang '{term}' ditemukan {len(matches)} kali. "
                    f"Gunakan '{entry['replacement']}'."
                ),
            })

    # 2. Placeholder check (saring baris Daftar Isi seperti "Bab I ...... 12" atau "Kata Pengantar .... iv")
    content_without_toc = re.sub(
        r"^[^\n]*\.{4,}\s*(?:[ivxlcdm]+|\d+)\s*$",
        "",
        content,
        flags=re.MULTILINE | re.IGNORECASE,
    )
    placeholders_found: List[Dict[str, Any]] = []
    for entry in schema.get("placeholder_patterns", []):
        regex = re.compile(entry["pattern"])
        matches = regex.findall(content_without_toc)
        if matches:
            placeholders_found.append({
                "label": entry["label"],
                "samples": matches[:5],
                "count": len(matches),
            })
            findings.append({
                "rule": "PLACEHOLDER_CHECK",
                "severity": "error",
                "message": f"{entry['label']} ditemukan {len(matches)} kali (contoh: {matches[0]!r}).",
            })

    # 3. Stale period / tahun anggaran check
    stale_periods_found: List[Dict[str, Any]] = []
    for entry in schema.get("stale_period_patterns", []):
        regex = re.compile(entry["pattern"], re.IGNORECASE)
        matches = regex.findall(content)
        if matches:
            stale_periods_found.append({
                "label": entry["label"],
                "samples": matches[:5],
                "count": len(matches),
            })
            findings.append({
                "rule": "STALE_YEAR_CHECK",
                "severity": "warning",
                "message": f"Pola periode kedaluwarsa terdeteksi ({entry['label']}): {matches[0]!r}.",
            })

    if tahun_anggaran is not None:
        ta_regex = re.compile(
            r"\b(?:Tahun\s+Anggaran|TA|LKjIP|LAPKIN)\s+(20\d{2})\b",
            re.IGNORECASE,
        )
        for match in ta_regex.finditer(content):
            found_year = int(match.group(1))
            if found_year < tahun_anggaran - 1:
                stale_periods_found.append({
                    "label": f"Tahun tertinggal terhadap TA {tahun_anggaran}",
                    "samples": [match.group(0)],
                    "count": 1,
                })
                findings.append({
                    "rule": "STALE_YEAR_CHECK",
                    "severity": "error",
                    "message": (
                        f"Penyebutan '{match.group(0)}' tertinggal jauh dari tahun_anggaran={tahun_anggaran}."
                    ),
                })

        renstra_regex = re.compile(r"\bRenstra\b[^\n]{0,30}?(20\d{2})\s*[-–/]\s*(20\d{2})\b", re.IGNORECASE)
        for match in renstra_regex.finditer(content):
            end_year = int(match.group(2))
            if end_year < tahun_anggaran:
                findings.append({
                    "rule": "STALE_YEAR_CHECK",
                    "severity": "error",
                    "message": (
                        f"Periode '{match.group(0)}' telah berakhir sebelum tahun_anggaran={tahun_anggaran}."
                    ),
                })

    # 4. Inkonsistensi angka vs terbilang: pola "28 (dua puluh empat)"
    number_word_mismatches: List[Dict[str, Any]] = []
    num_word_regex = re.compile(r"\b(\d{1,4})\s*\(\s*([a-zA-Z\s-]+?)\s*\)")
    for match in num_word_regex.finditer(content):
        num_val = int(match.group(1))
        word_raw = match.group(2).strip()
        parsed_val = parse_terbilang_id(word_raw)
        if parsed_val is not None and parsed_val != num_val:
            mismatch = {
                "text": match.group(0),
                "angka": num_val,
                "terbilang_parsed": parsed_val,
                "terbilang_text": word_raw,
            }
            number_word_mismatches.append(mismatch)
            findings.append({
                "rule": "NUMBER_WORD_CONSISTENCY",
                "severity": "error",
                "message": (
                    f"Inkonsistensi angka vs terbilang pada '{match.group(0)}': "
                    f"angka={num_val} tidak sama dengan terbilang='{word_raw}' ({parsed_val})."
                ),
            })

    # 5. Completeness gates
    gates_result: List[Dict[str, Any]] = []
    missing_gates: List[str] = []
    if check_gates:
        lowered = content.lower()
        for gate in schema.get("completeness_gates", []):
            matched_kw = [kw for kw in gate.get("keywords", []) if kw.lower() in lowered]
            passed = len(matched_kw) > 0
            gates_result.append({
                "id": gate["id"],
                "nama": gate["nama"],
                "passed": passed,
                "matched_keywords": matched_kw,
            })
            if not passed:
                missing_gates.append(gate["id"])
                findings.append({
                    "rule": gate["id"],
                    "severity": "error",
                    "message": f"Gate kelengkapan {gate['id']} ({gate['nama']}) belum terpenuhi.",
                })

    has_error = any(f["severity"] == "error" for f in findings)
    return {
        "valid": not has_error,
        "total_findings": len(findings),
        "negative_terms_found": negative_terms_found,
        "placeholders_found": placeholders_found,
        "stale_periods_found": stale_periods_found,
        "number_word_mismatches": number_word_mismatches,
        "completeness_gates": gates_result,
        "missing_gates": missing_gates,
        "findings": findings,
    }


@register_tool
class ValidateLkjipDocumentTool(BaseTool):
    """Tool MCP untuk mengaudit kepatuhan semantik dan kelengkapan dokumen LKjIP/LAPKIN."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="validate_lkjip_document",
            description=(
                "Memvalidasi teks dokumen LKjIP/LAPKIN terhadap taksonomi SAKIP: "
                "mendeteksi istilah/regulasi usang (LAKIP, Inpres 7/1999, SE MenPANRB 29/2010), "
                "placeholder, tahun tertinggal, inkonsistensi angka vs terbilang, dan 6 completeness gates."
            ),
            returns="Objek JSON hasil audit kepatuhan LKjIP beserta daftar temuan.",
            idempotent=True,
            parameters=[
                ToolParameter(
                    name="content",
                    type="string",
                    description="Teks atau markdown dokumen LKjIP yang akan diaudit.",
                    required=True,
                ),
                ToolParameter(
                    name="tahun_anggaran",
                    type="integer",
                    description="Tahun anggaran laporan (opsional) untuk mendeteksi tahun tertinggal.",
                    required=False,
                ),
                ToolParameter(
                    name="check_gates",
                    type="boolean",
                    description="Aktifkan pengecekan 6 completeness gates (default: true).",
                    required=False,
                    default=True,
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        try:
            inp = ValidateLkjipInput.model_validate(payload)
        except ValidationError as exc:
            return ToolResult.failure(
                f"Parameter tidak valid untuk validate_lkjip_document: {exc}",
                error_code="VALIDATION_ERROR",
            )
        result = run_validate_lkjip_document(
            content=inp.content,
            tahun_anggaran=inp.tahun_anggaran,
            check_gates=inp.check_gates,
        )
        return ToolResult.success(result)


# ---------------------------------------------------------------------------
# Tool 2: Audit Konsistensi Manajemen Risiko (SPIP Form 1–9)
# ---------------------------------------------------------------------------


class RiskEntry(BaseModel):
    """Entri risiko pada Risk Register / Formulir MR."""

    id: str = Field(..., min_length=1)
    lk_inherent: Optional[int] = Field(default=None, ge=1, le=5)
    ld_inherent: Optional[int] = Field(default=None, ge=1, le=5)
    lr_inherent: Optional[int] = Field(default=None, ge=1, le=25)
    lk_residual: Optional[int] = Field(default=None, ge=1, le=5)
    ld_residual: Optional[int] = Field(default=None, ge=1, le=5)
    lr_residual: Optional[int] = Field(default=None, ge=1, le=25)
    status_pengendalian: Optional[str] = None
    keputusan: Optional[str] = None
    in_form3: Optional[bool] = None
    in_form4: Optional[bool] = None
    in_form5: Optional[bool] = None
    in_form6: Optional[bool] = None
    kejadian_count: Optional[int] = Field(default=None, ge=0)
    subdit: Optional[str] = None
    unit: Optional[str] = None
    catatan_kenaikan_residual: Optional[str] = None
    extra_cells: Dict[str, Any] = Field(default_factory=dict)


class SuratPengantarMr(BaseModel):
    """Ringkasan angka pada draf surat pengantar laporan MR."""

    total_risiko: Optional[int] = Field(default=None, ge=0)
    belum_memadai_count: Optional[int] = Field(default=None, ge=0)
    belum_memadai_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    memadai_count: Optional[int] = Field(default=None, ge=0)
    memadai_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    kejadian_risiko_count: Optional[int] = Field(default=None, ge=0)
    klaim_realisasi_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)


class AuditMrPayload(BaseModel):
    """Skema payload audit konsistensi Manajemen Risiko."""

    risiko_list: List[RiskEntry] = Field(default_factory=list)
    surat_pengantar: Optional[SuratPengantarMr] = None
    perbandingan_smt_sebelumnya: Optional[List[RiskEntry]] = None
    peraturan_terkait: Optional[List[str]] = None


def _build_matrix_lookup() -> Dict[Tuple[int, int], Dict[str, Any]]:
    schema = _load_schema("mr_matrix_5x5_v1.json")
    return {(int(cell["lk"]), int(cell["ld"])): cell for cell in schema.get("matrix", [])}


def _check_error_cell(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    upper = value.strip().upper()
    return upper.startswith("#N/A") or upper in {
        "#NAME?",
        "#VALUE!",
        "#REF!",
        "#DIV/0!",
        "#NUM!",
        "#NULL!",
    }


def _check_matrix_pair(
    findings: List[Dict[str, Any]],
    matrix: Dict[Tuple[int, int], Dict[str, Any]],
    risk_id: str,
    phase: str,
    lk: Optional[int],
    ld: Optional[int],
    lr: Optional[int],
) -> None:
    if lk is None or ld is None or lr is None:
        return
    expected = matrix.get((lk, ld))
    if expected and expected["lr"] != lr:
        findings.append({
            "rule": "MATRIX_5X5_MISMATCH",
            "severity": "error",
            "risk_id": risk_id,
            "message": (
                f"Risiko {risk_id} ({phase}): kombinasi LK={lk}, LD={ld} pada Matriks 5x5 "
                f"seharusnya LR={expected['lr']} ({expected['level']}), bukan LR={lr}."
            ),
        })


def run_audit_mr_consistency(payload: AuditMrPayload) -> Dict[str, Any]:
    """Fungsi deterministik untuk mengaudit konsistensi data Manajemen Risiko Form 1–9."""
    matrix = _build_matrix_lookup()
    findings: List[Dict[str, Any]] = []
    risiko_map: Dict[str, RiskEntry] = {r.id: r for r in payload.risiko_list}

    # 1. Validasi per entri risiko
    for r in payload.risiko_list:
        _check_matrix_pair(findings, matrix, r.id, "inherent", r.lk_inherent, r.ld_inherent, r.lr_inherent)
        _check_matrix_pair(findings, matrix, r.id, "residual", r.lk_residual, r.ld_residual, r.lr_residual)

        # Residual naik > Inherent tanpa catatan
        if (
            r.lr_inherent is not None
            and r.lr_residual is not None
            and r.lr_residual > r.lr_inherent
            and not (r.catatan_kenaikan_residual and r.catatan_kenaikan_residual.strip())
        ):
            findings.append({
                "rule": "RESIDUAL_EXCEEDS_INHERENT",
                "severity": "error",
                "risk_id": r.id,
                "message": (
                    f"Risiko {r.id}: LR residual ({r.lr_residual}) lebih tinggi dari LR inherent "
                    f"({r.lr_inherent}) tanpa catatan klarifikasi."
                ),
            })

        # Risiko dimitigasi di Form 2 harus hadir di Form 3
        keputusan_low = (r.keputusan or "").lower()
        is_mitigated = "mitigasi" in keputusan_low or "dimitigasi" in keputusan_low
        if is_mitigated and r.in_form3 is False:
            findings.append({
                "rule": "MITIGATED_MISSING_IN_FORM3",
                "severity": "error",
                "risk_id": r.id,
                "message": (
                    f"Risiko {r.id} bertanda '{r.keputusan}' pada Formulir 2, "
                    "tetapi tidak ditemukan di Formulir 3 (Rencana Mitigasi)."
                ),
            })

        # Deteksi sel error (#N/A*, #NAME?, dll.)
        for field_name, val in (
            ("status_pengendalian", r.status_pengendalian),
            ("keputusan", r.keputusan),
            ("subdit", r.subdit),
            ("unit", r.unit),
            *r.extra_cells.items(),
        ):
            if _check_error_cell(val):
                findings.append({
                    "rule": "ERROR_CELL_VALUE",
                    "severity": "error",
                    "risk_id": r.id,
                    "message": f"Risiko {r.id}: sel '{field_name}' berisi nilai error '{val}'.",
                })

    # 2. Validasi Surat Pengantar vs Formulir
    surat = payload.surat_pengantar
    if surat is not None:
        total = surat.total_risiko
        if total is not None and payload.risiko_list and total != len(payload.risiko_list):
            findings.append({
                "rule": "SURAT_TOTAL_MISMATCH",
                "severity": "error",
                "message": (
                    f"Total risiko di surat pengantar ({total}) tidak sama dengan jumlah entri "
                    f"risiko ({len(payload.risiko_list)})."
                ),
            })

        if (
            total
            and total > 0
            and surat.belum_memadai_count is not None
            and surat.belum_memadai_pct is not None
        ):
            expected_bm_pct = round((surat.belum_memadai_count / total) * 100, 2)
            if abs(expected_bm_pct - surat.belum_memadai_pct) > 0.15:
                findings.append({
                    "rule": "SURAT_PERCENTAGE_MISMATCH",
                    "severity": "error",
                    "message": (
                        f"Persentase belum memadai di surat ({surat.belum_memadai_pct}%) tidak cocok "
                        f"dengan {surat.belum_memadai_count}/{total} = {expected_bm_pct:.2f}%."
                    ),
                })

        if (
            total
            and total > 0
            and surat.memadai_count is not None
            and surat.memadai_pct is not None
        ):
            expected_m_pct = round((surat.memadai_count / total) * 100, 2)
            if abs(expected_m_pct - surat.memadai_pct) > 0.15:
                findings.append({
                    "rule": "SURAT_PERCENTAGE_MISMATCH",
                    "severity": "error",
                    "message": (
                        f"Persentase memadai di surat ({surat.memadai_pct}%) tidak cocok "
                        f"dengan {surat.memadai_count}/{total} = {expected_m_pct:.2f}%."
                    ),
                })

        # Kontradiksi kejadian risiko surat vs Form 6
        if surat.kejadian_risiko_count is not None and payload.risiko_list:
            actual_events = sum(r.kejadian_count or 0 for r in payload.risiko_list)
            if surat.kejadian_risiko_count != actual_events:
                findings.append({
                    "rule": "SURAT_VS_FORM6_EVENTS_MISMATCH",
                    "severity": "error",
                    "message": (
                        f"Jumlah kejadian risiko di surat ({surat.kejadian_risiko_count}) bertentangan "
                        f"dengan total kejadian pada Formulir 6 ({actual_events})."
                    ),
                })

        # Form 4/5 kosong padahal klaim realisasi 100%
        if surat.klaim_realisasi_pct == 100.0 and payload.risiko_list:
            form4_flags = [r.in_form4 for r in payload.risiko_list if r.in_form4 is not None]
            form5_flags = [r.in_form5 for r in payload.risiko_list if r.in_form5 is not None]
            if form4_flags and not any(form4_flags):
                findings.append({
                    "rule": "EMPTY_FORM4_WITH_FULL_CLAIM",
                    "severity": "error",
                    "message": "Surat pengantar mengklaim realisasi 100%, tetapi Formulir 4 kosong seluruhnya.",
                })
            if form5_flags and not any(form5_flags):
                findings.append({
                    "rule": "EMPTY_FORM5_WITH_FULL_CLAIM",
                    "severity": "error",
                    "message": "Surat pengantar mengklaim realisasi 100%, tetapi Formulir 5 kosong seluruhnya.",
                })

    # 3. Perbandingan Semester I vs Semester II
    if payload.perbandingan_smt_sebelumnya:
        for prev in payload.perbandingan_smt_sebelumnya:
            curr = risiko_map.get(prev.id)
            if curr is None:
                findings.append({
                    "rule": "MISSING_RISK_IN_CURRENT_SEMESTER",
                    "severity": "error",
                    "risk_id": prev.id,
                    "message": f"Risiko {prev.id} tercatat pada semester sebelumnya, tetapi hilang di semester berjalan.",
                })
                continue

            if prev.in_form6 is True and curr.in_form6 is False:
                findings.append({
                    "rule": "MISSING_FORM6_IN_CURRENT_SEMESTER",
                    "severity": "error",
                    "risk_id": prev.id,
                    "message": f"Risiko {prev.id} terisi di Formulir 6 semester sebelumnya, tetapi kosong di semester berjalan.",
                })

            if (
                prev.lr_residual is not None
                and curr.lr_residual is not None
                and abs(curr.lr_residual - prev.lr_residual) >= 5
                and not (curr.catatan_kenaikan_residual and curr.catatan_kenaikan_residual.strip())
            ):
                findings.append({
                    "rule": "DRASTIC_SCORE_SHIFT_BETWEEN_SEMESTERS",
                    "severity": "warning",
                    "risk_id": prev.id,
                    "message": (
                        f"Risiko {prev.id}: perubahan drastis LR residual dari {prev.lr_residual} "
                        f"menjadi {curr.lr_residual} tanpa catatan penjelasan."
                    ),
                })

    # 4. Duplikasi peraturan terkait di Form 1
    if payload.peraturan_terkait:
        seen_regs: Dict[str, str] = {}
        for raw_reg in payload.peraturan_terkait:
            norm = re.sub(r"\s+", " ", raw_reg.strip()).lower()
            if not norm:
                continue
            if norm in seen_regs:
                findings.append({
                    "rule": "DUPLICATE_REGULATION_FORM1",
                    "severity": "warning",
                    "message": f"Duplikasi dasar hukum pada Formulir 1: '{raw_reg.strip()}'.",
                })
            else:
                seen_regs[norm] = raw_reg.strip()

    has_error = any(f["severity"] == "error" for f in findings)
    return {
        "consistent": not has_error,
        "total_risiko_checked": len(payload.risiko_list),
        "total_findings": len(findings),
        "findings": findings,
    }


def _parse_leading_int(val: Any) -> Optional[int]:
    if val is None:
        return None
    m = re.match(r"^\s*(\d+)", str(val))
    return int(m.group(1)) if m else None


def _extract_mr_payload_from_docx(
    docx_path: str,
    laporan_docx_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Ekstrak otomatis struktur AuditMrPayload dari file DOCX MR Form 1–3 dan/atau Laporan Form 4–8."""
    import docx  # lazy import agar ringan

    doc = docx.Document(docx_path)
    risiko_by_id: Dict[str, Dict[str, Any]] = {}
    risiko_statements: Dict[str, str] = {}
    peraturan_terkait: List[str] = []
    form3_statements: List[str] = []
    form4_has_data = False
    form5_has_data = False

    def _scan_doc(d: Any) -> None:
        nonlocal form4_has_data, form5_has_data
        for t in d.tables:
            if not t.rows:
                continue
            r0 = [re.sub(r"\s+", " ", c.text.strip().lower()) for c in t.rows[0].cells]
            r1 = [re.sub(r"\s+", " ", c.text.strip().lower()) for c in t.rows[1].cells] if len(t.rows) > 1 else []

            # Form 1: Peraturan Terkait
            if len(r0) >= 2 and "peraturan terkait" in r0[1]:
                for row in t.rows[1:]:
                    txt = re.sub(r"\s+", " ", row.cells[1].text.strip())
                    if txt:
                        peraturan_terkait.append(txt)
                continue

            # Form 2: Analisis & Evaluasi Risiko (Risiko Inheren + Risiko Residual)
            if len(r0) >= 14 and "risiko inheren" in " ".join(r0) and "risiko residual" in " ".join(r0):
                for row in t.rows[2:]:
                    cells = [re.sub(r"\s+", " ", c.text.strip()) for c in row.cells]
                    rid_raw = cells[0].rstrip(".").strip()
                    if not re.match(r"^R\d+$", rid_raw, re.IGNORECASE):
                        continue
                    rid = rid_raw.upper()
                    stmt = cells[1]
                    risiko_statements[rid] = stmt.lower()
                    risiko_by_id[rid] = {
                        "id": rid,
                        "lk_inherent": _parse_leading_int(cells[2]),
                        "ld_inherent": _parse_leading_int(cells[3]),
                        "lr_inherent": _parse_leading_int(cells[4]),
                        "status_pengendalian": cells[6] or None,
                        "lk_residual": _parse_leading_int(cells[8]),
                        "ld_residual": _parse_leading_int(cells[9]),
                        "lr_residual": _parse_leading_int(cells[10]),
                        "keputusan": cells[13] or None,
                        "in_form3": False,
                        "in_form4": False,
                        "in_form5": False,
                        "in_form6": False,
                        "kejadian_count": 0,
                    }
                continue

            # Form 3: Rencana Mitigasi
            if len(r0) >= 7 and "rencana mitigasi" in " ".join(r0) and "pernyataan risiko" in " ".join(r1):
                for row in t.rows[2:]:
                    stmt = re.sub(r"\s+", " ", row.cells[1].text.strip()).lower()
                    if stmt and not stmt.isdigit():
                        form3_statements.append(stmt)
                continue

            # Form 4: Pemantauan Kegiatan Mitigasi
            if len(r0) >= 5 and "kegiatan mitigasi" in " ".join(r0):
                for row in t.rows[1:]:
                    vals = [c.text.strip() for c in row.cells[1:5]]
                    if any(v and v != "-" for v in vals):
                        form4_has_data = True
                continue

            # Form 5: Pemantauan Peristiwa Risiko
            if len(r0) >= 5 and "waktu kejadian" in " ".join(r0):
                for row in t.rows[1:]:
                    vals = [c.text.strip() for c in row.cells[2:5]]
                    if any(v and v != "-" for v in vals):
                        form5_has_data = True
                continue

            # Form 6: Pemantauan Level Risiko
            if len(r0) >= 6 and "kejadian risiko 1 tahun" in " ".join(r0):
                for row in t.rows[2:]:
                    cells = [re.sub(r"\s+", " ", c.text.strip()) for c in row.cells]
                    rid_raw = cells[0].rstrip(".").strip()
                    if not re.match(r"^R\d+$", rid_raw, re.IGNORECASE):
                        continue
                    rid = rid_raw.upper()
                    kej = _parse_leading_int(cells[2]) or 0
                    has_form6_vals = any(bool(cells[idx]) for idx in (3, 4, 5, 6, 7, 8) if idx < len(cells))
                    entry = risiko_by_id.setdefault(rid, {"id": rid, "kejadian_count": 0})
                    entry["in_form6"] = has_form6_vals
                    entry["kejadian_count"] = max(entry.get("kejadian_count", 0), kej)

    _scan_doc(doc)
    all_paras = [p.text for p in doc.paragraphs]
    if laporan_docx_path:
        doc2 = docx.Document(laporan_docx_path)
        _scan_doc(doc2)
        all_paras.extend(p.text for p in doc2.paragraphs)

    # Cocokkan entri Form 3 ke Form 2 lewat pernyataan risiko
    for rid, stmt in risiko_statements.items():
        if any(f3[:40] in stmt or stmt[:40] in f3 for f3 in form3_statements if len(f3) >= 15):
            risiko_by_id[rid]["in_form3"] = True

    if form4_has_data or form5_has_data:
        for entry in risiko_by_id.values():
            entry["in_form4"] = form4_has_data
            entry["in_form5"] = form5_has_data

    # Ekstrak ringkasan surat pengantar bila ada di paragraf
    full_text = "\n".join(all_paras)
    surat: Optional[Dict[str, Any]] = None
    m_tot = re.search(r"teridentifikasi\s+(?:sebanyak\s+)?(\d+)", full_text, re.IGNORECASE)
    if m_tot:
        surat = {"total_risiko": int(m_tot.group(1))}
        m_bm = re.search(r"belum\s+memadai\s+(?:sebanyak\s+)?(\d+)\s*(?:\[[^\]]+\]\s*)?risiko\s*\((\d+(?:[.,]\d+)?)%\)", full_text, re.IGNORECASE)
        if m_bm:
            surat["belum_memadai_count"] = int(m_bm.group(1))
            surat["belum_memadai_pct"] = float(m_bm.group(2).replace(",", "."))
        m_mm = re.search(r"(?<!belum\s)memadai\s+(?:sebanyak\s+)?(\d+)\s*(?:\[[^\]]+\]\s*)?risiko\s*\((\d+(?:[.,]\d+)?)%\)", full_text, re.IGNORECASE)
        if m_mm:
            surat["memadai_count"] = int(m_mm.group(1))
            surat["memadai_pct"] = float(m_mm.group(2).replace(",", "."))
        m_kej = re.search(r"kejadian\s+risiko\s+(?:sebanyak\s+)?(\d+)", full_text, re.IGNORECASE)
        if m_kej:
            surat["kejadian_risiko_count"] = int(m_kej.group(1))
        m_real = re.search(r"terealisasi\s+(?:sebanyak\s+)?\d+\s*\((\d+(?:[.,]\d+)?)%\)", full_text, re.IGNORECASE)
        if m_real:
            surat["klaim_realisasi_pct"] = float(m_real.group(1).replace(",", "."))

    return {
        "risiko_list": list(risiko_by_id.values()),
        "surat_pengantar": surat,
        "peraturan_terkait": peraturan_terkait,
    }


@register_tool
class AuditMrConsistencyTool(BaseTool):
    """Tool MCP untuk mengaudit konsistensi lintas-formulir Manajemen Risiko (SPIP Form 1–9)."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="audit_mr_consistency",
            description=(
                "Mengaudit konsistensi data Manajemen Risiko (Formulir 1–9 SPIP): "
                "validasi skor Matriks 5x5 (LK, LD -> LR), persentase surat pengantar, "
                "kontradiksi kejadian risiko Form 6, risiko mitigasi hilang di Form 3, "
                "Form 4/5 kosong saat klaim 100%, diff antar-semester, duplikasi Form 1, dan sel #N/A*. "
                "Dapat menerima 'payload' JSON atau langsung membaca file '.docx' via 'docx_path'."
            ),
            returns="Objek JSON hasil audit konsistensi Manajemen Risiko.",
            idempotent=True,
            parameters=[
                ToolParameter(
                    name="payload",
                    type="string",
                    description=(
                        "JSON string atau objek berisi risiko_list, surat_pengantar (opsional), "
                        "perbandingan_smt_sebelumnya (opsional), dan peraturan_terkait (opsional)."
                    ),
                    required=False,
                ),
                ToolParameter(
                    name="docx_path",
                    type="string",
                    description="Path absolut file DOCX MR (Form 1–3 atau Form 4–8) di workspace/storage untuk ekstraksi otomatis.",
                    required=False,
                ),
                ToolParameter(
                    name="laporan_docx_path",
                    type="string",
                    description="Path absolut opsional file DOCX Laporan Semesteran (Form 4–8 + Surat Pengantar) untuk digabung dengan docx_path.",
                    required=False,
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        docx_path = payload.get("docx_path")
        laporan_docx_path = payload.get("laporan_docx_path")
        raw_input = payload.get("payload")

        if docx_path:
            for label, p in [("docx_path", docx_path), ("laporan_docx_path", laporan_docx_path)]:
                if not p:
                    continue
                if not is_safe_path(str(p)):
                    return ToolResult.failure(f"Akses {label} ditolak oleh path_guard.", error_code="ACCESS_DENIED")
                if not validate_extension(str(p), {".docx"}):
                    return ToolResult.failure(f"{label} harus berformat .docx.", error_code="INVALID_EXTENSION")
            try:
                raw_input = _extract_mr_payload_from_docx(str(docx_path), str(laporan_docx_path) if laporan_docx_path else None)
            except FileNotFoundError:
                return ToolResult.failure(f"Berkas DOCX tidak ditemukan: {docx_path}", error_code="FILE_NOT_FOUND")
            except Exception as exc:
                return ToolResult.failure(f"Gagal membaca DOCX MR: {exc}", error_code="READ_ERROR")
        elif raw_input is None:
            raw_input = payload

        try:
            parsed = json.loads(raw_input) if isinstance(raw_input, str) else raw_input
            validated = AuditMrPayload.model_validate(parsed)
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            return ToolResult.failure(
                f"Payload audit_mr_consistency tidak valid: {exc}",
                error_code="VALIDATION_ERROR",
            )
        return ToolResult.success(run_audit_mr_consistency(validated))


# ---------------------------------------------------------------------------
# Tool 3: Audit Workbook Fraud Risk (Permendagri 9/2025)
# ---------------------------------------------------------------------------


class AuditFraudRiskInput(BaseModel):
    """Skema input untuk audit workbook atau baris Fraud Risk Permendagri 9/2025."""

    xlsx_path: Optional[str] = None
    rows: Optional[List[Dict[str, Any]]] = None
    expected_units: Optional[List[str]] = None
    expected_ikk_count: Optional[int] = Field(default=None, ge=1)


def _normalize_col_name(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


# Alias kolom template resmi Permendagri 9/2025 (multi-baris header) -> nama kanonik skema
_FRAUD_COL_ALIASES: Dict[str, str] = {
    "no.": "no",
    "pengelola risiko": "unit kerja / subdit",
    "uke ii": "unit kerja / subdit",
    "kode dan uraian proses dan uraian proses bisnis": "kode proses bisnis",
    "kode dan uraian proses bisnis": "kode proses bisnis",
    "indikator kinerja kegiatan (ikk)": "sasaran / ikk",
    "indikator kinerja kegiatan": "sasaran / ikk",
    "sasaran kegiatan (sk)": "sasaran / ikk",
    "risiko kecurangan (pernyataan risiko)": "pernyataan risiko kecurangan",
    "skenario kecurangan": "kategori / skema kecurangan",
    "penyebab": "penyebab kecurangan",
    "uraian dampak": "dampak kecurangan",
    "uraian pengendalian": "pengendalian eksisting",
    "pengendalian existing": "pengendalian eksisting",
    "level kemungkinan": "lk inherent",
    "level dampak": "ld inherent",
    "skor risiko": "lr inherent",
    "uraian": "rencana tindak pengendalian (rtp)",
    "penanggung jawab": "penanggung jawab rtp",
    "jadwal implementasi": "target waktu",
    "sumber daya yang dibutuhkan": "sumber daya",
}


def _canonicalize_fraud_col(name: str) -> str:
    norm = _normalize_col_name(name)
    return _FRAUD_COL_ALIASES.get(norm, norm)


def _is_template_only_row(row: Dict[str, Any]) -> bool:
    """Deteksi baris template kosong yang hanya berisi formula nomor/skor tanpa substansi risiko."""
    meaningful = False
    for col_name, val in row.items():
        if val is None:
            continue
        s = str(val).strip()
        if not s:
            continue
        canon = _canonicalize_fraud_col(str(col_name))
        # Kolom nomor (=ROW()-6) dan skor (=xlookup / #NAME?) pada baris kosong bukan data isi
        if canon == "no" and s.startswith("="):
            continue
        if canon in ("lr inherent", "skor risiko") and (s.startswith("=") or s.upper() in ("#NAME?", "#N/A")):
            continue
        if s.startswith("<") and s.endswith(">"):
            continue
        meaningful = True
        break
    return not meaningful


def _audit_rows_against_schema(
    rows: List[Dict[str, Any]],
    schema: Dict[str, Any],
    sheet_label: str,
    findings: List[Dict[str, Any]],
    covered_ikks: set[str],
) -> None:
    required_cols = [c["name"] for c in schema.get("required_columns", [])]
    required_norm = {_normalize_col_name(c): c for c in required_cols}
    bp_regex = re.compile(schema["business_process_code_regex"])
    bp_extract_regex = re.compile(r"\b(DAGRI-\d{2}\.\d{2}\.CFM\.\d{2})\b")
    valid_bp_prefixes = {bp["code"] for bp in schema.get("business_processes", [])}
    bad_funcs = [fn["function"].lower() for fn in schema.get("incompatible_excel_functions", [])]
    err_tokens = {tok.upper() for tok in schema.get("error_cell_values", [])}

    # Filter baris template kosong, namun hitung error formula/sel di baris template untuk ringkasan
    data_rows: List[Tuple[int, Dict[str, Any]]] = []
    template_error_count = 0
    template_bad_funcs: set[str] = set()
    for idx, row in enumerate(rows, start=1):
        if _is_template_only_row(row):
            for cell_val in row.values():
                if not isinstance(cell_val, str):
                    continue
                s = cell_val.strip()
                u = s.upper()
                if s.startswith("="):
                    for fn in bad_funcs:
                        if re.search(rf"\b{re.escape(fn)}\s*\(", s.lower()):
                            template_bad_funcs.add(fn)
                elif u in err_tokens or u.startswith("#N/A"):
                    template_error_count += 1
            continue
        data_rows.append((idx, row))

    if template_error_count > 0 or template_bad_funcs:
        findings.append({
            "rule": "TEMPLATE_FORMULA_ERROR_SUMMARY",
            "severity": "warning",
            "sheet": sheet_label,
            "count": template_error_count,
            "functions": sorted(template_bad_funcs),
            "message": (
                f"[{sheet_label}] Ditemukan {template_error_count} sel error (#NAME?/#N/A) "
                f"pada baris template kosong (fungsi: {', '.join(sorted(template_bad_funcs)) or 'xlookup/concat'})."
            ),
        })

    if not data_rows:
        findings.append({
            "rule": "EMPTY_UNIT_OR_SHEET",
            "severity": "error",
            "sheet": sheet_label,
            "message": f"Unit/sheet '{sheet_label}' kosong (0 baris data Fraud Risk).",
        })
        return

    # Cek kelengkapan kolom (mendukung header flat 21 kolom maupun header multi-baris Permendagri 9/2025)
    sample_keys = list(data_rows[0][1].keys())
    present_canon = {_canonicalize_fraud_col(str(k)) for k in sample_keys}
    raw_norm_keys = {_normalize_col_name(str(k)) for k in sample_keys}
    is_multi_row_permendagri = any(
        k in raw_norm_keys for k in ("pengelola risiko", "skor risiko", "pengendalian existing", "risiko kecurangan (pernyataan risiko)")
    ) and len(sample_keys) >= 18

    if not is_multi_row_permendagri:
        missing_cols = [orig for norm, orig in required_norm.items() if norm not in present_canon]
        if missing_cols:
            findings.append({
                "rule": "MISSING_REQUIRED_COLUMNS",
                "severity": "error",
                "sheet": sheet_label,
                "missing_columns": missing_cols,
                "message": (
                    f"Sheet '{sheet_label}' kekurangan {len(missing_cols)} dari 21 kolom wajib "
                    f"Permendagri 9/2025: {', '.join(missing_cols[:5])}"
                    + (" ..." if len(missing_cols) > 5 else "")
                ),
            })

    for idx, row in data_rows:
        norm_row = {_canonicalize_fraud_col(str(k)): v for k, v in row.items()}

        # Cek kode proses bisnis (mendukung sel "DAGRI-03.03.CFM.01 Uraian...")
        bp_code = norm_row.get("kode proses bisnis")
        if bp_code is not None and str(bp_code).strip():
            raw_bp = str(bp_code).strip()
            extracted = bp_extract_regex.search(raw_bp)
            code_str = extracted.group(1) if extracted else raw_bp
            if not bp_regex.match(code_str):
                findings.append({
                    "rule": "INVALID_BUSINESS_PROCESS_CODE",
                    "severity": "error",
                    "sheet": sheet_label,
                    "row": idx,
                    "message": (
                        f"[{sheet_label} baris {idx}] Kode proses bisnis '{raw_bp[:60]}' "
                        f"tidak sesuai pola {schema['business_process_code_regex']}."
                    ),
                })
            else:
                prefix = code_str.split(".")[0]
                if prefix not in valid_bp_prefixes:
                    findings.append({
                        "rule": "UNKNOWN_DAGRI_PREFIX",
                        "severity": "warning",
                        "sheet": sheet_label,
                        "row": idx,
                        "message": f"[{sheet_label} baris {idx}] Prefix '{prefix}' di luar DAGRI-01 s.d. DAGRI-14.",
                    })

        # Kumpulkan cakupan IKK
        ikk_val = norm_row.get("sasaran / ikk") or norm_row.get("ikk")
        if ikk_val and str(ikk_val).strip():
            covered_ikks.add(str(ikk_val).strip())

        # Cek formula non-kompatibel dan nilai error sel pada baris data aktif
        for col_name, cell_val in row.items():
            if not isinstance(cell_val, str):
                continue
            stripped = cell_val.strip()
            upper = stripped.upper()
            if stripped.startswith("="):
                lower_formula = stripped.lower()
                for fn in bad_funcs:
                    if re.search(rf"\b{re.escape(fn)}\s*\(", lower_formula):
                        findings.append({
                            "rule": "INCOMPATIBLE_EXCEL_FORMULA",
                            "severity": "error",
                            "sheet": sheet_label,
                            "row": idx,
                            "column": col_name,
                            "message": (
                                f"[{sheet_label} baris {idx}, kolom '{col_name}'] Formula menggunakan "
                                f"fungsi '{fn}()' yang rentan menghasilkan #NAME? lintas-engine."
                            ),
                        })
            elif upper in err_tokens or upper.startswith("#N/A"):
                findings.append({
                    "rule": "EXCEL_ERROR_VALUE",
                    "severity": "error",
                    "sheet": sheet_label,
                    "row": idx,
                    "column": col_name,
                    "message": f"[{sheet_label} baris {idx}, kolom '{col_name}'] Sel bernilai error '{stripped}'.",
                })


def _detect_xlsx_headers_and_start_row(rows_f: List[Tuple[Any, ...]]) -> Tuple[List[str], int]:
    """Deteksi baris header (termasuk header bertingkat 1-3 + baris nomor 1..21) dan indeks awal data."""
    # Cek apakah ada baris nomor kolom 1..10 berurutan di 6 baris pertama
    num_row_idx: Optional[int] = None
    for r_idx in range(min(6, len(rows_f))):
        row = rows_f[r_idx]
        if len(row) >= 10 and row[0] == 1 and row[1] == 2 and row[2] == 3 and row[9] == 10:
            num_row_idx = r_idx
            break

    if num_row_idx is not None and num_row_idx >= 1:
        col_count = max(len(rows_f[r]) for r in range(num_row_idx + 1))
        headers: List[str] = []
        for c_idx in range(col_count):
            # Ambil label paling spesifik (dari baris terbawah ke teratas di atas num_row_idx)
            chosen = None
            for r_idx in range(num_row_idx - 1, -1, -1):
                val = rows_f[r_idx][c_idx] if c_idx < len(rows_f[r_idx]) else None
                if val is not None and str(val).strip():
                    chosen = re.sub(r"\s+", " ", str(val).strip())
                    break
            headers.append(chosen or f"Col_{c_idx + 1}")
        start_idx = num_row_idx + 1
        # Lewati baris kosong dan baris petunjuk "<diisi dengan ...>"
        while start_idx < len(rows_f):
            row = rows_f[start_idx]
            non_empty = [str(c).strip() for c in row if c is not None and str(c).strip()]
            if not non_empty:
                start_idx += 1
                continue
            if sum(1 for s in non_empty if s.startswith("<") and s.endswith(">")) >= 3:
                start_idx += 1
                continue
            break
        return headers, start_idx

    headers = [str(h).strip() if h is not None else f"Col_{i+1}" for i, h in enumerate(rows_f[0])]
    return headers, 1


def _read_xlsx_sheets_for_audit(xlsx_path: str) -> Dict[str, List[Dict[str, Any]]]:
    """Membaca workbook XLSX read-only dalam dua mode (formula & nilai terhitung)."""
    wb_formulas = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=False)
    wb_values = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    sheets_data: Dict[str, List[Dict[str, Any]]] = {}
    try:
        for sheet_name in wb_formulas.sheetnames:
            if sheet_name.strip().lower() in _REFERENCE_SHEET_NAMES:
                continue
            ws_f = wb_formulas[sheet_name]
            ws_v = wb_values[sheet_name]
            rows_f = list(ws_f.iter_rows(values_only=True))
            rows_v = list(ws_v.iter_rows(values_only=True))
            if not rows_f:
                sheets_data[sheet_name] = []
                continue
            headers, start_idx = _detect_xlsx_headers_and_start_row(rows_f)
            parsed_rows: List[Dict[str, Any]] = []
            for r_idx in range(start_idx, len(rows_f)):
                row_f = rows_f[r_idx]
                row_v = rows_v[r_idx] if r_idx < len(rows_v) else ()
                if not any(cell is not None and str(cell).strip() != "" for cell in row_f):
                    continue
                row_dict: Dict[str, Any] = {}
                for c_idx, header in enumerate(headers):
                    val_f = row_f[c_idx] if c_idx < len(row_f) else None
                    val_v = row_v[c_idx] if c_idx < len(row_v) else None
                    # Ekstrak teks formula bila berupa openpyxl ArrayFormula
                    if hasattr(val_f, "text"):
                        val_f = getattr(val_f, "text")
                    # Prioritaskan nilai error terhitung jika ada, namun pertahankan formula untuk inspeksi
                    if isinstance(val_v, str) and (val_v.strip().startswith("#")):
                        row_dict[header] = val_v
                    else:
                        row_dict[header] = val_f
                parsed_rows.append(row_dict)
            sheets_data[sheet_name] = parsed_rows
    finally:
        wb_formulas.close()
        wb_values.close()
    return sheets_data


def run_audit_fraud_risk_workbook(
    xlsx_path: Optional[str] = None,
    rows: Optional[List[Dict[str, Any]]] = None,
    expected_units: Optional[List[str]] = None,
    expected_ikk_count: Optional[int] = None,
) -> Dict[str, Any]:
    """Fungsi deterministik untuk mengaudit kepatuhan Fraud Risk Permendagri 9/2025."""
    schema = _load_schema("fraud_risk_permendagri9_2025_v1.json")
    findings: List[Dict[str, Any]] = []
    covered_ikks: set[str] = set()
    units_checked: List[str] = []

    if xlsx_path:
        sheets_data = _read_xlsx_sheets_for_audit(xlsx_path)
        for sheet_name, sheet_rows in sheets_data.items():
            units_checked.append(sheet_name)
            _audit_rows_against_schema(sheet_rows, schema, sheet_name, findings, covered_ikks)
    elif rows is not None:
        units_checked.append("rows_input")
        _audit_rows_against_schema(rows, schema, "rows_input", findings, covered_ikks)

    # Coverage gap unit/sheet
    if expected_units:
        present_lower = {u.strip().lower() for u in units_checked}
        for unit in expected_units:
            if unit.strip().lower() not in present_lower:
                findings.append({
                    "rule": "COVERAGE_GAP_UNIT",
                    "severity": "error",
                    "message": f"Unit wajib '{unit}' tidak ditemukan pada workbook Fraud Risk.",
                })

    # Coverage gap jumlah IKK
    if expected_ikk_count is not None and len(covered_ikks) < expected_ikk_count:
        findings.append({
            "rule": "COVERAGE_GAP_IKK",
            "severity": "warning",
            "message": (
                f"Cakupan IKK Fraud Risk baru {len(covered_ikks)} dari target {expected_ikk_count} IKK."
            ),
        })

    has_error = any(f["severity"] == "error" for f in findings)
    return {
        "valid": not has_error,
        "units_checked": units_checked,
        "covered_ikk_count": len(covered_ikks),
        "total_findings": len(findings),
        "findings": findings,
    }


@register_tool
class AuditFraudRiskWorkbookTool(BaseTool):
    """Tool MCP untuk mengaudit workbook/baris Fraud Risk Assessment Permendagri 9/2025."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="audit_fraud_risk_workbook",
            description=(
                "Mengaudit workbook Excel (.xlsx) atau daftar baris JSON Fraud Risk Permendagri 9/2025: "
                "kelengkapan 21 kolom wajib, format kode DAGRI-xx.xx.CFM.xx, deteksi formula non-kompatibel "
                "(concat, xlookup), nilai error (#NAME?, #N/A*), unit/sheet kosong, dan coverage gap."
            ),
            returns="Objek JSON hasil audit Fraud Risk beserta daftar temuan.",
            idempotent=True,
            parameters=[
                ToolParameter(
                    name="xlsx_path",
                    type="string",
                    description="Jalur absolut berkas .xlsx Fraud Risk (opsional jika rows diisi).",
                    required=False,
                ),
                ToolParameter(
                    name="rows",
                    type="string",
                    description="JSON string atau array objek baris Fraud Risk (opsional jika xlsx_path diisi).",
                    required=False,
                ),
                ToolParameter(
                    name="expected_units",
                    type="array",
                    description="Daftar nama unit/sheet yang wajib ada (opsional).",
                    required=False,
                    items={"type": "string"},
                ),
                ToolParameter(
                    name="expected_ikk_count",
                    type="integer",
                    description="Jumlah minimal IKK unik yang diharapkan tercakup (opsional).",
                    required=False,
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        raw_rows = payload.get("rows")
        if isinstance(raw_rows, str):
            try:
                raw_rows = json.loads(raw_rows)
            except json.JSONDecodeError as exc:
                return ToolResult.failure(
                    f"Parameter 'rows' bukan JSON valid: {exc}",
                    error_code="VALIDATION_ERROR",
                )

        try:
            inp = AuditFraudRiskInput.model_validate({
                "xlsx_path": payload.get("xlsx_path"),
                "rows": raw_rows,
                "expected_units": payload.get("expected_units"),
                "expected_ikk_count": payload.get("expected_ikk_count"),
            })
        except ValidationError as exc:
            return ToolResult.failure(
                f"Parameter audit_fraud_risk_workbook tidak valid: {exc}",
                error_code="VALIDATION_ERROR",
            )

        if not inp.xlsx_path and inp.rows is None:
            return ToolResult.failure(
                "Harus menyertakan 'xlsx_path' atau 'rows' untuk diaudit.",
                error_code="MISSING_INPUT",
            )

        if inp.xlsx_path:
            if not is_safe_path(inp.xlsx_path):
                return ToolResult.failure(
                    f"Jalur berkas ditolak oleh path_guard: {inp.xlsx_path}",
                    error_code="unsafe_path",
                )
            if not validate_extension(inp.xlsx_path, _XLSX_EXTENSIONS):
                return ToolResult.failure(
                    f"Ekstensi berkas harus .xlsx: {inp.xlsx_path}",
                    error_code="invalid_extension",
                )
            if not pathlib.Path(inp.xlsx_path).is_file():
                return ToolResult.failure(
                    f"Berkas tidak ditemukan: {inp.xlsx_path}",
                    error_code="FILE_NOT_FOUND",
                )

        result = await asyncio.to_thread(
            run_audit_fraud_risk_workbook,
            xlsx_path=inp.xlsx_path,
            rows=inp.rows,
            expected_units=inp.expected_units,
            expected_ikk_count=inp.expected_ikk_count,
        )
        return ToolResult.success(result)
