"""Ekstraksi Tier 0: 29 PDF ber-text-layer + data_kk.csv.

Alur:
1. Registrasi seluruh berkas manifest ke tabel `dokumen`.
2. PDF dengan text layer diparsing per halaman (lihat `ekstraksi.py`).
3. CSV dikelompokkan menjadi rumah tangga (No anggota kembali ke 1).
4. Hasil mentah disimpan ke `storage/admin_data/kependudukan/ekstraksi/`
   sekaligus ke `ekstraksi_raw` untuk jejak audit.

Tidak ada data yang dihapus: halaman yang gagal ditandai `gagal`/`sebagian`.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

import fitz

from . import db
from .ekstraksi import NIK, parse_halaman
from .ekstraksi import normal as normalisasi
from .ekstraksi import rapi, tanggal_iso, bersihkan_nama

DIREKTORI_EKSTRAKSI = db.DIREKTORI_DATA / "ekstraksi"
MIN_KARAKTER_TEXT_LAYER = 200

KOLOM_CSV = {
    "Nama Lengkap": "nama",
    "NIK": "nik",
    "Jenis Kelamin": "jenis_kelamin",
    "Tempat Lahir": "tempat_lahir",
    "Tanggal Lahir": "tanggal_lahir",
    "Agama": "agama",
    "Pendidikan": "pendidikan",
    "Jenis Pekerjaan": "pekerjaan",
    "Golongan Darah": "golongan_darah",
    "Status Perkawinan": "status_perkawinan",
    "Tanggal Perkawinan": "tanggal_perkawinan",
    "Status Hubungan Dalam Keluarga": "status_hubungan",
    "Kewarganegaraan": "kewarganegaraan",
    "No. Paspor": "no_paspor",
    "No. KITAP": "no_kitap",
    "Ayah": "nama_ayah",
    "Ibu": "nama_ibu",
}


@dataclass
class Ringkasan:
    dokumen_terdaftar: int = 0
    diproses: int = 0
    selesai: int = 0
    sebagian: int = 0
    gagal: int = 0
    tertunda: int = 0
    total_anggota: int = 0
    total_kk: int = 0
    detail: list[dict] = field(default_factory=list)

    def tambah_status(self, status: str) -> None:
        setattr(self, status, getattr(self, status) + 1)


def muat_manifest() -> list[dict]:
    if not db.JALUR_MANIFEST.exists():
        raise FileNotFoundError(
            f"manifest cache tidak ditemukan: {db.JALUR_MANIFEST}. Jalankan sinkronisasi cache."
        )
    return json.loads(db.JALUR_MANIFEST.read_text(encoding="utf-8"))


def klasifikasi(item: dict) -> str:
    mime = item.get("mimeType", "")
    nama = item.get("name", "").lower()
    if mime == "text/csv":
        return "CSV"
    if mime.startswith(("image/", "application/pdf")):
        return "KTP" if "ktp" in nama else "KK"
    return "LAINNYA"


def jumlah_halaman(path: Path, mime: str) -> int | None:
    if mime != "application/pdf":
        return None
    try:
        with fitz.open(path) as doc:
            return doc.page_count
    except Exception:
        return None


def punya_text_layer(path: Path) -> bool:
    try:
        with fitz.open(path) as doc:
            return sum(len(p.get_text("text").strip()) for p in doc) >= MIN_KARAKTER_TEXT_LAYER
    except Exception:
        return False


def jalankan(dry_run: bool = False) -> Ringkasan:
    ringkasan = Ringkasan()
    manifest = muat_manifest()
    DIREKTORI_EKSTRAKSI.mkdir(parents=True, exist_ok=True)

    koneksi = None if dry_run else db.sambung()
    try:
        for item in manifest:
            jenis = klasifikasi(item)
            path = Path(item["local_path"])
            status_awal = "tertunda"
            if jenis == "KK" and path.exists() and punya_text_layer(path):
                status_awal = "sebagian"
            if not dry_run:
                _simpan_dokumen(koneksi, item, jenis, status_awal)
            ringkasan.dokumen_terdaftar += 1

            if jenis == "CSV":
                _proses_csv(item, path, koneksi, ringkasan, dry_run)
            elif jenis == "KK" and path.exists() and punya_text_layer(path):
                _proses_pdf(item, path, koneksi, ringkasan, dry_run)
            else:
                ringkasan.tertunda += 1
                ringkasan.detail.append({"nama": item["name"], "status": "tertunda"})

        if koneksi is not None:
            koneksi.commit()
    finally:
        if koneksi is not None:
            koneksi.close()
    return ringkasan


def _simpan_dokumen(koneksi, item: dict, jenis: str, status: str) -> None:
    koneksi.execute(
        """
        INSERT INTO dokumen (
            dokumen_id, nama_berkas, mime_type, jenis, jumlah_halaman, ukuran_byte,
            md5, modified_drive, path_lokal, metode_ekstraksi, status_ekstraksi
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(dokumen_id) DO UPDATE SET
            nama_berkas = excluded.nama_berkas,
            jenis = excluded.jenis,
            jumlah_halaman = excluded.jumlah_halaman,
            ukuran_byte = excluded.ukuran_byte,
            modified_drive = excluded.modified_drive,
            path_lokal = excluded.path_lokal,
            diperbarui_pada = datetime('now')
        """,
        (
            item["id"], item["name"], item["mimeType"], jenis,
            jumlah_halaman(Path(item["local_path"]), item["mimeType"]),
            item.get("bytes"), item.get("md5Checksum"), item.get("modifiedTime"),
            item["local_path"],
            "text_layer" if jenis == "KK" else ("csv" if jenis == "CSV" else None),
            status,
        ),
    )


def _proses_pdf(item: dict, path: Path, koneksi, ringkasan: Ringkasan, dry_run: bool) -> None:
    halaman_hasil = []
    try:
        with fitz.open(path) as doc:
            for nomor, halaman in enumerate(doc, start=1):
                hasil = parse_halaman(halaman)
                halaman_hasil.append({"halaman": nomor, **hasil.ke_dict()})
    except Exception as exc:  # PDF rusak / text layer aneh
        ringkasan.gagal += 1
        ringkasan.detail.append({"nama": item["name"], "status": "gagal", "galat": str(exc)[:200]})
        if not dry_run:
            _tandai(koneksi, item["id"], "gagal")
        return

    status = _status_halaman(halaman_hasil)
    total_anggota = sum(len(h["anggota"]) for h in halaman_hasil)
    ringkasan.diproses += 1
    ringkasan.tambah_status(status)
    ringkasan.total_anggota += total_anggota
    ringkasan.total_kk += sum(1 for h in halaman_hasil if h["nomor_kk"])
    ringkasan.detail.append(
        {
            "nama": item["name"], "status": status,
            "anggota": total_anggota,
            "nomor_kk": [h["nomor_kk"] for h in halaman_hasil if h["nomor_kk"]],
            "skor": [h["skor"] for h in halaman_hasil],
        }
    )

    if dry_run:
        return

    _tulis_artefak(item, {"dokumen": _ringkas_item(item), "halaman": halaman_hasil})
    _tandai(koneksi, item["id"], status)
    for h in halaman_hasil:
        koneksi.execute(
            """
            INSERT INTO ekstraksi_raw (dokumen_id, halaman, jenis_konten, metode, payload_json, skor_kualitas)
            VALUES (?, ?, 'kk', ?, ?, ?)
            ON CONFLICT(dokumen_id, halaman, metode) DO UPDATE SET
                payload_json = excluded.payload_json,
                skor_kualitas = excluded.skor_kualitas
            """,
            (item["id"], h["halaman"], "text_layer", json.dumps(h, ensure_ascii=False), h["skor"]),
        )


def _status_halaman(halaman_hasil: list[dict]) -> str:
    if not any(h["anggota"] for h in halaman_hasil):
        return "gagal"
    if all(h["anggota"] and h["nomor_kk"] and h["skor"] >= 0.8 for h in halaman_hasil):
        return "selesai"
    return "sebagian"


def _proses_csv(item: dict, path: Path, koneksi, ringkasan: Ringkasan, dry_run: bool) -> None:
    rumah_tangga = baca_csv(path)
    total = sum(len(r["anggota"]) for r in rumah_tangga)
    ringkasan.diproses += 1
    ringkasan.selesai += 1
    ringkasan.total_anggota += total
    ringkasan.total_kk += len(rumah_tangga)
    ringkasan.detail.append(
        {"nama": item["name"], "status": "selesai", "anggota": total, "rumah_tangga": len(rumah_tangga)}
    )
    if dry_run:
        return

    payload = {
        "metode": "csv",
        "nomor_kk": None,
        "catatan": ["CSV tidak memuat nomor KK/alamat; identitas rumah tangga diturunkan dari urutan anggota"],
        "anggota": [a for r in rumah_tangga for a in r["anggota"]],
        "rumah_tangga": rumah_tangga,
        "skor": 0.9,
    }
    _tulis_artefak(item, {"dokumen": _ringkas_item(item), "halaman": [{"halaman": 1, **payload}]})
    _tandai(koneksi, item["id"], "selesai")
    koneksi.execute(
        """
        INSERT INTO ekstraksi_raw (dokumen_id, halaman, jenis_konten, metode, payload_json, skor_kualitas)
        VALUES (?, 1, 'kk', 'csv', ?, 0.9)
        ON CONFLICT(dokumen_id, halaman, metode) DO UPDATE SET payload_json = excluded.payload_json
        """,
        (item["id"], json.dumps(payload, ensure_ascii=False)),
    )


def baca_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as berkas:
        pembaca = csv.DictReader(berkas)
        baris = list(pembaca)

    rumah_tangga: list[dict] = []
    for baris_data in baris:
        anggota = _anggota_csv(baris_data)
        if not anggota:
            continue
        if not rumah_tangga or _nomor(baris_data) <= 1:
            rumah_tangga.append({"anggota": []})
        rumah_tangga[-1]["anggota"].append(anggota)

    for rumah in rumah_tangga:
        rumah["kepala_keluarga"] = next(
            (a["nama"] for a in rumah["anggota"] if normalisasi(a.get("status_hubungan") or "") == "kepalakeluarga"),
            rumah["anggota"][0]["nama"] if rumah["anggota"] else None,
        )
    return rumah_tangga


def _nomor(baris: dict) -> int:
    try:
        return int(str(baris.get("No", "")).strip() or 0)
    except ValueError:
        return 0


def _anggota_csv(baris: dict) -> dict | None:
    hasil: dict = {}
    for kolom, nama_kolom in KOLOM_CSV.items():
        nilai = (baris.get(kolom) or "").strip()
        hasil[nama_kolom] = nilai or None
    if not hasil.get("nama"):
        return None
    hasil["nama"] = bersihkan_nama(hasil["nama"])
    hasil["nik"] = hasil["nik"] if hasil.get("nik") and NIK.match(hasil["nik"]) else None
    hasil["tanggal_lahir"] = tanggal_iso(hasil.get("tanggal_lahir") or "")
    hasil["tanggal_perkawinan"] = tanggal_iso(hasil.get("tanggal_perkawinan") or "")
    for kunci in ("jenis_kelamin", "agama", "pendidikan", "pekerjaan", "status_perkawinan",
                  "status_hubungan", "kewarganegaraan", "golongan_darah"):
        nilai = hasil.get(kunci)
        hasil[kunci] = rapi(nilai).upper() if nilai else None
    hasil["urutan"] = _nomor(baris)
    return hasil


def _tandai(koneksi, dokumen_id: str, status: str) -> None:
    koneksi.execute(
        "UPDATE dokumen SET status_ekstraksi = ?, diperbarui_pada = datetime('now') WHERE dokumen_id = ?",
        (status, dokumen_id),
    )


def _tulis_artefak(item: dict, payload: dict) -> None:
    DIREKTORI_EKSTRAKSI.mkdir(parents=True, exist_ok=True)
    jalur = DIREKTORI_EKSTRAKSI / f"{item['id']}.json"
    jalur.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def _ringkas_item(item: dict) -> dict:
    return {
        "dokumen_id": item["id"],
        "nama_berkas": item["name"],
        "mime_type": item["mimeType"],
        "modified_drive": item.get("modifiedTime"),
    }
