"""
DIM (Daftar Inventarisasi Masalah) Multi-Subdit Audit & Version Diff Tools — MCP Legal Server.

Menyediakan perkakas deterministik & asinkron murni (asyncio.to_thread) untuk:
1. legal_audit_dim_docx: Audit forensik berkas .docx DIM RUU (parsing multi-subdit KP, PERKIM,
   PERHUBUNGAN, PU, PUU; ekstraksi Kolom 6 KONFIRMASI; distribusi per-BAB; dan deteksi
   5 kategori anomali/inkonsistensi teknis).
2. legal_compare_dim_versions: Komparasi forensik 2 versi berkas .docx DIM (metadata Word,
   SHA-256, structural row diff via SequenceMatcher, dan cell-level diff per kolom).
"""
from __future__ import annotations

import asyncio
from collections import Counter, defaultdict
import difflib
import hashlib
import logging
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Tuple

import docx

from servers.base import BaseTool, ToolDefinition, ToolParameter, ToolResult, register_tool
from servers.security_primitives import AccessMode, resolve_safe_path, scrub_sensitive_data, tag_untrusted

logger = logging.getLogger("servers.legal.dim_audit")

_EXTRA_ALLOWED_ROOTS = (
    Path("/mnt/c/Users/aseps/OneDrive"),
    Path("/mnt/c/Users/aseps/Downloads"),
)

_SUBDIT_RE = re.compile(
    r"(?:^|\n)\s*(KP|KKP|PERKIM|Perkim|PERHUBUNGAN|Perhubungan|Perhubugan|PUU|Puu|PU)\s*:\s*",
    re.M,
)


def _clean_text(text: str) -> str:
    if not text:
        return ""
    t = text.replace("\r\n", "\n").replace("\r", "\n")
    t = re.sub(r"[ \t]+", " ", t)
    return t.strip()


def _split_by_subdit(text: str) -> Dict[str, str]:
    """Memecah teks sel Kolom 4/5 berdasarkan prefix label Subdit/Unit."""
    if not text or not text.strip():
        return {}
    matches = list(_SUBDIT_RE.finditer(text))
    if not matches:
        return {"UNLABELED": text.strip()}
    res: Dict[str, str] = {}
    if matches[0].start() > 0:
        pre = text[: matches[0].start()].strip()
        if pre:
            res["PRE_UNLABELED"] = pre
    for i, m in enumerate(matches):
        tag = m.group(1).upper()
        if tag == "PERHUBUGAN":
            tag = "PERHUBUNGAN"
        elif tag == "KKP":
            tag = "KP"
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        val = text[start:end].strip()
        res[tag] = (res.get(tag, "") + "\n" + val).strip()
    return res


def _normalize_disposisi(tanggapan_raw: str) -> Tuple[str, List[Dict[str, str]]]:
    """Menstandarkan taksonomi Kolom 3 dan mendeteksi anomali penulisan status."""
    anomalies: List[Dict[str, str]] = []
    t_strip = tanggapan_raw.strip()
    t_upper = t_strip.upper()

    if not t_strip:
        return "BELUM_DIISI", anomalies

    lines = [ln.strip().upper() for ln in t_strip.splitlines() if ln.strip()]
    unique_lines = list(dict.fromkeys(lines))
    if len(unique_lines) > 1:
        anomalies.append({
            "kode": "MULTI_STATUS_BENTURAN",
            "deskripsi": f"Kolom 3 memuat lebih dari satu status sikap: {' / '.join(unique_lines)}",
        })
        return "MULTI_STATUS", anomalies

    if t_strip == "baru":
        anomalies.append({
            "kode": "VARIASI_TYPO_TANGGAPAN",
            "deskripsi": "Penulisan status huruf kecil 'baru' (seharusnya 'BARU')",
        })
        return "BARU", anomalies

    if t_upper == "USULAN BARU":
        anomalies.append({
            "kode": "VARIASI_TYPO_TANGGAPAN",
            "deskripsi": "Penulisan status 'USULAN BARU' (standar baris lain: 'BARU')",
        })
        return "BARU", anomalies

    if t_upper == "PERUBAHAN REDAKSIONA":
        anomalies.append({
            "kode": "VARIASI_TYPO_TANGGAPAN",
            "deskripsi": "Typo status 'PERUBAHAN REDAKSIONA' (kurang huruf L)",
        })
        return "PERUBAHAN_REDAKSIONAL", anomalies

    if t_upper == "TETAP":
        return "TETAP", anomalies
    if t_upper == "PERUBAHAN REDAKSIONAL":
        return "PERUBAHAN_REDAKSIONAL", anomalies
    if t_upper == "PERUBAHAN SUBSTANSI":
        return "PERUBAHAN_SUBSTANSI", anomalies
    if t_upper == "BARU":
        return "BARU", anomalies
    if "DIUBAH" in t_upper:
        return "DIUBAH", anomalies
    if "DIHAPUS" in t_upper:
        return "DIHAPUS", anomalies
    if "TAMBAH" in t_upper or "PENAMBAHAN" in t_upper:
        return "PENAMBAHAN", anomalies

    return t_upper, anomalies


def _detect_row_anomalies(
    naskah_ruu: str,
    disposisi_clean: str,
    usul_perubahan: str,
    keterangan: str,
    s4: Dict[str, str],
    s5: Dict[str, str],
    base_anomalies: List[Dict[str, str]],
) -> List[Dict[str, str]]:
    """Deteksi 5 kategori anomali logika kompilasi DIM pada satu baris."""
    anomalies = list(base_anomalies)
    named_subdits = sorted((set(s4.keys()) | set(s5.keys())) - {"UNLABELED", "PRE_UNLABELED"})

    if disposisi_clean == "BELUM_DIISI" and (usul_perubahan or keterangan):
        anomalies.append({
            "kode": "TANGGAPAN_KOSONG_BERISI_CATATAN",
            "deskripsi": "Kolom 3 (Tanggapan) kosong, tetapi Kolom 4/5 berisi usulan atau catatan analisis.",
        })

    if disposisi_clean == "TETAP" and usul_perubahan:
        usul_stripped = _SUBDIT_RE.sub("", usul_perubahan).strip()
        if usul_stripped and usul_stripped != naskah_ruu.strip():
            anomalies.append({
                "kode": "TETAP_TAPI_ADA_USUL_BEDA",
                "deskripsi": "Kolom 3 tertulis 'TETAP', tetapi Kolom 4 memuat usulan perubahan rumusan atau catatan penghapusan.",
            })

    if not named_subdits and (usul_perubahan or keterangan):
        if usul_perubahan.strip() != naskah_ruu.strip():
            anomalies.append({
                "kode": "USUL_TANPA_TAG_SUBDIT",
                "deskripsi": "Usulan perubahan atau keterangan tidak memiliki label prefix Subdit (KP:/Perkim:/Perhubungan:/PU:/PUU:).",
            })

    if len(named_subdits) > 1:
        has_berciri = []
        has_non_berciri = []
        for sub, txt in s4.items():
            if sub in ("UNLABELED", "PRE_UNLABELED"):
                continue
            txt_low = txt.lower()
            if "berciri kepulauan" in txt_low:
                has_berciri.append(sub)
            elif (
                "daerah kepulauan" in txt_low
                or "provinsi kepulauan" in txt_low
                or "kabupaten/kota kepulauan" in txt_low
            ):
                has_non_berciri.append(sub)
        if has_berciri and has_non_berciri:
            anomalies.append({
                "kode": "INKONSISTENSI_DIKSI_BERCIRI",
                "deskripsi": (
                    f"Perbedaan nomenklatur antar-subdit: {has_berciri} memakai 'Daerah Berciri Kepulauan', "
                    f"sedangkan {has_non_berciri} memakai 'Daerah Kepulauan'."
                ),
            })

    return anomalies


def _sync_audit_dim_docx(file_path: Path, include_rows: bool = False) -> Dict[str, Any]:
    """Fungsi sinkron pembacaan dan audit penuh berkas .docx DIM (dijalankan di thread pool)."""
    with open(file_path, "rb") as bf:
        file_bytes = bf.read()
    file_sha256 = hashlib.sha256(file_bytes).hexdigest()

    doc = docx.Document(str(file_path))
    cp = doc.core_properties
    metadata = {
        "author": cp.author or "",
        "last_modified_by": cp.last_modified_by or "",
        "created": cp.created.isoformat() if cp.created else None,
        "modified": cp.modified.isoformat() if cp.modified else None,
        "revision": cp.revision,
        "file_size_bytes": len(file_bytes),
        "sha256": file_sha256,
    }

    if not doc.tables:
        raise ValueError("Berkas DOCX tidak memiliki tabel DIM.")

    t = doc.tables[0]
    headers = [_clean_text(c.text) for c in t.rows[0].cells]

    current_bab = "PEMBUKAAN"
    current_pasal = "Pembukaan"

    disposisi_counter: Counter = Counter()
    subdit_usel_counter: Counter = Counter()
    subdit_ket_counter: Counter = Counter()
    konfirmasi_counter: Counter = Counter()
    anomaly_counter: Counter = Counter()
    bab_stats: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {"active_rows": 0, "disposisi": Counter(), "subdits": Counter(), "konfirmasi": Counter()}
    )

    active_rows_count = 0
    multi_subdit_rows: List[Dict[str, Any]] = []
    anomaly_rows: List[Dict[str, Any]] = []
    parsed_rows: List[Dict[str, Any]] = []

    for r_idx in range(1, len(t.rows)):
        cells = [_clean_text(c.text) for c in t.rows[r_idx].cells]
        if len(cells) < 5:
            continue

        c1, c2, c3, c4, c5 = cells[:5]
        c6 = cells[5] if len(cells) > 5 else ""

        if c1 == "(1)" or c2 == "(2)":
            continue
        if not any([c1, c2, c3, c4, c5, c6]):
            continue

        active_rows_count += 1

        if re.match(r"^BAB\s+[IVXLCDM]+", c2, re.IGNORECASE):
            current_bab = c2.replace("\n", " ").strip()
        m_p = re.search(r"(Pasal\s+\d+[A-Z]?)", c2)
        if m_p:
            current_pasal = m_p.group(1)

        disp_clean, base_anom = _normalize_disposisi(c3)
        disposisi_counter[disp_clean] += 1

        s4 = _split_by_subdit(c4)
        s5 = _split_by_subdit(c5)
        named_s4 = set(s4.keys()) - {"UNLABELED", "PRE_UNLABELED"}
        named_s5 = set(s5.keys()) - {"UNLABELED", "PRE_UNLABELED"}
        named_all = sorted(named_s4 | named_s5)

        for sb in named_s4:
            subdit_usel_counter[sb] += 1
        for sb in named_s5:
            subdit_ket_counter[sb] += 1

        konf_norm = c6.replace("\n", " ").strip()
        if konf_norm:
            konfirmasi_counter[konf_norm] += 1

        bab_entry = bab_stats[current_bab]
        bab_entry["active_rows"] += 1
        bab_entry["disposisi"][disp_clean] += 1
        for sb in named_all:
            bab_entry["subdits"][sb] += 1
        if konf_norm:
            bab_entry["konfirmasi"][konf_norm] += 1

        row_anomalies = _detect_row_anomalies(c2, disp_clean, c4, c5, s4, s5, base_anom)
        for an in row_anomalies:
            anomaly_counter[an["kode"]] += 1

        if len(named_all) > 1:
            multi_subdit_rows.append({
                "row_index": r_idx,
                "bab": current_bab,
                "pasal": current_pasal,
                "tanggapan_raw": c3,
                "subdit_aktif": named_all,
                "naskah_preview": c2.replace("\n", " ")[:120],
            })

        if row_anomalies:
            anomaly_rows.append({
                "row_index": r_idx,
                "bab": current_bab,
                "pasal": current_pasal,
                "tanggapan_raw": c3,
                "disposisi_kanonik": disp_clean,
                "subdit_aktif": named_all,
                "anomali": row_anomalies,
                "naskah_preview": c2.replace("\n", " ")[:100],
                "usul_preview": c4.replace("\n", " ")[:120],
            })

        if include_rows:
            parsed_rows.append({
                "row_index": r_idx,
                "no_dim": c1,
                "bab": current_bab,
                "pasal": current_pasal,
                "disposisi": disp_clean,
                "subdit_aktif": named_all,
                "konfirmasi": konf_norm,
                "anomali_count": len(row_anomalies),
            })

    bab_summary = {
        b: {
            "active_rows": st["active_rows"],
            "disposisi": dict(st["disposisi"]),
            "subdits": dict(st["subdits"]),
            "konfirmasi": dict(st["konfirmasi"]),
        }
        for b, st in bab_stats.items()
    }

    result: Dict[str, Any] = {
        "file_path": str(file_path),
        "metadata": metadata,
        "headers": headers,
        "total_rows_table": len(t.rows),
        "active_rows_count": active_rows_count,
        "multi_subdit_rows_count": len(multi_subdit_rows),
        "anomaly_rows_count": len(anomaly_rows),
        "total_anomalies_count": sum(anomaly_counter.values()),
        "disposisi_distribution": dict(disposisi_counter),
        "subdit_contribution": {
            "usul_perubahan_col4": dict(subdit_usel_counter),
            "keterangan_col5": dict(subdit_ket_counter),
        },
        "konfirmasi_distribution_col6": dict(konfirmasi_counter),
        "anomaly_distribution": dict(anomaly_counter),
        "bab_breakdown": bab_summary,
        "anomaly_details": anomaly_rows,
        "multi_subdit_samples": multi_subdit_rows[:40],
    }
    if include_rows:
        result["rows"] = parsed_rows
    return result


def _sync_compare_dim_versions(path_a: Path, path_b: Path) -> Dict[str, Any]:
    """Komparasi forensik tingkat sel & struktur antara dua berkas .docx DIM."""
    with open(path_a, "rb") as fa, open(path_b, "rb") as fb:
        bytes_a = fa.read()
        bytes_b = fb.read()

    sha_a = hashlib.sha256(bytes_a).hexdigest()
    sha_b = hashlib.sha256(bytes_b).hexdigest()

    doc_a = docx.Document(str(path_a))
    doc_b = docx.Document(str(path_b))

    def _meta(d: docx.document.Document, sz: int, sha: str) -> Dict[str, Any]:
        cp = d.core_properties
        return {
            "author": cp.author or "",
            "last_modified_by": cp.last_modified_by or "",
            "created": cp.created.isoformat() if cp.created else None,
            "modified": cp.modified.isoformat() if cp.modified else None,
            "revision": cp.revision,
            "size_bytes": sz,
            "sha256": sha,
            "total_rows": len(d.tables[0].rows) if d.tables else 0,
        }

    if not doc_a.tables or not doc_b.tables:
        raise ValueError("Salah satu berkas DOCX tidak memiliki tabel DIM.")

    rows_a = [tuple(_clean_text(c.text) for c in r.cells[:6]) for r in doc_a.tables[0].rows]
    rows_b = [tuple(_clean_text(c.text) for c in r.cells[:6]) for r in doc_b.tables[0].rows]

    col_names = ["NO_DIM", "NASKAH_RUU", "TANGGAPAN", "USUL_PERUBAHAN", "KETERANGAN", "KONFIRMASI"]
    sm = difflib.SequenceMatcher(None, [r[1] for r in rows_a], [r[1] for r in rows_b])

    structural_changes: List[Dict[str, Any]] = []
    cell_diffs: List[Dict[str, Any]] = []
    changed_columns_counter: Counter = Counter()

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != "equal":
            structural_changes.append({
                "operation": tag,
                "file_a_rows": [i1, i2],
                "file_b_rows": [j1, j2],
                "delta_rows": (j2 - j1) - (i2 - i1),
                "preview_b": [rows_b[j][1][:80] or rows_b[j][3][:80] for j in range(j1, min(j2, j1 + 5))],
            })
        else:
            for k in range(i2 - i1):
                ra = rows_a[i1 + k]
                rb = rows_b[j1 + k]
                if ra != rb:
                    col_changes = []
                    for col_i, col_label in enumerate(col_names):
                        va = ra[col_i] if col_i < len(ra) else ""
                        vb = rb[col_i] if col_i < len(rb) else ""
                        if va != vb:
                            changed_columns_counter[col_label] += 1
                            col_changes.append({
                                "column_index": col_i + 1,
                                "column_name": col_label,
                                "before": va[:300],
                                "after": vb[:300],
                            })
                    cell_diffs.append({
                        "row_a": i1 + k,
                        "row_b": j1 + k,
                        "naskah_preview": rb[1].replace("\n", " ")[:90],
                        "changes": col_changes,
                    })

    return {
        "identical_sha256": sha_a == sha_b,
        "identical_table_content": len(structural_changes) == 0 and len(cell_diffs) == 0,
        "file_a": {"path": str(path_a), **_meta(doc_a, len(bytes_a), sha_a)},
        "file_b": {"path": str(path_b), **_meta(doc_b, len(bytes_b), sha_b)},
        "summary": {
            "row_count_delta": len(rows_b) - len(rows_a),
            "structural_blocks_changed": len(structural_changes),
            "aligned_rows_with_cell_diffs": len(cell_diffs),
            "changed_columns_distribution": dict(changed_columns_counter),
        },
        "structural_changes": structural_changes[:50],
        "cell_diffs": cell_diffs[:100],
    }


@register_tool
class LegalAuditDimDocxTool(BaseTool):
    """Audit forensik dan ekstraksi taksonomi multi-subdit dari berkas .docx DIM RUU."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="legal_audit_dim_docx",
            description=(
                "Menganalisis berkas .docx Daftar Inventarisasi Masalah (DIM) RUU secara komprehensif: "
                "mem-parsing usulan & keterangan multi-subdit (KP, PERKIM, PERHUBUNGAN, PU, PUU), "
                "rekapitulasi Kolom 6 (KONFIRMASI), distribusi per-BAB, serta mendeteksi 5 kategori anomali/benturan."
            ),
            returns="Laporan audit JSON lengkap berisi statistik BAB, kontribusi Subdit, dan daftar anomali harmonisasi",
            parameters=[
                ToolParameter(
                    name="file_path",
                    type="string",
                    description="Jalur absolut berkas .docx DIM RUU yang akan diaudit",
                    required=True,
                ),
                ToolParameter(
                    name="include_rows",
                    type="boolean",
                    description="Sertakan daftar ringkas seluruh baris aktif dalam output",
                    default=False,
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        raw_path = str(payload.get("file_path", "")).strip()
        if not raw_path:
            return ToolResult.failure("Parameter 'file_path' wajib diisi.", error_code="invalid_params")

        resolved, err = resolve_safe_path(
            raw_path,
            AccessMode.READ,
            extra_allowed_roots=_EXTRA_ALLOWED_ROOTS,
        )
        if not resolved:
            return ToolResult.failure(f"Jalur berkas ditolak oleh kebijakan keamanan: {err}", error_code=err)

        if not os.path.isfile(resolved):
            return ToolResult.failure(f"Berkas tidak ditemukan: {raw_path}", error_code="file_not_found")

        include_rows = bool(payload.get("include_rows", False))

        try:
            audit_data = await asyncio.to_thread(_sync_audit_dim_docx, resolved, include_rows)
            tagged = tag_untrusted(scrub_sensitive_data(audit_data))
            return ToolResult.success(tagged)
        except Exception as exc:
            logger.error("[legal_audit_dim_docx] Error: %s", exc)
            return ToolResult.failure(
                scrub_sensitive_data(f"Gagal mengaudit berkas DIM DOCX: {exc}"),
                error_code="dim_audit_error",
            )


@register_tool
class LegalCompareDimVersionsTool(BaseTool):
    """Komparasi forensik tingkat sel dan metadata antara dua versi berkas .docx DIM RUU."""

    @property
    def tool_definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="legal_compare_dim_versions",
            description=(
                "Membandingkan dua versi berkas .docx DIM RUU secara forensik (SHA-256, metadata revisi Word, "
                "penambahan/penghapusan baris, serta perbedaan teks sel per kolom)."
            ),
            returns="Hasil perbandingan forensik dua berkas .docx DIM beserta daftar sel yang berubah",
            parameters=[
                ToolParameter(
                    name="file_path_a",
                    type="string",
                    description="Jalur absolut berkas .docx DIM versi awal / baseline",
                    required=True,
                ),
                ToolParameter(
                    name="file_path_b",
                    type="string",
                    description="Jalur absolut berkas .docx DIM versi pembanding / terbaru",
                    required=True,
                ),
            ],
        )

    async def execute(self, payload: Dict[str, Any]) -> ToolResult:
        raw_a = str(payload.get("file_path_a", "")).strip()
        raw_b = str(payload.get("file_path_b", "")).strip()
        if not raw_a or not raw_b:
            return ToolResult.failure(
                "Parameter 'file_path_a' dan 'file_path_b' wajib diisi.",
                error_code="invalid_params",
            )

        res_a, err_a = resolve_safe_path(raw_a, AccessMode.READ, extra_allowed_roots=_EXTRA_ALLOWED_ROOTS)
        if not res_a:
            return ToolResult.failure(f"Jalur file_path_a ditolak: {err_a}", error_code=err_a)

        res_b, err_b = resolve_safe_path(raw_b, AccessMode.READ, extra_allowed_roots=_EXTRA_ALLOWED_ROOTS)
        if not res_b:
            return ToolResult.failure(f"Jalur file_path_b ditolak: {err_b}", error_code=err_b)

        if not os.path.isfile(res_a):
            return ToolResult.failure(f"Berkas A tidak ditemukan: {raw_a}", error_code="file_not_found")
        if not os.path.isfile(res_b):
            return ToolResult.failure(f"Berkas B tidak ditemukan: {raw_b}", error_code="file_not_found")

        try:
            diff_data = await asyncio.to_thread(_sync_compare_dim_versions, res_a, res_b)
            tagged = tag_untrusted(scrub_sensitive_data(diff_data))
            return ToolResult.success(tagged)
        except Exception as exc:
            logger.error("[legal_compare_dim_versions] Error: %s", exc)
            return ToolResult.failure(
                scrub_sensitive_data(f"Gagal membandingkan berkas DIM DOCX: {exc}"),
                error_code="dim_compare_error",
            )
