#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Modul Kanonik Resolusi Urusan & Sub-Urusan Konkuren UU No. 23 Tahun 2014 (`urusan_resolver.py`).

Memisahkan seluruh kamus taksonomi 32 Urusan Konkuren (Huruf A–FF), alias bidang,
aturan override instansi, heuristik kata kunci, pencocokan sub-urusan baseline,
dan derivasi lokus K1–K4 dari skrip perender utama (`generate_matriks_komparasi_redline_v4.py`).
"""

import re
from difflib import SequenceMatcher

# Registrasi Klaster Resmi 32 Urusan UU 23/2014 (A–FF).
KLASTER_REGISTRY = {
    1: {
        "title": "🏛️ KLASTER 1: URUSAN PEMERINTAHAN WAJIB PELAYANAN DASAR",
        "huruf_list": ["A", "B", "C", "D", "E", "F"],
        "names": {
            "A": "Pendidikan",
            "B": "Kesehatan",
            "C": "Pekerjaan Umum dan Penataan Ruang",
            "D": "Perumahan Rakyat dan Kawasan Permukiman",
            "E": "Ketenteraman, Ketertiban Umum, dan Pelindungan Masyarakat",
            "F": "Sosial",
        },
    },
    2: {
        "title": "🏢 KLASTER 2: URUSAN PEMERINTAHAN WAJIB NON-PELAYANAN DASAR",
        "huruf_list": [
            "G", "H", "I", "J", "K", "L", "M", "N", "O",
            "P", "Q", "R", "S", "T", "U", "V", "W", "X",
        ],
        "names": {
            "G": "Tenaga Kerja",
            "H": "Pemberdayaan Perempuan dan Perlindungan Anak",
            "I": "Pangan",
            "J": "Pertanahan",
            "K": "Lingkungan Hidup",
            "L": "Administrasi Kependudukan dan Pencatatan Sipil",
            "M": "Pemberdayaan Masyarakat dan Desa",
            "N": "Pengendalian Penduduk dan Keluarga Berencana",
            "O": "Perhubungan",
            "P": "Komunikasi dan Informatika",
            "Q": "Koperasi, Usaha Kecil, dan Menengah",
            "R": "Penanaman Modal",
            "S": "Kepemudaan dan Olahraga",
            "T": "Statistik",
            "U": "Persandian",
            "V": "Kebudayaan",
            "W": "Perpustakaan",
            "X": "Kearsipan",
        },
    },
    3: {
        "title": "🏬 KLASTER 3: URUSAN PEMERINTAHAN PILIHAN",
        "huruf_list": ["Y", "Z", "AA", "BB", "CC", "DD", "EE", "FF"],
        "names": {
            "Y": "Kelautan dan Perikanan",
            "Z": "Pariwisata",
            "AA": "Pertanian",
            "BB": "Kehutanan",
            "CC": "Energi dan Sumber Daya Mineral",
            "DD": "Perdagangan",
            "EE": "Perindustrian",
            "FF": "Transmigrasi",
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
    (r"pertanian|tanaman pangan|hortikultura|perkebunan|peternakan|kesehatan hewan|veteriner|karantina", "PERTANIAN_AA"),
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

PLACEHOLDERS = {"", "-", "—", "–", "tidak ada", "tetap", "n/a", "none", "nil"}

GENERIC_SUB_TOKENS = {
    "PEMANFAATAN", "PENGELOLAAN", "PENGEMBANGAN", "PEMBINAAN", "PERENCANAAN",
    "PENGAWASAN", "PELAYANAN", "PENYELENGGARAAN", "PENGENDALIAN", "PENINGKATAN",
    "PENDIDIKAN", "KESEHATAN", "LINGKUNGAN HIDUP", "PERDAGANGAN", "KEHUTANAN",
}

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
K1_TEXT_FIELDS = (
    "bunyi_rekomendasi_saran", "usulan_norma_baru", "pokok_masalah",
    "substansi_sumber", "keterangan",
)


# ============================================================
# Utilitas Normalisasi Teks
# ============================================================
def strip_html(text) -> str:
    if not text:
        return ""
    t = re.sub(r"<br\s*/?>", " ", str(text), flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = t.replace("**", "").replace("*", "").replace("`", "")
    return re.sub(r"\s+", " ", t).strip()


def norm_key(text) -> str:
    return re.sub(r"[^A-Z0-9 ]", " ", strip_html(text).upper()).strip()


def norm_sub(text) -> str:
    t = norm_key(text)
    t = re.sub(r"^SUB\s*BIDANG\s+", "", t)
    t = re.split(r"\s*CATATAN\b", t)[0]
    return re.sub(r"\s+", " ", t).strip()


def meaningful(text) -> str:
    """Kembalikan teks bersih, atau '' bila hanya placeholder."""
    t = strip_html(text)
    return "" if t.strip().lower() in PLACEHOLDERS else t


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


def fuzzy(query, candidates, threshold):
    best_val, best_score = None, 0.0
    for key, val in candidates.items():
        score = SequenceMatcher(None, query, key).ratio()
        if score > best_score:
            best_score, best_val = score, val
    return (best_val, best_score) if best_score >= threshold else (None, best_score)


def action_label(tipe):
    emoji, label = TIPE_AKSI.get((tipe or "").upper(), ("🔄", "Modifikasi"))
    return f"{emoji} **{label}**"


# ============================================================
# Fungsi Resolusi Bidang, Sub-Urusan, dan Lokus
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
    blob = " ".join(
        str(rec.get(k) or "")
        for k in ("pokok_masalah", "bunyi_rekomendasi_saran", "usulan_norma_baru", "keterangan")
    ).lower()
    for pat, kode in BIDANG_KEYWORD:
        if re.search(pat, blob):
            return _KEYWORD_KODE_FIX.get(kode, kode)
    return None


def _word_contains(a, b):
    return (" " + a + " ") in (" " + b + " ") or (" " + b + " ") in (" " + a + " ")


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
        return {
            "status": "UNIK", "kode": hits[0]["bidang_kode"], "sub": hits[0]["sub"],
            "sub_obj": hits[0]["sub_obj"], "kandidat": hits,
        }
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
    status = (
        "EKSPLISIT-PASAL" if pasal
        else "INFERENSI-BIDANG" if ent else "TANPA-LOKUS"
    )
    return {
        "status": status, "pasal": pasal, "kode": kode if ent else None,
        "nama": ent["nama"] if ent else "", "sub": meaningful(rec.get("sub_bidang_urusan")),
        "tipe": meaningful(norm_plain(action_label(rec.get("tipe_perubahan")))),
    }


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


__all__ = [
    "KLASTER_REGISTRY",
    "BIDANG_ALIAS",
    "INSTANSI_BIDANG_OVERRIDE",
    "BIDANG_KEYWORD",
    "_KEYWORD_KODE_FIX",
    "TIPE_AKSI",
    "PLACEHOLDERS",
    "GENERIC_SUB_TOKENS",
    "MULTI_SUB_REGISTRY",
    "K1_TINGKAT",
    "K1_TINGKAT_LABEL",
    "K1_STATUS_LABEL",
    "K1_TARGET_PREFIX",
    "K1_UU23",
    "K1_PASAL",
    "K1_CUE",
    "K1_TEXT_FIELDS",
    "strip_html",
    "norm_key",
    "norm_sub",
    "meaningful",
    "norm_plain",
    "fuzzy",
    "action_label",
    "extract_pasal",
    "infer_bidang_keyword",
    "_word_contains",
    "_token_overlap",
    "_find_sub_by_name",
    "_best_sub",
    "_global_sub_match_detail",
    "_global_sub_match",
    "resolve_bidang",
    "lookup_sub",
    "resolve_multi_sub",
    "k1_explicit_pasal",
    "k1_target_levels",
    "k1_lokus",
    "k2_lokus_parts",
    "resolve_row_urusan",
    "resolve_related_urusan_bt",
    "canonical_urusan_index",
    "sub_urusan_sort_key",
    "build_urusan_matrix_stats",
]

