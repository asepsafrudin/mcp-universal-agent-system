"""Parser & query read-only untuk Master Struktur Organisasi & Tim Kerja Ditjen Bina Bangda."""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from structured_query_cli import StructuredQueryInput, _rerank_rows_if_enabled

_REPO_ROOT = Path(__file__).resolve().parents[3]
_DEFAULT_STRUKTUR_JSON = (
    _REPO_ROOT / "storage/admin_data/struktur_organisasi/master_struktur_bangda_2025.json"
)
_DEFAULT_TIM_KERJA_MD = _REPO_ROOT / "storage/reports/master_tim_kerja_bangda_2026_rekap.md"

_NIP_PATTERN = re.compile(r"\b\d{8}\s*\d{6}\s*\d\s*\d{3}\b|\b\d{18}\b")

_ORG_SYNONYMS: tuple[tuple[str, str], ...] = (
    (r"\bsesditjen\b", "sekretaris direktorat jenderal"),
    (r"\bdirjen\b", "direktur jenderal"),
    (r"\bditjen\b", "direktorat jenderal"),
    (r"\bbina\s+bangda\b", "bina pembangunan daerah"),
    (r"\bbangda\b", "bina pembangunan daerah"),
    (r"\bsubdit\b", "subdirektorat"),
    (r"\bkasubdit\b", "kepala subdirektorat"),
    (r"\bkasubbag\b", "kepala subbagian"),
    (r"\bkabag\b", "kepala bagian"),
    (r"\bsupd\b", "sinkronisasi urusan pemerintahan daerah"),
    (r"\bpeipd\b", "perencanaan evaluasi informasi pembangunan daerah"),
)


def _normalize_org_text(text: str) -> str:
    norm = " ".join((text or "").lower().split())
    for pat, repl in _ORG_SYNONYMS:
        norm = re.sub(pat, repl, norm)
    return norm


def _strip_nip(text: str) -> str:
    return _NIP_PATTERN.sub("[REDACTED]", text or "").strip()


def _clean_md_cell(text: str) -> str:
    cleaned = text.strip().strip("*").strip("`").strip()
    return _strip_nip(cleaned)


@dataclass(frozen=True)
class StrukturTimEntry:
    """Satu entri posisi struktur organisasi atau penugasan tim kerja (tanpa NIP)."""

    sumber: str
    unit_kerja: str
    sub_unit: str
    tim_kerja: str
    peran: str
    nama: str
    jabatan: str
    pangkat_gol: str

    def to_dict(self) -> dict[str, Any]:
        snippet = f"{self.unit_kerja} | {self.tim_kerja} | {self.peran}: {self.nama} ({self.jabatan})"
        return {
            "sumber": self.sumber,
            "unit_kerja": self.unit_kerja,
            "sub_unit": self.sub_unit,
            "tim_kerja": self.tim_kerja,
            "peran": self.peran,
            "nama": self.nama,
            "jabatan": self.jabatan,
            "pangkat_gol": self.pangkat_gol,
            "snippet": snippet[:450],
        }


_CACHE_KEY: tuple[str, int | None, str, int | None] | None = None
_CACHE_ENTRIES: list[StrukturTimEntry] = []


def _parse_struktur_json(path: Path) -> list[StrukturTimEntry]:
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    root = data.get("struktur_organisasi_lengkap") or {}
    entries: list[StrukturTimEntry] = []

    for unit in root.get("unit_kerja") or []:
        unit_name = _strip_nip(str(unit.get("nama_unit") or unit.get("id") or "-"))
        pimpinan = unit.get("pimpinan")
        if isinstance(pimpinan, dict) and pimpinan.get("nama"):
            entries.append(
                StrukturTimEntry(
                    sumber="struktur_2025",
                    unit_kerja=unit_name,
                    sub_unit="Pimpinan Unit",
                    tim_kerja="-",
                    peran="Struktural",
                    nama=_strip_nip(str(pimpinan.get("nama") or "")),
                    jabatan=_strip_nip(str(pimpinan.get("jabatan") or "Pimpinan")),
                    pangkat_gol=_strip_nip(str(pimpinan.get("pangkat") or "-")),
                )
            )

        kjf = unit.get("kelompok_jabatan_fungsional")
        if isinstance(kjf, dict):
            kjf_name = _strip_nip(str(kjf.get("nama") or "Jabatan Fungsional"))
            for ang in kjf.get("anggota") or []:
                if isinstance(ang, dict) and ang.get("nama"):
                    entries.append(
                        StrukturTimEntry(
                            sumber="struktur_2025",
                            unit_kerja=unit_name,
                            sub_unit="Kelompok Jabatan Fungsional",
                            tim_kerja=kjf_name,
                            peran="Fungsional",
                            nama=_strip_nip(str(ang.get("nama") or "")),
                            jabatan=kjf_name,
                            pangkat_gol=_strip_nip(str(ang.get("pangkat") or "-")),
                        )
                    )

        tu = unit.get("tata_usaha")
        if isinstance(tu, dict) and tu.get("nama"):
            entries.append(
                StrukturTimEntry(
                    sumber="struktur_2025",
                    unit_kerja=unit_name,
                    sub_unit="Tata Usaha",
                    tim_kerja="-",
                    peran="Struktural",
                    nama=_strip_nip(str(tu.get("nama") or "")),
                    jabatan=_strip_nip(str(tu.get("jabatan") or "Kepala Subbagian Tata Usaha")),
                    pangkat_gol=_strip_nip(str(tu.get("pangkat") or "-")),
                )
            )

        for sub in unit.get("sub_unit") or []:
            if not isinstance(sub, dict):
                continue
            sub_name = _strip_nip(
                str(sub.get("nama_bagian") or sub.get("nama_subdit") or sub.get("nama") or "-")
            )
            kepala = sub.get("kepala_bagian") or sub.get("kasubdit") or sub.get("pimpinan")
            if isinstance(kepala, dict) and kepala.get("nama"):
                entries.append(
                    StrukturTimEntry(
                        sumber="struktur_2025",
                        unit_kerja=unit_name,
                        sub_unit=sub_name,
                        tim_kerja="-",
                        peran="Struktural",
                        nama=_strip_nip(str(kepala.get("nama") or "")),
                        jabatan=_strip_nip(str(kepala.get("jabatan") or f"Kepala {sub_name}")),
                        pangkat_gol=_strip_nip(str(kepala.get("pangkat") or "-")),
                    )
                )
            for tim in sub.get("tim_kerja") or []:
                if not isinstance(tim, dict):
                    continue
                tim_name = _strip_nip(str(tim.get("nama_tim") or "-"))
                ketua = tim.get("ketua")
                if isinstance(ketua, dict) and ketua.get("nama"):
                    entries.append(
                        StrukturTimEntry(
                            sumber="struktur_2025",
                            unit_kerja=unit_name,
                            sub_unit=sub_name,
                            tim_kerja=tim_name,
                            peran="Ketua Tim",
                            nama=_strip_nip(str(ketua.get("nama") or "")),
                            jabatan=_strip_nip(str(ketua.get("jabatan") or "-")),
                            pangkat_gol=_strip_nip(str(ketua.get("pangkat") or "-")),
                        )
                    )
    return entries


def _parse_tim_kerja_md(path: Path) -> list[StrukturTimEntry]:
    if not path.is_file():
        return []
    entries: list[StrukturTimEntry] = []
    in_detail_table = False

    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if line.startswith("## ") and "rincian daftar lengkap" in line.lower():
            in_detail_table = True
            continue
        if not in_detail_table or not line.startswith("|"):
            continue
        if line.startswith("| No") or line.startswith("| :-") or line.startswith("|---"):
            continue

        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 8:
            continue
        unit_kerja = _clean_md_cell(cells[1])
        tim_kerja = _clean_md_cell(cells[2])
        peran = _clean_md_cell(cells[3])
        nama = _clean_md_cell(cells[4])
        pangkat_gol = _clean_md_cell(cells[5])
        # cells[6] adalah NIP -> sengaja dibuang/tidak pernah disimpan
        jabatan = _clean_md_cell(cells[7]).lstrip(":- ").strip() or "-"

        if not nama or nama == "-" or "lampiran surat tugas" in nama.lower():
            continue
        if tim_kerja.lower().startswith("sumber berkas:"):
            continue

        entries.append(
            StrukturTimEntry(
                sumber="tim_kerja_2026",
                unit_kerja=unit_kerja,
                sub_unit="-",
                tim_kerja=tim_kerja,
                peran=peran,
                nama=nama,
                jabatan=jabatan,
                pangkat_gol=pangkat_gol,
            )
        )
    return entries


def load_struktur_tim_index(
    struktur_json_path: str | Path | None = None,
    tim_kerja_md_path: str | Path | None = None,
) -> list[StrukturTimEntry]:
    """Muat gabungan master struktur organisasi (2025) & tim kerja (2026) tanpa NIP."""
    global _CACHE_KEY, _CACHE_ENTRIES

    s_path = Path(
        struktur_json_path
        or os.getenv("STRUKTUR_BANGDA_JSON_PATH")
        or _DEFAULT_STRUKTUR_JSON
    ).resolve()
    t_path = Path(
        tim_kerja_md_path
        or os.getenv("TIM_KERJA_BANGDA_MD_PATH")
        or _DEFAULT_TIM_KERJA_MD
    ).resolve()

    s_mtime = s_path.stat().st_mtime_ns if s_path.is_file() else None
    t_mtime = t_path.stat().st_mtime_ns if t_path.is_file() else None
    cache_key = (str(s_path), s_mtime, str(t_path), t_mtime)
    if _CACHE_KEY == cache_key and _CACHE_ENTRIES:
        return _CACHE_ENTRIES

    combined = _parse_struktur_json(s_path) + _parse_tim_kerja_md(t_path)
    _CACHE_KEY = cache_key
    _CACHE_ENTRIES = combined
    return combined


def query_struktur_tim(
    req: StructuredQueryInput,
    *,
    struktur_json_path: str | Path | None = None,
    tim_kerja_md_path: str | Path | None = None,
) -> dict[str, Any]:
    """Query terparameter read-only atas struktur organisasi & tim kerja Bangda."""
    entries = load_struktur_tim_index(
        struktur_json_path=struktur_json_path,
        tim_kerja_md_path=tim_kerja_md_path,
    )

    unit_filter = _normalize_org_text(req.filter.project or "")
    role_filter = (req.filter.status or "").strip().lower()
    norm_kw = _normalize_org_text(req.kata_kunci)
    terms = [t for t in norm_kw.split() if len(t) >= 2 and t not in {"dan", "di", "pada", "yang"}]

    filtered: list[StrukturTimEntry] = []
    partial_scored: list[tuple[int, StrukturTimEntry]] = []
    for e in entries:
        if unit_filter:
            u_norm = _normalize_org_text(f"{e.unit_kerja} {e.sub_unit}")
            if unit_filter not in u_norm:
                continue
        if role_filter and role_filter not in e.peran.lower():
            continue
        if terms:
            hay = _normalize_org_text(
                f"{e.unit_kerja} {e.sub_unit} {e.tim_kerja} "
                f"{e.peran} {e.nama} {e.jabatan} {e.pangkat_gol}"
            )
            hits = sum(1 for t in terms if t in hay)
            if hits == len(terms):
                filtered.append(e)
            elif len(terms) >= 3 and hits >= max(2, len(terms) // 2):
                partial_scored.append((hits, e))
        else:
            filtered.append(e)

    if not filtered and partial_scored:
        partial_scored.sort(key=lambda item: item[0], reverse=True)
        filtered = [item[1] for item in partial_scored]

    if req.agregasi == "hitung_per_kategori":
        counts = Counter(e.unit_kerja for e in filtered)
        rows = [{"unit_kerja": k, "jumlah": v} for k, v in counts.most_common(req.limit)]
        return {
            "ok": True,
            "domain": "struktur_tim",
            "agregasi": req.agregasi,
            "read_only": True,
            "nip_redacted": True,
            "total": len(rows),
            "total_entri": len(filtered),
            "rows": rows,
        }

    if req.agregasi == "ringkasan_periode":
        counts = Counter(e.peran for e in filtered)
        rows = [{"peran": k, "jumlah": v} for k, v in counts.most_common(req.limit)]
        return {
            "ok": True,
            "domain": "struktur_tim",
            "agregasi": req.agregasi,
            "read_only": True,
            "nip_redacted": True,
            "total": len(rows),
            "total_entri": len(filtered),
            "rows": rows,
        }

    candidates = [e.to_dict() for e in filtered[: min(req.limit * 3, 60)]]
    final_rows, reranked = _rerank_rows_if_enabled(req.kata_kunci, candidates, req.limit)
    return {
        "ok": True,
        "domain": "struktur_tim",
        "agregasi": "daftar",
        "read_only": True,
        "nip_redacted": True,
        "reranked": reranked,
        "total": len(final_rows),
        "rows": final_rows,
    }
