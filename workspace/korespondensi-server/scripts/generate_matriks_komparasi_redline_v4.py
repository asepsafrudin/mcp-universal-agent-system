#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generator Matriks Komparasi Perubahan UU No. 23 Tahun 2014 — v4 (Golden Dataset, strict).

Sumber usulan kanonik: `sarmak_master_atomik.json`. Penempatan presentasi dibaca dari
peta strict `strict-presentasi.jsonl` (TASK-238): redline normatif (I/II) dipisah dari
kajian (K1–K4). Tidak ada fallback ke struktur lama.

Prinsip:
- Naskah Asli Lembaran Negara UU 23/2014 tetap menjadi anchor (baseline) per pasal & sub-urusan.
- I/II hanya memuat rumusan normatif; rekomendasi/kewenangan/pokok masalah pindah ke K1–K4.
- Zero-entity-loss: setiap record aktif ditampilkan tepat sekali (I + II + K1–K4 == total).
- Resolusi bidang bertingkat: bidang eksak -> alias -> sub-urusan baseline -> inferensi keyword.

Pemakaian:
    python3 generate_matriks_komparasi_redline_v4.py
    python3 generate_matriks_komparasi_redline_v4.py --dry-run --output-dir /tmp/matriks-strict
"""

import argparse
import html
import json
import os
from pathlib import Path
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher

BASE = "/home/aseps/MCP"
ATOMIK_JSON = f"{BASE}/storage/processed/saran_masukan_atomik/json/sarmak_master_atomik.json"
NASKAH_ASLI_JSON = f"{BASE}/storage/reports/uu23_2014_naskah_asli.json"
LAMPIRAN_BASELINE_JSON = f"{BASE}/storage/reports/matriks_komparasi_lampiran_uu23.json"
KL_MANIFEST = f"{BASE}/storage/reports/saran_masukan_kl_extracted/manifest_ekstraksi.json"
DAERAH_MANIFEST = f"{BASE}/storage/reports/saran_masukan_daerah_extracted/manifest_ekstraksi.json"
DAERAH_EXTRACTED_DIR = f"{BASE}/storage/reports/saran_masukan_daerah_extracted"
OUTPUT_MD = f"{BASE}/workspace/korespondensi-server/docs/matriks-komparasi-perubahan-uu23-redline.md"
OUTPUT_AUDIT_JSON = f"{BASE}/storage/reports/matriks_komparasi_strict_v4.json"
STRICT_MAP = f"{BASE}/workspace/evaluasi-uu23-2014/storage/reports/strict-presentasi.jsonl"
MANIFEST_DOKUMEN_SUMBER = f"{BASE}/workspace/evaluasi-uu23-2014/manifests/dokumen_sumber.json"


def _load_naskah_hukum():
    """Muat normalizer naskah bersama dari `scripts/naskah_hukum.py`."""
    import importlib.util

    path = os.path.join(BASE, "scripts", "naskah_hukum.py")
    spec = importlib.util.spec_from_file_location("naskah_hukum", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


naskah_hukum = _load_naskah_hukum()

# Struktur strict TASK-238: redline normatif (I/II) dipisah dari kajian (K1–K4).
STRICT_SECTIONS = [
    ("I_REDLINE_BATANG", "I — Persandingan Norma Batang Tubuh"),
    ("II_REDLINE_LAMPIRAN", "II — Persandingan Pembagian Urusan Pemerintahan"),
    ("K1_KAJIAN_EKSPLISIT", "K1 — Kajian Naratif & Pertimbangan Akademik"),
    ("K2_KAJIAN_PERMASALAHAN", "K2 — Inventarisasi Masalah Yuridis & Evaluasi Empiris"),
    ("K3_HARMONISASI_KLARIFIKASI", "K3 — Harmonisasi Hukum & Sinkronisasi Regulasi"),
    ("K4_STATUS_TINDAK_LANJUT", "K4 — Status Rekomendasi & Tindak Lanjut Regulasi"),
]
STRICT_LABEL = dict(STRICT_SECTIONS)
STRICT_INDEX = {k: i for i, (k, _) in enumerate(STRICT_SECTIONS)}
STRICT_BAGIAN_I = {"I_REDLINE_BATANG", "II_REDLINE_LAMPIRAN"}

OLD_BUCKET_LABEL = {
    "I": "I — Batang Tubuh",
    "II": "II — Lampiran",
    "II-C": "II-C — Kajian Lampiran",
    "III": "III — Residu",
    "LAINNYA": "Tidak dikenal",
}

# Registrasi Klaster Resmi 32 Urusan UU 23/2014 (A–FF).
KLASTER_REGISTRY = {
    1: {
        "title": "🏛️ KLASTER 1: URUSAN PEMERINTAHAN WAJIB PELAYANAN DASAR",
        "huruf_list": ["A", "B", "C", "D", "E", "F"],
        "names": {
            "A": "Pendidikan", "B": "Kesehatan",
            "C": "Pekerjaan Umum dan Penataan Ruang",
            "D": "Perumahan Rakyat dan Kawasan Permukiman",
            "E": "Ketenteraman, Ketertiban Umum, dan Pelindungan Masyarakat",
            "F": "Sosial",
        },
    },
    2: {
        "title": "🏢 KLASTER 2: URUSAN PEMERINTAHAN WAJIB NON-PELAYANAN DASAR",
        "huruf_list": ["G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X"],
        "names": {
            "G": "Tenaga Kerja", "H": "Pemberdayaan Perempuan dan Perlindungan Anak",
            "I": "Pangan", "J": "Pertanahan", "K": "Lingkungan Hidup",
            "L": "Administrasi Kependudukan dan Pencatatan Sipil",
            "M": "Pemberdayaan Masyarakat dan Desa",
            "N": "Pengendalian Penduduk dan Keluarga Berencana", "O": "Perhubungan",
            "P": "Komunikasi dan Informatika", "Q": "Koperasi, Usaha Kecil, dan Menengah",
            "R": "Penanaman Modal", "S": "Kepemudaan dan Olahraga", "T": "Statistik",
            "U": "Persandian", "V": "Kebudayaan", "W": "Perpustakaan", "X": "Kearsipan",
        },
    },
    3: {
        "title": "🏬 KLASTER 3: URUSAN PEMERINTAHAN PILIHAN",
        "huruf_list": ["Y", "Z", "AA", "BB", "CC", "DD", "EE", "FF"],
        "names": {
            "Y": "Kelautan dan Perikanan", "Z": "Pariwisata", "AA": "Pertanian",
            "BB": "Kehutanan", "CC": "Energi dan Sumber Daya Mineral", "DD": "Perdagangan",
            "EE": "Perindustrian", "FF": "Transmigrasi",
        },
    },
}

# Alias bidang tak-standar pada dataset atomik -> kode huruf kanonik UU 23/2014.
BIDANG_ALIAS = {
    "EKONOMI KREATIF": "Z",
    "KESEHATAN HEWAN DAN KESEHATAN MASYARAKAT VETERINER": "AA",
    "KEAMANAN SIBER DAN SANDI": "U",
    "KEAMANAN SIBER DAN PERSANDIAN": "U",
    "KOMUNIKASI DAN INFORMASI": "P",
    "PERUMAHAN RAKYAT DAN KAWASAN PERMUKIMAN": "D",
    "PEMUDA DAN OLAHRAGA": "S",
    "KEOLAHRAGAAN": "S",
    "KEPEMUDAAN": "S",
    "KEPRAMUKAAN": "S",
    "PEMAJUAN MASYARAKAT ADAT": "K",
    "PENANGGULANGAN BENCANA": "E",
}

# Override bidang (otoritatif) untuk instansi yang mendeklarasikan bidang di luar 32 urusan UU 23/2014.
# KP2MI mengusulkan bidang "Pekerja Migran Indonesia" (tidak ada di UU 23) -> disauhkan ke Tenaga Kerja (G),
# sebab UU 23/2014 menempatkan PMI pada G -> "Penempatan Tenaga Kerja".
INSTANSI_BIDANG_OVERRIDE = [
    (r"pelindungan pekerja migran|pekerja migran indonesia|\bp2mi\b|\bbp2mi\b", "G"),
]

# Tier terakhir: inferensi bidang dari kata kunci substantif (dipakai HANYA bila metadata bidang kosong).
BIDANG_KEYWORD = [
    (r"sampah|limbah|pencemaran|karhutla|gambut|perubahan iklim|lingkungan hidup|"
     r"laboratorium lingkungan|dokumen lingkungan|amdal|pplh|adipura|rehabilitasi hutan dan lahan|ekosistem esensial", "K"),
    (r"kehutanan|kawasan hutan|perhutanan|pbph|kph", "BB"),
    (r"perumahan|permukiman|rumah\b|mbr|kumuh|\bpsu\b", "D"),
    (r"pertanahan|agraria|ulayat|izin lokasi|sengketa tanah|pengadaan tanah|gtra|tanah kosong", "J"),
    (r"tenaga kerja|pekerja migran|\bpmi\b|p2mi|upah\b|hubungan industrial|phk", "G"),
    (r"pertanian|tanaman pangan|hortikultura|perkebunan|peternakan|kesehatan hewan|veteriner|karantina", "PERTANIAN_AA")
    ,
    (r"perdagangan|ekspor|impor|konsumen|pasar rakyat|metrologi|tera ulang", "DD"),
    (r"perikanan|kelautan|nelayan|laut|pesisir|pulau-pulau kecil", "Y"),
    (r"ekonomi kreatif|pariwisata|destinasi wisata|perfilman|kriya|kuliner", "Z"),
    (r"kependudukan|keluarga berencana|stunting|bkkbn|pendataan keluarga", "N"),
    (r"pendidikan|sekolah|dikdasmen|kurikulum|peserta didik|guru\b", "A"),
    (r"kesehatan|rumah sakit|puskesmas|\bbpom\b|farmasi|alat kesehatan", "B"),
    (r"komunikasi|informatika|digital|spbe|\bsipd\b|\bpdn\b|data center|komdigi", "P"),
    (r"perhubungan|perkeretaapian|angkutan|terminal|pelabuhan|bandara", "O"),
    (r"pekerjaan umum|penataan ruang|jembatan|irigasi|sumber daya air|jalan\b|das\b", "C"),
    (r"kepemudaan|olahraga|pramuka|keolahragaan|kemenpora", "S"),
    (r"kebudayaan|cagar budaya|permuseuman|kesenian|tradisi", "V"),
    (r"statistik|satu data|regsosek|data sektoral", "T"),
    (r"kearsipan|arsip\b|\banri\b", "X"),
    (r"perpustakaan|literasi", "W"),
    (r"persandian|sandi\b|siber|\bbssn\b|keamanan informasi|sertifikat elektronik|\btte\b", "U"),
    (r"penanaman modal|investasi|perizinan berusaha|\boss\b|dpmptsp|kpb u", "R"),
    (r"koperasi|\bukm\b|usaha kecil|umkm", "Q"),
    (r"energi|mineral|tambang|batubara|ketenagalistrikan|migas|esdm|panas bumi", "CC"),
    (r"perindustrian|kawasan industri", "EE"),
    (r"transmigrasi", "FF"),
    (r"sosial|bansos|dtks|kemiskinan|disabilitas|ppks|rehabilitasi sosial", "F"),
    (r"pemberdayaan masyarakat|\bdesa\b|apbdes|pemdes", "M"),
    (r"perempuan|perlindungan anak|\bppa\b", "H"),
]
# Normalisasi token khusus yang butuh kode berbeda.
_KEYWORD_KODE_FIX = {"PERTANIAN_AA": "AA"}

# Peta tipe_perubahan (enum resmi) -> (emoji, label aksi).
TIPE_AKSI = {
    "MODIFIKASI": ("🔄", "Modifikasi"),
    "PENAMBAHAN_AYAT": ("➕", "Penambahan Ayat"),
    "PENAMBAHAN_PASAL": ("➕", "Penambahan Pasal"),
    "PENAMBAHAN_BARU": ("➕", "Penambahan Baru"),
    "PENGHAPUSAN": ("➖", "Penghapusan"),
    "TETAP_DIPERTAHANKAN": ("⏸️", "Tetap Dipertahankan"),
    "RESTRUKTURISASI_SUBBIDANG": ("🔀", "Restrukturisasi Sub-Bidang"),
    "RELOKASI": ("↔️", "Relokasi"),
    "HARMONISASI_REGULASI": ("⚖️", "Harmonisasi Regulasi"),
    "HARMONISASI_PUTUSAN_MK": ("⚖️", "Harmonasi Putusan MK"),
}


# ============================================================
# Utilitas teks
# ============================================================
def strip_html(text) -> str:
    if not text:
        return ""
    t = re.sub(r"<br\s*/?>", " ", str(text), flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = t.replace("**", "").replace("*", "").replace("`", "")
    return re.sub(r"\s+", " ", t).strip()


def clean_cell(text) -> str:
    if text is None or str(text).strip() == "":
        return "—"
    t = str(text).replace("\r\n", "\n").replace("\r", "\n")
    t = t.replace("|", "\\|")
    t = t.replace("\n\n", "<br><br>").replace("\n", "<br>")
    return t.strip()


def norm_key(text) -> str:
    return re.sub(r"[^A-Z0-9 ]", " ", strip_html(text).upper()).strip()


def norm_sub(text) -> str:
    t = norm_key(text)
    t = re.sub(r"^SUB\s*BIDANG\s+", "", t)
    t = re.split(r"\s*CATATAN\b", t)[0]
    return re.sub(r"\s+", " ", t).strip()


NIP_PATTERN = re.compile(r"(?i)\bNIP\.?\s*[:.]?\s*[\d\s.\-]{6,}")


def clean_pii_text(text) -> str:
    """Buang NIP dari teks sumber agar penanda redaksi tidak tampil di UI."""
    t = NIP_PATTERN.sub("", str(text or ""))
    t = re.sub(r"\s*,\s*\)", ")", t)
    t = re.sub(r"\(\s*[,;]?\s*\)", "", t)
    t = re.sub(r"\s{2,}", " ", t)
    return t.strip(" ,;")


PLACEHOLDERS = {"", "-", "—", "–", "tidak ada", "tetap", "n/a", "none", "nil"}


def meaningful(text) -> str:
    """Kembalikan teks bersih, atau '' bila hanya placeholder."""
    t = strip_html(text)
    return "" if t.strip().lower() in PLACEHOLDERS else t


def truncate(text, limit=600) -> str:
    """Padatkan teks panjang, tetapi simpan teks utuh di balik tombol ekspand."""
    text = text or ""
    if len(text) <= limit:
        return text
    head = text[: max(0, limit - 30)]
    head = re.sub(r"<[^<]*$", "", head).rstrip()
    return (f'<details class="kutipan"><summary>{head} '
            f'<em>(kutipan dipadatkan — klik untuk membuka)</em></summary>'
            f'<span class="kutipan-full">{text}</span></details>')


def fuzzy(query, candidates, threshold):
    best_val, best_score = None, 0.0
    for key, val in candidates.items():
        score = SequenceMatcher(None, query, key).ratio()
        if score > best_score:
            best_score, best_val = score, val
    return (best_val, best_score) if best_score >= threshold else (None, best_score)


# ============================================================
# Loader
# ============================================================
def is_active_record(rec):
    """Record DIGABUNG/FRAGMEN tetap tersimpan di master, tetapi bukan usulan aktif."""
    return (rec.get("status_record") or "AKTIF").upper() not in ("DIGABUNG", "FRAGMEN")


def load_atomik(include_merged=False):
    with open(ATOMIK_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    if include_merged:
        return data
    return [rec for rec in data if is_active_record(rec)]


def load_naskah_asli():
    pasal_map, bab_map = {}, {}
    with open(NASKAH_ASLI_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    for bab in data.get("bab_list", []):
        bab_map[(bab.get("nomor") or "").upper().strip()] = (bab.get("judul") or "").strip()
        for pas in bab.get("pasal_list", []):
            try:
                pasal_map[int(pas.get("nomor"))] = (pas.get("teks_lengkap") or "").strip()
            except (ValueError, TypeError):
                continue
    return pasal_map, bab_map


def load_bab_pasal_map():
    with open(NASKAH_ASLI_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    out = {}
    for bab in data.get("bab_list", []):
        nomor = (bab.get("nomor") or "").upper().strip()
        nums = []
        for pas in bab.get("pasal_list", []):
            try:
                nums.append(int(pas.get("nomor")))
            except (ValueError, TypeError):
                continue
        out[nomor] = sorted(nums)
    return out


def load_preamble():
    with open(NASKAH_ASLI_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    return {"menimbang": data.get("menimbang") or [],
            "mengingat": data.get("mengingat") or []}


def _teks_levels_eksisting(kew):
    levels = {}
    for lvl in ("pusat", "provinsi", "kab_kota"):
        obj = (kew or {}).get(lvl, {}) or {}
        lines = []
        umum = (obj.get("teks_umum") or "").strip()
        if umum:
            lines.append(umum)
        for item in obj.get("butir", []) or []:
            h, t = item.get("huruf"), item.get("teks")
            lines.append(f"{h}. {t}" if h else str(t))
        levels[lvl] = "<br>".join(lines) if lines else "—"
    return levels


def load_lampiran_baseline():
    with open(LAMPIRAN_BASELINE_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    bidang_map, canon_norm, sub2kode = {}, {}, {}
    for b in data.get("data_komparasi", []):
        kode = (b.get("kode") or "").upper().strip()
        nama = (b.get("nama_bidang") or "").strip()
        subs = []
        for s in b.get("sub_urusan_list", []):
            nm = (s.get("nama_sub_urusan") or "").strip()
            subs.append({"nama": nm, "norm": norm_sub(nm),
                         "teks_levels": _teks_levels_eksisting(s.get("kewenangan_eksisting", {}))})
            if not b.get("is_new_bidang"):
                sub2kode.setdefault(norm_sub(nm), kode)
        bidang_map[kode] = {"kode": kode, "nama": nama, "is_new": bool(b.get("is_new_bidang")), "subs": subs}
        if not b.get("is_new_bidang"):
            canon_norm[norm_key(nama)] = kode
    return bidang_map, canon_norm, sub2kode


def _parse_body_surat_meta(md_path):
    meta = {}
    if not os.path.exists(md_path):
        return meta
    try:
        with open(md_path, "r", encoding="utf-8", errors="replace") as f:
            head = f.read(2500)
    except OSError:
        return meta
    for field, key in [("Nomor Surat", "nomor_surat"), ("Tanggal", "tanggal_surat"), ("Penandatangan", "penandatangan")]:
        m = re.search(rf"{field}:\*\*\s*`?([^`|\n]+)", head)
        if m:
            meta[key] = m.group(1).strip()
    m = re.search(r"gdrive_file_id:\s*\"?([A-Za-z0-9_-]+)\"?", head)
    if m:
        meta["gdrive"] = f"https://drive.google.com/file/d/{m.group(1)}/view"
    return meta


def load_metadata():
    meta = {}
    if os.path.exists(KL_MANIFEST):
        with open(KL_MANIFEST, "r", encoding="utf-8") as f:
            for e in json.load(f):
                key = e.get("file_markdown")
                if not key:
                    continue
                meta[key] = {
                    "instansi": e.get("asal_lembaga", ""),
                    "nomor_surat": e.get("nomor_surat", ""),
                    "tanggal_surat": e.get("tanggal_surat", ""),
                    "penandatangan": e.get("penandatangan", ""),
                    "gdrive": e.get("link_gdrive", ""),
                }
    if os.path.exists(DAERAH_MANIFEST):
        with open(DAERAH_MANIFEST, "r", encoding="utf-8") as f:
            da = json.load(f)
        for e in da.get("dokumen", []):
            key = e.get("filename_md")
            if not key:
                continue
            entry = {
                "instansi": e.get("daerah", ""),
                "nomor_surat": "", "tanggal_surat": "", "penandatangan": "",
                "gdrive": (f"https://drive.google.com/file/d/{e['gdrive_file_id']}/view"
                           if e.get("gdrive_file_id") else ""),
            }
            entry.update({k: v for k, v in _parse_body_surat_meta(os.path.join(DAERAH_EXTRACTED_DIR, key)).items() if v})
            meta.setdefault(key, entry)

    # TASK-300: Petakan dokumen_sumber -> slug kanal baca lokal teredaksi (/dokumen/{slug}.html)
    if os.path.exists(MANIFEST_DOKUMEN_SUMBER):
        try:
            with open(MANIFEST_DOKUMEN_SUMBER, "r", encoding="utf-8") as f:
                ds_manifest = json.load(f)
            for d in ds_manifest.get("dokumen", []):
                doc_src = d.get("dokumen_sumber")
                clean_path = d.get("berkas_bersih") or ""
                if doc_src and clean_path:
                    stem = os.path.splitext(os.path.basename(clean_path))[0]
                    slug = stem[:-6] if stem.endswith("_clean") else stem
                    if doc_src in meta:
                        meta[doc_src]["slug"] = slug
                        meta[doc_src]["local_doc"] = f"/dokumen/{slug}.html"
                    else:
                        meta[doc_src] = {
                            "instansi": d.get("asal_instansi", ""),
                            "nomor_surat": "", "tanggal_surat": "", "penandatangan": "",
                            "gdrive": "",
                            "slug": slug,
                            "local_doc": f"/dokumen/{slug}.html",
                        }
        except Exception as e:
            print(f"Peringatan load MANIFEST_DOKUMEN_SUMBER: {e}")
    return meta


# ============================================================
# Adapter / derivasi
# ============================================================
def extract_pasal(rujukan):
    rp = strip_html(rujukan)
    m = re.search(r"pasal\s+(\d+)", rp, re.I)
    if m:
        return int(m.group(1)), "PASAL"
    if re.search(r"\bBAB\b\s+[IVXLCDM]+", rp, re.I):
        return None, "BAB"
    return None, "NARATIF"


def infer_bidang_keyword(rec):
    blob = " ".join(str(rec.get(k) or "") for k in
                    ("pokok_masalah", "bunyi_rekomendasi_saran", "usulan_norma_baru", "keterangan")).lower()
    for pat, kode in BIDANG_KEYWORD:
        if re.search(pat, blob):
            return _KEYWORD_KODE_FIX.get(kode, kode)
    return None


def _word_contains(a, b):
    return (" " + a + " ") in (" " + b + " ") or (" " + b + " ") in (" " + a + " ")


GENERIC_SUB_TOKENS = {
    "PEMANFAATAN", "PENGELOLAAN", "PENGEMBANGAN", "PEMBINAAN", "PERENCANAAN",
    "PENGAWASAN", "PELAYANAN", "PENYELENGGARAAN", "PENGENDALIAN", "PENINGKATAN",
    "PENDIDIKAN", "KESEHATAN", "LINGKUNGAN HIDUP", "PERDAGANGAN", "KEHUTANAN",
}


def _token_overlap(a, b):
    ta, tb = set(a.split()), set(b.split())
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / min(len(ta), len(tb))


def _find_sub_by_name(bidang_map, kode, name):
    target = norm_sub(name)
    for s in bidang_map.get(kode, {}).get("subs", []):
        if s["norm"] == target:
            return s
    return None


def _best_sub(subs, sv):
    """Exact -> word-contain unik -> fuzzy ber-guard. Tolak label generik/ambigu."""
    if not sv or not subs:
        return None
    for s in subs:
        if s["norm"] == sv:
            return s
    if sv in GENERIC_SUB_TOKENS:
        return None
    cand = [s for s in subs if _word_contains(sv, s["norm"]) and min(len(sv), len(s["norm"])) >= 8]
    if cand:
        return max(cand, key=lambda s: len(s["norm"]))
    best, bs = None, 0.0
    for s in subs:
        r = SequenceMatcher(None, sv, s["norm"]).ratio()
        if r > bs:
            bs, best = r, s
    return best if (best is not None and bs >= 0.85 and _token_overlap(sv, best["norm"]) >= 0.6) else None


def _global_sub_match_detail(sv, bidang_map, exact_only=False):
    """Cari sub di SELURUH bidang baseline dan laporkan status keunikan.

    Status: UNIK, AMBIGU, TIDAK_ADA. AMBIGU mencakup beberapa bidang maupun
    beberapa sub dalam satu bidang; pemanggil tidak boleh memilih kandidat pertama.
    """
    if not sv:
        return {"status": "TIDAK_ADA", "kode": None, "sub": None, "sub_obj": None, "kandidat": []}
    hits = []
    for kode, info in bidang_map.items():
        if info.get("is_new"):
            continue
        if exact_only:
            h = next((s for s in info["subs"] if s["norm"] == sv), None)
        else:
            h = _best_sub(info["subs"], sv)
        if h:
            hits.append({"bidang_kode": kode, "sub": h["nama"], "norm": h["norm"], "sub_obj": h})
    if not hits:
        return {"status": "TIDAK_ADA", "kode": None, "sub": None, "sub_obj": None, "kandidat": []}
    if len(hits) == 1:
        return {"status": "UNIK", "kode": hits[0]["bidang_kode"], "sub": hits[0]["sub"],
                "sub_obj": hits[0]["sub_obj"], "kandidat": hits}
    return {"status": "AMBIGU", "kode": None, "sub": None, "sub_obj": None, "kandidat": hits}


def _global_sub_match(sv, bidang_map, exact_only=False):
    """Kompatibilitas: kembalikan (kode, sub) hanya bila pemetaan unik."""
    detail = _global_sub_match_detail(sv, bidang_map, exact_only)
    if detail["status"] != "UNIK":
        return None, None
    return detail["kode"], detail["sub_obj"]


def resolve_bidang(rec, canon_norm, bidang_map):
    """Kembalikan (kode, method).

    Urutan: naskah_asli_ref (eksplisit) > override instansi > bidang+sub > bidang > keyword.
    Sub-global HANYA dipakai bila bidang tidak diketahui dan match-nya exact.
    """
    ref = rec.get("naskah_asli_ref")
    if isinstance(ref, dict) and ref.get("bidang_kode"):
        kode = str(ref["bidang_kode"]).strip().upper()
        if kode in bidang_map:
            return kode, "naskah_asli_ref"
    inst = strip_html(rec.get("asal_instansi")).lower()
    for pat, kode in INSTANSI_BIDANG_OVERRIDE:
        if re.search(pat, inst):
            return kode, "doc-override"
    bv = norm_key(rec.get("bidang_urusan"))
    sv = norm_sub(rec.get("sub_bidang_urusan"))
    bk = None
    if bv in canon_norm:
        bk = canon_norm[bv]
    elif bv in BIDANG_ALIAS:
        bk = BIDANG_ALIAS[bv]
    elif bv:
        bk, _ = fuzzy(bv, canon_norm, 0.90)
    if sv and bk and _best_sub(bidang_map.get(bk, {}).get("subs", []), sv):
        return bk, "bidang+sub"
    if sv and bk is None:
        detail = _global_sub_match_detail(sv, bidang_map)
        if detail["status"] == "UNIK":
            return detail["kode"], "sub-global"
        if detail["status"] == "AMBIGU":
            return None, "AMBIGU"
    if bk:
        return bk, "bidang"
    kw = infer_bidang_keyword(rec)
    if kw:
        return kw, "keyword"
    return None, "none"


def lookup_sub(rec, kode, bidang_map):
    """Sub-urusan baseline untuk kolom naskah asli.

    Urutan: naskah_asli_ref/sub_urusan_baseline (eksplisit) > exact/word-contain/fuzzy
    di bidang yang sudah ditetapkan > global exact-only. Tidak ada override lintas bidang
    lewat fuzzy.
    """
    ref = rec.get("naskah_asli_ref")
    explicit_name = None
    explicit_kode = kode
    if isinstance(ref, dict) and ref.get("sub_urusan"):
        explicit_name = ref["sub_urusan"]
        explicit_kode = str(ref.get("bidang_kode") or kode).strip().upper()
    elif rec.get("sub_urusan_baseline"):
        explicit_name = rec["sub_urusan_baseline"]
    if explicit_name:
        return _find_sub_by_name(bidang_map, explicit_kode, explicit_name)
    raw_sub = strip_html(rec.get("sub_bidang_urusan")).strip()
    explicit_sub = bool(
        (isinstance(ref, dict) and (ref.get("sub_urusan") or ref.get("sub_urusan_list")))
        or rec.get("sub_urusan_baseline")
    )
    if re.match(r"^SUB\s*BIDANG\b", raw_sub, re.I) and not explicit_sub:
        return None
    sv = norm_sub(rec.get("sub_bidang_urusan"))
    if not sv:
        return None
    h = _best_sub(bidang_map.get(kode, {}).get("subs", []), sv)
    if h:
        return h
    if not kode:
        _, gh = _global_sub_match(sv, bidang_map)
        return gh
    return None


# Registry multi-sub tervalidasi TASK-223. Read-only terhadap master: hanya dipakai
# untuk representasi renderer, bukan mengubah perilaku single-target.
MULTI_SUB_REGISTRY = {
    "SARM-DAERAH-10-018": [
        {"bidang_kode": "O", "sub_urusan": "Lalu Lintas dan Angkutan Jalan (LLAJ)"},
        {"bidang_kode": "O", "sub_urusan": "Pelayaran"},
        {"bidang_kode": "O", "sub_urusan": "Penerbangan"},
    ],
    "SARM-DAERAH-10-020": [
        {"bidang_kode": "AA", "sub_urusan": "Sarana Pertanian"},
        {"bidang_kode": "Y", "sub_urusan": "Pengembangan SDM Masyarakat Kelautan dan Perikanan"},
    ],
    "SARM-DAERAH-14-033": [
        {"bidang_kode": "CC", "sub_urusan": "Mineral dan Batubara"},
        {"bidang_kode": "CC", "sub_urusan": "Energi Baru Terbarukan"},
    ],
}


def resolve_multi_sub(rec):
    """Daftar pasangan (bidang_kode, sub_urusan) eksplisit untuk record multi-sub.

    Presedensi: field `sub_urusan_multi` > `naskah_asli_ref.sub_urusan_list` >
    registry multi-sub tervalidasi. Daftar kosong berarti single-target.
    """
    raw = rec.get("sub_urusan_multi")
    ref = rec.get("naskah_asli_ref") if isinstance(rec.get("naskah_asli_ref"), dict) else {}
    if not raw:
        raw = ref.get("sub_urusan_list")
    if not raw:
        raw = MULTI_SUB_REGISTRY.get(rec.get("id_usulan"))
    default_kode = str(ref.get("bidang_kode") or "").strip().upper() or None
    pairs = []
    for item in raw or []:
        if isinstance(item, str):
            pairs.append({"bidang_kode": default_kode, "sub_urusan": item})
        elif isinstance(item, dict) and item.get("sub_urusan"):
            kode = str(item.get("bidang_kode") or default_kode or "").strip().upper() or None
            pairs.append({"bidang_kode": kode, "sub_urusan": item["sub_urusan"]})
    return pairs


def action_label(tipe):
    emoji, label = TIPE_AKSI.get((tipe or "").upper(), ("🔄", "Modifikasi"))
    return f"{emoji} **{label}**"


def verif_cell(rec, meta_map):
    m = meta_map.get(rec.get("dokumen_sumber"), {})
    instansi = m.get("instansi") or rec.get("asal_instansi") or "—"
    parts = [f"**{instansi}**"]
    if m.get("nomor_surat"):
        parts.append(f"📄 Surat: `{m['nomor_surat']}`")
    if m.get("tanggal_surat"):
        parts.append(f"📅 {m['tanggal_surat']}")
    # TASK-300: Prioritaskan tautan lokal teredaksi (/dokumen/{slug}.html) & Canvas PDF
    if m.get("local_doc"):
        slug = Path(m["local_doc"]).stem
        parts.append(f"[🔗 Naskah Dinas]({m['local_doc']}) · [📄 PDF Asli](/preview/canvas/{slug})")
    elif m.get("gdrive", "").startswith("http"):
        parts.append(f"[🔗 Naskah]({m['gdrive']})")
    parts.append(f"`ID: {rec.get('id_usulan', '—')}`")
    return "<br>".join(parts)


# ============================================================
# Kontrak peta presentasi strict (TASK-238)
# ============================================================
def old_bucket(old) -> str:
    """Ember tampilan matriks terbit (sebelum struktur strict)."""
    o = str(old or "").strip()
    if o.startswith("I ("):
        return "I"
    if o == "II":
        return "II"
    if o == "II-C":
        return "II-C"
    if o.startswith("III"):
        return "III"
    return "LAINNYA"


def norm_plain(text) -> str:
    """Normalisasi teks sumber: <br> -> newline, tag & penekanan dibuang."""
    t = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    t = re.sub(r"<\s*br\s*/?\s*>", "\n", t, flags=re.I)
    t = re.sub(r"<\s*/\s*(?:p|div|li|tr)\s*>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = t.replace("**", "").replace("*", "").replace("`", "")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\n[ \t]+", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def md_cell(text, empty="—", limit=None) -> str:
    """Teks polos -> sel Markdown (newline jadi <br>, pipa di-escape)."""
    t = norm_plain(text)
    if not t:
        return empty
    if limit and len(t) > limit:
        t = truncate(t, limit)
    return clean_cell(t)


def md_naskah_cell(text, empty="—", limit=None) -> str:
    """Sel Markdown untuk naskah hukum: reflow + hierarki + hanging indent."""
    return naskah_hukum.md_cell(text, empty=empty, limit=limit)


def free_html(text) -> str:
    """Teks naskah -> fragmen HTML aman (kartu/heading di luar tabel)."""
    return naskah_hukum.normalize_html(str(text or ""))


def raw_cell_html(text) -> str:
    """Panel lipat (mis. Kolom asli): reflow + hierarki tanpa mengubah substansi."""
    return naskah_hukum.normalize_html(str(text or ""))


def load_strict_map(path=STRICT_MAP):
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{n} bukan JSON sah: {exc}") from exc
    return rows


def validate_strict(rows, records):
    """Kontrak data 238-A: 778 ID unik, presentasi/alasan/lokus terisi.

    Gate I/II: hanya teks normatif, tanpa fallback dan tanpa `*Rekomendasi:*`.
    """
    errors = []
    ids = [r.get("id_usulan") for r in rows]
    dup = sorted(k for k, v in Counter(ids).items() if v > 1)
    if dup:
        errors.append(f"{len(dup)} ID duplikat: {dup[:5]}")

    active = {r.get("id_usulan") for r in records}
    missing = sorted(active - set(ids))
    extra = sorted(set(ids) - active)
    if missing:
        errors.append(f"{len(missing)} record aktif tidak ada di peta: {missing[:5]}")
    if extra:
        errors.append(f"{len(extra)} ID peta bukan record aktif: {extra[:5]}")

    by_id = {r.get("id_usulan"): r for r in records}
    for row in rows:
        rid = row.get("id_usulan")
        section = row.get("section") or row.get("presentasi")
        if section not in STRICT_LABEL:
            errors.append(f"{rid}: section tidak sah ({section!r})")
            continue
        if row.get("presentasi") and row.get("presentasi") != section:
            errors.append(f"{rid}: presentasi != section")
        if not str(row.get("alasan") or "").strip():
            errors.append(f"{rid}: alasan kosong")
        if not str(row.get("lokus") or "").strip():
            errors.append(f"{rid}: lokus kosong")
        if section in STRICT_BAGIAN_I:
            teks = str(row.get("teks_bersih") or by_id.get(rid, {}).get("usulan_norma_baru") or "")
            if not norm_plain(teks):
                errors.append(f"{rid}: I/II tanpa teks normatif")
            if "*Rekomendasi:*" in teks:
                errors.append(f"{rid}: teks normatif memuat '*Rekomendasi:*'")

    if errors:
        raise ValueError("Kontrak peta strict gagal:\n- " + "\n- ".join(errors))

    counts = Counter(row.get("section") for row in rows)
    return {
        "total": len(rows),
        "unique": len(set(ids)),
        "sections": {key: counts.get(key, 0) for key, _ in STRICT_SECTIONS},
    }


# ============================================================
# Render strict (TASK-238)
# ============================================================
K_INTRO = {
    "K3_HARMONISASI_KLARIFIKASI": (
        "⚖️ BAGIAN K3 — HARMONISASI HUKUM & SINKRONISASI REGULASI (UJI MATERI MK & PERATURAN PERUNDANG-UNDANGAN)",
        "Telaah harmonisasi vertikal/horizontal, rujukan keselarasan regulasi sektoral, putusan Mahkamah Konstitusi, "
        "serta materi muatan yang memerlukan klarifikasi kebijakan sebelum diformulasikan ke dalam draf norma.",
    ),
    "K4_STATUS_TINDAK_LANJUT": (
        "🗂️ BAGIAN K4 — STATUS REKOMENDASI & TINDAK LANJUT REGULASI",
        "Inventarisasi materi muatan dengan rekomendasi tetap dipertahankan, restrukturisasi kewenangan sub-urusan, "
        "relokasi pengaturan, maupun materi yang memerlukan pendalaman data empiris lebih lanjut. Seluruh aspirasi "
        "tetap terakomodasi dalam kerangka akuntabilitas publik (Zero-Entity-Loss).",
    ),
}


def _pasal_of(row, rec):
    m = re.match(r"\s*Pasal\s+(\d+)", norm_plain(row.get("lokus")), re.I)
    if m:
        return int(m.group(1))
    pasal, _ = extract_pasal(rec.get("rujukan_pasal"))
    return pasal


def _pasal_lokus_cell(row):
    text = norm_plain(row.get("lokus"))
    m = re.match(r"Pasal\s+(\d+)\s*\((.*)\)\s*$", text, re.I | re.S)
    if m:
        return f"**Pasal {m.group(1)}**<br><em>{md_naskah_cell(m.group(2))}</em>"
    return md_naskah_cell(text)


def _norma_cell(row, rec):
    """I/II: hanya rumusan normatif. Tanpa fallback rekomendasi/kewenangan."""
    return md_naskah_cell(row.get("teks_bersih") or rec.get("usulan_norma_baru"))


ANCHOR_PREFIX = {
    "I_REDLINE_BATANG": "i",
    "II_REDLINE_LAMPIRAN": "ii",
    "K1_KAJIAN_EKSPLISIT": "k1",
    "K2_KAJIAN_PERMASALAHAN": "k2",
    "K3_HARMONISASI_KLARIFIKASI": "k3",
    "K4_STATUS_TINDAK_LANJUT": "k4",
}
REF_RE = re.compile(
    r"(Sesuai usulan(?:(?:\s|<br\s*/?>)+pada)?(?:\s|<br\s*/?>)+"
    r"(BAB\s+[IVXLC]+|Pasal\s+\d+)(?:(?:\s|<br\s*/?>)+di\s?atas)?)", re.I)


def build_ref_targets(rows, by_id, first_order):
    """Peta rujukan internal: baris pertama per dokumen dan per (dokumen, pasal)."""
    prefix = {r["id_usulan"]: ANCHOR_PREFIX.get(r["section"], "") for r in rows}
    by_row = {r["id_usulan"]: r for r in rows}
    first_of_doc, pasal_of_doc = {}, {}
    for rid in first_order:
        doc = by_id[rid].get("dokumen_sumber")
        if not doc:
            continue
        first_of_doc.setdefault(doc, rid)
        pasal = _pasal_of(by_row[rid], by_id[rid])
        if pasal is not None:
            pasal_of_doc.setdefault((doc, pasal), rid)
    return {"prefix": prefix, "first": first_of_doc, "pasal": pasal_of_doc}


def link_refs(text, doc, current_rid, targets):
    """Ubah rujukan '(Sesuai usulan pada BAB I diatas)' menjadi tautan internal."""
    def repl(m):
        label, ref = m.group(1), m.group(2)
        target = None
        num = re.search(r"Pasal\s+(\d+)", ref, re.I)
        if num:
            target = targets["pasal"].get((doc, int(num.group(1))))
        if not target:
            target = targets["first"].get(doc)
        if not target or target == current_rid:
            return label
        prefix = targets["prefix"].get(target, "")
        if not prefix:
            return label
        return (f'<a class="ref-internal" href="#{prefix}-{target}" '
                f'title="Menuju {target}">{label}</a>')
    return REF_RE.sub(repl, text)


def lampiran_lokus_cell(row, rec, kode, bidang_map):
    text = norm_plain(row.get("lokus"))
    bidang, _, sub = text.partition(" / ")
    parts = [f"<strong>{md_naskah_cell(bidang)}</strong>"]
    subs = bidang_map.get(kode, {}).get("subs", [])
    sub_idx_map = {norm_sub(s["nama"]): (i + 1, s["nama"]) for i, s in enumerate(subs)}
    sub_obj = lookup_sub(rec, kode, bidang_map)
    if sub_obj and norm_sub(sub_obj["nama"]) in sub_idx_map:
        s_no, s_nama = sub_idx_map[norm_sub(sub_obj["nama"])]
        parts.append(f'<span class="k1-kode" title="Sub-Urusan Kanonik #{s_no} pada Huruf {html.escape(kode)}">'
                     f'Sub #{s_no}: {html.escape(s_nama)}</span>')
    if sub:
        parts.append(md_naskah_cell(sub))
    multi = resolve_multi_sub(rec)
    if multi:
        lines = []
        for item in multi:
            mk = item["bidang_kode"] or kode
            msub = _find_sub_by_name(bidang_map, mk, item["sub_urusan"])
            label = msub["nama"] if msub else item["sub_urusan"]
            suffix = "" if mk == kode else f" <em>(lintas bidang {mk})</em>"
            lines.append(f"• **{clean_cell(label)}**{suffix}")
        parts.append("<br>".join(lines))
    return "<br>".join(parts)


def _baseline_level(label, teks, limit=600):
    """Satu tingkat kewenangan baseline: label tebal + naskah ber-hierarki."""
    body = md_naskah_cell(teks, empty="—", limit=limit) if norm_plain(teks) else "—"
    return f"**[{label}]** {body}"


def lampiran_baseline_cell(rec, kode, bidang_map):
    multi = resolve_multi_sub(rec)
    if multi:
        teks = []
        for item in multi:
            msub = _find_sub_by_name(bidang_map, item["bidang_kode"] or kode, item["sub_urusan"])
            if msub:
                teks.append("<br><br>".join(
                    _baseline_level(lvl, msub["teks_levels"][lvl])
                    for lvl in ("pusat", "provinsi", "kab_kota")))
        return ("<br><br>".join(teks) if teks
                else "— *(tidak ada klausul eksisting yang identik)*")
    sub = lookup_sub(rec, kode, bidang_map)
    if sub:
        return "<br><br>".join(
            _baseline_level(lvl, sub["teks_levels"][lvl], limit=500)
            for lvl in ("pusat", "provinsi", "kab_kota"))
    return "— *(tidak ada klausul eksisting yang identik)*"


K1_TINGKAT = ("pusat", "provinsi", "kab_kota")
K1_TINGKAT_LABEL = {"pusat": "Pusat", "provinsi": "Provinsi", "kab_kota": "Kabupaten/Kota"}
K1_STATUS_LABEL = {
    "EKSPLISIT-PASAL": "eksplisit pasal",
    "INFERENSI-BIDANG": "inferensi bidang",
    "TANPA-LOKUS": "tanpa lokus",
}
K1_TARGET_PREFIX = (
    ("kab_kota", re.compile(r"^\s*kabupaten\s*/\s*kota\b\s*:", re.I)),
    ("provinsi", re.compile(r"^\s*provinsi\b\s*:", re.I)),
    ("pusat", re.compile(r"^\s*(?:pemerintah\s+)?pusat\b\s*:", re.I)),
)
K1_UU23 = re.compile(r"(?:UU|Undang[- ]Undang)\s*(?:Nomor\s*)?23(?:\s*Tahun\s*2014|/2014)", re.I)
K1_PASAL = re.compile(r"Pasal\s+(\d+[A-Z]?)", re.I)
K1_CUE = re.compile(r"\b(perubahan|diubah|mengubah|disempurnakan|revisi)\b", re.I)
K1_TEXT_FIELDS = ("bunyi_rekomendasi_saran", "usulan_norma_baru", "pokok_masalah",
                  "substansi_sumber", "keterangan")


def k1_explicit_pasal(rec):
    """Pasal sasaran hanya bila UU 23/2014 dan kata kerja perubahan berdekatan."""
    text = norm_plain(" ".join(str(rec.get(f) or "") for f in K1_TEXT_FIELDS))
    found = set()
    for m in K1_UU23.finditer(text):
        window = text[max(0, m.start() - 80):m.end() + 80]
        if not K1_CUE.search(window):
            continue
        found.update(K1_PASAL.findall(window))
    return sorted(found, key=lambda x: (int(re.sub(r"\D", "", x) or 0), x))


def k1_target_levels(rec):
    """Tingkat yang disorong: prefiks eksplisit, lalu field kewenangan_*."""
    levels = set()
    for field in ("bunyi_rekomendasi_saran", "usulan_norma_baru"):
        for line in norm_plain(rec.get(field)).split("\n"):
            for level, rx in K1_TARGET_PREFIX:
                if rx.match(line):
                    levels.add(level)
    if levels:
        return levels
    return {lvl for lvl in K1_TINGKAT if meaningful(rec.get(f"kewenangan_{lvl}"))}


def k1_lokus(rec, canon_norm, bidang_map):
    pasal = k1_explicit_pasal(rec)
    bidang = meaningful(rec.get("bidang_urusan"))
    kode = canon_norm.get(norm_key(bidang)) if bidang else None
    ent = bidang_map.get(kode) if kode else None
    status = ("EKSPLISIT-PASAL" if pasal
              else "INFERENSI-BIDANG" if ent else "TANPA-LOKUS")
    return {"status": status, "pasal": pasal, "kode": kode if ent else None,
            "nama": ent["nama"] if ent else "", "sub": meaningful(rec.get("sub_bidang_urusan")),
            "tipe": meaningful(norm_plain(action_label(rec.get("tipe_perubahan"))))}


def _k1_items(text):
    items = [x.strip() for x in re.split(r"<br\s*/?>", str(text or "")) if x.strip()]
    return [x for x in items if x not in ("—", "-")]


def _eksisting_subs(ent, shown, targets, only_sub=None):
    out = []
    for sub in ent["subs"]:
        if only_sub and norm_sub(sub["nama"]) != norm_sub(only_sub):
            continue
        levels = sub.get("teks_levels") or {}
        counts = " · ".join(
            f"{K1_TINGKAT_LABEL[lvl]} {len(_k1_items(levels.get(lvl)))} butir"
            if meaningful(levels.get(lvl)) else f"{K1_TINGKAT_LABEL[lvl]} belum diatur"
            for lvl in shown)
        if not any(meaningful(levels.get(lvl)) for lvl in K1_TINGKAT):
            out.append(f'<div class="k1-sub"><b>{html.escape(sub["nama"])}</b> '
                       f'<span class="k1-void">belum terpetakan di baseline</span></div>')
            continue
        shown_items = {lvl: _k1_items(levels.get(lvl)) for lvl in shown}
        if not any(shown_items.values()):
            out.append(f'<div class="k1-sub"><b>{html.escape(sub["nama"])}</b> '
                       f'<span class="k1-void">{counts}</span></div>')
            continue
        body = []
        for lvl in shown:
            items = shown_items[lvl]
            cls = "k1-tier k1-target" if lvl in targets else "k1-tier"
            label = K1_TINGKAT_LABEL[lvl]
            content = ("".join(raw_cell_html(item) for item in items) if items
                       else '<span class="k1-void">belum diatur</span>')
            body.append(f'<div class="{cls}"><span class="k1-tier-n">{label}</span> {content}</div>')
        out.append(f'<div class="k1-sub"><b>{html.escape(sub["nama"])}</b>'
                   f'<div class="k1-subsum">{counts}</div>'
                   f'<details class="k1-details"><summary>butir lengkap</summary>'
                   f'{"".join(body)}</details></div>')
    return "".join(out)


def k1_eksisting_cell(lokus, rec, bidang_map):
    ent = bidang_map.get(lokus["kode"]) if lokus["kode"] else None
    if not ent:
        return '<span class="k1-void">bidang tidak terpetakan di baseline</span>'
    targets = k1_target_levels(rec)
    shown = ([lvl for lvl in K1_TINGKAT if lvl in targets] if len(targets) == 1
             else list(K1_TINGKAT))
    return _eksisting_subs(ent, shown, targets)


def k1_pertimbangan_cell(rec):
    parts = []
    bunyi = meaningful(rec.get("bunyi_rekomendasi_saran"))
    usulan = meaningful(rec.get("usulan_norma_baru"))
    if bunyi:
        parts.append(f'<p><b>Pertimbangan:</b> {free_html(rec.get("bunyi_rekomendasi_saran"))}</p>')
    elif usulan:
        parts.append(f'<p><b>Usulan:</b> {free_html(rec.get("usulan_norma_baru"))}</p>')
    pokok = meaningful(rec.get("pokok_masalah"))
    if pokok:
        parts.append(f'<p><b>Pokok masalah:</b> {free_html(rec.get("pokok_masalah"))}</p>')
    keterangan = meaningful(rec.get("keterangan"))
    if keterangan:
        parts.append(f'<p><b>Keterangan:</b> {free_html(rec.get("keterangan"))}</p>')
    substansi = meaningful(rec.get("substansi_sumber"))
    if substansi:
        basis = " ".join(norm_plain(rec.get(f)) for f in
                         ("bunyi_rekomendasi_saran", "usulan_norma_baru", "pokok_masalah",
                          "keterangan")).lower()
        if norm_plain(substansi).lower() not in basis:
            parts.append(f'<p><b>Substansi sumber:</b> {free_html(rec.get("substansi_sumber"))}</p>')
    kolom = norm_plain(rec.get("kolom_tambahan"))
    if kolom:
        parts.append(f'<details class="k1-asli"><summary>Kolom asli · {len(kolom):,} karakter</summary>'
                     f'<div class="k1-kolom">{raw_cell_html(rec.get("kolom_tambahan"))}</div></details>')
    return "".join(parts) or '<span class="k1-void">tidak ada uraian</span>'


def k1_sumber_cell(rec, meta_map):
    meta = meta_map.get(rec.get("dokumen_sumber"), {})
    instansi = meaningful(meta.get("instansi") or rec.get("asal_instansi")) or "—"
    out = [f'<p><b>{html.escape(instansi)}</b></p>']
    for label, key in (("Surat", "nomor_surat"), ("Tanggal", "tanggal_surat"),
                       ("Penandatangan", "penandatangan")):
        val = meaningful(meta.get(key))
        if key == "penandatangan":
            val = clean_pii_text(val)
        if val:
            out.append(f'<p class="k1-src-line">{label}: {html.escape(val)}</p>')
    lokasi = meaningful(rec.get("halaman_sumber"))
    if lokasi:
        out.append(f'<p class="k1-src-line">Lokasi sumber: {html.escape(lokasi)}</p>')
    # TASK-300: Prioritaskan tautan lokal teredaksi (/dokumen/{slug}.html) & Canvas PDF
    if meta.get("local_doc"):
        slug = Path(meta["local_doc"]).stem
        out.append(f'<p><a href="{html.escape(meta["local_doc"])}">🔗 Naskah Dinas</a> · <a href="/preview/canvas/{html.escape(slug)}" target="_blank" rel="noopener noreferrer">📄 PDF Asli</a></p>')
    elif str(meta.get("gdrive", "")).startswith("http"):
        out.append(f'<p><a href="{html.escape(meta["gdrive"])}">🔗 Naskah sumber</a></p>')
    out.append(f'<p><code class="k1-id">ID: {html.escape(str(rec.get("id_usulan")))}</code></p>')
    return "".join(out)


def k1_no_cell(idx, row):
    parts = [f'<span class="k1-no">K1-{idx:03d}</span>',
             '<span class="k1-badge">KAJIAN · non-normatif</span>']
    alasan = meaningful(row.get("alasan"))
    if alasan:
        parts.append(f'<span class="k1-reason">{html.escape(alasan)}</span>')
    return "".join(parts)


def k1_lokus_cell(lokus):
    if lokus["status"] == "TANPA-LOKUS":
        out = ['<div class="k1-lokus"><span class="k1-void">TANPA LOKUS</span></div>']
    else:
        head = (f'<span class="k1-kode">{html.escape(lokus["kode"])}</span> '
                if lokus["kode"] else "")
        out = [f'<div class="k1-lokus">{head}<b>{html.escape(lokus["nama"])}</b></div>']
        if lokus["pasal"]:
            out.append(f'<div class="k1-pasal">Pasal {", ".join(lokus["pasal"])}</div>')
        if lokus["sub"]:
            out.append(f'<div class="k1-sub-label">Label pengusul: '
                       f'<em>“{html.escape(lokus["sub"])}”</em></div>')
    if lokus["tipe"]:
        out.append(f'<div class="k1-tipe">{html.escape(lokus["tipe"])}</div>')
    out.append(f'<div class="k1-status">{html.escape(K1_STATUS_LABEL[lokus["status"]])}</div>')
    return "".join(out)


def k2_lokus_parts(row):
    raw = norm_plain(row.get("lokus"))
    if not raw or raw in ("—", "-"):
        return {"jenis": "tanpa", "teks": ""}
    m = re.match(r"(?i)^Pasal\s+(\d+)[A-Z]?\b", raw)
    if m:
        return {"jenis": "pasal", "nomor": int(m.group(1)), "teks": raw}
    if raw.strip().lower().rstrip(".:") in ("preamble", "menimbang", "mengingat", "konsiderans"):
        return {"jenis": "preamble", "teks": raw}
    if raw.strip().lower().rstrip(".:") in ("dokumen", "deskripsi bagian dokumen"):
        return {"jenis": "dokumen", "teks": raw}
    m = re.match(r"(?i)^(BAB\s+[IVXLC]+[A-Z]*)\b(.*)$", raw)
    if m:
        return {"jenis": "bab", "bab": m.group(1).upper(), "teks": raw}
    if raw.upper().startswith("LAMPIRAN UU 23"):
        return {"jenis": "lampiran-meta", "teks": raw}
    if raw.upper().startswith("LAMPIRAN"):
        return {"jenis": "lampiran", "teks": raw}
    teks = raw
    if len(teks) > 90 and ":" in teks:
        teks = teks.split(":", 1)[0].strip()

    def squash(x):
        return re.sub(r"[^A-Z0-9]", "", x.upper())

    if " — " in teks:
        kiri, kanan = teks.split(" — ", 1)
        if squash(kiri) == squash(kanan):
            teks = kiri
    return {"jenis": "bidang", "teks": teks}


def _pasal_eksisting_cell(nomor, pasal_map):
    raw = pasal_map.get(nomor)
    teks = norm_plain(raw)
    if not teks:
        return '<span class="k1-void">teks pasal tidak ditemukan</span>'
    body = naskah_hukum.normalize_html(raw)
    return (f'<div class="k1-subsum">Pasal {nomor} · {len(teks):,} karakter</div>'
            f'<details class="k1-details"><summary>teks pasal lengkap</summary>'
            f'<div class="k1-pasal-teks">{body}</div></details>')


def _bab_eksisting_cell(parts, bab_pasal):
    nums = bab_pasal.get(parts.get("bab"), [])
    if not nums:
        return '<span class="k1-void">lokus BAB — daftar pasal tidak tersedia</span>'
    return (f'<div class="k1-subsum">BAB ini memuat {len(nums)} pasal</div>'
            f'<details class="k1-details"><summary>daftar pasal</summary>'
            f'<div>Pasal {", ".join(str(n) for n in nums)}</div></details>')


def _k2_bidang_cell(teks, bidang_map, canon_norm):
    head = teks.split(" / ")[0].strip()
    kode = canon_norm.get(norm_key(head))
    ent = bidang_map.get(kode) if kode else None
    if not ent:
        return '<span class="k1-void">bidang tidak terpetakan di baseline</span>'
    only = teks.split(" / ", 1)[1].strip() if " / " in teks else None
    if only:
        only = re.sub(r"(?i)^sub\s+urusan\s+", "", only)
    out = _eksisting_subs(ent, list(K1_TINGKAT), set(), only_sub=only) if only else ""
    return out or _eksisting_subs(ent, list(K1_TINGKAT), set())


def _preamble_eksisting_cell(parts, preamble):
    if not preamble:
        return '<span class="k1-void">Preamble — bukan pasal/BAB/bidang</span>'
    key = parts["teks"].strip().lower().rstrip(".:")
    wanted = ["menimbang", "mengingat"] if key in ("preamble", "konsiderans") else [key]
    out = []
    for name in wanted:
        items = preamble.get(name) or []
        if not items:
            continue
        body = "".join(raw_cell_html(item) for item in items)
        out.append(f'<div class="k1-subsum">{name.title()} · {len(items)} butir</div>'
                   f'<details class="k1-details"><summary>teks {name}</summary>'
                   f'<div class="k1-pasal-teks">{body}</div></details>')
    return "".join(out) or '<span class="k1-void">Preamble — bukan pasal/BAB/bidang</span>'


def _lampiran_meta_cell(bidang_map):
    entries = [(k, v["nama"], len(v["subs"])) for k, v in bidang_map.items() if not v.get("is_new")]
    total = sum(n for _, _, n in entries)
    items = "<br>".join(f"{kode} · {nama} ({n} sub-urusan)" for kode, nama, n in entries)
    return (f'<div class="k1-subsum">Lampiran UU 23/2014 · {len(entries)} bidang · '
            f'{total} sub-urusan</div>'
            f'<details class="k1-details"><summary>daftar bidang</summary>'
            f'<div>{items}</div></details>')


def k2_eksisting_cell(parts, bidang_map, canon_norm, pasal_map, bab_pasal, preamble=None):
    if parts["jenis"] == "pasal":
        return _pasal_eksisting_cell(parts["nomor"], pasal_map)
    if parts["jenis"] == "bab":
        return _bab_eksisting_cell(parts, bab_pasal)
    if parts["jenis"] == "bidang":
        return _k2_bidang_cell(parts["teks"], bidang_map, canon_norm)
    if parts["jenis"] == "preamble":
        return _preamble_eksisting_cell(parts, preamble)
    if parts["jenis"] == "dokumen":
        return '<span class="k1-void">Deskripsi bagian dokumen — bukan pasal/BAB/bidang</span>'
    if parts["jenis"] == "lampiran-meta":
        return _lampiran_meta_cell(bidang_map)
    if parts["jenis"] == "lampiran":
        return '<span class="k1-void">lokus lampiran — tidak ada teks eksisting tunggal</span>'
    return '<span class="k1-void">TANPA LOKUS</span>'


def k2_lokus_cell(parts, row):
    if parts["jenis"] == "tanpa":
        out = ['<div class="k1-lokus"><span class="k1-void">TANPA LOKUS</span></div>']
    else:
        out = [f'<div class="k1-lokus"><b>{html.escape(parts["teks"])}</b></div>']
    tipe = meaningful(norm_plain(action_label(row.get("tipe"))))
    if tipe and row.get("reason") not in ("BUKAN_USULAN", "TANPA_USULAN"):
        out.append(f'<div class="k1-tipe">{html.escape(tipe)}</div>')
    status = meaningful(row.get("lokus_status"))
    if status:
        out.append(f'<div class="k1-status">{html.escape(status)}</div>')
    return "".join(out)


def k2_kajian_cell(rec):
    pokok = meaningful(rec.get("pokok_masalah"))
    usulan = meaningful(rec.get("usulan_norma_baru"))
    keterangan = meaningful(rec.get("keterangan"))
    substansi = meaningful(rec.get("substansi_sumber"))
    pok_n, us_n, ket_n = (norm_plain(x).lower() for x in (pokok, usulan, keterangan))
    parts = []
    if pokok:
        parts.append(("Pokok masalah", free_html(rec.get("pokok_masalah"))))
    if usulan and us_n != pok_n and not (pok_n and us_n in pok_n):
        parts.append(("Usulan/kajian", free_html(rec.get("usulan_norma_baru"))))
    if keterangan and ket_n not in (pok_n + " " + us_n):
        parts.append(("Keterangan", free_html(rec.get("keterangan"))))
    basis = " ".join(x for x in (pok_n, us_n, ket_n) if x)
    if substansi and norm_plain(substansi).lower() not in basis:
        parts.append(("Substansi sumber", free_html(rec.get("substansi_sumber"))))
    kolom = norm_plain(rec.get("kolom_tambahan"))
    if kolom:
        parts.append(("Kolom asli", f'<details class="k1-asli">'
                      f'<summary>{len(kolom):,} karakter</summary>'
                      f'<div class="k1-kolom">{raw_cell_html(rec.get("kolom_tambahan"))}'
                      f'</div></details>'))
    if not parts:
        return '<span class="k1-void">tidak ada uraian</span>'
    return "".join(f'<p><b>{label}:</b> {val}</p>' for label, val in parts)


def k3_content_cell(rec):
    pokok = meaningful(rec.get("pokok_masalah"))
    usulan = meaningful(rec.get("usulan_norma_baru"))
    keterangan = meaningful(rec.get("keterangan"))
    substansi = meaningful(rec.get("substansi_sumber"))
    pok_n, us_n, ket_n, sub_n = (norm_plain(x).lower()
                                 for x in (pokok, usulan, keterangan, substansi))
    parts = []
    if usulan:
        parts.append(("Harmonisasi/Klarifikasi", free_html(rec.get("usulan_norma_baru"))))
    if pokok and pok_n not in (us_n + " " + ket_n):
        parts.append(("Pokok masalah", free_html(rec.get("pokok_masalah"))))
    if keterangan and ket_n not in (us_n + " " + pok_n):
        parts.append(("Keterangan", free_html(rec.get("keterangan"))))
    basis = " ".join(x for x in (us_n, pok_n, ket_n) if x)
    if substansi and sub_n not in basis:
        parts.append(("Substansi sumber", free_html(rec.get("substansi_sumber"))))
    kolom = norm_plain(rec.get("kolom_tambahan"))
    if kolom:
        parts.append(("Kolom asli", f'<details class="k1-asli">'
                      f'<summary>{len(kolom):,} karakter</summary>'
                      f'<div class="k1-kolom">{raw_cell_html(rec.get("kolom_tambahan"))}'
                      f'</div></details>'))
    if not parts:
        return '<span class="k1-void">tidak ada uraian</span>'
    return "".join(f'<p><b>{label}:</b> {val}</p>' for label, val in parts)


def k4_content_cell(rec):
    keterangan = meaningful(rec.get("keterangan"))
    usulan = meaningful(rec.get("usulan_norma_baru"))
    pokok = meaningful(rec.get("pokok_masalah"))
    substansi = meaningful(rec.get("substansi_sumber"))
    ket_n, us_n, pok_n, sub_n = (norm_plain(x).lower()
                                 for x in (keterangan, usulan, pokok, substansi))
    parts = []
    if keterangan and ket_n not in (us_n + " " + pok_n):
        parts.append(("Tindak lanjut", free_html(rec.get("keterangan"))))
    if usulan:
        parts.append(("Substansi", free_html(rec.get("usulan_norma_baru"))))
    if pokok and pok_n not in (us_n + " " + ket_n):
        parts.append(("Pokok masalah", free_html(rec.get("pokok_masalah"))))
    basis = " ".join(x for x in (us_n, ket_n, pok_n) if x)
    if substansi and sub_n not in basis:
        parts.append(("Catatan sumber", free_html(rec.get("substansi_sumber"))))
    kolom = norm_plain(rec.get("kolom_tambahan"))
    if kolom:
        parts.append(("Kolom asli", f'<details class="k1-asli">'
                      f'<summary>{len(kolom):,} karakter</summary>'
                      f'<div class="k1-kolom">{raw_cell_html(rec.get("kolom_tambahan"))}'
                      f'</div></details>'))
    if not parts:
        return '<span class="k1-void">tidak ada tindak lanjut</span>'
    return "".join(f'<p><b>{label}:</b> {val}</p>' for label, val in parts)


def kajian_no_cell(idx, row, prefix):
    parts = [f'<span class="k1-no">{prefix.upper()}-{idx:03d}</span>',
             '<span class="k1-badge">KAJIAN · non-normatif</span>']
    alasan = meaningful(row.get("alasan"))
    if alasan:
        parts.append(f'<span class="k1-reason">{html.escape(alasan)}</span>')
    badge = meaningful(row.get("badge"))
    if badge:
        parts.append(f'<span class="k1-reason">{html.escape(badge)}</span>')
    return "".join(parts)


def resolve_row_urusan(row, rec, canon_norm, bidang_map) -> str:
    """Kembalikan kode urusan ('A'..'FF' atau 'LINTAS') untuk baris lampiran/urusan, atau '' untuk Batang Tubuh."""
    if row.get("urusan_kode"):
        uk = str(row["urusan_kode"]).strip().upper()
        return "" if uk == "BT" else uk
    sec = row.get("section")
    if sec == "II_REDLINE_LAMPIRAN":
        kode, _ = resolve_bidang(rec, canon_norm, bidang_map)
        return kode or "LINTAS"
    if sec == "K1_KAJIAN_EKSPLISIT":
        lok = k1_lokus(rec, canon_norm, bidang_map)
        if lok["status"] == "INFERENSI-BIDANG" and lok["kode"]:
            return lok["kode"]
        return "LINTAS"
    p = k2_lokus_parts(row)
    if sec == "K2_KAJIAN_PERMASALAHAN":
        if p["jenis"] in ("pasal", "bab"):
            return ""
        teks = p["teks"].replace("\n", " ")
        m = re.search(r"HURUF\s+([A-Z]{1,2})\b", teks, re.I)
        if m:
            return m.group(1).upper()
        head = teks.split(" / ")[0].strip()
        return canon_norm.get(norm_key(head)) or "LINTAS"
    if sec == "K3_HARMONISASI_KLARIFIKASI":
        if p["jenis"] not in ("bidang", "lampiran"):
            return ""
        teks = p["teks"].replace("\n", " ")
        m = re.search(r"HURUF\s+([A-Z]{1,2})\b", teks, re.I)
        if m:
            return m.group(1).upper()
        head = teks.split(" / ")[0].strip()
        return canon_norm.get(norm_key(head)) or "LINTAS"
    if sec == "K4_STATUS_TINDAK_LANJUT":
        if p["jenis"] not in ("bidang", "lampiran", "lampiran-meta"):
            return ""
        teks = p["teks"].replace("\n", " ")
        m = re.search(r"HURUF\s+([A-Z]{1,2})\b", teks, re.I)
        if m:
            return m.group(1).upper()
        head = teks.split(" / ")[0].strip()
        kode, _ = resolve_bidang(rec, canon_norm, bidang_map)
        return canon_norm.get(norm_key(head)) or kode or "LINTAS"
    return ""


def resolve_related_urusan_bt(row, rec, canon_norm, bidang_map) -> str:
    """Untuk baris Batang Tubuh ('BT'), kembalikan kode urusan konkuren terkait ('A'..'FF') bila ada."""
    if row.get("related_urusan"):
        return str(row["related_urusan"]).strip().upper()
    if resolve_row_urusan(row, rec, canon_norm, bidang_map):
        return ""
    bv = norm_key(rec.get("bidang_urusan"))
    bk = canon_norm.get(bv) or BIDANG_ALIAS.get(bv)
    if not bk:
        bk = infer_bidang_keyword(rec)
    if bk and bk in bidang_map:
        return bk
    return ""


def canonical_urusan_index(kode):
    """Indeks urutan kanonik 0..31 untuk Huruf A..FF, 32 untuk LINTAS, 99 lainnya."""
    idx = 0
    for kn in (1, 2, 3):
        for h in KLASTER_REGISTRY[kn]["huruf_list"]:
            if h == kode:
                return idx
            idx += 1
    if kode == "LINTAS":
        return 32
    return 99


def sub_urusan_sort_key(row, rec, kode, bidang_map):
    """Kunci urut kanonik baris Bagian II & K1 di dalam satu Bidang Urusan (Huruf A-FF).

    Mengelompokkan usulan dari berbagai K/L & Pemda yang menyasar Sub-Urusan yang
    sama secara berdampingan sesuai urutan Sub-Urusan resmi di Lampiran UU 23/2014.
    """
    subs = bidang_map.get(kode, {}).get("subs", [])
    sub_idx_map = {norm_sub(s["nama"]): i for i, s in enumerate(subs)}

    multi = resolve_multi_sub(rec)
    if multi:
        first_sub = norm_sub(multi[0].get("sub_urusan"))
        s_idx = sub_idx_map.get(first_sub, 800)
        return (1, s_idx, first_sub, row.get("id_usulan") or "")

    sub_obj = lookup_sub(rec, kode, bidang_map)
    if sub_obj:
        s_norm = norm_sub(sub_obj["nama"])
        s_idx = sub_idx_map.get(s_norm, 500)
        return (0, s_idx, s_norm, row.get("id_usulan") or "")

    raw_lokus = norm_plain(row.get("lokus") or "")
    _, _, lok_sub = raw_lokus.partition(" / ")
    raw_sub = norm_sub(lok_sub or rec.get("sub_bidang_urusan") or "")
    if raw_sub:
        best = _best_sub(subs, raw_sub)
        if best:
            b_norm = norm_sub(best["nama"])
            return (0, sub_idx_map.get(b_norm, 600), b_norm, row.get("id_usulan") or "")
        return (2, 900, raw_sub, row.get("id_usulan") or "")
    return (3, 999, "", row.get("id_usulan") or "")


def build_urusan_matrix_stats(rows, by_id, canon_norm, bidang_map):
    """Hitung sebaran 32 urusan konkuren + LINTAS di Bagian II dan K1–K4."""
    sec_key_map = {
        "II_REDLINE_LAMPIRAN": "II",
        "K1_KAJIAN_EKSPLISIT": "K1",
        "K2_KAJIAN_PERMASALAHAN": "K2",
        "K3_HARMONISASI_KLARIFIKASI": "K3",
        "K4_STATUS_TINDAK_LANJUT": "K4",
    }
    stats = {}
    for kn in (1, 2, 3):
        for h in KLASTER_REGISTRY[kn]["huruf_list"]:
            stats[h] = {
                "kode": h,
                "klaster": kn,
                "nama": KLASTER_REGISTRY[kn]["names"][h],
                "II": 0, "K1": 0, "K2": 0, "K3": 0, "K4": 0, "total": 0,
            }
    stats["LINTAS"] = {
        "kode": "LINTAS",
        "klaster": 0,
        "nama": "Lintas Bidang / Nomenklatur Baru",
        "II": 0, "K1": 0, "K2": 0, "K3": 0, "K4": 0, "total": 0,
    }
    for r in rows:
        sk = sec_key_map.get(r.get("section"))
        if not sk:
            continue
        rec = by_id[r["id_usulan"]]
        u = resolve_row_urusan(r, rec, canon_norm, bidang_map)
        if not u:
            continue
        if u not in stats:
            u = "LINTAS"
        stats[u][sk] += 1
        stats[u]["total"] += 1
    return stats


def render_urusan_nav_matrix(urusan_stats):
    """Render tabel Peta Sebaran & Navigasi Interaktif 32 Urusan Konkuren (II vs K1–K4)."""
    lines = [
        '<div class="urusan-matrix-panel" id="peta-klaster-urusan">',
        '<div class="um-header">',
        '<div class="um-title-wrap">',
        '<strong>🗺️ Peta Sebaran &amp; Navigasi Klaster 32 Urusan Konkuren (Bagian II vs K1–K4)</strong>',
        '<span class="um-subtitle">Klik <b>Nama Urusan</b> atau tombol <b>🗂️ Klaster Terpadu</b> '
        'untuk menyaring &amp; mengumpulkan seluruh materi urusan tersebut (II + K1 + K2 + K3 + K4) '
        'di layar baca. Klik angka pada kolom Bagian untuk langsung melompat ke irisan bagian terkait.</span>',
        '</div>',
        '</div>',
        '<table class="urusan-matrix-table">',
        '<thead><tr>',
        '<th scope="col">Kode</th>',
        '<th scope="col">Nama Urusan Pemerintahan</th>',
        '<th scope="col" title="Bagian II — Persandingan Norma Redline Lampiran">Bag. II<br><small>Redline</small></th>',
        '<th scope="col" title="Bagian K1 — Kajian Naratif &amp; Pertimbangan Akademik">Bag. K1<br><small>Akademik</small></th>',
        '<th scope="col" title="Bagian K2 — Inventarisasi Masalah &amp; Kewenangan Parsial">Bag. K2<br><small>Masalah</small></th>',
        '<th scope="col" title="Bagian K3 — Harmonisasi Regulasi Sektoral">Bag. K3<br><small>Harmonisasi</small></th>',
        '<th scope="col" title="Bagian K4 — Status Rekomendasi &amp; Tindak Lanjut">Bag. K4<br><small>Tindak Lanjut</small></th>',
        '<th scope="col" title="Gabungan seluruh butir Urusan di Bagian II, K1, K2, K3, dan K4">Klaster Terpadu<br><small>(II + K1..K4)</small></th>',
        '</tr></thead>',
        '<tbody>',
    ]

    def _cell(h, sec_code, val, tot):
        low = h.lower()
        if val > 0:
            href_map = {
                "II": f"#huruf-{low}" if h != "LINTAS" else "#bagian-ii",
                "K1": f"#k1-huruf-{low}" if h != "LINTAS" else "#k1-pasal",
                "K2": f"#k2-huruf-{low}" if h != "LINTAS" else "#k2-kelompok-b",
                "K3": f"#k3-huruf-{low}" if h != "LINTAS" else "#k3-huruf-lainnya",
                "K4": "#bagian-k4-status-tindak-lanjut",
            }
            return (f'<a href="{href_map[sec_code]}" class="um-cell-btn um-sec-{sec_code.lower()}" '
                    f'data-focus-urusan="{html.escape(h)}" data-jump-sec="{sec_code.lower()}" '
                    f'title="Tampilkan {val} butir {sec_code} pada Urusan {html.escape(h)}">{val}</a>')
        if sec_code == "II" and tot > 0 and h != "LINTAS":
            return (f'<span class="um-zero-warn" '
                    f'title="Nihil di Bagian II, namun terdapat {tot} butir usulan di K1–K4">0*</span>')
        return '<span class="um-zero">—</span>'

    grand = {"II": 0, "K1": 0, "K2": 0, "K3": 0, "K4": 0, "total": 0}
    for kn in (1, 2, 3):
        k_title = KLASTER_REGISTRY[kn]["title"]
        lines.append(f'<tr class="um-group-row"><td colspan="8">{html.escape(k_title)}</td></tr>')
        for h in KLASTER_REGISTRY[kn]["huruf_list"]:
            st = urusan_stats[h]
            nama = st["nama"]
            tot = st["total"]
            for k in grand:
                grand[k] += st[k]
            lines.append(f'<tr class="um-row" data-urusan-row="{html.escape(h)}">')
            lines.append(f'<td class="um-c-kode"><span class="k1-kode">{html.escape(h)}</span></td>')
            lines.append(
                f'<td class="um-c-nama">'
                f'<a href="#klaster-{h.lower()}" class="um-name-link" '
                f'data-focus-urusan="{html.escape(h)}" data-urusan-nama="{html.escape(nama)}" '
                f'title="Fokuskan tampilan ke seluruh {tot} butir Urusan {html.escape(nama)}">'
                f'{html.escape(nama)}</a></td>'
            )
            for sc in ("II", "K1", "K2", "K3", "K4"):
                lines.append(f'<td class="um-c-num">{_cell(h, sc, st[sc], tot)}</td>')
            lines.append(
                f'<td class="um-c-tot">'
                f'<button type="button" class="um-cluster-btn" '
                f'data-focus-urusan="{html.escape(h)}" data-urusan-nama="{html.escape(nama)}" '
                f'title="Kumpulkan seluruh {tot} butir Urusan {html.escape(nama)} dalam 1 tampilan">'
                f'🗂️ {tot} Butir ▸</button></td>'
            )
            lines.append('</tr>')

    st_l = urusan_stats.get("LINTAS")
    if st_l and st_l["total"] > 0:
        for k in grand:
            grand[k] += st_l[k]
        tot_l = st_l["total"]
        nama_l = st_l["nama"]
        lines.append('<tr class="um-group-row"><td colspan="8">🌐 KLASTER LINTAS BIDANG &amp; NOMENKLATUR BARU</td></tr>')
        lines.append('<tr class="um-row" data-urusan-row="LINTAS">')
        lines.append('<td class="um-c-kode"><span class="k1-kode">LINTAS</span></td>')
        lines.append(
            f'<td class="um-c-nama">'
            f'<a href="#klaster-lintas" class="um-name-link" '
            f'data-focus-urusan="LINTAS" data-urusan-nama="{html.escape(nama_l)}">'
            f'{html.escape(nama_l)}</a></td>'
        )
        for sc in ("II", "K1", "K2", "K3", "K4"):
            lines.append(f'<td class="um-c-num">{_cell("LINTAS", sc, st_l[sc], tot_l)}</td>')
        lines.append(
            f'<td class="um-c-tot">'
            f'<button type="button" class="um-cluster-btn" '
            f'data-focus-urusan="LINTAS" data-urusan-nama="{html.escape(nama_l)}">'
            f'🗂️ {tot_l} Butir ▸</button></td>'
        )
        lines.append('</tr>')

    lines.append(
        f'<tr class="um-total-row">'
        f'<td colspan="2"><b>Total Materi Lampiran 32 Urusan Konkuren</b></td>'
        f'<td class="um-c-num"><b>{grand["II"]}</b></td>'
        f'<td class="um-c-num"><b>{grand["K1"]}</b></td>'
        f'<td class="um-c-num"><b>{grand["K2"]}</b></td>'
        f'<td class="um-c-num"><b>{grand["K3"]}</b></td>'
        f'<td class="um-c-num"><b>{grand["K4"]}</b></td>'
        f'<td class="um-c-tot"><b>{grand["total"]} Butir</b></td>'
        f'</tr>'
    )
    lines += ['</tbody>', '</table>', '</div>']
    return lines


def render_urusan_xbanner(h, nama, st):
    """Pita navigasi silang per urusan di bawah heading Huruf A–FF Bagian II."""
    low = h.lower()
    tot = st["total"]
    pills = [
        f'<span class="ux-pill ux-ii">📜 Bag. II Redline: <b>{st["II"]}</b></span>'
    ]
    if st["K1"]:
        pills.append(
            f'<a href="#k1-huruf-{low}" class="ux-pill ux-k1" '
            f'data-focus-urusan="{html.escape(h)}" data-jump-sec="k1">'
            f'🔎 K1 Kajian Akademik: <b>{st["K1"]}</b></a>'
        )
    if st["K2"]:
        pills.append(
            f'<a href="#k2-huruf-{low}" class="ux-pill ux-k2" '
            f'data-focus-urusan="{html.escape(h)}" data-jump-sec="k2">'
            f'📚 K2 Masalah/Parsial: <b>{st["K2"]}</b></a>'
        )
    if st["K3"]:
        pills.append(
            f'<a href="#k3-huruf-{low}" class="ux-pill ux-k3" '
            f'data-focus-urusan="{html.escape(h)}" data-jump-sec="k3">'
            f'⚖️ K3 Harmonisasi: <b>{st["K3"]}</b></a>'
        )
    if st["K4"]:
        pills.append(
            f'<a href="#bagian-k4-status-tindak-lanjut" class="ux-pill ux-k4" '
            f'data-focus-urusan="{html.escape(h)}" data-jump-sec="k4">'
            f'🗂️ K4 Tindak Lanjut: <b>{st["K4"]}</b></a>'
        )
    action_btn = ""
    if tot > st["II"]:
        action_btn = (
            f'<button type="button" class="ux-focus-btn" '
            f'data-focus-urusan="{html.escape(h)}" data-urusan-nama="{html.escape(nama)}">'
            f'🗂️ Kumpulkan Semua Materi {html.escape(nama)} ({tot} Butir)</button>'
        )
    return (
        f'<div class="urusan-xbanner" data-urusan="{html.escape(h)}">'
        f'<div class="ux-left">'
        f'<span class="ux-label">📌 Klaster Urusan {html.escape(h)} ({tot} Butir):</span> '
        f'{"".join(pills)}'
        f'</div>'
        f'{action_btn}'
        f'</div>'
    )


def _render_kajian_subtable(items_with_idx, prefix, col4_label, content_fn, by_id,
                            bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble=None):
    label = html.escape(col4_label)
    lines = [
        '<table class="k1-table kajian-table">',
        '<thead><tr>',
        '<th scope="col">No</th>',
        '<th scope="col">Lokus Usulan</th>',
        '<th scope="col">Naskah Asli Eksisting UU 23/2014</th>',
        f'<th scope="col">{label}</th>',
        '<th scope="col">Pengusul &amp; Sumber Verifikasi</th>',
        '</tr></thead>',
        '<tbody>',
    ]
    for idx, row, parts in items_with_idx:
        rid = row["id_usulan"]
        rec = by_id[rid]
        u_kode = resolve_row_urusan(row, rec, canon_norm, bidang_map) or "BT"
        rel_u = resolve_related_urusan_bt(row, rec, canon_norm, bidang_map) if u_kode == "BT" else ""
        rel_attr = f' data-related-urusan="{html.escape(rel_u)}"' if rel_u else ""
        lines.append(f'<tr id="{prefix}-{idx:03d}" data-urusan="{html.escape(u_kode)}"{rel_attr}>')
        lines.append(f'<td class="k1-c1" data-label="No">'
                     f'<a id="{prefix}-{html.escape(rid)}"></a>'
                     f'{kajian_no_cell(idx, row, prefix)}</td>')
        lines.append(f'<td class="k1-c2" data-label="Lokus Usulan">'
                     f'{k2_lokus_cell(parts, row)}</td>')
        lines.append(f'<td class="k1-c3" data-label="Naskah Asli Eksisting UU 23/2014">'
                     f'{k2_eksisting_cell(parts, bidang_map, canon_norm, pasal_map, bab_pasal, preamble)}</td>')
        lines.append(f'<td class="k1-c4" data-label="{label}">'
                     f'{content_fn(rec)}</td>')
        lines.append(f'<td class="k1-c5" data-label="Pengusul &amp; Sumber Verifikasi">'
                     f'{k1_sumber_cell(rec, meta_map)}</td>')
        lines.append('</tr>')
    lines += ['</tbody>', '</table>', '']
    return lines


def kajian_table(rows, prefix, col4_label, content_fn, by_id, bidang_map, canon_norm,
                 meta_map, pasal_map, bab_pasal, preamble=None):
    order = {bab: i for i, bab in enumerate(bab_pasal)}

    def sort_key(row):
        p = k2_lokus_parts(row)
        if p["jenis"] == "pasal":
            return (0, p["nomor"], "")
        if p["jenis"] == "bab":
            return (1, order.get(p["bab"], 99), p["teks"])
        if p["jenis"] == "bidang":
            return (2, 0, p["teks"])
        if p["jenis"] in ("lampiran", "lampiran-meta"):
            return (3, 0, p["teks"])
        if p["jenis"] == "dokumen":
            return (4, 0, p["teks"])
        if p["jenis"] == "preamble":
            return (5, 0, p["teks"])
        return (6, 0, "")

    items_with_idx = []
    for idx, row in enumerate(sorted(rows, key=sort_key), 1):
        items_with_idx.append((idx, row, k2_lokus_parts(row)))
    return _render_kajian_subtable(items_with_idx, prefix, col4_label, content_fn, by_id,
                                  bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble)


def k2_table(k2_rows, by_id, bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble=None):
    order = {bab: i for i, bab in enumerate(bab_pasal)}

    def sort_key_bt(row):
        p = k2_lokus_parts(row)
        if p["jenis"] == "pasal":
            return (0, p["nomor"], "")
        if p["jenis"] == "bab":
            return (1, order.get(p["bab"], 99), p["teks"])
        return (2, 0, "")

    rows_bt = []
    rows_lampiran = []
    for r in k2_rows:
        p = k2_lokus_parts(r)
        if p["jenis"] in ("pasal", "bab"):
            rows_bt.append(r)
        else:
            rows_lampiran.append(r)

    # Kelompok A: Batang Tubuh (94 butir)
    items_a = []
    global_idx = 1
    for r in sorted(rows_bt, key=sort_key_bt):
        items_a.append((global_idx, r, k2_lokus_parts(r)))
        global_idx += 1

    # Kelompok B: Lampiran Urusan (22 butir)
    def get_lamp_kode(r):
        p = k2_lokus_parts(r)
        teks = p["teks"].replace("\n", " ")
        m = re.search(r"HURUF\s+([A-Z]{1,2})\b", teks, re.I)
        if m:
            return m.group(1).upper()
        head = teks.split(" / ")[0].strip()
        return canon_norm.get(norm_key(head)) or ""

    letter_order = ["C", "D", "J", "AA", "BB", "CC", "EE"]
    groups_b = defaultdict(list)
    for r in rows_lampiran:
        kd = get_lamp_kode(r)
        groups_b[kd].append(r)

    klaster_names = {}
    for kn in (1, 2, 3):
        klaster_names.update(KLASTER_REGISTRY[kn]["names"])

    items_b = {}
    for h in letter_order:
        raw_list = sorted(groups_b.get(h, []), key=lambda x: x["id_usulan"])
        h_items = []
        for r in raw_list:
            h_items.append((global_idx, r, k2_lokus_parts(r)))
            global_idx += 1
        if h_items:
            items_b[h] = h_items

    lines = []
    # Section Heading Kelompok A
    lines.append("### <a id='k2-kelompok-a'></a>📜 KELOMPOK A — INVENTARISASI PERMASALAHAN NORMA BATANG TUBUH (PASAL & BAB) (94 Butir Usulan)")
    lines.append("")
    lines.append("> Inventarisasi permasalahan pelaksanaan norma Batang Tubuh UU No. 23 Tahun 2014 "
                 "(47 butir pasal dan 47 butir penataan BAB). Materi muatan memotret kendala operasional "
                 "kelembagaan, tata kelola pemerintahan daerah, forum koordinasi pimpinan daerah, serta "
                 "pengaturan kepegawaian di lapangan.")
    lines.append("")
    lines.extend(_render_kajian_subtable(items_a, "k2", "Kajian Permasalahan", k2_kajian_cell, by_id,
                                        bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble))
    lines.append("---")
    lines.append("")

    # Section Heading Kelompok B
    lines.append("### <a id='k2-kelompok-b'></a>📑 KELOMPOK B — INVENTARISASI PERMASALAHAN PENYELENGGARAAN URUSAN PEMERINTAHAN KONKUREN (KENDALA IMPLEMENTASI & PENGATURAN KEWENANGAN PARSIAL) (22 Butir Usulan)")
    lines.append("")
    lines.append("> ℹ️ **Catatan Penjelasan Kedudukan Materi Muatan dan Dasar Pengelompokan:**  \n"
                 "> 1. **Keterbatasan Format Distribusi Kewenangan Antartingkatan Pemerintahan:** Materi muatan usulan belum memenuhi kriteria rumusan pembagian urusan konkuren secara berjenjang dan komprehensif (Pusat, Provinsi, Kab/Kota). Sebagian besar substansi berupa pengaturan kewenangan sepihak/parsial tanpa menyandingkan pembagian tugas pada tingkatan lainnya, atau usulan deregulasi/penghapusan butir tanpa draf pengganti.  \n"
                 "> 2. **Karakteristik Usulan Merefleksikan Hambatan Implementasi Kebijakan di Daerah:** Substansi materi bukan merupakan pertimbangan filosofis makro Naskah Akademik (K1), melainkan potret hambatan teknis-operasional penyelenggaraan otonomi di daerah (administrasi klasifikasi belanja daerah pada sistem informasi pemerintahan, ketiadaan standar teknis sektoral, serta friksi pembagian fungsi antarinstrumen perangkat daerah).  \n"
                 "> 3. **Fungsi Strategis dalam Daftar Inventarisasi Masalah (DIM):** Memberikan pemetaan komprehensif kepada Tim Perancang mengenai titik sumbatan regulasi (*regulatory bottleneck*) di tingkat pelaksanaan yang memerlukan sinkronisasi kebijakan lintas kementerian/lembaga.")
    lines.append("")

    # Navigasi Cepat Kelompok B
    lines.append("<p class='k1-subsum'><b>📌 Navigasi Cepat Urusan Kelompok B</b></p>")
    lines.append("")
    for h in letter_order:
        cnt = len(items_b.get(h, []))
        nama = klaster_names.get(h) or bidang_map.get(h, {}).get("nama", "")
        if cnt:
            lines.append(f"- [**Huruf {h} — {nama}**](#k2-huruf-{h.lower()}) `({cnt} butir)`")
    lines.append("")

    # Sub-tables per Urusan
    for h in letter_order:
        h_items = items_b.get(h, [])
        if not h_items:
            continue
        nama = klaster_names.get(h) or bidang_map.get(h, {}).get("nama", "")
        lines.append(f"#### <a id='k2-huruf-{h.lower()}'></a>Huruf {h}. Urusan Pemerintahan "
                     f"Bidang {nama} (Kendala Implementasi & Kewenangan Parsial) `({len(h_items)} Butir Usulan)`")
        lines.append("")
        lines.extend(_render_kajian_subtable(h_items, "k2", "Kajian Permasalahan", k2_kajian_cell, by_id,
                                            bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble))

    return lines


def k3_table(k3_rows, by_id, bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble=None):
    order = {bab: i for i, bab in enumerate(bab_pasal)}

    def sort_key(row):
        p = k2_lokus_parts(row)
        if p["jenis"] == "pasal":
            return (0, p["nomor"], "")
        if p["jenis"] == "bab":
            return (1, order.get(p["bab"], 99), p["teks"])
        if p["jenis"] == "bidang":
            return (2, 0, p["teks"])
        if p["jenis"] in ("lampiran", "lampiran-meta"):
            return (3, 0, p["teks"])
        if p["jenis"] == "dokumen":
            return (4, 0, p["teks"])
        if p["jenis"] == "preamble":
            return (5, 0, p["teks"])
        return (6, 0, "")

    categories = [
        ("GANTI_ISTILAH", r"diubah menjadi|diganti|berubah menjadi|perubahan .{0,40}menjadi|disesuaikan menjadi"),
        ("PENAMBAHAN_KLAUSA", r"ditambah|ditambahkan|penambahan|disisip|menambahkan|perlu tambahan"),
        ("PEMBATASAN_PENGURANGAN", r"dibatasi|membatasi|dikurangi|mengurangi|disederhanakan|tidak perlu|dihapus"),
        ("KLARIFIKASI_PENEGASAN", r"diperjelas|kejelasan|klarifikasi|ditegaskan|ketegasan|mempertegas|penegasan"),
        ("ANGKA_AMBANG_WAKTU", r"\b\d+\s*(bulan|tahun|hari|gt|kva|mw|persen|%)|paling lama|paling sedikit|paling rendah|paling tinggi"),
        ("KELEMBAGAAN_NOMENKLATUR", r"nomenklatur|kelembagaan|dinas|badan|opd|urusan .{0,30}menjadi"),
        ("HARMONISASI_REGULASI", r"\bpp\b|perpres|permen|uu\s*(no|nomor|\d)|cipta kerja|hkpd|putusan mk"),
        ("PEMBAGIAN_KEWENANGAN", r"kewenangan|pusat|provinsi|kabupaten|kota"),
    ]

    def classify(r):
        rec = by_id[r["id_usulan"]]
        tipe = (rec.get("tipe_perubahan") or "").upper()
        alasan = r.get("alasan")
        p = k2_lokus_parts(r)
        if tipe.startswith("HARMONISASI_PUTUSAN_MK"):
            return "A"
        if p["jenis"] in ("bidang", "lampiran"):
            return "C"
        if alasan in ("STRUKTUR", "CATATAN_TRANSISI"):
            return "D"
        if tipe.startswith("HARMONISASI"):
            return "B"
        text = " ".join(str(rec.get(f) or "") for f in
                        ("pokok_masalah", "bunyi_rekomendasi_saran",
                         "usulan_norma_baru", "keterangan")).lower()
        cat = next((name for name, pattern in categories if re.search(pattern, text)), "LAINNYA")
        if cat == "KLARIFIKASI_PENEGASAN":
            return "D"
        return "B"

    k3_a = sorted([r for r in k3_rows if classify(r) == "A"], key=sort_key)
    k3_b = sorted([r for r in k3_rows if classify(r) == "B"], key=sort_key)
    k3_c = sorted([r for r in k3_rows if classify(r) == "C"], key=sort_key)
    k3_d = sorted([r for r in k3_rows if classify(r) == "D"], key=sort_key)

    global_idx = 1
    items_a = []
    for r in k3_a:
        items_a.append((global_idx, r, k2_lokus_parts(r)))
        global_idx += 1

    items_b = []
    for r in k3_b:
        items_b.append((global_idx, r, k2_lokus_parts(r)))
        global_idx += 1

    # Kelompok C: Rincian per urusan
    def get_k3_kode(r):
        p = k2_lokus_parts(r)
        teks = p["teks"].replace("\n", " ")
        m = re.search(r"HURUF\s+([A-Z]{1,2})\b", teks, re.I)
        if m:
            return m.group(1).upper()
        head = teks.split(" / ")[0].strip()
        kd = canon_norm.get(norm_key(head))
        return kd or "LAINNYA"

    groups_c = defaultdict(list)
    for r in k3_c:
        groups_c[get_k3_kode(r)].append(r)

    letter_order_k3 = ["B", "F", "G", "J", "K", "L", "N", "O", "V", "AA", "BB", "DD", "LAINNYA"]
    klaster_names = {}
    for kn in (1, 2, 3):
        klaster_names.update(KLASTER_REGISTRY[kn]["names"])
    klaster_names["LAINNYA"] = "Ekonomi Kreatif & Keamanan Siber"

    items_c = {}
    for h in letter_order_k3:
        raw_list = sorted(groups_c.get(h, []), key=lambda x: x["id_usulan"])
        h_items = []
        for r in raw_list:
            h_items.append((global_idx, r, k2_lokus_parts(r)))
            global_idx += 1
        if h_items:
            items_c[h] = h_items

    items_d = []
    for r in k3_d:
        items_d.append((global_idx, r, k2_lokus_parts(r)))
        global_idx += 1

    assert global_idx == len(k3_rows) + 1, f"K3 indexing mismatch: {global_idx - 1} != {len(k3_rows)}"

    lines = []
    # Heading Kelompok A
    lines.append(f"### <a id='k3-kelompok-a'></a>🏛️ KELOMPOK A — KEPATUHAN PUTUSAN MAHKAMAH KONSTITUSI ({len(items_a)} Butir Usulan)")
    lines.append("")
    lines.append("> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  \n"
                 "> Menghimpun materi muatan Batang Tubuh yang bersinggungan langsung dengan putusan pengujian materiil "
                 "Mahkamah Konstitusi (khususnya Pasal 251 UU 23/2014 terkait pembatalan Peraturan Daerah oleh Pemerintah Pusat/Gubernur "
                 "yang telah dinyatakan bertentangan dengan UUD 1945 melalui Putusan MK No. 137/PUU-XIII/2015 dan No. 56/PUU-XIV/2016). "
                 "Kelompok ini diposisikan prioritas guna menjamin kepatuhan konstitusional perancangan undang-undang.")
    lines.append("")
    lines.extend(_render_kajian_subtable(items_a, "k3", "Harmonisasi & Klarifikasi", k3_content_cell, by_id,
                                        bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble))
    lines.append("---")
    lines.append("")

    # Heading Kelompok B
    lines.append(f"### <a id='k3-kelompok-b'></a>⚖️ KELOMPOK B — HARMONISASI REGULASI SEKTORAL BATANG TUBUH ({len(items_b)} Butir Usulan)")
    lines.append("")
    lines.append("> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  \n"
                 "> Menghimpun usulan penyesuaian pasal Batang Tubuh yang memerlukan sinkronisasi horizontal terhadap undang-undang "
                 "sektoral pasca-2014 (antara lain UU Cipta Kerja, UU Hubungan Keuangan Pusat-Daerah No. 1/2022, UU Pertambangan Mineral "
                 "dan Batubara, dll.) demi menegakkan asas kepastian hukum dan ketiadaan tumpang tindih regulasi nasional.")
    lines.append("")
    lines.extend(_render_kajian_subtable(items_b, "k3", "Harmonisasi & Klarifikasi", k3_content_cell, by_id,
                                        bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble))
    lines.append("---")
    lines.append("")

    # Heading Kelompok C
    lines.append(f"### <a id='k3-kelompok-c'></a>📑 KELOMPOK C — HARMONISASI REGULASI SEKTORAL LAMPIRAN URUSAN ({sum(len(v) for v in items_c.values())} Butir Usulan)")
    lines.append("")
    lines.append("> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  \n"
                 "> Menghimpun usulan pembagian urusan konkuren pada Lampiran yang terdampak oleh terbitnya undang-undang sektoral baru, "
                 "antara lain transformasi sektor kesehatan (UU 17/2023 yang menghapus kelas rumah sakit), penataan izin angkutan/helipad "
                 "(sektor perhubungan), perizinan lingkungan hidup terintegrasi, serta pengelolaan kehutanan dan sumber daya alam. "
                 "Disajikan per bidang urusan untuk memudahkan temu kembali data.")
    lines.append("")
    lines.append("<p class='k1-subsum'><b>📌 Navigasi Cepat Urusan Kelompok C</b></p>")
    lines.append("")
    for h in letter_order_k3:
        cnt = len(items_c.get(h, []))
        nama = klaster_names.get(h, "")
        if cnt:
            tag = f"Huruf {h}" if h != "LAINNYA" else "Urusan Penunjang"
            lines.append(f"- [**{tag} — {nama}**](#k3-huruf-{h.lower()}) `({cnt} butir)`")
    lines.append("")

    for h in letter_order_k3:
        h_items = items_c.get(h, [])
        if not h_items:
            continue
        nama = klaster_names.get(h, "")
        title_tag = f"Huruf {h}. Urusan Pemerintahan Bidang {nama}" if h != "LAINNYA" else f"Urusan Penunjang / Nomenklatur Baru ({nama})"
        lines.append(f"#### <a id='k3-huruf-{h.lower()}'></a>{title_tag} (Harmonisasi Regulasi) `({len(h_items)} Butir Usulan)`")
        lines.append("")
        lines.extend(_render_kajian_subtable(h_items, "k3", "Harmonisasi & Klarifikasi", k3_content_cell, by_id,
                                            bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble))
    lines.append("---")
    lines.append("")

    # Heading Kelompok D
    lines.append(f"### <a id='k3-kelompok-d'></a>🔍 KELOMPOK D — KLARIFIKASI PENAFSIRAN NORMA & KETENTUAN TRANSISI ({len(items_d)} Butir Usulan)")
    lines.append("")
    lines.append("> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  \n"
                 "> Menghimpun materi muatan yang membutuhkan penafsiran resmi (*authentieke interpretatie*), penegasan ambang batas "
                 "angka/waktu operasional, usulan struktur kelembagaan baru (keamanan siber), serta perumusan aturan peralihan "
                 "(*transitional provisions*) guna mencegah kekosongan hukum selama masa penyesuaian regulasi.")
    lines.append("")
    lines.extend(_render_kajian_subtable(items_d, "k3", "Harmonisasi & Klarifikasi", k3_content_cell, by_id,
                                        bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble))

    return lines


def k4_table(k4_rows, by_id, bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble=None):
    order = {bab: i for i, bab in enumerate(bab_pasal)}

    def sort_key(row):
        p = k2_lokus_parts(row)
        rid = row.get("id_usulan") or ""
        rec = by_id.get(rid, {})
        if p["jenis"] == "pasal":
            return (0, p["nomor"], "", rid)
        if p["jenis"] == "bab":
            return (1, order.get(p["bab"], 99), p["teks"], rid)
        if p["jenis"] in ("bidang", "lampiran", "lampiran-meta"):
            u_kode = resolve_row_urusan(row, rec, canon_norm, bidang_map)
            u_idx = canonical_urusan_index(u_kode)
            sub_key = sub_urusan_sort_key(row, rec, u_kode, bidang_map) if u_kode in bidang_map else (9, 999, "", rid)
            return (2, u_idx, sub_key, rid)
        if p["jenis"] == "dokumen":
            return (4, 0, p["teks"], rid)
        if p["jenis"] == "preamble":
            return (5, 0, p["teks"], rid)
        return (6, 0, "", rid)

    k4_a = sorted([r for r in k4_rows if r.get("alasan") == "RESTRUKTURISASI_SUBBIDANG"], key=sort_key)
    k4_b = sorted([r for r in k4_rows if r.get("alasan") == "TETAP_DIPERTAHANKAN"], key=sort_key)
    k4_c = sorted([r for r in k4_rows if r.get("alasan") == "RELOKASI"], key=sort_key)
    k4_d = sorted([r for r in k4_rows if r.get("alasan") not in ("RESTRUKTURISASI_SUBBIDANG", "TETAP_DIPERTAHANKAN", "RELOKASI")], key=sort_key)

    global_idx = 1

    def _build_split_items(grp_rows):
        nonlocal global_idx
        bt_raw = [
            r for r in grp_rows
            if not resolve_row_urusan(r, by_id.get(r["id_usulan"], {}), canon_norm, bidang_map)
        ]
        lp_raw = [
            r for r in grp_rows
            if resolve_row_urusan(r, by_id.get(r["id_usulan"], {}), canon_norm, bidang_map)
        ]
        bt_items = []
        for r in bt_raw:
            bt_items.append((global_idx, r, k2_lokus_parts(r)))
            global_idx += 1
        lp_items = []
        for r in lp_raw:
            lp_items.append((global_idx, r, k2_lokus_parts(r)))
            global_idx += 1
        return bt_items, lp_items

    bt_items_a, lp_items_a = _build_split_items(k4_a)
    bt_items_b, lp_items_b = _build_split_items(k4_b)
    bt_items_c, lp_items_c = _build_split_items(k4_c)
    bt_items_d, lp_items_d = _build_split_items(k4_d)

    bt_a, lp_a = len(bt_items_a), len(lp_items_a)
    bt_b, lp_b = len(bt_items_b), len(lp_items_b)
    bt_c, lp_c = len(bt_items_c), len(lp_items_c)
    bt_d, lp_d = len(bt_items_d), len(lp_items_d)

    assert global_idx == len(k4_rows) + 1, f"K4 indexing mismatch: {global_idx - 1} != {len(k4_rows)}"

    def _append_k4_split_subtables(target_lines, grp_letter, bt_items, lp_items, bt_label="Ketentuan Batang Tubuh"):
        gl = grp_letter.lower()
        target_lines.append(
            f"<p class='k1-subsum'><b>📌 Navigasi Sub-Tabel Kelompok {grp_letter}:</b> "
            f"<a href='#k4-kelompok-{gl}-bt'>Sub-Kelompok {grp_letter}.1 ({bt_label} · {len(bt_items)} butir)</a> · "
            f"<a href='#k4-kelompok-{gl}-lampiran'>Sub-Kelompok {grp_letter}.2 (Lampiran Urusan Konkuren · {len(lp_items)} butir)</a></p>"
        )
        target_lines.append("")
        if bt_items:
            target_lines.append(
                f"#### <a id='k4-kelompok-{gl}-bt'></a>📜 Sub-Kelompok {grp_letter}.1 — {bt_label} `({len(bt_items)} Butir Usulan)`"
            )
            target_lines.append("")
            target_lines.extend(_render_kajian_subtable(
                bt_items, "k4", "Tindak Lanjut & Substansi", k4_content_cell, by_id,
                bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble
            ))
        if lp_items:
            target_lines.append(
                f"#### <a id='k4-kelompok-{gl}-lampiran'></a>📑 Sub-Kelompok {grp_letter}.2 — Ketentuan Lampiran Urusan Konkuren `({len(lp_items)} Butir Usulan)`"
            )
            target_lines.append("")
            target_lines.extend(_render_kajian_subtable(
                lp_items, "k4", "Tindak Lanjut & Substansi", k4_content_cell, by_id,
                bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble
            ))

    lines = []
    # Heading Kelompok A
    lines.append(f"### <a id='k4-kelompok-a'></a>🔄 KELOMPOK A — RESTRUKTURISASI SUB-BIDANG & NOMENKLATUR URUSAN ({bt_a + lp_a} Butir: {bt_a} Batang Tubuh · {lp_a} Lampiran Urusan)")
    lines.append("")
    lines.append("> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  \n"
                 "> Menghimpun usulan yang merekomendasikan penataan kembali, pemekaran, atau penyesuaian nomenklatur "
                 "sub-urusan pada kementerian/lembaga teknis. Materi ini dipilah tersendiri karena penyelesaiannya tidak "
                 "selalu menuntut revisi pasal undang-undang, melainkan dapat diakomodasi melalui revisi peraturan pelaksana sektoral. "
                 f"*(Dipisahkan ke dalam 2 sub-tabel mandiri: **{bt_a} butir Batang Tubuh** dan **{lp_a} butir Lampiran Urusan Huruf A–FF**).*")
    lines.append("")
    _append_k4_split_subtables(lines, "A", bt_items_a, lp_items_a)
    lines.append("---")
    lines.append("")

    # Heading Kelompok B
    lines.append(f"### <a id='k4-kelompok-b'></a>⏸️ KELOMPOK B — KETENTUAN STATUS QUO / TETAP DIPERTAHANKAN ({bt_b + lp_b} Butir: {bt_b} Batang Tubuh · {lp_b} Lampiran Urusan)")
    lines.append("")
    lines.append("> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  \n"
                 "> Menghimpun pasal atau sub-urusan yang diusulkan oleh pihak tertentu namun berdasarkan hasil telaah mendalam "
                 "disimpulkan bahwa norma eksisting UU 23/2014 masih sangat relevan, efektif, dan memadai (*status quo dipertahankan*). "
                 "Dokumentasi ini penting sebagai pertanggungjawaban publik atas alasan penolakan perubahan norma. "
                 f"*(Dipisahkan ke dalam 2 sub-tabel mandiri: **{bt_b} butir Batang Tubuh** dan **{lp_b} butir Lampiran Urusan Huruf A–FF**).*")
    lines.append("")
    _append_k4_split_subtables(lines, "B", bt_items_b, lp_items_b)
    lines.append("---")
    lines.append("")

    # Heading Kelompok C
    lines.append(f"### <a id='k4-kelompok-c'></a>↔️ KELOMPOK C — RELOKASI MATERI MUATAN & PENGATURAN ANTAR-KLASTER ({bt_c + lp_c} Butir: {bt_c} Batang Tubuh · {lp_c} Lampiran Urusan)")
    lines.append("")
    lines.append("> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  \n"
                 "> Menghimpun usulan perubahan struktur makro yang menghendaki pemindahan klausul kewenangan antar-bagian, "
                 "antar-klaster pelayanan (misalnya usulan memasukkan persampahan ke urusan pekerjaan umum, atau memindahkan pangan "
                 "menjadi pelayanan dasar). Memerlukan koordinasi kebijakan makro pada tingkat menteri koordinator. "
                 f"*(Dipisahkan ke dalam 2 sub-tabel mandiri: **{bt_c} butir Batang Tubuh** dan **{lp_c} butir Lampiran Urusan Huruf A–FF**).*")
    lines.append("")
    _append_k4_split_subtables(lines, "C", bt_items_c, lp_items_c)
    lines.append("---")
    lines.append("")

    # Heading Kelompok D
    lines.append(f"### <a id='k4-kelompok-d'></a>📜 KELOMPOK D — KONSIDERANS PREAMBLE & ASPIRASI MAKRO EKSEKUTIF ({bt_d + lp_d} Butir: {bt_d} Batang Tubuh/Preamble · {lp_d} Lampiran Urusan)")
    lines.append("")
    lines.append("> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  \n"
                 "> Menghimpun masukan yang menyangkut filosofi bagian Menimbang (*considerans*) dan Mengingat (*desiderans*), "
                 "serta rekomendasi manajerial eksekutif makro (seperti adopsi tata kelola berbasis jejaring dan simplifikasi pelaksanaan tanpa menunggu petunjuk teknis kementerian). "
                 f"*(Dipisahkan ke dalam 2 sub-tabel mandiri: **{bt_d} butir Konsiderans/Batang Tubuh** dan **{lp_d} butir Lampiran Urusan**).*")
    lines.append("")
    _append_k4_split_subtables(lines, "D", bt_items_d, lp_items_d, bt_label="Konsiderans Preamble & Ketentuan Makro Batang Tubuh")

    return lines


def k3_composition(rows, by_id):
    """Komposisi semantik K3; pola selaras dengan build_modifikasi_preview.CATEGORIES."""
    categories = [
        ("GANTI_ISTILAH", r"diubah menjadi|diganti|berubah menjadi|perubahan .{0,40}menjadi|disesuaikan menjadi"),
        ("PENAMBAHAN_KLAUSA", r"ditambah|ditambahkan|penambahan|disisip|menambahkan|perlu tambahan"),
        ("PEMBATASAN_PENGURANGAN", r"dibatasi|membatasi|dikurangi|mengurangi|disederhanakan|tidak perlu|dihapus"),
        ("KLARIFIKASI_PENEGASAN", r"diperjelas|kejelasan|klarifikasi|ditegaskan|ketegasan|mempertegas|penegasan"),
        ("ANGKA_AMBANG_WAKTU", r"\b\d+\s*(bulan|tahun|hari|gt|kva|mw|persen|%)|paling lama|paling sedikit|paling rendah|paling tinggi"),
        ("KELEMBAGAAN_NOMENKLATUR", r"nomenklatur|kelembagaan|dinas|badan|opd|urusan .{0,30}menjadi"),
        ("HARMONISASI_REGULASI", r"\bpp\b|perpres|permen|uu\s*(no|nomor|\d)|cipta kerja|hkpd|putusan mk"),
        ("PEMBAGIAN_KEWENANGAN", r"kewenangan|pusat|provinsi|kabupaten|kota"),
    ]
    counts = Counter()
    for row in rows:
        rec = by_id[row["id_usulan"]]
        tipe = (rec.get("tipe_perubahan") or "").upper()
        alasan = row.get("alasan")
        if tipe.startswith("HARMONISASI_PUTUSAN_MK"):
            counts["mk"] += 1
            continue
        if tipe.startswith("HARMONISASI"):
            counts["regulasi"] += 1
            continue
        if alasan == "STRUKTUR":
            counts["struktur"] += 1
            continue
        if alasan == "CATATAN_TRANSISI":
            counts["transisi"] += 1
            continue
        text = " ".join(str(rec.get(f) or "") for f in
                        ("pokok_masalah", "bunyi_rekomendasi_saran",
                         "usulan_norma_baru", "keterangan")).lower()
        category = next((name for name, pattern in categories if re.search(pattern, text)), "LAINNYA")
        counts[{"HARMONISASI_REGULASI": "regulasi",
                "KLARIFIKASI_PENEGASAN": "klarifikasi"}.get(category, "lain")] += 1
    return counts


def _render_k1_subtable(items_with_idx, by_id, bidang_map, canon_norm, meta_map):
    lines = [
        '<table class="k1-table">',
        '<thead><tr>',
        '<th scope="col">No</th>',
        '<th scope="col">Lokus Usulan</th>',
        '<th scope="col">Naskah Asli Eksisting UU 23/2014</th>',
        '<th scope="col">Pertimbangan Pengusul</th>',
        '<th scope="col">Pengusul &amp; Sumber Verifikasi</th>',
        '</tr></thead>',
        '<tbody>',
    ]
    for idx, row, lokus, rec in items_with_idx:
        rid = row["id_usulan"]
        u_kode = lokus["kode"] if (lokus["status"] == "INFERENSI-BIDANG" and lokus["kode"]) else "LINTAS"
        lines.append(f'<tr id="k1-{idx:03d}" data-urusan="{html.escape(u_kode)}">')
        lines.append(f'<td class="k1-c1" data-label="No">'
                     f'<a id="k1-{html.escape(rid)}"></a>{k1_no_cell(idx, row)}</td>')
        lines.append(f'<td class="k1-c2" data-label="Lokus Usulan">'
                     f'{k1_lokus_cell(lokus)}</td>')
        lines.append(f'<td class="k1-c3" data-label="Naskah Asli Eksisting UU 23/2014">'
                     f'{k1_eksisting_cell(lokus, rec, bidang_map)}</td>')
        lines.append(f'<td class="k1-c4" data-label="Pertimbangan Pengusul">'
                     f'{k1_pertimbangan_cell(rec)}</td>')
        lines.append(f'<td class="k1-c5" data-label="Pengusul &amp; Sumber Verifikasi">'
                     f'{k1_sumber_cell(rec, meta_map)}</td>')
        lines.append('</tr>')
    lines += ['</tbody>', '</table>', '']
    return lines


def k1_table(k1_rows, by_id, bidang_map, canon_norm, meta_map):
    k1_by_kode = defaultdict(list)
    k1_tanpa = []
    k1_pasal = []

    for r in k1_rows:
        rec = by_id[r["id_usulan"]]
        lok = k1_lokus(rec, canon_norm, bidang_map)
        st = lok["status"]
        kd = lok["kode"]
        if st == "INFERENSI-BIDANG" and kd:
            k1_by_kode[kd].append((r, lok, rec))
        elif st == "EKSPLISIT-PASAL":
            k1_pasal.append((r, lok, rec))
        else:
            k1_tanpa.append((r, lok, rec))

    global_idx = 1
    klaster_items = {}
    for k_num in [1, 2, 3]:
        klaster_items[k_num] = {}
        for h in KLASTER_REGISTRY[k_num]["huruf_list"]:
            raw_items = sorted(
                k1_by_kode.get(h, []),
                key=lambda x, _h=h: sub_urusan_sort_key(x[0], x[2], _h, bidang_map)
            )
            indexed_items = []
            for r, lok, rec in raw_items:
                indexed_items.append((global_idx, r, lok, rec))
                global_idx += 1
            if indexed_items:
                klaster_items[k_num][h] = indexed_items

    pasal_items = []
    for r, lok, rec in sorted(k1_pasal, key=lambda x: x[0]["id_usulan"]):
        pasal_items.append((global_idx, r, lok, rec))
        global_idx += 1

    tanpa_items = []
    for r, lok, rec in sorted(k1_tanpa, key=lambda x: x[0]["id_usulan"]):
        tanpa_items.append((global_idx, r, lok, rec))
        global_idx += 1

    lines = []
    lines.append("### 📌 Navigasi Cepat Kajian Urusan")
    lines.append("")
    for k_num in [1, 2, 3]:
        for h in KLASTER_REGISTRY[k_num]["huruf_list"]:
            cnt = len(klaster_items[k_num].get(h, []))
            if cnt:
                lines.append(f"- [**Huruf {h} — {KLASTER_REGISTRY[k_num]['names'][h]}**]"
                             f"(#k1-huruf-{h.lower()}) `({cnt} butir)`")
    if pasal_items:
        lines.append(f"- [**Keterkaitan Batang Tubuh & Lampiran**](#k1-pasal) `({len(pasal_items)} butir)`")
    if tanpa_items:
        lines.append(f"- [**Lintas Bidang / Tanpa Lokus Tunggal**](#k1-lintas) `({len(tanpa_items)} butir)`")
    lines.append("")
    lines.append("---")
    lines.append("")

    for k_num in [1, 2, 3]:
        cnt_k = sum(len(items) for items in klaster_items[k_num].values())
        if not cnt_k:
            continue
        lines.append(f"### {KLASTER_REGISTRY[k_num]['title']} (KAJIAN AKADEMIK) `({cnt_k} Butir Usulan)`")
        lines.append("")
        for h in KLASTER_REGISTRY[k_num]["huruf_list"]:
            items = klaster_items[k_num].get(h, [])
            if not items:
                continue
            nama = KLASTER_REGISTRY[k_num]["names"][h]
            lines.append(f"#### <a id='k1-huruf-{h.lower()}'></a>Huruf {h}. Urusan Pemerintahan "
                         f"Bidang {nama} (Kajian Akademik) `({len(items)} Butir Usulan)`")
            lines.append("")
            lines.extend(_render_k1_subtable(items, by_id, bidang_map, canon_norm, meta_map))
        lines.append("---")
        lines.append("")

    cnt_lintas = len(pasal_items) + len(tanpa_items)
    if cnt_lintas:
        lines.append(f"### 🌐 KLASTER LINTAS URUSAN & KETERKAITAN REGULASI (KAJIAN AKADEMIK) `({cnt_lintas} Butir Usulan)`")
        lines.append("")
        if pasal_items:
            lines.append(f"#### <a id='k1-pasal'></a>Keterkaitan Batang Tubuh & Lampiran (Pasal 11, 12, 24) `({len(pasal_items)} Butir Usulan)`")
            lines.append("")
            lines.extend(_render_k1_subtable(pasal_items, by_id, bidang_map, canon_norm, meta_map))
        if tanpa_items:
            lines.append(f"#### <a id='k1-lintas'></a>Lintas Bidang / Tanpa Lokus Tunggal `({len(tanpa_items)} Butir Usulan)`")
            lines.append("")
            lines.extend(_render_k1_subtable(tanpa_items, by_id, bidang_map, canon_norm, meta_map))
        lines.append("---")
        lines.append("")

    return lines


def render_strict(records, pasal_map, bidang_map, canon_norm, sub2kode, meta_map,
                  strict_rows=None):
    strict_rows = strict_rows if strict_rows is not None else load_strict_map()
    validate_strict(strict_rows, records)

    by_id = {r.get("id_usulan"): r for r in records}
    rows = sorted(strict_rows, key=lambda r: (STRICT_INDEX[r["section"]], r.get("id_usulan") or ""))
    counts = Counter(r["section"] for r in rows)
    total = len(rows)
    assert total == len(records), f"Rekonsiliasi gagal: {total} != {len(records)}"

    before = Counter(old_bucket(r.get("old")) for r in rows)
    transitions = Counter((old_bucket(r.get("old")), r["section"]) for r in rows)

    doc = []
    doc.append("# Naskah Persandingan Materi Muatan UU No. 23 Tahun 2014 dan Harmonisasi Norma")
    doc.append("## Klasifikasi Komparasi Normatif (Bagian I/II) dan Klaster Telaah Yuridis (Bagian K1–K4)")
    doc.append("")
    doc.append("> **Regulasi Rujukan:** Undang-Undang Republik Indonesia Nomor 23 Tahun 2014 tentang "
               "Pemerintahan Daerah (Lembaran Negara Republik Indonesia Tahun 2014 Nomor 244)  ")
    doc.append("> **Landasan Data:** *Golden Dataset* atomik `sarmak_master_atomik.json` — konsolidasi "
               "resmi aspirasi kedinasan Kementerian/Lembaga dan Pemerintah Daerah.  ")
    doc.append("> **Instrumen Inventarisasi:** `strict-presentasi.jsonl` — matriks klasifikasi dan "
               "rekonsiliasi yuridis terhadap naskah aspirasi aktif.  ")
    doc.append("> **Prinsip Akuntabilitas:** Materi muatan yang tidak diklasifikasikan sebagai norma persandingan "
               "dialihkan ke Klaster Telaah Yuridis (Bagian K1–K4) guna menjamin keutuhan seluruh aspirasi "
               "(Zero-Entity-Loss).  ")
    doc.append("> **🛡️ Disclaimer Tata Kelola & Pelindungan Data Pribadi (UU No. 27/2022):** Seluruh tautan "
               "naskah dinas dialihkan ke instrumen penyimpanan server internal terproteksi (`/dokumen/`) "
               "yang telah disanitasi dari informasi data pribadi aparatur (NIP, kontak telepon, dan spesimen tanda tangan). "
               "Akses berkas mentah PDF asli dibatasi khusus bagi pejabat verifikator dan tim kerja pembahas RUU.  ")
    doc.append("")
    doc.append("---")
    doc.append("")

    doc.append("## 📊 Konsolidasi Inventarisasi Masalah & Rekonsiliasi Yuridis")
    doc.append("")
    doc.append(f"- Materi usulan aktif terhimpun: **{len(records)}**")
    doc.append(f"- Baris matriks inventarisasi: **{total}**")
    doc.append(f"- Selisih rekonsiliasi: **{total - len(records)}** · Entitas usulan unik: **{len({r.get('id_usulan') for r in rows})}**")
    doc.append("")
    doc.append("### Distribusi Klasifikasi Substansi Usulan")
    doc.append("")
    doc.append("| Klasifikasi Bagian | Jumlah Butir |")
    doc.append("| :--- | ---: |")
    for key, label in STRICT_SECTIONS:
        doc.append(f"| {label} | {counts.get(key, 0)} |")
    doc.append(f"| **Total Rekonsiliasi** | **{total}** |")
    doc.append("")
    doc.append("### Matriks Pengalihan Klaster (Preservasi Penuh Aspirasi)")
    doc.append("")
    doc.append("| Asal Klasifikasi Awal | I | II | K1 | K2 | K3 | K4 | Total |")
    doc.append("| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for bucket in ("I", "II", "II-C", "III", "LAINNYA"):
        if not before.get(bucket):
            continue
        cells = [str(transitions.get((bucket, key), 0)) for key, _ in STRICT_SECTIONS]
        doc.append(f"| {OLD_BUCKET_LABEL[bucket]} | " + " | ".join(cells) + f" | {before[bucket]} |")
    doc.append("| **Total** | " + " | ".join(str(counts.get(k, 0)) for k, _ in STRICT_SECTIONS)
               + f" | **{total}** |")
    doc.append("")
    doc.append("> **Kriteria Verifikasi Normatif:** Hanya rumusan norma konkret yang dimasukkan ke dalam "
               "matriks persandingan Bagian I dan II. Catatan pertimbangan, evaluasi implementasi, dan "
               "permasalahan sosiologis-yuridis dihimpun secara utuh pada Klaster K1–K4.")
    doc.append("")
    tipe_counts = Counter((r.get("tipe_perubahan") or "").upper() for r in records)
    doc.append("### Sebaran Karakteristik Tipologi Perubahan Norma")
    doc.append("")
    doc.append("| Tipologi Perubahan Norma (Nomenklatur Resmi) | Jumlah Butir |")
    doc.append("| :--- | ---: |")
    for tipe, cnt in tipe_counts.most_common():
        doc.append(f"| `{tipe or '—'}` | {cnt} |")
    doc.append("")
    doc.append("---")
    doc.append("")

    # ===== BAGIAN I =====
    i_rows = [r for r in rows if r["section"] == "I_REDLINE_BATANG"]
    doc.append("## <a id='bagian-i'></a>📜 BAGIAN I — PERSANDINGAN NORMA BATANG TUBUH")
    doc.append("")
    doc.append(f"> **{len(i_rows)} butir.** Hanya rumusan normatif yang lolos gate; tanpa teks "
               "rekomendasi, tanpa fallback kewenangan, dan tanpa label rekomendasi.")
    doc.append("")
    doc.append("> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  \n"
               "> Bagian I dikhususkan semata-mata untuk memuat usulan perubahan yang telah memenuhi kriteria "
               "**rumusan norma hukum definitif (*redline drafting ready*)** pada tataran Batang Tubuh UU No. 23 Tahun 2014 "
               "(Pasal 1 sampai dengan Pasal 409).  \n"
               "> - **Kriteria Inklusi:** Materi muatan wajib memiliki lokus Pasal/Ayat yang eksplisit dan memuat redaksi teks "
               "norma pengganti atau penyisip (*bukan berupa rekomendasi umum, catatan telaah, maupun pertimbangan kebijakan*).  \n"
               "> - **Fungsi Legislatif:** Menjadi draf primer penyusunan batang tubuh Rancangan Undang-Undang (RUU) tentang "
               "Perubahan UU Pemerintahan Daerah pada tahapan pembahasan antar-kementerian.")
    doc.append("")
    ROMAN_ORDER = ['I', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X',
                   'XI', 'XII', 'XIV', 'XVI', 'XVII', 'XIX', 'XX', 'XXI',
                   'XXIII', 'XXIV', 'XXVII']

    BAB_TITLES = {
        'I': 'BAB I — KETENTUAN UMUM',
        'III': 'BAB III — KEKUASAAN PEMERINTAHAN',
        'IV': 'BAB IV — URUSAN PEMERINTAHAN',
        'V': 'BAB V — KEWENANGAN DAERAH PROVINSI DI LAUT DAN DAERAH PROVINSI YANG BERCIRI KEPULAUAN',
        'VI': 'BAB VI — PENATAAN DAERAH',
        'VII': 'BAB VII — PENYELENGGARA PEMERINTAHAN DAERAH',
        'VIII': 'BAB VIII — PERANGKAT DAERAH',
        'IX': 'BAB IX — PERDA DAN PERKADA',
        'X': 'BAB X — PEMBANGUNAN DAERAH',
        'XI': 'BAB XI — KEUANGAN DAERAH',
        'XII': 'BAB XII — BUMD',
        'XIV': 'BAB XIV — PARTISIPASI MASYARAKAT',
        'XVI': 'BAB XVI — KAWASAN KHUSUS DAN KAWASAN PERBATASAN NEGARA',
        'XVII': 'BAB XVII — KERJA SAMA DAERAH DAN PERSELISIHAN',
        'XIX': 'BAB XIX — PEMBINAAN DAN PENGAWASAN',
        'XX': 'BAB XX — TINDAKAN HUKUM TERHADAP APARATUR SIPIL NEGARA DI INSTANSI DAERAH',
        'XXI': 'BAB XXI — INOVASI DAERAH',
        'XXIII': 'BAB XXIII — DEWAN PERTIMBANGAN OTONOMI DAERAH',
        'XXIV': 'BAB XXIV — KETENTUAN PIDANA',
        'XXVII': 'BAB XXVII — KETENTUAN PENUTUP',
    }

    def _bab_of(row, rec):
        lokus = row.get("lokus", "")
        m = re.search(r"BAB\s+([IVXLCDM]+)", lokus, re.I)
        if m:
            return m.group(1).upper()
        for field in ("target_pasal_atau_bab", "bab", "rujukan_pasal"):
            val = rec.get(field) or ""
            m = re.search(r"BAB\s+([IVXLCDM]+)", val, re.I)
            if m:
                return m.group(1).upper()
        return "LAINNYA"

    pasal_of = {r["id_usulan"]: _pasal_of(r, by_id[r["id_usulan"]]) for r in i_rows}
    bab_of_row = {r["id_usulan"]: _bab_of(r, by_id[r["id_usulan"]]) for r in i_rows}

    bab_groups = defaultdict(list)
    for r in i_rows:
        b = bab_of_row[r["id_usulan"]]
        bab_groups[b].append(r)

    for b in bab_groups:
        bab_groups[b].sort(key=lambda r: (pasal_of[r["id_usulan"]] is None,
                                           pasal_of[r["id_usulan"]] or 0,
                                           r["id_usulan"]))

    doc.append("<p class='k1-subsum'><b>📌 Navigasi Cepat Daftar Bab (Batang Tubuh)</b></p>")
    doc.append("")
    for b in ROMAN_ORDER:
        items = bab_groups.get(b, [])
        if not items:
            continue
        title = BAB_TITLES.get(b, f"BAB {b}")
        slug = f"i-bab-{b.lower()}"
        doc.append(f"- [**{title}**](#{slug}) `({len(items)} butir)`")
    doc.append("")

    all_sorted_i = []
    for b in ROMAN_ORDER:
        all_sorted_i.extend(bab_groups.get(b, []))
    ref_targets = build_ref_targets(rows, by_id, [r["id_usulan"] for r in all_sorted_i])

    idx = 1
    for b in ROMAN_ORDER:
        items = bab_groups.get(b, [])
        if not items:
            continue
        title = BAB_TITLES.get(b, f"BAB {b}")
        slug = f"i-bab-{b.lower()}"
        doc.append(f"### <a id='{slug}'></a>{title} ({len(items)} Butir Usulan)")
        doc.append("")
        doc.append("| No | Lokus Regulasi | Ketentuan Naskah Asli UU 23/2014 | Jenis Perubahan | "
                   "Rumusan Usulan Perubahan | Pengusul & Sumber Verifikasi |")
        doc.append("|:--:|:---|:---|:---:|:---|:---|")
        for row in items:
            rid = row["id_usulan"]
            rec = by_id[rid]
            pasal = pasal_of[rid]
            rel_u = resolve_related_urusan_bt(row, rec, canon_norm, bidang_map)
            rel_attr = f" data-related-urusan='{html.escape(rel_u)}'" if rel_u else ""
            teks_asli = (md_naskah_cell(pasal_map.get(pasal, "*(Teks Pasal Tidak Ditemukan)*"), limit=600)
                         if pasal else "— *(tanpa pasal eksplisit)*")
            doc.append(
                f"| **{idx}** | {_pasal_lokus_cell(row)}<a id='i-{rid}'{rel_attr}></a><br>`[{rid}]` "
                f"| {teks_asli} | {action_label(rec.get('tipe_perubahan'))} "
                f"| {link_refs(_norma_cell(row, rec), rec.get('dokumen_sumber'), rid, ref_targets)} "
                f"| {verif_cell(rec, meta_map)} |")
            idx += 1
        doc.append("")
    doc.append("---")
    doc.append("")

    # ===== BAGIAN II =====
    ii_rows = [r for r in rows if r["section"] == "II_REDLINE_LAMPIRAN"]
    lampiran = defaultdict(list)
    method_by_id = {}
    for row in ii_rows:
        rec = by_id[row["id_usulan"]]
        kode, method = resolve_bidang(rec, canon_norm, bidang_map)
        method_by_id[row["id_usulan"]] = method
        lampiran[kode or ""].append(row)
    n_lamp_unmapped = len(lampiran.get("", []))
    urusan_stats = build_urusan_matrix_stats(rows, by_id, canon_norm, bidang_map)

    doc.append("## <a id='bagian-ii'></a>📑 BAGIAN II — PERSANDINGAN PEMBAGIAN URUSAN PEMERINTAHAN (32 URUSAN KONKUREN)")
    doc.append("")
    doc.append(f"> **{len(ii_rows)} butir.** Setiap baris memuat naskah asli eksisting sub-urusan "
               "dan rumusan normatif usulan. Teks rekomendasi/kajian tidak masuk bagian ini.")
    doc.append("")
    doc.append("> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  \n"
               "> Bagian II merupakan instrumen komparasi pembagian kewenangan konkuren yang telah memenuhi "
               "**standar format distribusi urusan berjenjang secara tripartit (*Pemerintah Pusat, Daerah Provinsi, dan Daerah Kabupaten/Kota*)** "
               "pada 32 Bidang Urusan Konkuren (Klaster 1 Pelayanan Dasar, Klaster 2 Non-Pelayanan Dasar, dan Klaster 3 Pilihan).  \n"
               "> - **Kriteria Inklusi:** Usulan wajib menyandingkan ketentuan naskah asli eksisting sub-urusan dengan rumusan "
               "redline usulan pembagian beban tugas yang jelas pada masing-masing tingkatan pemerintahan.  \n"
               "> - **Fungsi Legislatif:** Menjadi materi teknis lampiran pembagian urusan konkuren RUU, menjamin kepastian pembagian "
               "urusan konkuren guna mencegah terjadinya kekosongan hukum (*rechtsvacuum*) atau sengketa kewenangan antartingkat pemerintahan.")
    doc.append("")
    doc.append("### 📌 Navigasi Cepat Daftar Urusan")
    doc.append("")
    doc.extend(render_urusan_nav_matrix(urusan_stats))
    doc.append("")
    if n_lamp_unmapped:
        doc.append(f"- [**⚠️ Belum Terpetakan ke 32 Urusan**](#bidang-baru) `({n_lamp_unmapped} butir)`")
        doc.append("")
    doc.append("---")
    doc.append("")

    for k_num in [1, 2, 3]:
        doc.append(f"### {KLASTER_REGISTRY[k_num]['title']}")
        doc.append("")
        for h in KLASTER_REGISTRY[k_num]["huruf_list"]:
            items = lampiran.get(h, [])
            nama = KLASTER_REGISTRY[k_num]["names"][h]
            u_st = urusan_stats[h]
            if not items:
                doc.append(f"#### <a id='huruf-{h.lower()}'></a>Huruf {h}. Urusan Pemerintahan "
                           f"Bidang {nama}")
                doc.append("")
                doc.append(render_urusan_xbanner(h, nama, u_st))
                doc.append("")
                if u_st["total"] > 0:
                    rincian_k = ", ".join(
                        f"**{sc}: {u_st[sc]} butir**"
                        for sc in ("K1", "K2", "K3", "K4") if u_st[sc] > 0
                    )
                    doc.append(
                        f"*Status Bagian II: Nihil rumusan redline tripartit pada Bagian II, "
                        f"namun terdapat **{u_st['total']} butir usulan aktif Bidang {nama}** "
                        f"pada Klaster Telaah Yuridis ({rincian_k}). Gunakan tombol "
                        f"**\"🗂️ Kumpulkan Semua Materi {nama}\"** di atas untuk menampilkannya secara terpadu.*"
                    )
                else:
                    doc.append("*Status: Nihil usulan perubahan (ketentuan naskah asli tetap "
                               "dipertahankan).*")
                doc.append("")
                continue
            doc.append(f"#### <a id='huruf-{h.lower()}'></a>Huruf {h}. Urusan Pemerintahan "
                       f"Bidang {nama} `({len(items)} Butir Usulan)`")
            doc.append("")
            doc.append(render_urusan_xbanner(h, nama, u_st))
            doc.append("")
            doc.append("| No | Lokus Usulan | Naskah Asli Eksisting UU 23/2014 | Jenis Perubahan | "
                       "Rumusan Usulan Perubahan | Pengusul & Sumber Verifikasi |")
            doc.append("|:--:|:---|:---|:---:|:---|:---|")
            sorted_b2_items = sorted(
                items,
                key=lambda r, _h=h: sub_urusan_sort_key(r, by_id[r["id_usulan"]], _h, bidang_map)
            )
            for sub_idx, row in enumerate(sorted_b2_items, 1):
                rid_i = row["id_usulan"]
                rec = by_id[rid_i]
                doc.append(
                    f"| **{sub_idx}** | {lampiran_lokus_cell(row, rec, h, bidang_map)}"
                    f"<a id='ii-{rid_i}'></a> "
                    f"| {lampiran_baseline_cell(rec, h, bidang_map)} "
                    f"| {action_label(rec.get('tipe_perubahan'))} "
                    f"| {link_refs(_norma_cell(row, rec), rec.get('dokumen_sumber'), rid_i, ref_targets)} "
                    f"| {verif_cell(rec, meta_map)} |")
            doc.append("")
        doc.append("---")
        doc.append("")

    if n_lamp_unmapped:
        doc.append("## <a id='bidang-baru'></a>⚠️ USULAN BELUM TERPETAKAN KE 32 URUSAN")
        doc.append("")
        doc.append("> Usulan lampiran yang metadata bidang/sub-urusannya tidak lengkap. "
                   "Tidak masuk redline sampai lokus terverifikasi.")
        doc.append("")
        doc.append("| No | Lokus Usulan | Naskah Asli Eksisting | Jenis Perubahan | "
                   "Rumusan Usulan | Pengusul & Sumber Verifikasi |")
        doc.append("|:--:|:---|:---|:---:|:---|:---|")
        for i, row in enumerate(sorted(lampiran[""], key=lambda r: r["id_usulan"]), 1):
            rec = by_id[row["id_usulan"]]
            doc.append(
                f"| **{i}** | {md_cell(row.get('lokus'))} "
                f"| {lampiran_baseline_cell(rec, '', bidang_map)} "
                f"| {action_label(rec.get('tipe_perubahan'))} "
                f"| {_norma_cell(row, rec)} | {verif_cell(rec, meta_map)} |")
        doc.append("")
        doc.append("---")
        doc.append("")

    # ===== K1 =====
    k1_rows = [r for r in rows if r["section"] == "K1_KAJIAN_EKSPLISIT"]
    k1_status = Counter(k1_lokus(by_id[r["id_usulan"]], canon_norm, bidang_map)["status"]
                        for r in k1_rows)
    doc.append("## <a id='bagian-k1-kajian-eksplisit'></a><a id='k1'></a>"
               "🔎 BAGIAN K1 — KAJIAN NARATIF & PERTIMBANGAN AKADEMIK (LAMPIRAN URUSAN)")
    doc.append("")
    doc.append(f"> **{len(k1_rows)} butir.** Cakupan: "
               f"**{k1_status.get('INFERENSI-BIDANG', 0)} bidang urusan Lampiran** · "
               f"{k1_status.get('TANPA-LOKUS', 0)} lintas bidang · "
               f"{k1_status.get('EKSPLISIT-PASAL', 0)} keterkaitan Batang Tubuh & Lampiran "
               "(Pasal 11/12/24). Matriks inventarisasi 5 kolom: lokus pengaturan, naskah asli eksisting "
               "UU 23/2014, pertimbangan filosofis/sosiologis pengusul, serta pengusul & instrumen verifikasi. "
               "Seluruh muatan dihimpun sebagai bahan penyusunan Naskah Akademik.")
    doc.append("")
    doc.append("> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  \n"
               "> Bagian K1 menghimpun seluruh aspirasi perubahan Lampiran Urusan yang disampaikan oleh Kementerian/Lembaga "
               "dan Pemerintah Daerah dalam bentuk **uraian pertimbangan filosofis, sosiologis, dan argumentasi akademis kebijakan (*naratif eksplisit*)**, "
               "bukan rumusan norma redline matriks.  \n"
               "> - **Kriteria Inklusi:** Usulan memiliki lokus urusan konkuren yang jelas, namun format teksnya berupa penjelasan latar belakang "
               "rasionalitas kebutuhan daerah, urgensi faktual, atau landasan teoretis.  \n"
               "> - **Fungsi Legislatif:** Dihimpun khusus sebagai **bahan baku penyusunan Naskah Akademik (khususnya Bab III Landasan Filosofis, "
               "Sosiologis, dan Yuridis, serta Bab IV Jangkauan Materi Muatan RUU)** guna memperkuat dasar argumentasi pembagian urusan pemerintahan.")
    doc.append("")
    doc.extend(k1_table(k1_rows, by_id, bidang_map, canon_norm, meta_map))

    # ===== K2 =====
    k2_rows = [r for r in rows if r["section"] == "K2_KAJIAN_PERMASALAHAN"]
    bab_pasal = load_bab_pasal_map()
    preamble = load_preamble()
    k2_comp = Counter(k2_lokus_parts(r)["jenis"] for r in k2_rows)
    n_bt = k2_comp.get("pasal", 0) + k2_comp.get("bab", 0)
    n_lampiran = (k2_comp.get("bidang", 0) + k2_comp.get("lampiran", 0)
                  + k2_comp.get("lampiran-meta", 0))
    doc.append("## <a id='bagian-k2-kajian-permasalahan'></a><a id='k2'></a>"
               "📚 BAGIAN K2 — INVENTARISASI MASALAH YURIDIS & EVALUASI EMPIRIS (BATANG TUBUH & LAMPIRAN)")
    doc.append("")
    doc.append(f"> **{len(k2_rows)} butir.** Cakupan: **{n_bt} butir Batang Tubuh** "
               f"({k2_comp.get('pasal', 0)} pasal · {k2_comp.get('bab', 0)} BAB) · "
               f"**{n_lampiran} butir Urusan Konkuren Lampiran** ({k2_comp.get('bidang', 0)} bidang · "
               f"{k2_comp.get('lampiran', 0)} lampiran huruf). Matriks inventarisasi 5 kolom: lokus regulasi, "
               "naskah asli eksisting, kajian permasalahan empiris, serta pengusul & instrumen verifikasi. "
               "Berfungsi sebagai dasar identifikasi kendala pelaksanaan otonomi daerah di lapangan.")
    doc.append("")
    doc.append("> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  \n"
               "> Bagian K2 berfungsi sebagai **Daftar Inventarisasi Masalah (DIM) Penelaahan Kendala Faktual dan Evaluasi Penyelenggaraan Otonomi di Lapangan**, "
               "menyandingkan masalah Batang Tubuh dan Lampiran Urusan secara komprehensif.  \n"
               "> - **Kriteria Inklusi:** Memuat butir-butir yang belum memenuhi standar formulasi norma definitif, terbagi ke dalam 2 kelompok penelaahan utama:  \n"
               ">   1. **Kelompok A (Norma Batang Tubuh - 94 Butir):** Identifikasi pasal dan BAB yang memicu kendala operasional kelembagaan, "
               "pembentukan daerah, forkopimda, atau kepegawaian daerah di tingkat implementasi;  \n"
               ">   2. **Kelompok B (Urusan Konkuren Lampiran - 22 Butir):** Kendala implementasi teknis-operasional (seperti tata kelola rekening belanja SIPD/hibah) "
               "serta usulan kewenangan parsial yang belum memiliki persandingan tripartit berimbang.  \n"
               "> - **Fungsi Legislatif:** Menjadi dasar bagi Tim Antar-Kementerian untuk merumuskan kebijakan penyelarasan operasional sebelum draf pasal difinalisasi.")
    doc.append("")
    doc.extend(k2_table(k2_rows, by_id, bidang_map, canon_norm, meta_map,
                        pasal_map, bab_pasal, preamble))
    doc.append("---")
    doc.append("")

    # ===== K3 =====
    k3_rows = [r for r in rows if r["section"] == "K3_HARMONISASI_KLARIFIKASI"]
    comp = k3_composition(k3_rows, by_id)
    lok = Counter(k2_lokus_parts(r)["jenis"] for r in k3_rows)
    batang = lok.get("pasal", 0) + lok.get("bab", 0)
    lampiran = lok.get("bidang", 0) + lok.get("lampiran", 0)
    extra = f" · {comp['lain']} lain" if comp.get("lain") else ""
    title, intro = K_INTRO["K3_HARMONISASI_KLARIFIKASI"]
    doc.append(f"## <a id='bagian-k3-harmonisasi-klarifikasi'></a><a id='k3'></a>{title}")
    doc.append("")
    doc.append(f"> **{len(k3_rows)} butir.** {intro}")
    doc.append("")
    doc.append("> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  \n"
               "> Bagian K3 difokuskan pada materi muatan yang memerlukan **uji keselarasan asas hierarki perundang-undangan (Pasal 7 UU 12/2011 jo. UU 13/2022)** "
               "serta kepatuhan terhadap putusan yudisial Mahkamah Konstitusi.  \n"
               "> - **Kriteria Inklusi:** Materi usulan yang bersinggungan langsung dengan:  \n"
               ">   1. Putusan Mahkamah Konstitusi (MK) terkait pengujian materiil pasal-pasal UU 23/2014;  \n"
               ">   2. Sinkronisasi horizontal terhadap undang-undang sektoral pasca-2014 (antara lain UU Cipta Kerja, UU HKPD, UU Minerba, UU Kehutanan, dll.);  \n"
               ">   3. Usulan yang memerlukan penegasan dan klarifikasi penafsiran norma (*authentieke interpretatie*) serta aturan transisi.  \n"
               "> - **Fungsi Legislatif:** Menjadi instrumen kerja tim Panitia Antar-Kementerian (PAK) dalam melakukan kliring materi muatan "
               "agar RUU tidak bertentangan dengan putusan peradilan konstitusi maupun regulasi payung nasional.")
    doc.append("")
    doc.append(f"> **Cakupan:** **{comp['regulasi'] + comp['mk']} harmonisasi** "
               f"({comp['regulasi']} regulasi · {comp['mk']} putusan MK) · "
               f"**{comp['klarifikasi']} klarifikasi/penegasan** · "
               f"{comp['struktur']} struktur BAB baru · {comp['transisi']} catatan transisi"
               f"{extra} — lokus **{batang} batang tubuh** ({lok.get('pasal', 0)} pasal · "
               f"{lok.get('bab', 0)} BAB) · **{lampiran} Lampiran** "
               f"({lok.get('bidang', 0)} bidang · {lok.get('lampiran', 0)} lampiran huruf) · "
               f"{lok.get('tanpa', 0)} tanpa lokus.")
    doc.append("")
    doc.extend(k3_table(k3_rows, by_id, bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble))
    doc.append("---")
    doc.append("")

    # ===== K4 =====
    k4_rows = [r for r in rows if r["section"] == "K4_STATUS_TINDAK_LANJUT"]
    k4_comp = Counter(r.get("alasan") for r in k4_rows)
    lok4 = Counter(k2_lokus_parts(r)["jenis"] for r in k4_rows)
    batang4 = lok4.get("pasal", 0) + lok4.get("bab", 0)
    lampiran4 = (lok4.get("bidang", 0) + lok4.get("lampiran", 0)
                 + lok4.get("lampiran-meta", 0))
    label_map = [
        ("TETAP_DIPERTAHANKAN", "tetap dipertahankan"),
        ("RESTRUKTURISASI_SUBBIDANG", "restrukturisasi sub-bidang"),
        ("RELOKASI", "relokasi"),
        ("TANPA_LOKUS", "tanpa lokus"),
        ("PREAMBLE", "preamble"),
        ("OCR_RUSAK", "OCR rusak"),
        ("BUKAN_USULAN", "bukan usulan"),
        ("TANPA_USULAN", "tidak diatur"),
    ]
    bits = []
    for key, lab in label_map:
        count = k4_comp.get(key, 0)
        if not count:
            continue
        text = f"{count} {lab}"
        bits.append(f"**{text}**" if key == "TETAP_DIPERTAHANKAN" else text)
    known = sum(k4_comp.get(key, 0) for key, _ in label_map)
    if len(k4_rows) - known:
        bits.append(f"{len(k4_rows) - known} salvage")
    title, intro = K_INTRO["K4_STATUS_TINDAK_LANJUT"]
    doc.append(f"## <a id='bagian-k4-status-tindak-lanjut'></a><a id='k4'></a>{title}")
    doc.append("")
    doc.append(f"> **{len(k4_rows)} butir.** {intro}")
    doc.append("")
    doc.append("> ℹ️ **Dasar Penelaahan & Justifikasi Yuridis:**  \n"
               "> Bagian K4 disusun guna menegakkan **prinsip akuntabilitas publik dan asas pengayoman aspirasi daerah (*Zero-Entity-Loss Policy*)**, "
               "di mana setiap aspirasi yang disampaikan tetap terdokumentasi pertanggungjawaban tindak lanjutnya.  \n"
               "> - **Kriteria Inklusi:** Materi muatan usulan yang setelah diuji telaah diputuskan:  \n"
               ">   1. Tetap mempertahankan ketentuan eksisting UU 23/2014 (*status quo* dipertahankan karena pertimbangan stabilitas otonomi);  \n"
               ">   2. Diakomodasi ke dalam peraturan pelaksanaan turunan (Peraturan Pemerintah, Peraturan Presiden, atau Peraturan Daerah), bukan pada level undang-undang;  \n"
               ">   3. Restrukturisasi nomenklatur sub-urusan internal kementerian/lembaga;  \n"
               ">   4. Masukan pada bagian Konsiderans/Preamble.  \n"
               "> - **Fungsi Legislatif:** Memberikan kepastian status hukum dan lembar disposisi resmi bagi instansi pengusul (K/L dan Pemda) "
               "mengenai alasan mengapa materi tertentu tidak dimasukkan ke dalam revisi norma level undang-undang.")
    doc.append("")
    doc.append("> **Cakupan:** " + " · ".join(bits)
               + f" — lokus **{batang4} batang tubuh** ({lok4.get('pasal', 0)} pasal · "
               f"{lok4.get('bab', 0)} BAB) · **{lampiran4} Lampiran** ({lok4.get('bidang', 0)} bidang · "
               f"{lok4.get('lampiran', 0)} lampiran huruf) · {lok4.get('tanpa', 0)} tanpa lokus.")
    doc.append("")
    doc.extend(k4_table(k4_rows, by_id, bidang_map, canon_norm, meta_map, pasal_map, bab_pasal, preamble))
    doc.append("---")
    doc.append("")

    instansi_unik = len({r.get("asal_instansi") for r in records})
    doc.append(f"*Dokumen disusun otomatis dari peta presentasi strict ({total} butir aktif, "
               f"{instansi_unik} instansi). Master atomik, matriks terbit lama, dan kanal publik "
               f"tidak diubah oleh renderer ini.*")

    cue_re = re.compile(r"^(sebaiknya|perlu|disarankan|agar|usul|saran|mohon|diharapkan)\b", re.I)
    cue_ids = [r["id_usulan"] for r in rows if r["section"] in STRICT_BAGIAN_I
               and cue_re.match(norm_plain(by_id[r["id_usulan"]].get("usulan_norma_baru") or ""))]

    stats = {
        "total": total,
        "n_batang": counts.get("I_REDLINE_BATANG", 0),
        "n_lampiran": counts.get("II_REDLINE_LAMPIRAN", 0),
        "n_k1": counts.get("K1_KAJIAN_EKSPLISIT", 0),
        "n_k2": counts.get("K2_KAJIAN_PERMASALAHAN", 0),
        "n_k3": counts.get("K3_HARMONISASI_KLARIFIKASI", 0),
        "n_k4": counts.get("K4_STATUS_TINDAK_LANJUT", 0),
        "n_lamp_unmapped": n_lamp_unmapped,
        "sections": {k: counts.get(k, 0) for k, _ in STRICT_SECTIONS},
        "before": {k: before.get(k, 0) for k in OLD_BUCKET_LABEL},
        "transitions": {f"{a}->{b}": n for (a, b), n in sorted(transitions.items())},
        "reasons": dict(Counter(r.get("alasan") for r in rows).most_common()),
        "method": dict(Counter(method_by_id.values())),
        "kualitas": {"i_ii_cue_rekomendasi": len(cue_ids), "ids": cue_ids},
        "urusan_matrix": urusan_stats,
    }
    return doc, stats


def main():
    ap = argparse.ArgumentParser(description="Generator matriks komparasi redline UU 23/2014 (strict).")
    ap.add_argument("--output-dir", help="Direktori keluaran alternatif untuk dry-run.")
    ap.add_argument("--dry-run", action="store_true",
                    help="Wajib bersama --output-dir; menolak menimpa matriks terbit.")
    ap.add_argument("--strict-presentasi", default=STRICT_MAP,
                    help="Peta presentasi strict (JSONL). Wajib ada; tanpa fallback struktur lama.")
    args = ap.parse_args()
    if args.dry_run and not args.output_dir:
        ap.error("--dry-run membutuhkan --output-dir")
    output_md, output_audit = OUTPUT_MD, OUTPUT_AUDIT_JSON
    if args.output_dir:
        out_dir = os.path.abspath(args.output_dir)
        if out_dir == os.path.abspath(os.path.dirname(OUTPUT_MD)):
            ap.error("--output-dir tidak boleh sama dengan direktori matriks terbit")
        output_md = os.path.join(out_dir, os.path.basename(OUTPUT_MD))
        output_audit = os.path.join(out_dir, os.path.basename(OUTPUT_AUDIT_JSON))

    print("=" * 78)
    print("GENERATOR MATRIKS KOMPARASI REDLINE v4 — STRUKTUR STRICT (TASK-238)")
    print(f"Output: {output_md}{' [DRY-RUN]' if args.dry_run else ''}")
    print("=" * 78)

    all_records = load_atomik(include_merged=True)
    records = [r for r in all_records if is_active_record(r)]
    n_digabung = sum(1 for r in all_records if (r.get("status_record") or "").upper() == "DIGABUNG")
    n_fragmen = sum(1 for r in all_records if (r.get("status_record") or "").upper() == "FRAGMEN")
    pasal_map, _ = load_naskah_asli()
    bidang_map, canon_norm, sub2kode = load_lampiran_baseline()
    meta_map = load_metadata()
    strict_rows = load_strict_map(args.strict_presentasi)
    print(f"Atomik: {len(records)} butir aktif ({n_digabung} DIGABUNG, {n_fragmen} FRAGMEN tidak dirender) | "
          f"Peta strict: {len(strict_rows)} baris | Pasal asli: {len(pasal_map)} | "
          f"Bidang: {len(bidang_map)} | Metadata: {len(meta_map)}")

    doc, stats = render_strict(records, pasal_map, bidang_map, canon_norm, sub2kode,
                               meta_map, strict_rows)

    os.makedirs(os.path.dirname(output_md), exist_ok=True)
    with open(output_md, "w", encoding="utf-8") as f:
        f.write("\n".join(doc))
    audit = {
        "ringkasan": stats,
        "record": [{"id_usulan": r["id_usulan"], "bagian": r["section"],
                    "alasan": r.get("alasan"), "badge": r.get("badge"),
                    "lokus": r.get("lokus"), "asal": r.get("old")}
                   for r in sorted(strict_rows, key=lambda x: (STRICT_INDEX[x["section"]],
                                                               x["id_usulan"]))],
    }
    with open(output_audit, "w", encoding="utf-8") as f:
        json.dump(audit, f, ensure_ascii=False, indent=2)

    print(f"✅ Bagian I (Redline Batang Tubuh): {stats['n_batang']}")
    print(f"✅ Bagian II (Redline Lampiran): {stats['n_lampiran']} "
          f"(belum terpetakan: {stats['n_lamp_unmapped']})")
    print(f"✅ Bagian K1 (Kajian eksplisit): {stats['n_k1']}")
    print(f"✅ Bagian K2 (Kajian permasalahan): {stats['n_k2']}")
    print(f"✅ Bagian K3 (Harmonisasi & klarifikasi): {stats['n_k3']}")
    print(f"✅ Bagian K4 (Status & tindak lanjut): {stats['n_k4']}")
    print(f"🔎 Metode resolusi bidang: {stats['method']}")
    ok = stats["total"] == len(records)
    print(f"📊 Total: {stats['total']} {'=' if ok else '!='} {len(records)} "
          f"({'rekon OK' if ok else 'REKON GAGAL'})")
    print(f"💾 Audit JSON: {output_audit}")
    print(f"🎉 Selesai. Baris Markdown: {len(doc)}")


if __name__ == "__main__":
    main()
