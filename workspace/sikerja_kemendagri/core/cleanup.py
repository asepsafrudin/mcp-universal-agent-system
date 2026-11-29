"""Logika pembersihan rekaman uji SIKERJA (fail-closed).

Seluruh keputusan di sini murni (tanpa browser) sehingga dapat diuji:

- :func:`extract_item_id` — ambil id dari ``onclick="del('123')"``.
- :func:`select_candidates` — pilih target berdasarkan penanda teks atau id eksplisit.
- :func:`build_manifest` — manifest **wajib ditulis sebelum** operasi hapus.
- :func:`apply_results` — rangkum hasil + verifikasi pasca-hapus.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Iterable, Sequence

from core.guard import WIB

_DEL_RE = re.compile(r"del\(\s*['\"]([^'\"]+)['\"]\s*\)")
MARKER_DEFAULT = "[TEST UJI INJEKSI]"


class CleanupError(RuntimeError):
    """Operasi pembersihan tidak aman untuk dijalankan."""


def extract_item_id(onclick: str) -> str | None:
    """Ambil id rekaman dari atribut ``onclick`` portal."""

    match = _DEL_RE.search(onclick or "")
    return match.group(1).strip() if match else None


def select_candidates(
    rows: Sequence[dict],
    marker: str | None = None,
    ids: Iterable[str] = (),
) -> list[dict]:
    """Pilih baris yang akan dihapus (penanda teks ATAU id eksplisit).

    Baris tanpa tombol hapus atau tanpa id yang dapat diurai selalu dilewati.
    """

    wanted = {str(item) for item in ids if str(item).strip()}
    needle = (marker or "").strip().lower()
    chosen: list[dict] = []
    seen: set[str] = set()

    for row in rows:
        if not row.get("ada_tombol", True):
            continue
        item_id = extract_item_id(str(row.get("onclick", "")))
        if not item_id or item_id in seen:
            continue
        teks = str(row.get("teks", ""))
        cocok = item_id in wanted or (needle and needle in teks.lower())
        if not cocok:
            continue
        seen.add(item_id)
        chosen.append(
            {
                "id": item_id,
                "tabel": str(row.get("tabel", "")),
                "teks": " ".join(teks.split())[:400],
                "onclick": str(row.get("onclick", "")),
            }
        )
    return chosen


def build_manifest(
    candidates: Sequence[dict],
    *,
    marker: str | None = None,
    ids: Iterable[str] = (),
    mode: str = "dry-run",
    source: str = "",
) -> dict:
    """Manifest awal — **wajib** ditulis sebelum operasi hapus dijalankan."""

    return {
        "dibuat": datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S WIB"),
        "mode": mode,
        "sumber": source,
        "penanda": marker or "",
        "id_eksplisit": sorted({str(item) for item in ids}),
        "jumlah_kandidat": len(candidates),
        "kandidat": list(candidates),
        "dihapus": [],
        "gagal": [],
        "verifikasi": {"masih_ada": [], "bersih": None},
    }


def assert_safe(candidates: Sequence[dict], mode: str) -> None:
    """Fail-closed: mode ``apply`` tanpa kandidat tidak boleh menghapus apa pun."""

    if mode == "apply" and not candidates:
        raise CleanupError(
            "tidak ada kandidat yang cocok; operasi hapus dibatalkan (fail-closed)"
        )


def apply_results(
    manifest: dict,
    *,
    deleted: Iterable[str],
    failed: Sequence[dict],
    remaining_ids: Iterable[str],
) -> dict:
    """Lengkapi manifest dengan hasil aksi dan verifikasi pasca-hapus."""

    manifest["dihapus"] = sorted({str(item) for item in deleted})
    manifest["gagal"] = list(failed)
    remaining = sorted({str(item) for item in remaining_ids})
    manifest["verifikasi"] = {"masih_ada": remaining, "bersih": not remaining}
    manifest["selesai"] = datetime.now(WIB).strftime("%Y-%m-%d %H:%M:%S WIB")
    return manifest


def render_markdown(manifest: dict) -> str:
    """Ringkasan manusiawi dari manifest pembersihan."""

    lines = [
        "# Manifest Pembersihan Rekaman Uji SIKERJA",
        "",
        f"- **Dibuat:** {manifest.get('dibuat', '-')}",
        f"- **Mode:** {manifest.get('mode', '-')}",
        f"- **Sumber:** `{manifest.get('sumber', '-')}`",
        f"- **Penanda:** {manifest.get('penanda') or '-'}",
        f"- **Kandidat:** {manifest.get('jumlah_kandidat', 0)}",
        f"- **Dihapus:** {len(manifest.get('dihapus', []))}",
        f"- **Gagal:** {len(manifest.get('gagal', []))}",
    ]
    verifikasi = manifest.get("verifikasi") or {}
    if verifikasi.get("bersih") is not None:
        lines.append(f"- **Bersih setelah verifikasi:** {verifikasi.get('bersih')}")

    kandidat = manifest.get("kandidat") or []
    if kandidat:
        lines += ["", "## Kandidat", "", "| ID | Tabel | Teks |", "|---|---|---|"]
        for item in kandidat:
            teks = str(item.get("teks", "")).replace("|", "/")[:120]
            lines.append(f"| {item.get('id', '-')} | {item.get('tabel', '-')} | {teks} |")

    gagal = manifest.get("gagal") or []
    if gagal:
        lines += ["", "## Gagal", ""]
        lines += [f"- {item.get('id', '-')}: {item.get('alasan', '-')}" for item in gagal]

    sisa = verifikasi.get("masih_ada") or []
    if sisa:
        lines += ["", "## Masih Ada Setelah Aksi", ""]
        lines += [f"- `{item}`" for item in sisa]

    return "\n".join(lines) + "\n"
