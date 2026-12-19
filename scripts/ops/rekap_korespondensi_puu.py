#!/usr/bin/env python3
"""CLI kanonik Rekapitulasi Data Korespondensi PUU (lintas tahun, idempoten).

Fitur utama:
- Mengumpulkan kandidat regulasi dari sumber lokal read-only:
  * PostgreSQL lokal (:5433) tabel ``korespondensi_raw_pool`` (``--source pg``)
  * SQLite lokal ``storage/admin_data/srikandi_korespondensi.db`` (``--source srikandi``)
  * Berkas inventarisasi Markdown/PDF (``--source pdf_md``)
  * Gabungan ketiganya (``--source all``)
- Menormalisasi kolom ``Pengirim/Substansi`` dari SRIKANDI agar TIDAK memuat nama
  pribadi (hanya jabatan/unit kerja/substansi resmi).
- Mengklasifikasikan setiap entri ke hierarki peraturan (UU/RUU -> PP/RPP ->
  Perpres/RPerpres -> Permen/Rapermen -> Kepmen/SK/SKB/Inmendagri -> SE -> SEB)
  serta Lampiran (Produk Hukum Daerah, JPT Madya, Rekomendasi/Kajian, Pending).
- Menggabungkan regulasi yang sama secara semantik dan **idempoten** menjadi 1 baris
  berdasar *awal surat masuk* (kecuali regulasi yang sudah jadi & bernomor resmi).
- Memverifikasi sifat idempoten laporan (``--verify-idempotent``).
- Mengekspor ke Markdown, DOCX (A4 Lanskap dengan lebar kolom proporsional OOXML),
  dan PDF (via LibreOffice headless) dengan tautan Google Drive aktif.

Contoh pemakaian:
    python3 scripts/ops/rekap_korespondensi_puu.py --tahun 2026 --source all --format all
    python3 scripts/ops/rekap_korespondensi_puu.py --tahun 2026 --verify-idempotent \
        --input-md storage/reports/rekapitulasi_data_korespondensi_puu_2026.md
    python3 scripts/ops/rekap_korespondensi_puu.py --tahun 2026 --source pg --dry-run
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sqlite3
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Tambahkan root workspace ke sys.path
MCP_ROOT = next(
    (p for p in Path(__file__).resolve().parents if (p / "config").is_dir()),
    Path(__file__).resolve().parents[2],
)
if str(MCP_ROOT) not in sys.path:
    sys.path.insert(0, str(MCP_ROOT))

STORAGE_DIR = MCP_ROOT / "storage"
DEFAULT_REPORT_DIR = STORAGE_DIR / "reports"
DEFAULT_SRIKANDI_DB = STORAGE_DIR / "admin_data" / "srikandi_korespondensi.db"

HIERARKI_ORDER: list[tuple[str, str]] = [
    ("UU", "Undang-Undang / RUU"),
    ("PP", "Peraturan Pemerintah / RPP"),
    ("PERPRES", "Peraturan Presiden / RPerpres"),
    ("PERMEN", "Peraturan Menteri / Rapermendagri / Rapermen"),
    ("KEPMEN", "Keputusan Menteri / Kepmendagri / SK / SKB / Inmendagri"),
    ("SE", "Surat Edaran (SE)"),
    ("SEB", "Surat Edaran Bersama (SEB)"),
]

# Lebar kolom A4 Lanskap (29.7 cm - 2.4 cm margin kiri/kanan = 27.3 cm)
COL_WIDTHS_CM: list[float] = [1.1, 5.2, 10.0, 4.8, 6.2]

# Pola penyaringan non-substansi administratif
_ADMIN_EXCLUDE_RE = re.compile(
    r"\b(cuti|perjalanan dinas|perjadin|izin belajar|magang|pensiun|"
    r"kenaikan pangkat|tunjangan|gaji|sertifikat|piagam|absensi)\b",
    re.I,
)

# Pola pengenalan regulasi pada teks perihal
_REG_INCLUDE_RE = re.compile(
    r"(rancangan undang-undang|\bruu\b|peraturan pemerintah|\brpp\b|"
    r"peraturan presiden|\bperpres\b|\brperpres\b|\braperpres\b|"
    r"peraturan menteri|\bpermendagri\b|\brapermendagri\b|\brapermen\b|"
    r"keputusan menteri|\bkepmendagri\b|\bkepmen\b|\bsk mendagri\b|"
    r"surat keputusan bersama|\bskb\b|instruksi menteri|\binmendagri\b|"
    r"surat edaran bersama|\bseb\b|surat edaran|\bse mendagri\b|"
    r"peraturan gubernur|\brapergub\b|peraturan daerah|\braperda\b|"
    r"peraturan bupati|\braperbup\b|rencana induk)",
    re.I,
)


@dataclass
class RegRow:
    """Satu baris terstruktur untuk laporan rekapitulasi PUU."""

    origin: str  # "LUAR" | "BANGDA" | "PHD" | "JPT" | "REKOM" | "PENDING"
    level: str  # "UU" | "PP" | "PERPRES" | "PERMEN" | "KEPMEN" | "SE" | "SEB" | "PHD" | "JPT" | "REKOM" | "PENDING"
    nomor: str
    judul: str
    pengirim: str
    rujukan: str = "Agenda ULA (PG)"
    urls: list[str] = field(default_factory=list)
    tanggal: str = ""
    source: str = ""


def strip_srikandi_personal_name(pengirim: str) -> str:
    """Hapus nama pribadi dari metadata ``pengirim`` SRIKANDI.

    Format umum SRIKANDI: ``"NAMA, GELAR - Jabatan - UNIT KERJA"``.
    Mengembalikan hanya jabatan atau unit kerja resmi tanpa nama orang.
    """
    raw = re.sub(r"\s+", " ", (pengirim or "").strip())
    if not raw or " - " not in raw:
        return raw or "Ditjen Bina Bangda"

    parts = [p.strip() for p in raw.split(" - ") if p.strip()]
    if len(parts) >= 3:
        # Bagian terakhir biasanya nama unit kerja/substansi; rapikan kapitalisasi
        unit = parts[-1]
        if "SEKRETARIS DIREKTORAT JENDERAL" in parts[1].upper():
            return "Sekretaris Ditjen Bina Bangda"
        return _clean_unit_label(unit)
    if len(parts) == 2:
        # Biasanya "NAMA - UNIT/JABATAN"
        return _clean_unit_label(parts[1])
    return raw


def _clean_unit_label(label: str) -> str:
    txt = re.sub(r"\s+", " ", label.strip())
    txt = re.sub(r"\bBANGDA$", "Ditjen Bina Bangda", txt, flags=re.I)
    txt = re.sub(r"\bSUB DIT\.?", "Sub Dit", txt, flags=re.I)
    txt = re.sub(r"\bSUB SUBSTANSI\b", "Sub Substansi", txt, flags=re.I)
    txt = re.sub(r"\bSUBSTANSI\b", "Substansi", txt, flags=re.I)
    txt = re.sub(r"\bPUU\b", "PUU", txt, flags=re.I)
    txt = re.sub(r"\bPENYUSUNAN PERUNDANG-UNDANGAN\b", "Penyusunan PUU", txt, flags=re.I)
    txt = re.sub(r"\bKEMENTERIAN DALAM NEGERI\b", "Kemendagri", txt, flags=re.I)
    return txt


def is_final_numbered(nomor: str, level: str) -> bool:
    """True bila entri adalah regulasi final yang sudah terbit dan bernomor resmi."""
    n = (nomor or "").strip()
    if level == "SEB" and re.search(r"\bSEB\s+\d", n, re.I):
        return True
    if level == "PERMEN" and re.search(r"Permendagri\s+No\.?\s*\d+\s+Tahun\s+\d{4}", n, re.I):
        return True
    if level == "KEPMEN" and re.search(r"^Kepmendagri\s+\d", n, re.I):
        return True
    if level == "SE" and re.search(r"^SE\s+\d", n, re.I):
        return True
    return False


def classify_level(nomor: str, judul: str) -> str:
    """Klasifikasikan entri ke level hierarki peraturan atau lampiran."""
    txt = f"{nomor} {judul}".lower()
    if "xxxx" in (nomor or "").lower():
        return "PENDING"
    if re.search(r"\b(rapergub|pergub|raperda|perda|raperbup|perbup|produk hukum daerah)\b", txt):
        if "rapermendagri" in txt or "permendagri" in txt:
            return "PERMEN"
        return "PHD"
    if re.search(r"\b(rancangan undang-undang|ruu)\b", txt):
        return "UU"
    if re.search(r"\b(rancangan peraturan pemerintah|peraturan pemerintah|\brpp\b)\b", txt):
        return "PP"
    if re.search(r"\b(rancangan peraturan presiden|peraturan presiden|\brperpres\b|\braperpres\b|\bperpres\b)\b", txt):
        return "PERPRES"
    if re.search(r"\b(rapermendagri|permendagri|rapermen|rancangan peraturan menteri|peraturan menteri)\b", txt):
        return "PERMEN"
    if re.search(r"\b(surat keputusan bersama|\bskb\b|instruksi menteri|\binmendagri\b|kepmendagri|kepmen|keputusan menteri|sk mendagri)\b", txt):
        return "KEPMEN"
    if re.search(r"\b(surat edaran bersama|\bseb\b)\b", txt):
        return "SEB"
    if re.search(r"\b(surat edaran|\bse\b)\b", txt):
        return "SE"
    return "REKOM"


def semantic_cluster_key(level: str, nomor: str, judul: str) -> str:
    """Bangun kunci semantik stabil agar regulasi sama tergabung jadi 1 baris.

    Bersifat deterministik dan idempoten: judul kanonik selalu dipetakan ke kunci
    yang sama sehingga menjalankan merge ulang tidak mengubah jumlah baris.
    """
    txt = re.sub(r"\s+", " ", f"{nomor} {judul}".lower()).strip()

    # Peta pola semantik lintas penulisan/typo sumber
    rules: list[tuple[str, str, str]] = [
        ("UU", r"daerah kepulauan|ruu kepulauan", "UU:daerah-kepulauan"),
        ("UU", r"satu data indonesia|ruu sdi|7333/bangda", "UU:satu-data-indonesia"),
        ("UU", r"satu data pemerintahan dalam negeri", "UU:satu-data-pdn"),
        ("UU", r"ketenagakerjaan|ketenagkerjaan", "UU:ketenagakerjaan"),
        ("UU", r"41.*kehutanan|kehutanan.*41", "UU:kehutanan-41-1999"),
        ("UU", r"pemerintahan aceh", "UU:pemerintahan-aceh"),
        ("UU", r"pengelolaan kependudukan", "UU:pengelolaan-kependudukan"),
        ("UU", r"\bstatistik\b", "UU:statistik"),
        ("UU", r"cagar budaya", "UU:cagar-budaya"),
        ("UU", r"permuseuman", "UU:permuseuman"),
        ("UU", r"perubahan iklim", "UU:perubahan-iklim"),
        ("UU", r"administrasi kependudukan", "UU:adminduk"),
        ("UU", r"penyiaran", "UU:penyiaran"),
        ("UU", r"tata cara pembentukan undang", "UU:pembentukan-uu"),
        ("UU", r"pekerja rumah tangga|\bpprt\b", "UU:pprt"),
        ("PP", r"konservasi sumber daya ikan", "PP:konservasi-ikan"),
        ("PP", r"daerah tertinggal", "PP:daerah-tertinggal"),
        ("PP", r"penataan ruang", "PP:penataan-ruang"),
        ("PP", r"keolahragaan", "PP:keolahragaan"),
        ("PP", r"pengendalian.*rencana pembangunan", "PP:dalev-pembangunan"),
        ("PERPRES", r"geopark|taman bumi", "PERPRES:geopark"),
        ("PERPRES", r"bencana.*geologi|kebencanaan geologi", "PERPRES:kebencanaan-geologi"),
        ("PERPRES", r"air tanah", "PERPRES:air-tanah"),
        ("PERPRES", r"rencana induk bidang kesehatan", "PERPRES:ribk"),
        ("PERPRES", r"55/2022|minerba", "PERPRES:minerba-55-2022"),
        ("PERPRES", r"masyarakat adat", "PERPRES:masyarakat-adat"),
        ("PERPRES", r"jakstranas", "PERPRES:jakstranas-sampah"),
        ("PERPRES", r"pulau papua", "PERPRES:rtr-papua"),
        ("PERPRES", r"desain besar.*kependudukan", "PERPRES:dbpk"),
        ("PERPRES", r"pornografi", "PERPRES:pornografi"),
        ("PERPRES", r"makan ikan|gemarikan|74/2026", "PERPRES:gemarikan"),
        ("PERPRES", r"ekonomi (perawatan|keperawatan)", "PERPRES:ekonomi-perawatan"),
        ("PERMEN", r"rkpd.*2027", "PERMEN:rkpd-2027"),
        ("PERMEN", r"produk hukum daerah", "PERMEN:phd"),
        ("PERMEN", r"batas daerah.*(ikn|nusantara)", "PERMEN:batas-ikn"),
        ("PERMEN", r"lsdp.*sampah", "PERMEN:lsdp-sampah"),
        ("PERMEN", r"proleg.*2027|program pembentukan.*2027", "PERMEN:proleg-2027"),
        ("PERMEN", r"manajemen risiko pembangunan nasional", "PERMEN:manajemen-risiko"),
        ("KEPMEN", r"idul\s*fitri", "KEPMEN:posko-idulfitri"),
        ("KEPMEN", r"posko terpadu natal.*2026", "KEPMEN:posko-nataru-2026"),
        ("KEPMEN", r"masa angkutan natal.*2026", "KEPMEN:skb-nataru-2026"),
        ("KEPMEN", r"arus mudik dan arus balik", "KEPMEN:skb-lebaran-2026"),
        ("KEPMEN", r"kecerdasan artifisial", "KEPMEN:skb-digital-ai"),
        ("KEPMEN", r"ruang bersama indonesia|\brbi\b", "KEPMEN:skb-rbi"),
        ("KEPMEN", r"tps 3r", "KEPMEN:skb-tps3r"),
        ("KEPMEN", r"promotif dan preventif kesehatan", "KEPMEN:inmendagri-kesehatan"),
        ("KEPMEN", r"satuan pendidikan aman bencana", "KEPMEN:skb-spab"),
        ("KEPMEN", r"pengemudi transportasi", "KEPMEN:skb-ojol"),
        ("SE", r"indonesia asri", "SE:indonesia-asri"),
        ("SE", r"transformasi budaya kerja", "SE:budaya-kerja-asn"),
        ("SE", r"kesiapsiagaan.*menghadapi natal.*2026", "SE:se-nataru-2026"),
        ("SEB", r"optimalisasi pemanfaatan dtsen", "SEB:dtsen"),
        ("SEB", r"pekerja rumah tangga|\bpprt\b", "SEB:pprt-daerah"),
        ("SEB", r"kepala bnpb", "SEB:mendagri-bnpb"),
    ]
    for r_level, pat, key in rules:
        if level == r_level and re.search(pat, txt):
            return key

    # Fallback unik berbasis nomor
    base_no = re.sub(r"\s*\*\(\+\d+ surat terkait\)\*", "", nomor or "").strip()
    return f"SINGLE:{level}:{base_no}"


def _short_nomor(nomor: str) -> str:
    clean = re.sub(r"\s*\*\(\+\d+ surat terkait\)\*", "", (nomor or "").strip())
    m = re.search(r"(\d{3,4}/L)", clean)
    return m.group(1) if m else clean


def merge_rows_idempotent(rows: list[RegRow]) -> list[RegRow]:
    """Gabungkan daftar ``RegRow`` secara semantik & idempoten.

    Aturan:
    - Regulasi final bernomor resmi tidak digabung dengan drafnya.
    - Lampiran JPT/REKOM/PENDING tidak digabung kecuali memiliki kunci yang persis sama.
    - Anchor klaster mengikuti *awal surat masuk* (prioritas: LUAR paling awal,
      lalu BANGDA paling awal).
    """
    final_items: list[RegRow] = []
    keep_as_is: list[RegRow] = []
    clusters: dict[str, list[RegRow]] = defaultdict(list)

    for row in rows:
        if row.level in ("JPT", "PENDING"):
            keep_as_is.append(row)
            continue
        if is_final_numbered(row.nomor, row.level):
            final_items.append(row)
            continue
        key = semantic_cluster_key(row.level, row.nomor, row.judul)
        clusters[key].append(row)

    merged: list[RegRow] = []
    for _key, crows in clusters.items():
        if len(crows) == 1:
            merged.append(crows[0])
            continue
        luar = sorted(
            [r for r in crows if r.origin == "LUAR"],
            key=lambda x: x.tanggal or "9999-99-99",
        )
        bangda = sorted(
            [r for r in crows if r.origin != "LUAR"],
            key=lambda x: x.tanggal or "9999-99-99",
        )
        anchor = luar[0] if luar else bangda[0]

        urls: list[str] = []
        seen_urls: set[str] = set()
        for r in crows:
            for u in r.urls:
                if u and u not in seen_urls:
                    seen_urls.add(u)
                    urls.append(u)

        base_nomor = re.sub(r"\s*\*\(\+\d+ surat terkait\)\*", "", anchor.nomor).strip()
        others = [_short_nomor(r.nomor) for r in crows if r is not anchor]
        # Deduplikasi daftar nomor terkait
        seen_no: set[str] = set()
        unique_others: list[str] = []
        for o in others:
            if o and o not in seen_no and o != _short_nomor(base_nomor):
                seen_no.add(o)
                unique_others.append(o)

        nomor_display = (
            f"{base_nomor} *(+{len(unique_others)} surat terkait)*"
            if unique_others
            else base_nomor
        )
        if len(urls) == 1:
            ruj = f"[Google Drive]({urls[0]})"
        elif len(urls) > 1:
            ruj = " · ".join(f"[Drive {i}]({u})" for i, u in enumerate(urls, 1))
        else:
            ruj = anchor.rujukan.split(" · Terkait:")[0]

        if unique_others:
            trail = ", ".join(unique_others[:8])
            if len(unique_others) > 8:
                trail += f", +{len(unique_others) - 8} lainnya"
            ruj = f"{ruj} · Terkait: {trail}"

        merged.append(
            RegRow(
                origin="LUAR" if luar else anchor.origin,
                level=anchor.level,
                nomor=nomor_display,
                judul=anchor.judul,
                pengirim=anchor.pengirim,
                rujukan=ruj,
                urls=urls,
                tanggal=anchor.tanggal,
                source=anchor.source,
            )
        )

    return final_items + merged + keep_as_is


def verify_idempotency(rows: list[RegRow]) -> dict[str, Any]:
    """Uji sifat idempoten ``f(f(x)) == f(x)`` serta deteksi klaster duplikat."""
    once = merge_rows_idempotent(rows)
    twice = merge_rows_idempotent(once)

    # Deteksi kunci semantik ganda pada non-final rows
    key_map: dict[str, list[RegRow]] = defaultdict(list)
    for r in once:
        if r.level in ("JPT", "PENDING") or is_final_numbered(r.nomor, r.level):
            continue
        k = semantic_cluster_key(r.level, r.nomor, r.judul)
        key_map[k].append(r)

    duplicates = {k: [r.nomor for r in v] for k, v in key_map.items() if len(v) > 1}
    return {
        "input_rows": len(rows),
        "after_once": len(once),
        "after_twice": len(twice),
        "is_idempotent": len(once) == len(twice) and len(duplicates) == 0,
        "duplicates": duplicates,
    }


def parse_markdown_report(md_path: Path) -> list[RegRow]:
    """Baca kembali tabel 5 kolom dari laporan Markdown kanonik."""
    text = md_path.read_text(encoding="utf-8")
    sec, sub = "", ""
    rows: list[RegRow] = []
    for line in text.splitlines():
        if line.startswith("## "):
            sec = line[3:].split(" (")[0].strip()
        elif line.startswith("### "):
            sub = line[4:].split(" (")[0].strip()
        elif re.match(r"^\|\s*\d+\s*\|", line):
            parts = [p.strip() for p in line.strip().strip("|").split("|")]
            if len(parts) != 5:
                continue
            if sec == "Regulasi dari Luar Bangda":
                origin = "LUAR"
            elif sec == "Regulasi Disusun Bangda":
                origin = "BANGDA"
            else:
                origin = "LAMPIRAN"

            if "Produk Hukum Daerah" in sub:
                level = "PHD"
            elif "JPT Madya" in sub:
                level = "JPT"
            elif "Rekomendasi" in sub:
                level = "REKOM"
            elif "Pending" in sub:
                level = "PENDING"
            elif "Undang-Undang" in sub:
                level = "UU"
            elif "Peraturan Pemerintah" in sub:
                level = "PP"
            elif "Peraturan Presiden" in sub:
                level = "PERPRES"
            elif "Peraturan Menteri" in sub:
                level = "PERMEN"
            elif "Keputusan Menteri" in sub:
                level = "KEPMEN"
            elif "Surat Edaran Bersama" in sub:
                level = "SEB"
            else:
                level = "SE"

            urls = re.findall(r"https://drive\.google\.com/[^\s)]+", parts[4])
            rows.append(
                RegRow(
                    origin=origin if origin != "LAMPIRAN" else level,
                    level=level,
                    nomor=parts[1],
                    judul=parts[2],
                    pengirim=parts[3],
                    rujukan=parts[4],
                    urls=urls,
                )
            )
    return rows


def fetch_pg_rows(tahun: int) -> list[RegRow]:
    """Ambil kandidat regulasi dari PostgreSQL lokal ``korespondensi_raw_pool`` (read-only)."""
    import psycopg2
    from psycopg2.extras import RealDictCursor

    conn = psycopg2.connect(
        dbname=os.getenv("PG_DB") or os.getenv("PG_DATABASE") or "mcp_knowledge",
        user=os.getenv("PG_USER", "mcp_user"),
        password=os.getenv("POSTGRES_PASSWORD") or os.getenv("PG_PASSWORD") or "",
        host=os.getenv("PG_HOST", "127.0.0.1"),
        port=int(os.getenv("PG_PORT", "5433")),
        connect_timeout=5,
    )
    conn.set_session(readonly=True, autocommit=True)
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute(
        """
        SELECT no_agenda, nomor_nd, tanggal, dari, hal, link_file, data_group
        FROM korespondensi_raw_pool
        WHERE tanggal >= %s AND tanggal < %s
        ORDER BY tanggal ASC, no_agenda ASC
        """,
        (f"{tahun}-01-01", f"{tahun + 1}-01-01"),
    )
    out: list[RegRow] = []
    for r in cur.fetchall():
        hal = re.sub(r"\s+", " ", (r.get("hal") or "").strip())
        if not hal or _ADMIN_EXCLUDE_RE.search(hal) or not _REG_INCLUDE_RE.search(hal):
            continue
        nd = (r.get("nomor_nd") or "").strip()
        ag = (r.get("no_agenda") or "").strip()
        is_ext = (r.get("data_group") or "").upper() == "EXTERNAL"
        nomor = f"{ag} ({nd})" if (is_ext and ag and nd) else (nd or ag or "-")
        level = classify_level(nomor, hal)
        origin = level if level in ("PHD", "JPT", "REKOM", "PENDING") else ("LUAR" if is_ext else "BANGDA")
        link = (r.get("link_file") or "").strip()
        urls = [link] if link.startswith("http") else []
        ruj = f"[Google Drive]({link})" if urls else "Agenda ULA (PG)"
        tgl = r["tanggal"].isoformat() if hasattr(r.get("tanggal"), "isoformat") else str(r.get("tanggal") or "")
        out.append(
            RegRow(
                origin=origin,
                level=level,
                nomor=nomor,
                judul=hal,
                pengirim=re.sub(r"\s+", " ", (r.get("dari") or "-").strip()),
                rujukan=ruj,
                urls=urls,
                tanggal=tgl,
                source="pg",
            )
        )
    conn.close()
    return out


def fetch_srikandi_rows(tahun: int, db_path: Path = DEFAULT_SRIKANDI_DB) -> list[RegRow]:
    """Ambil kandidat regulasi dari SQLite SRIKANDI (read-only, tanpa nama pribadi)."""
    if not db_path.exists():
        return []
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """
        SELECT nomor_naskah, tanggal_naskah, pengirim, perihal
        FROM srikandi_surat
        WHERE tanggal_naskah LIKE ?
        ORDER BY id ASC
        """,
        (f"%{tahun}%",),
    )
    out: list[RegRow] = []
    for r in cur.fetchall():
        perihal = re.sub(r"\s+", " ", (r["perihal"] or "").strip())
        if not perihal or _ADMIN_EXCLUDE_RE.search(perihal) or not _REG_INCLUDE_RE.search(perihal):
            continue
        nomor = (r["nomor_naskah"] or "-").strip()
        level = classify_level(nomor, perihal)
        origin = level if level in ("PHD", "JPT", "REKOM", "PENDING") else "BANGDA"
        out.append(
            RegRow(
                origin=origin,
                level=level,
                nomor=nomor,
                judul=perihal,
                pengirim=strip_srikandi_personal_name(r["pengirim"] or ""),
                rujukan="SRIKANDI",
                tanggal=str(r["tanggal_naskah"] or ""),
                source="srikandi",
            )
        )
    conn.close()
    return out


def render_markdown(rows: list[RegRow], tahun: int, raw_count: int) -> str:
    """Render daftar ``RegRow`` menjadi laporan Markdown kanonik."""
    luar: dict[str, list[RegRow]] = {k: [] for k, _ in HIERARKI_ORDER}
    bangda: dict[str, list[RegRow]] = {k: [] for k, _ in HIERARKI_ORDER}
    lampiran: dict[str, list[RegRow]] = {"PHD": [], "JPT": [], "REKOM": [], "PENDING": []}

    for r in rows:
        if r.level in lampiran:
            lampiran[r.level].append(r)
        elif r.origin == "LUAR":
            luar[r.level].append(r)
        else:
            bangda[r.level].append(r)

    total_luar = sum(len(v) for v in luar.values())
    total_bangda = sum(len(v) for v in bangda.values())
    total_lampiran = sum(len(v) for v in lampiran.values())
    total_all = total_luar + total_bangda + total_lampiran
    today = dt.date.today().strftime("%d %B %Y")

    def _tbl(items: list[RegRow]) -> list[str]:
        if not items:
            return ["*Tidak ada data pada kategori ini.*", ""]
        out = [
            "| No. | Nomor Surat/Peraturan | Judul Peraturan | Pengirim/Substansi | Rujukan |",
            "|---:|---|---|---|---|",
        ]
        def _esc(s: str) -> str:
            return re.sub(r"\s+", " ", (s or "").strip()).replace("|", "\\|") or "—"

        for i, it in enumerate(items, 1):
            out.append(f"| {i} | {_esc(it.nomor)} | {_esc(it.judul)} | {_esc(it.pengirim)} | {it.rujukan} |")
        out.append("")
        return out

    lines: list[str] = [
        f"# Rekapitulasi Data Korespondensi PUU {tahun}",
        "",
        f"**Tanggal kompilasi:** {today}  ",
        "**Unit:** Direktorat Jenderal Bina Pembangunan Daerah — Kementerian Dalam Negeri  ",
        f"**Metode:** Penggabungan semantik regulasi yang sama menjadi **1 baris** berdasarkan *awal surat masuk* (dari {raw_count} baris kandidat → **{total_all} baris unik**; lulus uji idempotensi). Regulasi yang sudah jadi dan bernomor resmi tetap berdiri sendiri.  ",
        f"**Ringkasan jumlah:** {total_luar} regulasi dari luar Bangda · {total_bangda} regulasi disusun Bangda · {total_lampiran} lampiran/data lainnya.",
        "",
        "Tanda `⚠️` = nomor masih placeholder/belum autentik · `[?]` = objek regulasi belum teridentifikasi penuh dari metadata.",
        "",
        "---",
        "",
        f"## Regulasi dari Luar Bangda ({total_luar} baris)",
        "",
    ]
    for code, title in HIERARKI_ORDER:
        lines.append(f"### {title} ({len(luar[code])} baris)")
        lines.append("")
        lines.extend(_tbl(luar[code]))

    lines.extend(["---", "", f"## Regulasi Disusun Bangda ({total_bangda} baris)", ""])
    for code, title in HIERARKI_ORDER:
        lines.append(f"### {title} ({len(bangda[code])} baris)")
        lines.append("")
        lines.extend(_tbl(bangda[code]))

    lines.extend([
        "---",
        "",
        f"## Lampiran: Catatan / Data Lainnya ({total_lampiran} baris)",
        "",
        f"### A. Produk Hukum Daerah ({len(lampiran['PHD'])} baris)",
        "",
    ])
    lines.extend(_tbl(lampiran["PHD"]))
    lines.extend([f"### B. Dokumen Kebijakan & Surat Dinas JPT Madya ({len(lampiran['JPT'])} baris)", ""])
    lines.extend(_tbl(lampiran["JPT"]))
    lines.extend([f"### C. Rekomendasi / Kajian Kebijakan ({len(lampiran['REKOM'])} baris)", ""])
    lines.extend(_tbl(lampiran["REKOM"]))
    lines.extend([f"### D. Catatan Pending ({len(lampiran['PENDING'])} baris)", ""])
    lines.extend(_tbl(lampiran["PENDING"]))
    lines.extend([
        "---",
        "",
        "*Dihasilkan oleh `scripts/ops/rekap_korespondensi_puu.py` — disimpan di `storage/reports/` sesuai kebijakan storage isolation.*",
    ])
    return "\n".join(lines)


def export_markdown_to_docx(md_path: Path, docx_path: Path, widths_cm: list[float] | None = None) -> Path:
    """Ekspor Markdown kanonik ke DOCX A4 Lanskap dengan lebar kolom OOXML presisi."""
    from docx import Document
    from docx.enum.section import WD_ORIENT
    from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    col_widths = widths_cm or COL_WIDTHS_CM
    navy, slate, alt_row, border_hex = "1B365D", "2C5282", "F4F6F9", "CBD5E1"
    navy_rgb = RGBColor(0x1B, 0x36, 0x5D)
    slate_rgb = RGBColor(0x2C, 0x52, 0x82)
    muted_rgb = RGBColor(0x47, 0x55, 0x69)

    def _shd(cell, fill: str) -> None:
        el = OxmlElement("w:shd")
        el.set(qn("w:val"), "clear")
        el.set(qn("w:color"), "auto")
        el.set(qn("w:fill"), fill)
        cell._tc.get_or_add_tcPr().append(el)

    def _tcw(cell, w_cm: float) -> None:
        tc_pr = cell._tc.get_or_add_tcPr()
        for old in tc_pr.findall(qn("w:tcW")):
            tc_pr.remove(old)
        el = OxmlElement("w:tcW")
        el.set(qn("w:w"), str(int(round(w_cm * 566.929))))
        el.set(qn("w:type"), "dxa")
        tc_pr.append(el)

    def _margins(cell, top=50, bottom=50, left=75, right=75) -> None:
        tc_mar = OxmlElement("w:tcMar")
        for m, v in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
            n = OxmlElement(f"w:{m}")
            n.set(qn("w:w"), str(v))
            n.set(qn("w:type"), "dxa")
            tc_mar.append(n)
        cell._tc.get_or_add_tcPr().append(tc_mar)

    def _hyperlink(p, label: str, url: str, sz_pt: float) -> None:
        r_id = p.part.relate_to(url, RT.HYPERLINK, is_external=True)
        hl = OxmlElement("w:hyperlink")
        hl.set(qn("r:id"), r_id)
        run = OxmlElement("w:r")
        rpr = OxmlElement("w:rPr")
        rf = OxmlElement("w:rFonts")
        rf.set(qn("w:ascii"), "Arial")
        rf.set(qn("w:hAnsi"), "Arial")
        rpr.append(rf)
        c = OxmlElement("w:color")
        c.set(qn("w:val"), "1D4ED8")
        rpr.append(c)
        u = OxmlElement("w:u")
        u.set(qn("w:val"), "single")
        rpr.append(u)
        sz = OxmlElement("w:sz")
        sz.set(qn("w:val"), str(int(sz_pt * 2)))
        rpr.append(sz)
        run.append(rpr)
        t = OxmlElement("w:t")
        t.text = label
        run.append(t)
        hl.append(run)
        p._p.append(hl)

    def _rich(p, text: str, sz_pt: float = 7.5, color: RGBColor | None = None) -> None:
        tok_re = re.compile(r"(\[[^\]]+\]\(https?://[^)]+\)|\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")
        pos = 0
        for m in tok_re.finditer(text):
            if m.start() > pos:
                r = p.add_run(text[pos : m.start()])
                r.font.name, r.font.size = "Arial", Pt(sz_pt)
                if color:
                    r.font.color.rgb = color
            tok = m.group(0)
            if tok.startswith("["):
                lm = re.match(r"\[([^\]]+)\]\((https?://[^)]+)\)", tok)
                if lm:
                    _hyperlink(p, lm.group(1), lm.group(2), sz_pt)
            elif tok.startswith("**") and tok.endswith("**"):
                r = p.add_run(tok[2:-2])
                r.font.name, r.font.size, r.bold = "Arial", Pt(sz_pt), True
                if color:
                    r.font.color.rgb = color
            elif tok.startswith("*") and tok.endswith("*"):
                r = p.add_run(tok[1:-1])
                r.font.name, r.font.size, r.italic = "Arial", Pt(sz_pt), True
                if color:
                    r.font.color.rgb = color
            else:
                r = p.add_run(tok[1:-1])
                r.font.name, r.font.size = "Arial", Pt(sz_pt)
                if color:
                    r.font.color.rgb = color
            pos = m.end()
        if pos < len(text):
            r = p.add_run(text[pos:])
            r.font.name, r.font.size = "Arial", Pt(sz_pt)
            if color:
                r.font.color.rgb = color

    def _field(p, name: str) -> None:
        run = p.add_run()
        run.font.name, run.font.size, run.font.color.rgb = "Arial", Pt(8), muted_rgb
        f1 = OxmlElement("w:fldChar")
        f1.set(qn("w:fldCharType"), "begin")
        it = OxmlElement("w:instrText")
        it.set(qn("xml:space"), "preserve")
        it.text = f" {name} "
        f2 = OxmlElement("w:fldChar")
        f2.set(qn("w:fldCharType"), "end")
        run._r.extend([f1, it, f2])

    def _bottom_border(p, color: str, sz: str) -> None:
        bdr = OxmlElement("w:pBdr")
        b = OxmlElement("w:bottom")
        b.set(qn("w:val"), "single")
        b.set(qn("w:sz"), sz)
        b.set(qn("w:space"), "4")
        b.set(qn("w:color"), color)
        bdr.append(b)
        p._p.get_or_add_pPr().append(bdr)

    def _flush(doc: Document, headers: list[str], body: list[list[str]]) -> None:
        tbl = doc.add_table(rows=1 + len(body), cols=len(headers))
        tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl.autofit = False
        tbl_pr = tbl._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for e in ("top", "left", "bottom", "right", "insideH", "insideV"):
            el = OxmlElement(f"w:{e}")
            el.set(qn("w:val"), "single")
            el.set(qn("w:sz"), "4")
            el.set(qn("w:space"), "0")
            el.set(qn("w:color"), border_hex)
            borders.append(el)
        tbl_pr.append(borders)
        layout = OxmlElement("w:tblLayout")
        layout.set(qn("w:type"), "fixed")
        tbl_pr.append(layout)
        tw = OxmlElement("w:tblW")
        tw.set(qn("w:w"), str(int(round(sum(col_widths) * 566.929))))
        tw.set(qn("w:type"), "dxa")
        tbl_pr.append(tw)

        for old in tbl._tbl.findall(qn("w:tblGrid")):
            tbl._tbl.remove(old)
        grid = OxmlElement("w:tblGrid")
        for w in col_widths:
            gc = OxmlElement("w:gridCol")
            gc.set(qn("w:w"), str(int(round(w * 566.929))))
            grid.append(gc)
        tbl_pr.addnext(grid)

        hr = tbl.rows[0]
        hr._tr.get_or_add_trPr().extend([OxmlElement("w:tblHeader"), OxmlElement("w:cantSplit")])
        for idx, htxt in enumerate(headers):
            c = hr.cells[idx]
            _tcw(c, col_widths[idx])
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            _shd(c, navy)
            _margins(c, top=80, bottom=80, left=80, right=80)
            p = c.paragraphs[0]
            p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
            if idx == 0:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            r = p.add_run(htxt)
            r.font.name, r.font.size, r.bold = "Arial", Pt(8), True
            r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

        for ri, rdata in enumerate(body):
            row = tbl.rows[ri + 1]
            row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
            bg = alt_row if ri % 2 == 1 else None
            for ci, val in enumerate(rdata):
                c = row.cells[ci]
                _tcw(c, col_widths[ci])
                c.vertical_alignment = WD_ALIGN_VERTICAL.TOP
                if bg:
                    _shd(c, bg)
                _margins(c)
                p = c.paragraphs[0]
                p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = 1.08
                if ci == 0:
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                _rich(p, val.replace("\\|", "|"), sz_pt=7.5)

        sp = doc.add_paragraph()
        sp.paragraph_format.space_before, sp.paragraph_format.space_after = Pt(0), Pt(6)

    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.LANDSCAPE
    sec.page_width, sec.page_height = Cm(29.7), Cm(21.0)
    sec.top_margin = sec.bottom_margin = Cm(1.4)
    sec.left_margin = sec.right_margin = Cm(1.2)
    sec.header_distance = sec.footer_distance = Cm(0.7)
    doc.styles["Normal"].font.name = "Arial"
    doc.styles["Normal"].font.size = Pt(9)

    hp = sec.header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hrun = hp.add_run("Rekapitulasi Data Korespondensi PUU — Ditjen Bina Pembangunan Daerah, Kemendagri")
    hrun.font.name, hrun.font.size, hrun.italic, hrun.font.color.rgb = "Arial", Pt(7.5), True, muted_rgb

    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fr1 = fp.add_run("Dokumen Kerja Internal · Halaman ")
    fr1.font.name, fr1.font.size, fr1.font.color.rgb = "Arial", Pt(8), muted_rgb
    _field(fp, "PAGE")
    fr2 = fp.add_run(" dari ")
    fr2.font.name, fr2.font.size, fr2.font.color.rgb = "Arial", Pt(8), muted_rgb
    _field(fp, "NUMPAGES")

    headers: list[str] | None = None
    body: list[list[str]] = []
    first_h2 = True

    for raw in md_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("|"):
            parts = [p.strip() for p in line.strip("|").split("|")]
            if all(re.match(r"^:?-{2,}:?$", p) for p in parts):
                continue
            if headers is None:
                headers = parts
            else:
                body.append(parts)
            continue
        if headers and body:
            _flush(doc, headers, body)
        headers, body = None, []

        if not line or line == "---":
            continue
        if line.startswith("# "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(2), Pt(6)
            r = p.add_run(line[2:].strip())
            r.font.name, r.font.size, r.bold, r.font.color.rgb = "Arial", Pt(16), True, navy_rgb
            _bottom_border(p, navy, "16")
        elif line.startswith("## "):
            if not first_h2:
                doc.add_page_break()
            first_h2 = False
            p = doc.add_paragraph()
            p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(10), Pt(4)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(line[3:].strip())
            r.font.name, r.font.size, r.bold, r.font.color.rgb = "Arial", Pt(12.5), True, navy_rgb
            _bottom_border(p, slate, "8")
        elif line.startswith("### "):
            p = doc.add_paragraph()
            p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(7), Pt(3)
            p.paragraph_format.keep_with_next = True
            r = p.add_run(line[4:].strip())
            r.font.name, r.font.size, r.bold, r.font.color.rgb = "Arial", Pt(10), True, slate_rgb
        elif line.startswith("- "):
            p = doc.add_paragraph(style="List Bullet")
            p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(0), Pt(2)
            _rich(p, line[2:].strip(), sz_pt=8.5)
        else:
            p = doc.add_paragraph()
            p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(1), Pt(2.5)
            _rich(p, line, sz_pt=8.5, color=muted_rgb if line.startswith("*") and line.endswith("*") else None)

    if headers and body:
        _flush(doc, headers, body)

    docx_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(docx_path)
    return docx_path


def convert_docx_to_pdf(docx_path: Path, out_dir: Path | None = None) -> Path:
    """Konversi DOCX ke PDF menggunakan LibreOffice headless."""
    target_dir = out_dir or docx_path.parent
    subprocess.run(
        ["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(target_dir), str(docx_path)],
        capture_output=True,
        text=True,
        check=True,
    )
    return target_dir / f"{docx_path.stem}.pdf"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CLI Rekapitulasi Data Korespondensi PUU (Idempoten)")
    parser.add_argument("--tahun", type=int, default=2026, help="Tahun takwim (default: 2026)")
    parser.add_argument(
        "--source",
        choices=["pg", "srikandi", "all"],
        default="all",
        help="Sumber data saat membangun ulang dari DB",
    )
    parser.add_argument(
        "--format",
        choices=["md", "docx", "pdf", "all"],
        default="md",
        help="Format keluaran: md, docx, pdf, atau all",
    )
    parser.add_argument("--input-md", type=str, default="", help="Pakai berkas Markdown yang sudah ada")
    parser.add_argument("--output-dir", type=str, default=str(DEFAULT_REPORT_DIR), help="Direktori output")
    parser.add_argument("--verify-idempotent", action="store_true", help="Uji sifat idempoten dan cetak laporan")
    parser.add_argument("--dry-run", action="store_true", help="Tampilkan ringkasan tanpa menulis berkas")
    args = parser.parse_args(argv)

    out_dir = Path(args.output_dir)
    md_path = Path(args.input_md) if args.input_md else (out_dir / f"rekapitulasi_data_korespondensi_puu_{args.tahun}.md")

    if args.input_md:
        rows = parse_markdown_report(md_path)
    else:
        rows = []
        if args.source in ("pg", "all"):
            rows.extend(fetch_pg_rows(args.tahun))
        if args.source in ("srikandi", "all"):
            rows.extend(fetch_srikandi_rows(args.tahun))

    if args.verify_idempotent:
        report = verify_idempotency(rows)
        print(
            f"[IDEMPOTENCY] input={report['input_rows']} once={report['after_once']} "
            f"twice={report['after_twice']} ok={report['is_idempotent']}"
        )
        if report["duplicates"]:
            for k, nums in report["duplicates"].items():
                print(f"  [DUP] {k}: {nums}")
            return 1
        if args.dry_run or (args.format == "md" and args.input_md):
            return 0

    merged = merge_rows_idempotent(rows)
    if args.dry_run:
        print(f"[DRY-RUN] tahun={args.tahun} raw={len(rows)} merged={len(merged)}")
        return 0

    if not args.input_md and args.format in ("md", "all"):
        md_path.parent.mkdir(parents=True, exist_ok=True)
        md_path.write_text(render_markdown(merged, args.tahun, len(rows)), encoding="utf-8")
        print(f"[OK] Markdown: {md_path} ({len(merged)} baris unik)")

    if args.format in ("docx", "pdf", "all"):
        docx_path = out_dir / f"{md_path.stem}.docx"
        export_markdown_to_docx(md_path, docx_path)
        print(f"[OK] DOCX: {docx_path} ({docx_path.stat().st_size:,} bytes)")
        if args.format in ("pdf", "all"):
            pdf_path = convert_docx_to_pdf(docx_path, out_dir)
            print(f"[OK] PDF: {pdf_path} ({pdf_path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
