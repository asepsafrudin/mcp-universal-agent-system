"""
services/ai-orchestrator/ghs_data.py
Akses data GHS (HasanahBot) langsung ke database kanonik `ghs_keuangan.db`.

Menggantikan `storage/admin_data/ghs_info.json` (data mock/usang yang pernah memicu halusinasi)
untuk iuran, pengumuman, dan kontak darurat, serta menyediakan penentuan peran admin
berbasis tabel `users`/`user_roles` (bukan tebakan dari nama profil WhatsApp).

Prinsip:
- Baca-saja (mode=ro) untuk iuran & peran. Satu-satunya penulisan: pengumuman (pengaturan_sistem).
- Minimisasi data (UU PDP): ringkasan iuran tidak memuat nama warga; detail per rumah hanya
  untuk admin dan memakai label blok-nomor.
"""

import datetime
import json
import os
import re
import sqlite3
from typing import Dict, List, Optional, Set

ADMIN_ROLES = {"admin", "pengurus", "bendahara"}
LID_ALIAS = {"247871219699963": "6288294969615"}  # sama dengan alias di satria_gateway.py

BULAN = {
    "januari": 1, "februari": 2, "maret": 3, "april": 4, "mei": 5, "juni": 6,
    "juli": 7, "agustus": 8, "september": 9, "oktober": 10, "november": 11, "desember": 12,
}
NAMA_BULAN = {v: k.capitalize() for k, v in BULAN.items()}


def _db_path() -> str:
    return os.getenv("GHS_DB_PATH", "/home/aseps/MCP/workspace/ghs-keuangan/storage/ghs_keuangan.db")


def _ro() -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{_db_path()}?mode=ro", uri=True, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def _rw() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path(), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 30000;")
    return conn


def clean_phone(raw: Optional[str]) -> str:
    val = str(raw or "").strip()
    val = val.split("@")[0].split(":")[0].replace("+", "").strip()
    return LID_ALIAS.get(val, val)


# ---------------------------------------------------------------- peran (RBAC)

def get_active_roles(user_id: Optional[str]) -> Set[str]:
    """Peran aktif pengirim dari tabel users/user_roles. Set kosong bila tidak terdaftar."""
    phone = clean_phone(user_id)
    if not phone or not phone.isdigit():
        return set()
    try:
        with _ro() as db:
            rows = db.execute(
                """
                SELECT LOWER(r.name) AS name
                FROM users u
                JOIN user_roles ur ON ur.user_id = u.id
                JOIN roles r ON r.id = ur.role_id
                WHERE u.no_hp = ?
                  AND COALESCE(u.status_akun, 'aktif') IN ('aktif', 'active')
                  AND (ur.berlaku_mulai IS NULL OR ur.berlaku_mulai <= datetime('now'))
                  AND (ur.berlaku_sampai IS NULL OR ur.berlaku_sampai > datetime('now'))
                """,
                (phone,),
            ).fetchall()
        return {r["name"] for r in rows}
    except Exception as e:
        print(f"[ghs_data] ⚠️ Gagal membaca peran untuk {phone[-4:]}: {e!r}")
        return set()  # gagal-aman: tanpa peran = bukan admin


def is_ghs_admin(user_id: Optional[str]) -> bool:
    return bool(get_active_roles(user_id) & ADMIN_ROLES)


# ---------------------------------------------------------------- iuran

def parse_periode(month: Optional[str]) -> Optional[str]:
    """'juli_2026' | 'Juli 2026' | '2026-07' | '' -> 'YYYY-MM' (kosong = bulan berjalan). None bila tidak valid."""
    m = (month or "").strip().lower().replace(" ", "_")
    if not m:
        t = datetime.date.today()
        return f"{t.year}-{t.month:02d}"
    mm = re.fullmatch(r"(\d{4})-(\d{1,2})", m)
    if mm and 1 <= int(mm.group(2)) <= 12:
        return f"{mm.group(1)}-{int(mm.group(2)):02d}"
    mm = re.fullmatch(r"([a-z]+)_(\d{4})", m)
    if mm and mm.group(1) in BULAN:
        return f"{mm.group(2)}-{BULAN[mm.group(1)]:02d}"
    return None


def _label_periode(periode: str) -> str:
    y, m = periode.split("-")
    return f"{NAMA_BULAN[int(m)]} {y}"


def _rp(x: float) -> str:
    return f"Rp {int(round(x or 0)):,}".replace(",", ".")


def dues_summary(month: Optional[str] = "") -> str:
    """Ringkasan agregat iuran satu periode (tanpa nama warga)."""
    periode = parse_periode(month)
    if not periode:
        return f"⚠️ Periode '{month}' tidak valid. Gunakan contoh: juli_2026 atau 2026-07."
    try:
        with _ro() as db:
            rows = db.execute(
                """
                SELECT status, COUNT(*) AS n,
                       SUM(nominal_kewajiban) AS wajib, SUM(nominal_bayar) AS bayar
                FROM iuran_bulanan WHERE periode_kode = ? GROUP BY status
                """,
                (periode,),
            ).fetchall()
            if not rows:
                return f"ℹ️ Belum ada data tagihan iuran untuk periode {_label_periode(periode)} di database GHS."
            per_blok = db.execute(
                """
                SELECT ru.blok_huruf AS blok, COUNT(*) AS n
                FROM iuran_bulanan i JOIN rumah_unit ru ON ru.id = i.rumah_unit_id
                WHERE i.periode_kode = ? AND i.status IN ('Belum Bayar', 'Kurang')
                GROUP BY ru.blok_huruf ORDER BY ru.blok_huruf
                """,
                (periode,),
            ).fetchall()
    except Exception as e:
        return f"❌ Gagal membaca data iuran dari database GHS: {e}"

    lines = [f"💵 *Ringkasan Iuran GHS — {_label_periode(periode)}* (sumber: database resmi GHS)", ""]
    kurang_total = 0.0
    for r in rows:
        lines.append(f"• {r['status']}: {r['n']} rumah")
        if r["status"] in ("Belum Bayar", "Kurang"):
            kurang_total += (r["wajib"] or 0) - (r["bayar"] or 0)
    lines.append("")
    lines.append(f"Sisa kewajiban periode ini: *{_rp(kurang_total)}*")
    if per_blok:
        lines.append("Rumah belum lunas per blok: " + ", ".join(f"{b['blok']}={b['n']}" for b in per_blok))
    lines.append("\n_Rincian per rumah hanya tersedia bagi Pengurus/Bendahara._")
    return "\n".join(lines)


def _parse_rumah(rumah: str):
    m = re.fullmatch(r"\s*([a-eA-E])\s*[-/ ]?\s*(\d{1,3})\s*", rumah or "")
    return (m.group(1).upper(), int(m.group(2))) if m else None


def dues_detail(month: Optional[str] = "", rumah: str = "") -> str:
    """[Admin] Rincian rumah belum lunas (tanpa nama) atau status satu rumah."""
    periode = parse_periode(month)
    if not periode:
        return f"⚠️ Periode '{month}' tidak valid. Gunakan contoh: juli_2026 atau 2026-07."
    try:
        with _ro() as db:
            if rumah:
                p = _parse_rumah(rumah)
                if not p:
                    return f"⚠️ Format rumah '{rumah}' tidak dikenali. Contoh: A-2 atau B12."
                rows = db.execute(
                    """
                    SELECT i.periode_kode, i.status, i.nominal_kewajiban, i.nominal_bayar
                    FROM iuran_bulanan i JOIN rumah_unit ru ON ru.id = i.rumah_unit_id
                    WHERE ru.blok_huruf = ? AND ru.blok_nomor = ? AND i.periode_kode <= ?
                    ORDER BY i.periode_kode DESC LIMIT 12
                    """,
                    (p[0], p[1], periode),
                ).fetchall()
                if not rows:
                    return f"ℹ️ Tidak ada data iuran untuk rumah {p[0]}-{p[1]} hingga {_label_periode(periode)}."
                out = [f"🏠 *Iuran Rumah {p[0]}-{p[1]}* (12 periode terakhir s.d. {_label_periode(periode)}):"]
                for r in rows:
                    sisa = (r["nominal_kewajiban"] or 0) - (r["nominal_bayar"] or 0)
                    extra = f" — kurang {_rp(sisa)}" if r["status"] in ("Belum Bayar", "Kurang") and sisa > 0 else ""
                    out.append(f"• {_label_periode(r['periode_kode'])}: {r['status']}{extra}")
                return "\n".join(out)

            rows = db.execute(
                """
                SELECT ru.blok_huruf AS b, ru.blok_nomor AS n, i.status,
                       i.nominal_kewajiban - i.nominal_bayar AS sisa
                FROM iuran_bulanan i JOIN rumah_unit ru ON ru.id = i.rumah_unit_id
                WHERE i.periode_kode = ? AND i.status IN ('Belum Bayar', 'Kurang')
                ORDER BY ru.blok_huruf, ru.blok_nomor
                """,
                (periode,),
            ).fetchall()
    except Exception as e:
        return f"❌ Gagal membaca data iuran dari database GHS: {e}"
    if not rows:
        return f"✅ Tidak ada rumah yang belum lunas pada {_label_periode(periode)}."
    out = [f"⚠️ *Rumah belum lunas — {_label_periode(periode)}* ({len(rows)} rumah):"]
    for r in rows[:40]:
        out.append(f"• {r['b']}-{r['n']}: {r['status']} (kurang {_rp(r['sisa'])})")
    if len(rows) > 40:
        out.append(f"... dan {len(rows) - 40} rumah lainnya.")
    return "\n".join(out)


# ---------------------------------------------------------------- pengumuman & kontak darurat

_KEY_PENGUMUMAN = "pengumuman_warga"
_KEY_KONTAK = "kontak_darurat_ghs"


def _get_setting(db: sqlite3.Connection, key: str):
    row = db.execute("SELECT value FROM pengaturan_sistem WHERE key = ?", (key,)).fetchone()
    if not row or not row["value"]:
        return None
    try:
        return json.loads(row["value"])
    except Exception:
        return None


def announcements_text() -> str:
    try:
        with _ro() as db:
            anns = _get_setting(db, _KEY_PENGUMUMAN) or []
            kontak = _get_setting(db, _KEY_KONTAK) or {}
    except Exception as e:
        return f"❌ Gagal membaca pengumuman dari database GHS: {e}"
    out = ["📢 *PENGUMUMAN PERUMAHAN GHS:*"]
    if isinstance(anns, list) and anns:
        for i, a in enumerate(anns[:5], 1):
            out.append(f"{i}. *[{a.get('date', '-')}] {a.get('title', 'Tanpa Judul')}*\n   {a.get('content', '')}")
    else:
        out.append("- Belum ada pengumuman resmi yang tercatat.")
    out.append("\n🚨 *KONTAK DARURAT GHS:*")
    if isinstance(kontak, dict) and kontak:
        out.extend(f"- {k}: {v}" for k, v in kontak.items())
    else:
        out.append("- Belum ada kontak darurat resmi yang tercatat. Hubungi Pengurus RT.")
    return "\n".join(out)


def add_announcement(title: str, content: str, author: str = "HasanahBot") -> str:
    title, content = (title or "").strip(), (content or "").strip()
    if not title or not content or len(title) > 120 or len(content) > 1500:
        return "⚠️ Judul (maks 120) dan isi (maks 1500 karakter) pengumuman wajib diisi."
    now = datetime.datetime.now()
    try:
        with _rw() as db:
            anns = _get_setting(db, _KEY_PENGUMUMAN) or []
            if not isinstance(anns, list):
                anns = []
            new = {"date": now.strftime("%Y-%m-%d"), "title": title, "content": content}
            anns.insert(0, new)
            db.execute(
                "INSERT INTO pengaturan_sistem (key, value, updated_at, updated_by) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value, "
                "updated_at = excluded.updated_at, updated_by = excluded.updated_by",
                (_KEY_PENGUMUMAN, json.dumps(anns[:50], ensure_ascii=False),
                 now.strftime("%Y-%m-%d %H:%M:%S"), author[:60]),
            )
            db.commit()
        return (f"✅ Pengumuman GHS tersimpan di database resmi:\n- Tanggal: {new['date']}\n"
                f"- Judul: *{title}*\n- Isi: {content}")
    except Exception as e:
        return f"❌ Gagal menyimpan pengumuman: {e}"
