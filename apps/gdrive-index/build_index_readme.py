#!/usr/bin/env python3
"""Generator indeks peraturan dan kebijakan untuk README.

Menggabungkan metadata Google Drive, dokumen indeks, dan ekstraksi halaman
pertama PDF. Dipisahkan ke `apps/gdrive-index/` pada PRD v3.1 Fase 4.1 (TASK-358).

Jalankan:
    python3 apps/gdrive-index/build_index_readme.py --year 2026
    python3 apps/gdrive-index/build_index_readme.py --year 2026 --dry-run
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

import fitz
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build

APP_DIR = Path(__file__).resolve().parent
MCP_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "config" / "modular-servers.json").exists()),
    APP_DIR.parents[1],
)
PROJECT_DIR = Path(
    os.getenv(
        "GDRIVE_INDEX_PROJECT_DIR",
        MCP_ROOT / "workspace" / "Gdrive-sync" / "dokumentasi-produk-hukum-kebijakan",
    )
)
STORAGE = Path(os.getenv("MCP_STORAGE_DIR", MCP_ROOT / "storage"))
CACHE_DIR = STORAGE / "admin_data" / "gdrive_index"
CACHE_FILE = CACHE_DIR / "cache.json"
PDF_DIR = CACHE_DIR / "files"
REPORT_DIR = STORAGE / "reports"
README_FILE = PROJECT_DIR / "README.md"

DEFAULT_CREDENTIALS = (
    MCP_ROOT / "config/credentials/google/asepsafrudin/sa-new-mcp-unified.json"
)

ROOT_FOLDER_ID = "1eKdrcVBpTy53S6wGd20C2QZtAti0yuZy"
INDEX_DOC_ID = "1kILOPTcDmx6aCQ8oEsg89Kb33w2WnWh19yb8UHU2mTU"
CATEGORIES = ("KEPMENDAGRI", "PERMENDAGRI", "SE", "SEB", "INMENDAGRI")

BEGIN_MARKER = "<!-- BEGIN:INDEX -->"
END_MARKER = "<!-- END:INDEX -->"
INDEX_HEADING = "## Indeks Peraturan dan Kebijakan"
TREE_HEADING = "## Struktur Folder dan Dokumen (Indeks GDrive)"

TYPE_RANK = {
    "Peraturan Menteri": 0,
    "Keputusan Menteri": 1,
    "Keputusan Menteri Dalam Negeri": 1,
    "Keputusan Menteri Keuangan": 1,
    "Instruksi Menteri Dalam Negeri": 2,
    "Surat Edaran": 2,
    "Surat Edaran Bersama": 3,
}


def log(message: str) -> None:
    print(message, flush=True)


def normalize_name(value: str) -> str:
    value = unicodedata.normalize("NFKD", value or "").lower()
    value = re.sub(r"[^a-z0-9.]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def normalize_number(value: str) -> str:
    if not value:
        return ""
    number = re.sub(r"\s+", " ", value).strip().rstrip(".")
    number = re.sub(r"^NOMOR\s+", "", number, flags=re.IGNORECASE)
    number = re.sub(r",\s*NOMOR\s+", ", ", number, flags=re.IGNORECASE)
    number = re.sub(r"\bTAHUN\b", "Tahun", number, flags=re.IGNORECASE)
    number = number.replace("\u2013", "-").replace("\u2014", "-")
    number = re.sub(r"^(\d+(?:\.\d+)+)\s+(\d+)\s+Tahun", r"\1/\2 Tahun", number)
    number = re.sub(r"\s*-\s*", "-", number)
    return number.strip()


def normalize_title(value: str) -> str:
    title = re.sub(r"\s+", " ", value or "").strip().rstrip(".")
    return title


def normalize_type(raw: str, text: str, filename: str) -> str:
    upper_text = (text or "").upper()
    upper_name = (filename or "").upper()
    upper_raw = (raw or "").upper()
    if (
        "SURAT EDARAN BERSAMA" in upper_text
        or upper_name.startswith("SEB ")
        or " SEB " in f" {upper_name} "
    ):
        return "Surat Edaran Bersama"
    if "INSTRUKSI MENTERI DALAM NEGERI" in upper_text or upper_name.startswith(
        "INMENDAGRI"
    ):
        return "Instruksi Menteri Dalam Negeri"
    if "PERATURAN" in upper_raw:
        return "Peraturan Menteri"
    if "KEPUTUSAN" in upper_raw:
        return "Keputusan Menteri"
    if "SURAT EDARAN" in upper_raw:
        return "Surat Edaran"
    if "KEPUTUSAN MENTERI KEUANGAN" in upper_text:
        return "Keputusan Menteri Keuangan"
    if "PERATURAN MENTERI" in upper_text:
        return "Peraturan Menteri"
    if "KEPUTUSAN MENTERI" in upper_text:
        return "Keputusan Menteri"
    if "SURAT EDARAN" in upper_text:
        return "Surat Edaran"
    return raw.strip() if raw else "Lainnya"


def list_children(service, parent_id: str):
    query = f"'{parent_id}' in parents and trashed=false"
    token = None
    while True:
        response = (
            service.files()
            .list(
                q=query,
                pageSize=1000,
                fields=(
                    "nextPageToken, files(id,name,mimeType,size,modifiedTime,"
                    "webViewLink,shortcutDetails)"
                ),
                pageToken=token,
                supportsAllDrives=True,
            )
            .execute()
        )
        yield from response.get("files", [])
        token = response.get("nextPageToken")
        if not token:
            break


def find_child(service, parent_id: str, name: str):
    for item in list_children(service, parent_id):
        if item.get("name") == name:
            return item
    return None


def walk_files(service, folder_id: str, path: str):
    for item in list_children(service, folder_id):
        item_path = f"{path}/{item['name']}" if path else item["name"]
        if item.get("mimeType") == "application/vnd.google-apps.folder":
            yield from walk_files(service, item["id"], item_path)
        else:
            yield item, item_path


def resolve_file(service, item: dict) -> dict | None:
    if item.get("mimeType") == "application/vnd.google-apps.shortcut":
        target_id = (item.get("shortcutDetails") or {}).get("targetId")
        if not target_id:
            return None
        target = (
            service.files()
            .get(
                fileId=target_id,
                fields="id,name,mimeType,size,modifiedTime,webViewLink",
                supportsAllDrives=True,
            )
            .execute()
        )
        return {
            "id": item["id"],
            "name": item["name"],
            "path": item.get("path"),
            "shortcut": True,
            "target_id": target_id,
            "target": target,
        }
    return {
        "id": item["id"],
        "name": item["name"],
        "path": item.get("path"),
        "shortcut": False,
        "target_id": item["id"],
        "target": {
            "id": item["id"],
            "name": item["name"],
            "mimeType": item.get("mimeType"),
            "size": item.get("size"),
            "modifiedTime": item.get("modifiedTime"),
            "webViewLink": item.get("webViewLink"),
        },
    }


def collect_folder_files(service, folder_id: str):
    collected = []
    for item, path in walk_files(service, folder_id, ""):
        item["path"] = path
        resolved = resolve_file(service, item)
        if not resolved:
            continue
        if (resolved["target"].get("mimeType") or "") != "application/pdf":
            continue
        resolved["path"] = path
        collected.append(resolved)
    return collected


def cell_text(cell: dict) -> str:
    parts = []

    def visit(node):
        if isinstance(node, dict):
            if "paragraph" in node:
                for element in node["paragraph"].get("elements", []):
                    run = element.get("textRun")
                    if run:
                        parts.append(run.get("content", ""))
            for value in node.values():
                if isinstance(value, (dict, list)):
                    visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)

    visit(cell.get("content", []))
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def load_index_document(docs_service) -> dict[str, dict]:
    document = docs_service.documents().get(documentId=INDEX_DOC_ID).execute()
    rows = []
    for element in document.get("body", {}).get("content", []):
        table = element.get("table")
        if not table:
            continue
        for row in table.get("tableRows", []):
            cells = [cell_text(cell) for cell in row.get("tableCells", [])]
            if any(cells):
                rows.append(cells)
    if not rows:
        return {}

    header = [cell.strip().lower() for cell in rows[0]]
    columns = {
        "name": next((i for i, c in enumerate(header) if "nama file" in c), None),
        "type": next((i for i, c in enumerate(header) if "jenis" in c), None),
        "number": next((i for i, c in enumerate(header) if "nomor" in c), None),
        "title": next((i for i, c in enumerate(header) if "judul" in c), None),
        "summary": next((i for i, c in enumerate(header) if "intisari" in c), None),
    }
    if columns["name"] is None:
        return {}

    index = {}
    for cells in rows[1:]:
        if len(cells) <= columns["name"]:
            continue
        name = cells[columns["name"]]
        if not name:
            continue
        index[normalize_name(name)] = {
            "name": name,
            "doc_type": (
                cells[columns["type"]]
                if columns["type"] is not None and len(cells) > columns["type"]
                else ""
            ),
            "number": (
                cells[columns["number"]]
                if columns["number"] is not None and len(cells) > columns["number"]
                else ""
            ),
            "title": (
                cells[columns["title"]]
                if columns["title"] is not None and len(cells) > columns["title"]
                else ""
            ),
            "summary": (
                cells[columns["summary"]]
                if columns["summary"] is not None and len(cells) > columns["summary"]
                else ""
            ),
        }
    return index


def load_overrides(year: int) -> dict[str, dict]:
    path = CACHE_DIR / f"overrides_{year}.json"
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    return {normalize_name(k): v for k, v in payload.get("entries", {}).items()}


def load_cache() -> dict:
    if CACHE_FILE.exists():
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    return {"schema_version": 1, "entries": {}}


def save_cache(cache: dict) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(
        json.dumps(cache, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def ensure_pdf(service, target_id: str, path: Path, refresh: bool = False) -> None:
    if path.exists() and path.stat().st_size > 0 and not refresh:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    data = service.files().get_media(fileId=target_id).execute()
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(data)
    temporary.replace(path)


def extract_first_pages(path: Path, pages: int = 2) -> str:
    document = fitz.open(path)
    try:
        return "\n".join(
            document[index].get_text()
            for index in range(min(pages, document.page_count))
        )
    finally:
        document.close()


def parse_pdf_text(text: str) -> tuple[str, str]:
    lines = [
        re.sub(r"[ \t]+", " ", line).strip()
        for line in (text or "").replace("\r", "\n").split("\n")
    ]
    lines = [line for line in lines if line]
    head = lines[:100]

    numbers = []
    for line in head[:40]:
        if re.match(r"^(MENIMBANG|MENGINGAT|DENGAN RAHMAT)", line, flags=re.IGNORECASE):
            break
        if "NOMOR" not in line.upper():
            continue
        before_title = re.split(r"\bTENTANG\b", line, flags=re.IGNORECASE)[0]
        segment = re.sub(
            r"^.*?\bNOMOR\b", "", before_title, flags=re.IGNORECASE
        ).strip()
        if segment:
            numbers.append(segment)
        if re.search(r"\bTENTANG\b", line, flags=re.IGNORECASE):
            break
    number = normalize_number(", ".join(numbers))

    title = ""
    for position, line in enumerate(head):
        match = re.match(r"^TENTANG\b(.*)$", line, flags=re.IGNORECASE)
        if not match:
            continue
        parts = [match.group(1).strip()] if match.group(1).strip() else []
        for following in head[position + 1 :]:
            upper = following.upper()
            if re.match(
                r"^(DENGAN RAHMAT|MENTERI\b|MENIMBANG|MENGINGAT|MEMUTUSKAN|"
                r"MENETAPKAN|KEPUTUSAN\b|SALINAN\b|NOMOR\b|REPUBLIK INDONESIA)",
                upper,
            ):
                break
            parts.append(following)
        title = normalize_title(" ".join(parts))
        break

    return number, title


def choose_entry(entries: dict, candidate: dict, index: dict) -> None:
    target = candidate["target"]
    key = candidate["target_id"]
    score = (
        1 if not candidate["shortcut"] else 0,
        1 if normalize_name(candidate["name"]) in index else 0,
        -len(candidate["path"]),
    )
    current = entries.get(key)
    if current is None or score > current["score"]:
        entries[key] = {
            "score": score,
            "entry": {
                "file_id": candidate["id"],
                "target_id": key,
                "name": candidate["name"],
                "target_name": target.get("name") or candidate["name"],
                "folder_path": candidate["path"],
                "is_shortcut": candidate["shortcut"],
                "size": target.get("size"),
                "modified_time": target.get("modifiedTime"),
                "url": target.get("webViewLink")
                or f"https://drive.google.com/file/d/{key}/view",
            },
        }


def is_non_regulatory(filename: str, text: str) -> bool:
    upper_name = (filename or "").upper()
    upper_text = (text or "").upper()
    return "TOR" in upper_name and "KERANGKA ACUAN KERJA" in upper_text


def build_documents(service, year: int, cache: dict, index: dict):
    documents = []
    duplicates = 0
    for category in CATEGORIES:
        category_folder = find_child(service, ROOT_FOLDER_ID, category)
        if not category_folder:
            continue
        year_folder = find_child(service, category_folder["id"], str(year))
        if not year_folder:
            continue
        log(f"[crawl] {category}/{year}")
        candidates = collect_folder_files(service, year_folder["id"])
        entries = {}
        for candidate in candidates:
            choose_entry(entries, candidate, index)
        duplicates += max(0, len(candidates) - len(entries))
        for item in entries.values():
            entry = item["entry"]
            entry["category"] = category
            documents.append(entry)
            cache_entry = cache["entries"].get(entry["target_id"], {})
            fingerprint = f"{entry['modified_time']}|{entry['size']}"
            text = ""
            if cache_entry.get("fingerprint") == fingerprint:
                text = cache_entry.get("text", "")
            else:
                pdf_path = PDF_DIR / f"{entry['target_id']}.pdf"
                try:
                    ensure_pdf(service, entry["target_id"], pdf_path, refresh=True)
                    text = extract_first_pages(pdf_path)
                except Exception as error:  # noqa: BLE001
                    log(f"[warn] gagal membaca {entry['name']}: {error}")
                cache["entries"][entry["target_id"]] = {
                    "fingerprint": fingerprint,
                    "text": text,
                }
            entry["text"] = text
    return documents, duplicates


def merge_metadata(document: dict, index: dict, overrides: dict, year: int) -> dict:
    name_key = normalize_name(document["name"])
    target_key = normalize_name(document["target_name"])
    parsed_number, parsed_title = parse_pdf_text(document.get("text", ""))
    parsed_type = normalize_type("", document.get("text", ""), document["name"])

    index_row = index.get(name_key) or index.get(target_key) or {}
    override = overrides.get(name_key) or overrides.get(target_key) or {}
    exclusion_reason = ""

    if is_non_regulatory(document["name"], document.get("text", "")):
        source = "exclusion"
        final = {
            "doc_type": "Non-regulasi",
            "number": "",
            "title": "KERANGKA ACUAN KERJA (TOR)",
            "summary": "Dokumen non-regulasi (TOR), tidak dimasukkan ke indeks.",
            "authenticator": "",
        }
        exclusion_reason = final["summary"]
    elif override:
        source = "exclusion" if override.get("exclude") is True else "override"
        final = {
            "doc_type": override.get("doc_type", parsed_type),
            "number": normalize_number(override.get("number", parsed_number)),
            "title": normalize_title(override.get("title", parsed_title)),
            "summary": override.get("summary", ""),
            "authenticator": override.get("authenticator", "") or index_row.get("authenticator", ""),
        }
        exclusion_reason = override.get("exclusion_reason", "")
    elif index_row.get("number") and index_row.get("title"):
        source = "index"
        final = {
            "doc_type": normalize_type(
                index_row.get("doc_type", ""),
                document.get("text", ""),
                document["name"],
            ),
            "number": normalize_number(index_row.get("number", "")),
            "title": normalize_title(index_row.get("title", "")),
            "summary": index_row.get("summary", ""),
            "authenticator": index_row.get("authenticator", ""),
        }
    else:
        source = "parser"
        final = {
            "doc_type": parsed_type,
            "number": parsed_number,
            "title": parsed_title,
            "summary": "",
            "authenticator": "",
        }

    reasons = []
    if source == "exclusion" or final["doc_type"] == "Non-regulasi":
        status = "excluded"
    else:
        if not final["number"]:
            reasons.append("nomor tidak terdeteksi")
        if not final["title"] or len(final["title"]) < 10:
            reasons.append("judul tidak valid")
        years = set(re.findall(r"\b(20\d{2})\b", f"{final['number']} {final['title']}"))
        if years and str(year) not in years:
            reasons.append("tahun tidak konsisten")
        if normalize_name(final["title"]) == normalize_name(document["name"]):
            reasons.append("judul sama dengan nama berkas")
        status = "verified" if not reasons else "needs_review"

    return {
        **document,
        **final,
        "source": source,
        "status": status,
        "reasons": reasons,
        "exclusion_reason": exclusion_reason,
    }


def sort_key(document: dict):
    match = re.match(r"^(\d+(?:\.\d+)*)", document["number"])
    natural = (
        tuple(int(part) for part in match.group(1).split(".")) if match else (9999,)
    )
    return (
        TYPE_RANK.get(document["doc_type"], 5),
        natural,
        document["number"],
        document["title"],
    )


def dedupe_key(document: dict) -> str:
    if document.get("number") and document.get("title"):
        return (
            f"{normalize_name(document['number'])}|"
            f"{normalize_name(document['title'])}"
        )
    return normalize_name(document.get("target_name") or document["name"])


def dedupe_rank(document: dict):
    source_rank = {"override": 3, "index": 2, "parser": 1, "exclusion": 0}
    status_rank = {"verified": 2, "needs_review": 1, "excluded": 0}
    return (
        status_rank.get(document["status"], 0),
        source_rank.get(document["source"], 0),
        1 if not document.get("is_shortcut") else 0,
        -len(document.get("folder_path", "")),
    )


def dedupe_documents(documents: list[dict]) -> list[dict]:
    best = {}
    for document in documents:
        key = dedupe_key(document)
        if key not in best or dedupe_rank(document) > dedupe_rank(best[key]):
            best[key] = document
    return list(best.values())


def markdown_escape(value: str) -> str:
    return (value or "").replace("|", r"\|").replace("\n", " ").strip()


def index_group(document: dict) -> str | None:
    if document.get("status") != "verified":
        return None

    doc_type = document.get("doc_type", "").strip()
    if doc_type.casefold().startswith("peraturan "):
        return "Hirarki Peraturan Perundang-undangan"
    if doc_type.casefold() in {
        "keputusan menteri",
        "keputusan menteri dalam negeri",
        "keputusan menteri keuangan",
        "instruksi menteri dalam negeri",
        "surat edaran",
        "surat edaran bersama",
    }:
        return "Produk Kebijakan"
    return None


def render_document_table(documents: list[dict]) -> list[str]:
    lines = [
        "| No. | Nama Berkas | Jenis | Nomor | Judul Peraturan | Intisari/Pokok Substansi | Autentikasi (Jabatan; Nama Pejabat) | Tautan Google Drive |",
        "|-----|-------------|-------|-------|----------------|--------------------------|----------------------------------------|---------------------|",
    ]
    for position, document in enumerate(documents, start=1):
        lines.append(
            "| {no} | {name} | {doc_type} | {number} | {title} | {summary} | {authenticator} | [Buka berkas]({url}) |".format(
                no=position,
                name=markdown_escape(document["name"] or "-"),
                doc_type=markdown_escape(document.get("doc_type") or "-"),
                number=markdown_escape(document.get("number") or "-"),
                title=markdown_escape(document["title"] or "-"),
                summary=markdown_escape(document.get("summary") or "Belum tersedia"),
                authenticator=markdown_escape(document.get("authenticator") or "-"),
                url=document["url"],
            )
        )
    return lines


def render_block(documents, year: int, excluded, duplicates: int) -> str:
    included = [document for document in documents if document["status"] != "excluded"]
    included.sort(key=sort_key)
    group_names = (
        "Hirarki Peraturan Perundang-undangan",
        "Produk Kebijakan",
    )
    groups = {name: [] for name in group_names}
    unclassified = []
    for document in included:
        group = index_group(document)
        if group is None:
            unclassified.append(document)
        else:
            groups[group].append(document)

    lines = [
        BEGIN_MARKER,
        "",
        INDEX_HEADING,
        "",
        "> Dibuat otomatis oleh `build_index_readme.py`. Jangan edit manual; "
        "jalankan ulang generator setelah ada dokumen baru.",
        f"> Tahun {year}: {len(included)} dokumen "
        f"({duplicates} duplikat konten digabung).",
    ]

    for group_name in group_names:
        group_documents = groups[group_name]
        lines.extend(["", f"### {group_name}", ""])
        if group_documents:
            lines.extend(render_document_table(group_documents))
        else:
            lines.append("Belum ada dokumen terverifikasi.")

    if unclassified:
        lines.extend(
            [
                "",
                "### Belum Terklasifikasi (Perlu Verifikasi)",
                "",
                *render_document_table(unclassified),
                "",
                "**Alasan verifikasi:**",
                "",
            ]
        )
        for document in unclassified:
            reasons = list(document.get("reasons", []))
            if document.get("status") != "verified" and not reasons:
                reasons.append("metadata belum terverifikasi")
            if index_group({**document, "status": "verified"}) is None:
                reasons.append("jenis dokumen belum dikenali")
            lines.append(f"- `{document['name']}` — {'; '.join(reasons)}")

    if excluded:
        lines.extend(["", "**Dikecualikan dari indeks:**", ""])
        for document in excluded:
            reason = document.get("exclusion_reason") or document["folder_path"]
            lines.append(f"- `{document['name']}` — {markdown_escape(reason)}")

    lines.extend(["", END_MARKER])
    return "\n".join(lines)


def update_readme(block: str) -> None:
    readme = README_FILE.read_text(encoding="utf-8")
    begin_count = len(
        re.findall(r"^" + re.escape(BEGIN_MARKER) + r"\s*$", readme, re.MULTILINE)
    )
    end_count = len(
        re.findall(r"^" + re.escape(END_MARKER) + r"\s*$", readme, re.MULTILINE)
    )
    if (begin_count, end_count) not in ((0, 0), (1, 1)):
        raise ValueError(
            "Marker indeks tidak konsisten: "
            f"{begin_count} BEGIN, {end_count} END. "
            "Pastikan marker hanya muncul satu pasang di awal baris."
        )
    pattern = re.compile(
        r"^" + re.escape(BEGIN_MARKER) + r"\s*$.*?^" + re.escape(END_MARKER) + r"\s*$",
        re.DOTALL | re.MULTILINE,
    )
    if pattern.search(readme):
        updated = pattern.sub(lambda _: block, readme)
    elif TREE_HEADING in readme:
        updated = readme.replace(TREE_HEADING, f"{block}\n\n{TREE_HEADING}", 1)
    else:
        updated = f"{readme.rstrip()}\n\n{block}\n"
    README_FILE.write_text(updated, encoding="utf-8")


def write_report(documents, year: int, duplicates: int, dry_run: bool) -> Path:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORT_DIR / f"gdrive-index-validation-{year}.md"
    included = [document for document in documents if document["status"] != "excluded"]
    excluded = [document for document in documents if document["status"] == "excluded"]
    review = [document for document in included if document["status"] == "needs_review"]

    lines = [
        f"# Laporan Validasi Indeks Peraturan {year}",
        "",
        f"- Dibuat: {dt.datetime.now().isoformat(timespec='seconds')}",
        f"- Folder Drive: `{ROOT_FOLDER_ID}`",
        f"- Dokumen indeks: `{INDEX_DOC_ID}`",
        f"- Mode: {'dry-run' if dry_run else 'tulis README'}",
        f"- Dokumen unik: {len(included)}",
        f"- Duplikat konten digabung: {duplicates}",
        f"- Dikecualikan: {len(excluded)}",
        f"- Perlu verifikasi: {len(review)}",
        "",
        "## Dokumen",
        "",
        "| No | Jenis | Nomor | Judul | Status | Sumber | Berkas |",
        "|----|-------|-------|-------|--------|--------|--------|",
    ]
    for position, document in enumerate(sorted(included, key=sort_key), start=1):
        lines.append(
            "| {no} | {type} | {number} | {title} | {status} | {source} | `{name}` |".format(
                no=position,
                type=markdown_escape(document["doc_type"]),
                number=markdown_escape(document["number"] or "-"),
                title=markdown_escape(document["title"] or "-"),
                status=document["status"],
                source=document["source"],
                name=document["name"],
            )
        )

    if excluded:
        lines.extend(["", "## Dikecualikan", ""])
        for document in excluded:
            reason = document.get("exclusion_reason") or document["folder_path"]
            lines.append(f"- `{document['name']}` — {markdown_escape(reason)}")

    if review:
        lines.extend(["", "## Perlu Verifikasi Manual", ""])
        for document in review:
            lines.append(f"- `{document['name']}` — {'; '.join(document['reasons'])}")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--credentials", type=Path, default=DEFAULT_CREDENTIALS)
    args = parser.parse_args()

    if not args.credentials.exists():
        log(f"[error] kredensial tidak ditemukan: {args.credentials}")
        return 1

    credentials = Credentials.from_service_account_file(
        str(args.credentials),
        scopes=[
            "https://www.googleapis.com/auth/drive",
            "https://www.googleapis.com/auth/documents",
        ],
    )
    drive = build("drive", "v3", credentials=credentials)
    docs = build("docs", "v1", credentials=credentials)

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache = load_cache()
    overrides = load_overrides(args.year)
    log(f"[index] membaca dokumen indeks {INDEX_DOC_ID}")
    index = load_index_document(docs)
    log(f"[index] {len(index)} baris indeks terbaca")

    documents, target_duplicates = build_documents(drive, args.year, cache, index)
    save_cache(cache)
    merged_all = [
        merge_metadata(document, index, overrides, args.year) for document in documents
    ]
    merged = dedupe_documents(merged_all)
    duplicates = len(merged_all) - len(merged)
    log(
        f"[dedupe] {len(merged_all)} kandidat -> {len(merged)} dokumen "
        f"({duplicates} duplikat konten, {target_duplicates} shortcut/ID ganda)"
    )

    excluded = [document for document in merged if document["status"] == "excluded"]
    included = [document for document in merged if document["status"] != "excluded"]
    review = [document for document in included if document["status"] == "needs_review"]

    block = render_block(merged, args.year, excluded, duplicates)
    report = write_report(merged, args.year, duplicates, args.dry_run)
    log(f"[report] {report}")
    log(
        f"[summary] {len(included)} dokumen, {len(review)} perlu verifikasi, {len(excluded)} dikecualikan"
    )

    if args.dry_run:
        log("[dry-run] README tidak diubah")
        print(block)
        return 0

    update_readme(block)
    log(f"[readme] blok indeks diperbarui di {README_FILE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
