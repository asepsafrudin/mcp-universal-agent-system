"""Formatter terstruktur berbasis Arketipe Naskah Dinas & Peraturan Perundang-undangan."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any


def classify_document_archetype(
    file_path: Path,
    page_texts: list[str],
    *,
    repo_root: Path,
    is_landscape: bool = False,
    table_count: int = 0,
) -> dict[str, Any]:
    """Klasifikasikan dokumen memakai ArchetypeClassifier kanonik + sub-tipe naskah dinas."""
    skills_scripts = repo_root / ".agents" / "skills" / "universal-document-extractor" / "scripts"
    archetype_info: dict[str, Any] = {
        "archetype": "ARCHETYPE_3_NARRATIVE_POLICY",
        "name": "Dokumen Naskah Umum",
        "confidence": 0.5,
    }
    if skills_scripts.is_dir():
        if str(skills_scripts) not in sys.path:
            sys.path.insert(0, str(skills_scripts))
        try:
            from archetype_classifier import ArchetypeClassifier

            archetype_info = ArchetypeClassifier.classify(
                file_path=str(file_path),
                text_samples=page_texts,
                is_landscape=is_landscape,
                table_count=table_count,
                total_pages=max(1, len(page_texts)),
            )
        except Exception:
            pass

    joined_upper = "\n".join(page_texts)[:8000].upper()
    subtype = "DOKUMEN_UMUM"
    if "SURAT TUGAS" in joined_upper:
        subtype = "SURAT_TUGAS"
    elif "NOTA DINAS" in joined_upper:
        subtype = "NOTA_DINAS"
    elif "SURAT EDARAN" in joined_upper:
        subtype = "SURAT_EDARAN"
    elif any(k in joined_upper for k in ("KEPUTUSAN ", "MEMUTUSKAN", "MENETAPKAN")) and "PASAL " not in joined_upper:
        subtype = "SURAT_KEPUTUSAN"
    elif any(k in joined_upper for k in ("UNDANG-UNDANG", "PERATURAN ", "BAB I", "PASAL 1")):
        subtype = "PERATURAN_PERUNDANG_UNDANGAN"
    elif archetype_info.get("archetype") == "ARCHETYPE_1_CORRESPONDENCE":
        subtype = "SURAT_DINAS"
    elif archetype_info.get("archetype") == "ARCHETYPE_2_COMPLEX_TABULAR":
        subtype = "MATRIKS_TABEL"
    elif archetype_info.get("archetype") == "ARCHETYPE_PRESENTATION_SLIDES":
        subtype = "PAPARAN_VISUAL"

    return {**archetype_info, "subtype": subtype}


def render_markdown_tables(tables: list[dict[str, Any]], max_tables: int = 10) -> str:
    """Konversi daftar tabel hasil PyMuPDF menjadi Tabel Markdown yang rapi."""
    blocks: list[str] = []
    for idx, tbl in enumerate(tables[:max_tables], start=1):
        rows = tbl.get("rows") or []
        if len(rows) < 2:
            continue
        col_count = max(len(r) for r in rows)
        if col_count == 0:
            continue

        def _norm_row(r: list[str]) -> list[str]:
            padded = [str(c or "").replace("\n", " ").replace("|", "\\|").strip() for c in r]
            return padded + [""] * (col_count - len(padded))

        header = _norm_row(rows[0])
        sep = ["---"] * col_count
        lines = [
            f"### Tabel {idx} (Halaman {tbl.get('page', '?')})",
            "",
            "| " + " | ".join(header) + " |",
            "| " + " | ".join(sep) + " |",
        ]
        for body_row in rows[1:]:
            lines.append("| " + " | ".join(_norm_row(body_row)) + " |")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def _format_statutory_body(full_text: str) -> str:
    """Strukturkan teks UU/Peraturan/SK menjadi heading BAB, Pasal, Ayat, Konsiderans, dan Lampiran."""
    lines = full_text.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        raw = lines[i].rstrip()
        s = raw.strip()
        if not s:
            out.append("")
            i += 1
            continue

        # BAB I / BAB II ... (+ judul BAB di baris berikutnya bila huruf kapital)
        if re.match(r"^BAB\s+[IVXLCDM]+\b", s, re.IGNORECASE):
            title = ""
            if i + 1 < len(lines) and lines[i + 1].strip() and lines[i + 1].strip().isupper():
                title = f" — {lines[i + 1].strip()}"
                i += 1
            out.append(f"\n## {s.upper()}{title}\n")
        elif re.match(r"^(?:Bagian\s+(?:Ke|Pertama|Kedua|Ketiga|Keempat|Kelima)|Paragraf\s+\d+)", s, re.IGNORECASE):
            out.append(f"\n### {s}\n")
        elif re.match(r"^Pasal\s+\d+[A-Z]?\b$", s, re.IGNORECASE):
            out.append(f"\n### {s}\n")
        elif re.match(r"^(?:Menimbang|Mengingat|MEMUTUSKAN|Menetapkan|KESATU|KEDUA|KETIGA|KEEMPAT|KELIMA)\s*:?", s, re.IGNORECASE):
            out.append(f"\n**{s}**")
        elif re.match(r"^LAMPIRAN\b", s, re.IGNORECASE):
            out.append(f"\n---\n\n## {s}\n")
        elif re.match(r"^\(\d+\)\s+", s):
            out.append(re.sub(r"^(\(\d+\))\s+", r"**\1** ", s))
        elif re.match(r"^[a-z]\.\s+", s):
            out.append(f"   - {s}")
        elif re.match(r"^\d+\)\s+", s):
            out.append(f"      - {s}")
        else:
            out.append(s)
        i += 1
    return "\n".join(out).strip()


def _extract_correspondence_header(full_text: str) -> tuple[dict[str, str], str]:
    """Ekstrak atribut kepala surat (Nomor, Sifat, Lampiran, Hal, Yth.) menjadi dict terstruktur."""
    fields: dict[str, str] = {}
    patterns = {
        "Nomor": r"(?im)^\s*Nomor\s*[:\-]\s*(.+)$",
        "Sifat": r"(?im)^\s*Sifat\s*[:\-]\s*(.+)$",
        "Lampiran": r"(?im)^\s*Lampiran\s*[:\-]\s*(.+)$",
        "Hal": r"(?im)^\s*(?:Hal|Perihal)\s*[:\-]\s*(.+)$",
        "Dari": r"(?im)^\s*Dari\s*[:\-]\s*(.+)$",
        "Kepada": r"(?im)^\s*(?:Yth\.|Kepada(?:\s+Yth\.)?)\s*[:\-]?\s*(.+)$",
    }
    for key, pat in patterns.items():
        m = re.search(pat, full_text)
        if m:
            fields[key] = m.group(1).strip()
    return fields, full_text


def _format_correspondence_body(full_text: str, subtype: str) -> str:
    """Format naskah Surat Dinas, Nota Dinas, Surat Tugas, atau Surat Edaran."""
    fields, _ = _extract_correspondence_header(full_text)
    header_section = ""
    if fields:
        rows = "\n".join(f"| **{k}** | {v} |" for k, v in fields.items())
        header_section = (
            "## 1. Identitas & Kepala Naskah\n\n"
            "| Atribut | Nilai |\n"
            "|:---|:---|\n"
            f"{rows}\n\n---\n\n"
        )

    lines = full_text.splitlines()
    body_lines: list[str] = []
    for raw in lines:
        s = raw.strip()
        if not s:
            body_lines.append("")
            continue
        if subtype == "SURAT_TUGAS" and re.match(r"^(?:Dasar|MEMERINTAHKAN|Kepada|Untuk)\s*:?$", s, re.IGNORECASE):
            body_lines.append(f"\n### {s.rstrip(':')}\n")
        elif re.match(r"^Tembusan\s*:?$", s, re.IGNORECASE):
            body_lines.append("\n### Tembusan\n")
        elif re.match(r"^[a-z]\.\s+", s):
            body_lines.append(f"   - {s}")
        elif re.match(r"^\d+\)\s+", s):
            body_lines.append(f"      - {s}")
        else:
            body_lines.append(s)

    return f"{header_section}## 2. Isi Naskah Dinas\n\n" + "\n".join(body_lines).strip()


def format_structured_document_markdown(
    *,
    file_name: str,
    classification: dict[str, Any],
    page_texts: list[str],
    tables: list[dict[str, Any]],
    total_pages: int,
    method: str,
) -> str:
    """Bangun Canvas Markdown terstruktur sesuai arketipe dokumen negara/naskah dinas."""
    subtype = classification.get("subtype", "DOKUMEN_UMUM")
    archetype_name = classification.get("name", "Dokumen Terstruktur")
    full_text = "\n\n".join(t for t in page_texts if t.strip()).strip()

    if subtype in {"PERATURAN_PERUNDANG_UNDANGAN", "SURAT_KEPUTUSAN"} or (
        classification.get("archetype") == "ARCHETYPE_3_NARRATIVE_POLICY"
        and any(k in full_text.upper() for k in ("PASAL ", "MENIMBANG", "BAB "))
    ):
        body_md = _format_statutory_body(full_text)
    elif subtype in {"SURAT_DINAS", "NOTA_DINAS", "SURAT_EDARAN", "SURAT_TUGAS"}:
        body_md = _format_correspondence_body(full_text, subtype)
    else:
        # Format per halaman rapi (dengan blockquote terjaga)
        page_blocks = []
        for idx, pt in enumerate(page_texts, start=1):
            if not pt.strip():
                continue
            quoted = "\n".join(f"> {ln}  " if ln.strip() else ">" for ln in pt.splitlines())
            page_blocks.append(f"### Halaman {idx} dari {total_pages}\n\n{quoted}")
        body_md = "\n\n---\n\n".join(page_blocks)

    tables_md = render_markdown_tables(tables)
    tables_section = f"\n\n---\n\n## Tabel Terdeteksi ({len(tables)})\n\n{tables_md}\n" if tables_md else ""

    return (
        f"# {file_name}\n\n"
        f"> **Arketipe:** `{subtype}` ({archetype_name}) | **Metode:** `{method}` | "
        f"**Halaman:** `{len(page_texts)}/{total_pages}` | **Tabel:** `{len(tables)}`\n\n"
        f"---\n\n"
        f"{body_md}"
        f"{tables_section}"
    )
