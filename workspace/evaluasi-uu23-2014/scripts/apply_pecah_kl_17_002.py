#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_pecah_kl_17_002.py — pecah usulan Lampiran Bappenas per urusan.

SARM-KL-17-002 memuat 22 frasa yang masing-masing mengomentari lokus urusan
berbeda (bagian a/b/c Lampiran UU 23/2014). Satu record tidak dapat mewakili
22 lokus, sehingga dipecah:

  - frasa 1 tetap di SARM-KL-17-002 (bidang SOSIAL);
  - frasa 2..22 menjadi SARM-KL-17-012 .. SARM-KL-17-032;
  - 19 frasa terpetakan ke bidang resmi, 3 frasa bersifat lintas bidang;
  - frasa Tenaga Kerja memuat usulan sub-urusan baru "Perencanaan Tenaga Kerja"
    sehingga tipenya PENAMBAHAN_BARU.

Nama sub-urusan diselesaikan terhadap daftar resmi baseline (bukan ditulis
manual) agar tidak salah eja. `keterangan` mencatat bagian a/b/c asal frasa.

Dampak: total 793 -> 814; aktif 778 -> 799; LAMPIRAN_URUSAN 301 -> 322.
Jalankan stage_inputs.py --force, build_doc_manifest.py, build_dashboard_status.py,
dan build_landing_enduser.py sesudahnya.
"""

import argparse
import json
import re
import shutil
from collections import Counter
from datetime import datetime
from pathlib import Path

BASE = Path("/home/aseps/MCP")
JSON_DIR = BASE / "storage/processed/saran_masukan_atomik/json"
BATCH = JSON_DIR / "batch_kl_squad4.jsonl"
MASTER_JSON = JSON_DIR / "sarmak_master_atomik.json"
MASTER_JSONL = JSON_DIR / "sarmak_master_atomik.jsonl"
BASELINE = BASE / "workspace/evaluasi-uu23-2014/inputs/baseline/matriks_komparasi_lampiran_uu23.json"
BACKUP = BASE / "storage/backups" / f"pecah-kl-17-002-{datetime.now():%Y%m%d_%H%M%S}"

RID = "SARM-KL-17-002"
FIRST_NEW = 12

BIDANG_LINTAS = "LINTAS BIDANG"

# urusan -> (bidang resmi, kata kunci sub-urusan, catatan)
PETA = {
    "Sosial": ("SOSIAL", "Pemberdayaan Sosial",
               "Frasa mencakup beberapa sub-urusan: pemberdayaan sosial, rehabilitasi sosial, perlindungan dan jaminan sosial, serta penanganan pekerja migran."),
    "Pendidikan": ("PENDIDIKAN", "Manajemen Pendidikan", None),
    "Kesehatan": ("KESEHATAN", "Sumber Daya Manusia",
                  "Frasa juga menyentuh sediaan farmasi/alat kesehatan dan kesehatan hewan (bidang Pertanian)."),
    "Pekerjaan Umum dan Perumahan Rakyat": ("PERUMAHAN DAN KAWASAN PERMUKIMAN", "Kumuh",
                  "Frasa menyentuh dua bidang: air minum dan persampahan termasuk bidang Pekerjaan Umum dan Penataan Ruang."),
    "Ketertiban Umum dan Penanggulangan Bencana": ("KETENTERAMAN DAN KETERTIBAN UMUM SERTA PERLINDUNGAN MASYARAKAT", "Bencana",
                  "Isi frasa menyoroti pendanaan darurat dan resiliensi bencana."),
    "Pertanahan": ("PERTANAHAN", "Redistribusi",
                   "Frasa menyoroti reforma agraria dan percepatan legalisasi aset."),
    "Pangan": ("PANGAN", "Ketahanan Pangan", None),
    "Lingkungan Hidup": ("LINGKUNGAN HIDUP", "Pencemaran",
                         "Inti usulan: menaikkan status urusan lingkungan hidup menjadi urusan wajib pelayanan dasar."),
    "Pemberdayaan Perempuan dan Perlindungan Anak": ("PEMBERDAYAAN PEREMPUAN DAN PELINDUNGAN ANAK", "Perlindungan Perempuan",
                         "Frasa menekankan pengakuan eksplisit dalam dokumen perencanaan dan indikator kinerja."),
    "Pengendalian Penduduk dan Keluarga Berencana": ("PENGENDALIAN PENDUDUK DAN KELUARGA BERENCANA", "Keluarga Berencana",
                         "Frasa menyoroti penyediaan dan pemutakhiran data sistem informasi keluarga."),
    "Kepemudaan dan Olahraga": ("KEPEMUDAAN DAN OLAHRAGA", "Kepemudaan", None),
    "Koperasi, Usaha Kecil, dan Menengah": ("KOPERASI, USAHA KECIL, DAN MENENGAH", "Simpan Pinjam",
                         "Frasa mencakup empat butir kewenangan: usaha mikro, UMKM, wirausaha, dan simpan pinjam."),
    "Administrasi Kependudukan dan Pencatatan Sipil": ("ADMINISTRASI KEPENDUDUKAN DAN PENCATATAN SIPIL", "Informasi Administrasi", None),
    "Tenaga Kerja": ("TENAGA KERJA", "Perencanaan Tenaga Kerja",
                     "Frasa mengusulkan sub-urusan baru, sehingga tipenya PENAMBAHAN_BARU."),
    "Transmigrasi": ("TRANSMIGRASI", "Perencanaan Kawasan", None),
    "Kelautan dan Perikanan": ("KELAUTAN DAN PERIKANAN", "Pulau", None),
    "Pertanian": ("PERTANIAN", "Sarana Pertanian",
                  "Frasa bersifat lintas sub-urusan di dalam bidang Pertanian."),
    "Kehutanan": ("KEHUTANAN", "Konservasi", None),
    "Energi dan Sumber Daya Mineral": ("ENERGI DAN SUMBER DAYA MINERAL", "Energi Baru Terbarukan", None),
}

LINTAS_CATATAN = {
    "Koordinasi dan Integrasi Lintas Pemerintahan":
        "Frasa bersifat lintas bidang: penguatan koordinasi antar pemerintahan, tanpa lokus urusan tunggal.",
    "Penambahan Urusan Pelayanan Dasar":
        "Frasa menyentuh beberapa bidang sekaligus (persampahan, jalan, lingkungan) sehingga tidak dapat dipetakan ke satu bidang.",
    "Optimalisasi Alokasi Sumber Daya dan Peningkatan Kapasitas Daerah dalam Urusan Pemerintahan Pilihan":
        "Frasa bersifat lintas bidang: alokasi sumber daya dan kapasitas daerah pada urusan pilihan.",
}


def load_subs():
    base = json.loads(BASELINE.read_text(encoding="utf-8"))["data_komparasi"]
    return {b["nama_bidang"]: [s["nama_sub_urusan"] for s in (b.get("sub_urusan_list") or [])]
            for b in base}


SUBS = load_subs()


def resolve_sub(bidang, kunci):
    daftar = SUBS.get(bidang, [])
    for nama in daftar:
        if kunci.lower() in nama.lower():
            return nama
    return kunci


def bersihkan(s):
    s = re.sub(r"-{3,}", " ", s)
    s = re.sub(r"###\s*📄\s*Halaman\s*\d+\s*\[DIGITAL\]", " ", s)
    s = re.sub(r"###\s*[abc]\.\s*Urusan[^\n]*", " ", s)
    return re.sub(r"\s+", " ", s).strip(" -")


def parse_bullets(teks):
    heads = [(m.start(), m.group(1), m.group(2).strip())
             for m in re.finditer(r"###\s*([abc])\.\s*(Urusan[^\n]*)", teks)]
    pos = [(m.start(), m.end(), m.group(1)) for m in re.finditer(r"•\s*\*\*(.+?):\*\*", teks)]
    hasil = []
    for i, (start, end, judul) in enumerate(pos):
        stop = pos[i + 1][0] if i + 1 < len(pos) else len(teks)
        isi = bersihkan(teks[end:stop])
        bagian = "—"
        for p, ab, nama in heads:
            if p < start:
                bagian = f"{ab}. {nama}"
        hasil.append({"judul": re.sub(r"^Urusan\s+", "", judul.strip()),
                      "teks": isi, "bagian": bagian})
    return hasil


def buat_record(tpl, urusan, isi, bagian, rid):
    lintas = urusan in LINTAS_CATATAN
    bidang = None if lintas else PETA[urusan][0]
    sub = None
    tipe = tpl.get("tipe_perubahan") or "RESTRUKTURISASI_SUBBIDANG"
    catatan = []
    if lintas:
        catatan.append(LINTAS_CATATAN[urusan])
    else:
        bidang, kunci, note = PETA[urusan]
        sub = resolve_sub(bidang, kunci)
        if note:
            catatan.append(note)
        if urusan == "Tenaga Kerja":
            tipe = "PENAMBAHAN_BARU"
    catatan.append(f"Bagian {bagian} Lampiran UU 23/2014. Frasa ke-{isi['urut']} dari butir 2 "
                   f"(SARM-KL-17-002) — teks verbatim frasa ini tersimpan di substansi_sumber.")
    return {
        "id_usulan": rid,
        "kategori_sumber": tpl.get("kategori_sumber"),
        "asal_instansi": tpl.get("asal_instansi"),
        "dokumen_sumber": tpl.get("dokumen_sumber"),
        "halaman_sumber": tpl.get("halaman_sumber"),
        "target_uu23": "LAMPIRAN_URUSAN",
        "rujukan_pasal": None,
        "bidang_urusan": bidang,
        "sub_bidang_urusan": sub,
        "substansi_sumber": isi["teks"],
        "pokok_masalah": f"Urusan {urusan}: " + isi["teks"][:400],
        "bunyi_rekomendasi_saran": isi["teks"],
        "usulan_norma_baru": isi["teks"],
        "kewenangan_pusat": None,
        "kewenangan_provinsi": None,
        "kewenangan_kab_kota": None,
        "keterangan": " ".join(catatan),
        "tipe_perubahan": tipe,
        "isu_strategis": ["Pembagian Urusan", urusan],
        "kolom_tambahan": None,
    }


def patch_rows(rows):
    idx = {r.get("id_usulan"): r for r in rows}
    src = idx.get(RID)
    if src is None:
        raise SystemExit(f"{RID} tidak ditemukan")
    if any(r.get("id_usulan") == f"SARM-KL-17-{FIRST_NEW:03d}" for r in rows):
        return 0

    frasa = parse_bullets(src.get("bunyi_rekomendasi_saran") or "")
    if len(frasa) != 22:
        raise SystemExit(f"jumlah frasa tidak sesuai: {len(frasa)}")

    for i, f in enumerate(frasa, 1):
        f["urut"] = i

    # frasa 1 tetap di record lama
    pertama = buat_record(src, frasa[0]["judul"], frasa[0], frasa[0]["bagian"], RID)
    for k, v in pertama.items():
        if k != "id_usulan":
            src[k] = v
    src["keterangan"] += (" Butir ini dipecah menjadi 22 frasa per urusan: 19 terpetakan ke bidang "
                          "resmi dan 3 lintas bidang; frasa 2..22 ada di SARM-KL-17-012 s/d -032.")

    baru = []
    for i, f in enumerate(frasa[1:], start=FIRST_NEW):
        baru.append(buat_record(src, f["judul"], f, f["bagian"], f"SARM-KL-17-{i:03d}"))

    posisi = max(i for i, r in enumerate(rows) if str(r.get("id_usulan", "")).startswith("SARM-KL-17-"))
    rows[posisi + 1:posisi + 1] = baru
    return len(baru)


def patch_jsonl(path):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    n = patch_rows(rows)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return n


def patch_master_json(path):
    rows = json.loads(path.read_text(encoding="utf-8"))
    n = patch_rows(rows)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    rows = [json.loads(line) for line in MASTER_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    src = next((r for r in rows if r.get("id_usulan") == RID), None)
    if src is None:
        raise SystemExit(f"{RID} tidak ditemukan di master")
    if any(r.get("id_usulan") == f"SARM-KL-17-{FIRST_NEW:03d}" for r in rows):
        print("SKIP: pemecahan sudah diterapkan.")
        return

    frasa = parse_bullets(src.get("bunyi_rekomendasi_saran") or "")
    print(f"{RID}: {len(frasa)} frasa")
    for i, f in enumerate(frasa, 1):
        j = f["judul"]
        if j in LINTAS_CATATAN:
            print(f"  {i:>2}. {j[:52]:<52} -> LINTAS BIDANG")
        else:
            b, k, _ = PETA[j]
            print(f"  {i:>2}. {j[:40]:<40} -> {b[:34]:<34} | {resolve_sub(b, k)[:40]}  [{f['bagian'][:1]}]")
    print(f"\ntotal {len(rows)} | target: {dict(Counter(r.get('target_uu23') for r in rows))}")

    if args.dry_run:
        print("DRY-RUN: tidak ada berkas ditulis.")
        return

    BACKUP.mkdir(parents=True, exist_ok=True)
    for path in (BATCH, MASTER_JSON, MASTER_JSONL):
        shutil.copy2(path, BACKUP / path.name)

    result = {"batch": patch_jsonl(BATCH), "master_json": patch_master_json(MASTER_JSON),
              "master_jsonl": patch_jsonl(MASTER_JSONL)}
    rows = [json.loads(line) for line in MASTER_JSONL.read_text(encoding="utf-8").splitlines() if line.strip()]
    print(f"hasil: {result}")
    print(f"total {len(rows)} | target: {dict(Counter(r.get('target_uu23') for r in rows))}")
    print(f"Backup: {BACKUP}")


if __name__ == "__main__":
    main()
