"""Parser & query terstruktur untuk indeks Dokumentasi Produk Hukum (GDrive README + OCR)."""

from __future__ import annotations

import os
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from structured_query_cli import (
    StructuredQueryInput,
    _rerank_rows_if_enabled,
    query_knowledge_readonly,
)

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_README_PATH = (
    _REPO_ROOT / "workspace/Gdrive-sync/dokumentasi-produk-hukum-kebijakan/README.md"
)
_DEFAULT_OCR_DIR = _REPO_ROOT / "storage/datasets/produk_hukum_bangda"
_DEFAULT_GDRIVE_FILES_DIR = _REPO_ROOT / "storage/admin_data/gdrive_index/files"
_DEFAULT_SURAT_MENTERI_DB = _REPO_ROOT / "storage/admin_data/surat_menteri.db"

_DRIVE_URL_RE = re.compile(r"\((https://drive\.google\.com/file/d/([A-Za-z0-9_-]+)[^)]*)\)")
_YEAR_HEADING_RE = re.compile(r"^###\s+Tahun\s+(\d{4})\b", re.IGNORECASE)

_BULAN_ID = {
    "januari": 1,
    "februari": 2,
    "maret": 3,
    "april": 4,
    "mei": 5,
    "juni": 6,
    "juli": 7,
    "agustus": 8,
    "agu": 8,
    "september": 9,
    "sep": 9,
    "oktober": 10,
    "okt": 10,
    "november": 11,
    "nopember": 11,
    "nov": 11,
    "desember": 12,
    "des": 12,
}
_BULAN_PATTERN = "|".join(_BULAN_ID.keys())
_RE_PENETAPAN_OCR = re.compile(
    rf"ditetapkan\s+di\s+[A-Za-z\s]+?\s+pada\s+tanggal\s+(\d{{1,2}})\s+({_BULAN_PATTERN})\s+(\d{{4}})",
    re.IGNORECASE,
)
_RE_JAKARTA_OCR = re.compile(
    rf"Jakarta,\s*(\d{{1,2}})\s+({_BULAN_PATTERN})\s+(\d{{4}})",
    re.IGNORECASE,
)
_RE_PENGUNDANGAN_OCR = re.compile(
    rf"diundangkan\s+di\s+Jakarta\s+pada\s+tanggal\s+(\d{{1,2}})\s+({_BULAN_PATTERN})\s+(\d{{4}})",
    re.IGNORECASE,
)
_RE_TANGGAL_TEKS = re.compile(
    rf"(\d{{1,2}})\s+({_BULAN_PATTERN})\s+(\d{{4}})",
    re.IGNORECASE,
)
_RE_YYMMDD_FILE = re.compile(r"(?:^|[_-])(\d{2})(\d{2})(\d{2})(?:[_.-]|$)")


def _to_iso_date(day_s: str, month_s: str, year_s: str) -> str | None:
    try:
        day = int(day_s)
        month = _BULAN_ID.get(month_s.strip().lower())
        year = int(year_s)
        if month is None or not (1 <= day <= 31) or not (1990 <= year <= 2035):
            return None
        return f"{year:04d}-{month:02d}-{day:02d}"
    except ValueError:
        return None


def compute_triwulan(tanggal_iso: str | None) -> str:
    """Turunkan label triwulan (TW I..TW IV) dari tanggal YYYY-MM-DD."""
    if not tanggal_iso or len(tanggal_iso) < 7:
        return "BELUM_DIKETAHUI"
    try:
        month = int(tanggal_iso[5:7])
    except ValueError:
        return "BELUM_DIKETAHUI"
    if 1 <= month <= 3:
        return "TW I"
    if 4 <= month <= 6:
        return "TW II"
    if 7 <= month <= 9:
        return "TW III"
    if 10 <= month <= 12:
        return "TW IV"
    return "BELUM_DIKETAHUI"


def infer_jenis_produk(nama_berkas: str, judul: str, kategori: str) -> str:
    """Klasifikasikan jenis produk hukum secara deterministik."""
    hay = f"{nama_berkas} {judul}".lower()
    if "permendagri" in hay or "peraturan menteri dalam negeri" in hay:
        return "Permendagri"
    if "kepmendagri" in hay or "keputusan menteri dalam negeri" in hay or "400." in hay:
        return "Kepmendagri"
    if "surat edaran" in hay or re.search(r"(?:^|[\s_])se(?:b)?(?:[\s_.-]|$)", hay):
        return "Surat Edaran"
    if kategori == "surat_menteri" or "surat menteri" in hay or "surat mdn" in hay or "surat ke" in hay:
        return "Surat Menteri"
    return "Lainnya"


def _load_surat_menteri_dates(db_path: Path | None = None) -> dict[str, str]:
    """Baca peta gdrive_id -> tanggal_surat (YYYY-MM-DD) secara read-only dari surat_menteri.db."""
    import sqlite3

    path = db_path or Path(os.getenv("SURAT_MENTERI_DB_PATH") or _DEFAULT_SURAT_MENTERI_DB)
    if not path.is_file():
        return {}
    out: dict[str, str] = {}
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=3.0)
        try:
            rows = conn.execute(
                "SELECT gdrive_id, tanggal_surat FROM surat_menteri_documents "
                "WHERE gdrive_id IS NOT NULL AND tanggal_surat IS NOT NULL"
            ).fetchall()
            for gid, tgl in rows:
                t_str = str(tgl).strip()
                if re.match(r"^\d{4}-\d{2}-\d{2}$", t_str):
                    out[str(gid).strip()] = t_str
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        return {}
    return out


def extract_tanggal_metadata(
    drive_file_id: str,
    nama_berkas: str,
    judul: str,
    intisari: str,
    tahun: str,
    ocr_dir: Path | None = None,
    surat_menteri_dates: dict[str, str] | None = None,
) -> tuple[str | None, str, bool]:
    """Ekstrak tanggal penetapan (YYYY-MM-DD), sumber tanggal, dan status keberadaan file OCR."""
    resolved_ocr_dir = ocr_dir or Path(os.getenv("PRODUK_HUKUM_OCR_DIR") or _DEFAULT_OCR_DIR)
    md_path = resolved_ocr_dir / f"{drive_file_id}.md"
    has_ocr_md = md_path.is_file()

    if has_ocr_md:
        txt = md_path.read_text(encoding="utf-8", errors="replace")
        for label, pattern in (
            ("ocr_penetapan", _RE_PENETAPAN_OCR),
            ("ocr_jakarta", _RE_JAKARTA_OCR),
            ("ocr_pengundangan", _RE_PENGUNDANGAN_OCR),
        ):
            m = pattern.search(txt)
            if m:
                iso = _to_iso_date(m.group(1), m.group(2), m.group(3))
                if iso:
                    return iso, label, True

    if surat_menteri_dates and drive_file_id in surat_menteri_dates:
        return surat_menteri_dates[drive_file_id], "surat_menteri_db", has_ocr_md

    for label, text in (("judul", judul), ("intisari", intisari)):
        m = _RE_TANGGAL_TEKS.search(text)
        if m:
            iso = _to_iso_date(m.group(1), m.group(2), m.group(3))
            if iso:
                return iso, label, has_ocr_md

    m_file = _RE_YYMMDD_FILE.search(nama_berkas)
    if m_file:
        yy, mm, dd = int(m_file.group(1)), int(m_file.group(2)), int(m_file.group(3))
        if tahun.isdigit() and len(tahun) == 4 and yy == int(tahun[2:]) and 1 <= mm <= 12 and 1 <= dd <= 31:
            return f"{tahun}-{mm:02d}-{dd:02d}", "nama_berkas", has_ocr_md

    return None, "belum_tersedia", has_ocr_md


@dataclass(frozen=True)
class ProdukHukumEntry:
    """Satu entri dokumen terindeks pada README dokumentasi produk hukum."""

    drive_file_id: str
    nama_berkas: str
    judul: str
    intisari: str
    kategori: str
    tahun: str
    drive_url: str
    tanggal_penetapan: str | None = None
    tanggal_sumber: str = "belum_tersedia"
    triwulan: str = "BELUM_DIKETAHUI"
    jenis_produk: str = "Lainnya"
    has_ocr_md: bool = False
    status_kelengkapan: str = "perlu_ocr_tanggal"

    def to_dict(self) -> dict[str, Any]:
        return {
            "drive_file_id": self.drive_file_id,
            "nama_berkas": self.nama_berkas,
            "judul": self.judul,
            "intisari": self.intisari,
            "kategori": self.kategori,
            "tahun": self.tahun,
            "drive_url": self.drive_url,
            "tanggal_penetapan": self.tanggal_penetapan,
            "tanggal_sumber": self.tanggal_sumber,
            "triwulan": self.triwulan,
            "jenis_produk": self.jenis_produk,
            "has_ocr_md": self.has_ocr_md,
            "status_kelengkapan": self.status_kelengkapan,
        }


_CACHE_MTIME_NS: int | None = None
_CACHE_PATH: str | None = None
_CACHE_ENTRIES: list[ProdukHukumEntry] = []
_CACHE_BY_ID: dict[str, ProdukHukumEntry] = {}


def _clean_cell(text: str) -> str:
    return text.strip().strip("`").strip()


def load_produk_hukum_index(
    readme_path: str | Path | None = None,
) -> tuple[list[ProdukHukumEntry], dict[str, ProdukHukumEntry]]:
    """Baca & cache entri tabel Markdown dari README dokumentasi produk hukum."""
    global _CACHE_MTIME_NS, _CACHE_PATH, _CACHE_ENTRIES, _CACHE_BY_ID

    path = Path(
        readme_path
        or os.getenv("PRODUK_HUKUM_README_PATH")
        or _DEFAULT_README_PATH
    ).resolve()
    if not path.is_file():
        return [], {}

    stat = path.stat()
    if (
        _CACHE_PATH == str(path)
        and _CACHE_MTIME_NS == stat.st_mtime_ns
        and _CACHE_ENTRIES
    ):
        return _CACHE_ENTRIES, _CACHE_BY_ID

    entries: list[ProdukHukumEntry] = []
    by_id: dict[str, ProdukHukumEntry] = {}
    surat_menteri_dates = _load_surat_menteri_dates()

    current_section = ""
    current_kategori = ""
    current_tahun = "2026"

    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if line.startswith("## "):
            current_section = line[3:].strip().lower()
            if "indeks surat menteri" in current_section:
                current_kategori = "surat_menteri"
            elif "struktur folder" in current_section:
                current_kategori = ""
            continue
        if line.startswith("### "):
            heading = line[4:].strip()
            h_low = heading.lower()
            if "hirarki peraturan" in h_low:
                current_kategori = "hirarki_peraturan"
                current_tahun = "2026"
            elif "produk kebijakan" in h_low:
                current_kategori = "produk_kebijakan"
                current_tahun = "2026"
            else:
                m_year = _YEAR_HEADING_RE.match(line)
                if m_year:
                    current_kategori = "surat_menteri"
                    current_tahun = m_year.group(1)
            continue

        if not current_kategori or not line.startswith("|"):
            continue
        if line.startswith("| No") or line.startswith("| :-") or line.startswith("|---"):
            continue

        match = _DRIVE_URL_RE.search(line)
        if not match:
            continue
        drive_url, drive_id = match.group(1), match.group(2)

        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) >= 5 and current_kategori in {"hirarki_peraturan", "produk_kebijakan"}:
            nama_berkas = _clean_cell(cells[1])
            judul = _clean_cell(cells[2])
            intisari = _clean_cell(cells[3])
        elif len(cells) >= 4:
            nama_berkas = _clean_cell(cells[1])
            judul = nama_berkas.removesuffix(".pdf")
            intisari = _clean_cell(cells[2])
        else:
            continue

        tanggal_iso, tanggal_sumber, has_ocr_md = extract_tanggal_metadata(
            drive_id,
            nama_berkas,
            judul,
            intisari,
            current_tahun,
            surat_menteri_dates=surat_menteri_dates,
        )
        triwulan = compute_triwulan(tanggal_iso)
        jenis_produk = infer_jenis_produk(nama_berkas, judul, current_kategori)
        if tanggal_iso and has_ocr_md:
            status_kelengkapan = "lengkap"
        elif tanggal_iso:
            status_kelengkapan = "parsial_tanpa_ocr"
        else:
            status_kelengkapan = "perlu_ocr_tanggal"

        entry = ProdukHukumEntry(
            drive_file_id=drive_id,
            nama_berkas=nama_berkas,
            judul=judul,
            intisari=intisari[:500],
            kategori=current_kategori,
            tahun=current_tahun,
            drive_url=drive_url,
            tanggal_penetapan=tanggal_iso,
            tanggal_sumber=tanggal_sumber,
            triwulan=triwulan,
            jenis_produk=jenis_produk,
            has_ocr_md=has_ocr_md,
            status_kelengkapan=status_kelengkapan,
        )
        entries.append(entry)
        by_id.setdefault(drive_id, entry)

    _CACHE_PATH = str(path)
    _CACHE_MTIME_NS = stat.st_mtime_ns
    _CACHE_ENTRIES = entries
    _CACHE_BY_ID = by_id
    return entries, by_id


def enrich_knowledge_rows(
    rows: list[dict[str, Any]],
    readme_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    """Perkaya baris `puu:produk-hukum:ocr` dengan metadata dari README produk hukum."""
    if not rows:
        return rows
    _, by_id = load_produk_hukum_index(readme_path)
    if not by_id:
        return rows

    enriched: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        fp = str(item.get("file_path") or "")
        stem = Path(fp).stem if fp else ""
        meta = by_id.get(stem)
        if meta is not None:
            item["drive_file_id"] = meta.drive_file_id
            item["nama_berkas"] = meta.nama_berkas
            item["judul"] = meta.judul
            item["kategori"] = meta.kategori
            item["tahun"] = meta.tahun
            item["drive_url"] = meta.drive_url
            item["tanggal_penetapan"] = meta.tanggal_penetapan
            item["tanggal_sumber"] = meta.tanggal_sumber
            item["triwulan"] = meta.triwulan
            item["jenis_produk"] = meta.jenis_produk
            item["status_kelengkapan"] = meta.status_kelengkapan
        enriched.append(item)
    return enriched


def _is_subyear_date_range(tanggal_dari: str | None, tanggal_sampai: str | None) -> bool:
    if tanggal_dari and not tanggal_dari.endswith("-01-01"):
        return True
    if tanggal_sampai and not tanggal_sampai.endswith("-12-31"):
        return True
    return False


def _read_ocr_header_and_tail(drive_file_id: str, ocr_dir: Path | None = None) -> dict[str, Any] | None:
    resolved_ocr_dir = ocr_dir or Path(os.getenv("PRODUK_HUKUM_OCR_DIR") or _DEFAULT_OCR_DIR)
    safe_id = Path(drive_file_id).name
    if not safe_id or safe_id != drive_file_id or "/" in safe_id or "\\" in safe_id:
        return None
    md_path = resolved_ocr_dir / f"{safe_id}.md"
    if not md_path.is_file():
        return None
    txt = md_path.read_text(encoding="utf-8", errors="replace")
    return {
        "drive_file_id": safe_id,
        "ocr_path": str(md_path),
        "char_count": len(txt),
        "header_snippet": txt[:1200],
        "signature_tail_snippet": txt[-2000:] if len(txt) > 1200 else txt,
    }


def query_produk_hukum(
    req: StructuredQueryInput,
    *,
    readme_path: str | Path | None = None,
    knowledge_db_path: str | None = None,
) -> dict[str, Any]:
    """Query terparameter gabungan: Katalog README GDrive + Teks OCR `puu:produk-hukum:ocr`."""
    entries, by_id = load_produk_hukum_index(readme_path)

    raw_kw = req.kata_kunci.strip()
    if raw_kw.lower().startswith("id:") and len(raw_kw) > 3:
        target_id = raw_kw[3:].strip()
        meta = by_id.get(target_id)
        excerpt = _read_ocr_header_and_tail(target_id)
        rows_out: list[dict[str, Any]] = []
        if meta is not None or excerpt is not None:
            row_data: dict[str, Any] = meta.to_dict() if meta is not None else {"drive_file_id": target_id}
            row_data["source"] = "ocr_header_tail" if excerpt else "readme_katalog"
            if excerpt:
                row_data.update(excerpt)
            rows_out.append(row_data)
        return {
            "ok": True,
            "domain": "produk_hukum",
            "agregasi": "daftar",
            "read_only": True,
            "total": len(rows_out),
            "total_katalog": len(rows_out),
            "has_more": False,
            "next_offset": None,
            "rows": rows_out,
        }

    subyear_range = _is_subyear_date_range(req.filter.tanggal_dari, req.filter.tanggal_sampai)
    filtered: list[ProdukHukumEntry] = []
    terms = [t.lower() for t in raw_kw.split() if len(t) >= 2]
    status_filter = req.filter.status.strip().lower() if req.filter.status else None

    for e in entries:
        if req.filter.project and e.kategori != req.filter.project:
            continue
        if status_filter and status_filter not in {
            e.kategori.lower(),
            e.status_kelengkapan.lower(),
            e.triwulan.lower(),
            e.jenis_produk.lower(),
        }:
            continue
        if req.filter.tanggal_dari and e.tahun < req.filter.tanggal_dari[:4]:
            continue
        if req.filter.tanggal_sampai and e.tahun > req.filter.tanggal_sampai[:4]:
            continue
        if subyear_range:
            if not e.tanggal_penetapan:
                continue
            if req.filter.tanggal_dari and e.tanggal_penetapan < req.filter.tanggal_dari:
                continue
            if req.filter.tanggal_sampai and e.tanggal_penetapan > req.filter.tanggal_sampai:
                continue
        if terms:
            hay = (
                f"{e.nama_berkas} {e.judul} {e.intisari} {e.kategori} "
                f"{e.tahun} {e.triwulan} {e.jenis_produk} {e.tanggal_penetapan or ''}"
            ).lower()
            if not all(t in hay for t in terms):
                continue
        filtered.append(e)

    if req.agregasi == "hitung_per_kategori":
        counts = Counter(e.kategori for e in filtered)
        rows = [{"kategori": k, "jumlah_dokumen": v} for k, v in counts.most_common(req.limit)]
        return {
            "ok": True,
            "domain": "produk_hukum",
            "agregasi": req.agregasi,
            "read_only": True,
            "total": len(rows),
            "total_katalog": len(filtered),
            "rows": rows,
        }

    if req.agregasi == "ringkasan_periode":
        counts = Counter(e.tahun for e in filtered)
        rows = [
            {"tahun": k, "jumlah_dokumen": v}
            for k, v in sorted(counts.items(), reverse=True)[: req.limit]
        ]
        triwulan_counts = dict(Counter(e.triwulan for e in filtered))
        status_counts = dict(Counter(e.status_kelengkapan for e in filtered))
        jenis_counts = dict(Counter(e.jenis_produk for e in filtered))
        return {
            "ok": True,
            "domain": "produk_hukum",
            "agregasi": req.agregasi,
            "read_only": True,
            "total": len(rows),
            "total_katalog": len(filtered),
            "by_triwulan": triwulan_counts,
            "by_status_kelengkapan": status_counts,
            "by_jenis_produk": jenis_counts,
            "rows": rows,
        }

    # Mode 'daftar' tanpa kata_kunci: kembalikan katalog terdeduplikasi dengan paginasi deterministik
    if not terms:
        page = filtered[req.offset : req.offset + req.limit]
        rows_out = []
        for e in page:
            d = e.to_dict()
            d["source"] = "readme_katalog"
            d["snippet"] = f"{e.judul} — {e.intisari}"[:450]
            rows_out.append(d)
        has_more = (req.offset + len(rows_out)) < len(filtered)
        return {
            "ok": True,
            "domain": "produk_hukum",
            "agregasi": "daftar",
            "read_only": True,
            "reranked": False,
            "offset": req.offset,
            "total": len(rows_out),
            "total_katalog": len(filtered),
            "has_more": has_more,
            "next_offset": (req.offset + len(rows_out)) if has_more else None,
            "rows": rows_out,
        }

    # Mode 'daftar' dengan kata_kunci: gabungkan katalog README + cuplikan OCR dari puu:produk-hukum:ocr
    combined: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for e in filtered[req.offset : req.offset + req.limit * 2]:
        d = e.to_dict()
        d["source"] = "readme_katalog"
        d["snippet"] = f"{e.judul} — {e.intisari}"[:450]
        combined.append(d)
        seen_ids.add(e.drive_file_id)

    ocr_req = StructuredQueryInput(
        domain="knowledge",
        agregasi="daftar",
        kata_kunci=req.kata_kunci,
        filter={"project": "puu:produk-hukum:ocr"},
        limit=min(req.limit * 2, 20),
    )
    ocr_res = query_knowledge_readonly(ocr_req, db_path=knowledge_db_path)
    ocr_rows = enrich_knowledge_rows(ocr_res.get("rows") or [], readme_path=readme_path)
    for r in ocr_rows:
        fid = str(r.get("drive_file_id") or Path(str(r.get("file_path") or "")).stem)
        row_item = dict(r)
        row_item["source"] = "ocr_knowledge_db"
        if fid in seen_ids:
            combined.append(row_item)
        else:
            seen_ids.add(fid)
            combined.append(row_item)

    final_rows, reranked = _rerank_rows_if_enabled(req.kata_kunci, combined, req.limit)
    return {
        "ok": True,
        "domain": "produk_hukum",
        "agregasi": "daftar",
        "read_only": True,
        "reranked": reranked,
        "offset": req.offset,
        "total": len(final_rows),
        "total_katalog": len(filtered),
        "has_more": (req.offset + req.limit) < len(filtered),
        "next_offset": (req.offset + req.limit) if (req.offset + req.limit) < len(filtered) else None,
        "rows": final_rows,
    }
