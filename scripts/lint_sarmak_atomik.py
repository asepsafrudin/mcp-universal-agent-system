#!/usr/bin/env python3
"""
Validator Kanonik untuk Data Olahan Atomik Saran/Masukan UU 23/2014.

Dua lapis pemeriksaan:
1. Kepatuhan Skema kanonik (`config/schemas/sarmak_atomik.schema.json`), ditegakkan penuh via
   jsonschema Draft-07: `required`, `minLength`, `enum`, `pattern`, `type`, dan aturan `anyOf`
   konten substantif (anti baris kosong/header). Setiap pelanggaran dilaporkan per baris
   beserta rekap per field, dan proses keluar dengan status bukan-nol.
2. Guard Kelengkapan Entitas (Zero Entity Loss): setiap entitas bernomor pada matriks usulan
   sumber (kolom "No." + label Sub Urusan/Pasal) wajib terwakili di rekaman output dokumen
   tersebut. Mencegah kasus sub-urusan/baris yang hilang saat atomisasi
   (lihat .agents/skills/universal-document-extractor/references/atomization_quality_sop.md).

Bila berkas skema tidak tersedia (atau `jsonschema` absen), validator jatuh ke pemeriksaan
legacy (pola ID, enum tipe, konten substantif) DAN mencetak peringatan mode ke stderr — agar
klaim "lolos" tidak pernah diam-diam melemah.

Pemakaian:
    python3 scripts/lint_sarmak_atomik.py <berkas.jsonl> [--lenient] [--no-entity-guard]
"""

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

try:
    from jsonschema import Draft7Validator
except ImportError:  # pragma: no cover - jalur fallback legacy
    Draft7Validator = None

SCHEMA_PATH = Path("/home/aseps/MCP/config/schemas/sarmak_atomik.schema.json")
ALLOWED_TIPES = {
    "MODIFIKASI",
    "PENAMBAHAN_AYAT",
    "PENAMBAHAN_PASAL",
    "PENAMBAHAN_BARU",
    "PENGHAPUSAN",
    "TETAP_DIPERTAHANKAN",
    "RESTRUKTURISASI_SUBBIDANG",
    "HARMONISASI_REGULASI",
    "HARMONISASI_PUTUSAN_MK",
    "RELOKASI"
}
ID_PATTERN = re.compile(r"^SARM-(DAERAH|KL)-\d{2}-\d{3}$")

# --- Guard "arah pindah" (TASK-215) -----------------------------------------
TIPE_RELOKASI = "RELOKASI"
PINDAH_PREFIXES = ("Pasal ", "Lampiran ", "Sub Bidang ", "Sub Urusan ")
INSTRUMEN_LUAR_RE = re.compile(
    r"\b(?:UU|Undang-Undang|Perppu|PP|Peraturan Pemerintah|Perpres|Permen|Perda)\b",
    re.IGNORECASE,
)


def _arah_pindah_messages(rec):
    """Empat guard arah pindah: wajib isi, prefiks alamat, larangan instrumen luar, field nyasar."""
    out = []
    tipe = rec.get("tipe_perubahan")
    pindah = rec.get("pindah_ke")
    has_value = isinstance(pindah, str) and pindah.strip() != ""
    if tipe == TIPE_RELOKASI and not has_value:
        out.append(("pindah_ke", "WAJIB diisi bila tipe_perubahan=RELOKASI"))
        return out
    if has_value and tipe != TIPE_RELOKASI:
        out.append(("pindah_ke", f"hanya boleh diisi untuk RELOKASI (tipe sekarang: {tipe})"))
    if has_value:
        value = pindah.strip()
        if not value.startswith(PINDAH_PREFIXES):
            out.append(("pindah_ke", "harus diawali 'Pasal ', 'Lampiran ', 'Sub Bidang ', atau 'Sub Urusan '"))
        if INSTRUMEN_LUAR_RE.search(value):
            out.append(("pindah_ke", "dilarang memuat instrumen luar UU 23 — pindahkan ke keterangan"))
    return out


# --- Guard status rekonsiliasi matriks–catatan (TASK-226/228) ----------------
STATUS_RECORD_VALUES = {"AKTIF", "DIGABUNG", "FRAGMEN"}


def _status_record_messages(rec):
    """Guard provenance merge/fragmen: status wajib konsisten dengan field tujuan."""
    out = []
    status = rec.get("status_record")
    digabung = rec.get("digabung_ke")
    fragmen = rec.get("fragmen_dari")
    sumber = rec.get("pokok_masalah_sumber")
    butir = rec.get("catatan_butir")
    own_id = rec.get("id_usulan", "")

    has_digabung = isinstance(digabung, str) and digabung.strip() != ""
    has_fragmen = isinstance(fragmen, str) and fragmen.strip() != ""
    has_sumber = isinstance(sumber, str) and sumber.strip() != ""
    has_butir = isinstance(butir, str) and butir.strip() != ""

    if status is not None and status not in STATUS_RECORD_VALUES:
        out.append(("status_record", f"nilai '{status}' tidak ada dalam enum {sorted(STATUS_RECORD_VALUES)}"))

    if status == "DIGABUNG":
        if not has_digabung:
            out.append(("digabung_ke", "WAJIB diisi bila status_record=DIGABUNG"))
        elif not ID_PATTERN.match(digabung.strip()):
            out.append(("digabung_ke", "harus sesuai pola SARM-(DAERAH|KL)-XX-YYY"))
        elif digabung.strip() == own_id:
            out.append(("digabung_ke", "tidak boleh menunjuk record sendiri"))
    elif has_digabung:
        out.append(("digabung_ke", "hanya boleh diisi bila status_record=DIGABUNG"))

    if status == "FRAGMEN":
        if not has_fragmen:
            out.append(("fragmen_dari", "WAJIB diisi bila status_record=FRAGMEN"))
        elif not ID_PATTERN.match(fragmen.strip()):
            out.append(("fragmen_dari", "harus sesuai pola SARM-(DAERAH|KL)-XX-YYY"))
        elif fragmen.strip() == own_id:
            out.append(("fragmen_dari", "tidak boleh menunjuk record sendiri"))
    elif has_fragmen:
        out.append(("fragmen_dari", "hanya boleh diisi bila status_record=FRAGMEN"))

    if has_sumber and not ID_PATTERN.match(sumber.strip()):
        out.append(("pokok_masalah_sumber", "harus sesuai pola SARM-(DAERAH|KL)-XX-YYY"))
    if has_sumber and not (rec.get("pokok_masalah") and str(rec.get("pokok_masalah")).strip()):
        out.append(("pokok_masalah_sumber", "record sumber wajib memiliki pokok_masalah terisi"))
    if has_butir and len(butir.strip()) > 20:
        out.append(("catatan_butir", "maksimal 20 karakter"))
    return out


def _status_relation_messages(records):
    """Guard lintas-record: tujuan DIGABUNG/FRAGMEN harus ada dan bukan record non-aktif."""
    by_id = {r.get("id_usulan"): r for r in records}
    out = []
    for rec in records:
        status = rec.get("status_record")
        rid = rec.get("id_usulan", "?")
        if status == "DIGABUNG":
            target_id = str(rec.get("digabung_ke") or "").strip()
            target = by_id.get(target_id)
            if target is None:
                out.append((rid, f"digabung_ke '{target_id}' tidak ditemukan di berkas"))
                continue
            if target.get("status_record") in ("DIGABUNG", "FRAGMEN"):
                out.append((rid, f"digabung_ke '{target_id}' juga non-aktif (rantai tidak valid)"))
            sumber = str(target.get("pokok_masalah_sumber") or "").strip()
            if sumber and sumber != rid:
                out.append((rid, f"record tujuan '{target_id}' menunjuk sumber '{sumber}', bukan '{rid}'"))
        elif status == "FRAGMEN":
            target_id = str(rec.get("fragmen_dari") or "").strip()
            target = by_id.get(target_id)
            if target is None:
                out.append((rid, f"fragmen_dari '{target_id}' tidak ditemukan di berkas"))
            elif target.get("status_record") in ("DIGABUNG", "FRAGMEN"):
                out.append((rid, f"fragmen_dari '{target_id}' juga non-aktif (rantai tidak valid)"))
    return out

# Direktori kanonik berkas sumber ekstraksi (md) per kategori.
SOURCE_DIRS = {
    "KL": Path("/home/aseps/MCP/storage/reports/saran_masukan_kl_extracted"),
    "DAERAH": Path("/home/aseps/MCP/storage/reports/saran_masukan_daerah_extracted"),
}

# Penanda entitas bernomor pada kolom pertama tabel (mis. "1.", "2)", "**3.**").
_ROW_MARKER_RE = re.compile(r"^\*{0,2}(\d{1,3})[\.\)]\*{0,2}$")
# Tabel Lampiran sering memakai nomor polos ("| 1 |"), bukan "1."/"1)".
_BARE_ROW_MARKER_RE = re.compile(r"^\*{0,2}(\d{1,3})\*{0,2}$")
EXPECTED_ENTITIES_PATH = Path("/home/aseps/MCP/config/sarmak_expected_entities.json")

# Kata kunci header yang menandai tabel "matriks usulan" (bukan daftar tim/hadir).
# Hanya tabel relevan yang dihitung sebagai entitas (mencegah false positive daftar nama/jabatan).
_USULAN_HEADER_KEYWORDS = (
    "suburusan", "usulan", "rumusan", "semula", "menjadi", "masukan",
    "pasal", "substansi", "perubahan", "rekomendasi", "penguatan", "masalah",
)


def _norm_header(value: str) -> str:
    value = re.sub(r"<[^>]+>", "", value or "")
    return re.sub(r"[^a-z0-9]", "", value.lower())


def _table_is_usulan(header) -> bool:
    joined = " ".join(_norm_header(c) for c in header)
    return any(k in joined for k in _USULAN_HEADER_KEYWORDS)


def _table_is_lampiran_usulan(header) -> bool:
    """Tabel Lampiran: punya SUB URUSAN dan kolom pemerintah pusat/daerah."""
    joined = " ".join(_norm_header(c) for c in header)
    return ("suburusan" in joined
            and ("pemerintahpusat" in joined or "daerahprovinsi" in joined or "daerahkabupatenkota" in joined))


def _is_separator(line: str) -> bool:
    s = line.strip()
    return bool(s) and "-" in s and re.fullmatch(r"[\s\|:\-]+", s) is not None


def _split_row(line: str):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


# Nama kolom yang memuat label/judul entitas (Sub Urusan, Pasal, dst.).
_LABEL_COLUMN_KEYWORDS = ("suburusan", "pasal", "substansi", "materi", "judul", "bidang")


def _label_column_index(header):
    for idx, cell in enumerate(header):
        if idx == 0:
            continue
        if any(k in _norm_header(cell) for k in _LABEL_COLUMN_KEYWORDS):
            return idx
    return None


def _source_entity_labels(text: str):
    """Ambil (nomor, label) setiap entitas bernomor pada tabel matriks usulan.

    Hanya tabel yang memiliki kolom label (Sub Urusan/Pasal/Substansi/...) yang diperiksa,
    sehingga daftar tim/hadir dan tabel naratif tidak memicu temuan palsu.
    """
    labels, lines, i = [], text.splitlines(), 0
    while i < len(lines):
        if lines[i].lstrip().startswith("|") and i + 1 < len(lines) and _is_separator(lines[i + 1]):
            header = _split_row(lines[i])
            relevant = _table_is_usulan(header)
            lampiran_table = _table_is_lampiran_usulan(header)
            lcol = _label_column_index(header)
            i += 2
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                if not _is_separator(lines[i]):
                    cells = _split_row(lines[i])
                    if relevant and lcol is not None and cells and lcol < len(cells):
                        marker = cells[0].strip()
                        if _ROW_MARKER_RE.match(marker) or (lampiran_table and _BARE_ROW_MARKER_RE.match(marker)):
                            norm_label = _norm_header(cells[lcol])
                            if len(norm_label) >= 8:
                                labels.append((marker, cells[lcol].strip()))
                i += 1
        else:
            i += 1
    return labels


def _source_entity_labels_for(dokumen_sumber: str, source_dir: Path):
    if not dokumen_sumber:
        return None
    p = source_dir / dokumen_sumber
    if not p.exists():
        return None
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None
    return _source_entity_labels(text)


def _record_blob_norm(records) -> str:
    return _norm_header(json.dumps(records, ensure_ascii=False))


def _load_expected_entities():
    if not EXPECTED_ENTITIES_PATH.exists():
        return {}
    try:
        data = json.loads(EXPECTED_ENTITIES_PATH.read_text(encoding="utf-8"))
        return data.get("docs", {})
    except Exception:
        return {}


def find_entity_loss(records) -> dict:
    """Deteksi entitas sumber yang tidak terwakili di rekaman output.

    Returns:
        Dict {dokumen_sumber: [label_hilang, ...]}. Kosong berarti tidak ada kehilangan entitas.
    """
    by_doc = {}
    for rec in records:
        doc = rec.get("dokumen_sumber")
        if doc:
            by_doc.setdefault(doc, []).append(rec)
    expected = _load_expected_entities()
    result = {}
    for doc, recs in sorted(by_doc.items()):
        prefix = "DAERAH" if recs[0].get("id_usulan", "").startswith("SARM-DAERAH") else "KL"
        labels = _source_entity_labels_for(doc, SOURCE_DIRS[prefix]) or []
        cfg = expected.get(doc, {})
        required = cfg.get("required", [])
        if not labels and not required:
            continue
        blob = _record_blob_norm(recs)
        allow = {_norm_header(x) for x in cfg.get("allow_missing", [])}
        missing = [raw for _, raw in labels
                   if _norm_header(raw) not in blob and _norm_header(raw) not in allow]
        missing_norm = {_norm_header(x) for x in missing}
        for label in required:
            n = _norm_header(label)
            if n not in blob and n not in missing_norm:
                missing.append(label)
                missing_norm.add(n)
        if missing:
            result[doc] = missing
    return result


def _load_validator():
    """Bangun validator Draft-07 dari skema kanonik; None bila skema/perpustakaan tak tersedia."""
    if Draft7Validator is None or not SCHEMA_PATH.exists():
        return None
    try:
        schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        Draft7Validator.check_schema(schema)
    except Exception as exc:
        print(f"⚠️  Skema kanonik tidak dapat dimuat ({exc}).", file=sys.stderr)
        return None
    return Draft7Validator(schema)


def _schema_messages(validator, rec):
    """Daftar pasangan (lokasi, pesan) pelanggaran skema untuk satu record."""
    out = []
    for err in sorted(validator.iter_errors(rec), key=lambda e: (list(map(str, e.path)), e.message)):
        loc = "/".join(str(part) for part in err.path) or "<root>"
        out.append((loc, err.message))
    return out


def _legacy_messages(rec):
    """Pemeriksaan cadangan yang dipakai hanya bila skema kanonik tidak tersedia."""
    out = []
    usulan_id = rec.get("id_usulan", "")
    if not ID_PATTERN.match(usulan_id):
        out.append(("id_usulan", f"id_usulan '{usulan_id}' tidak sesuai pola SARM-(DAERAH|KL)-XX-YYY"))
    tipe = rec.get("tipe_perubahan", "")
    if tipe not in ALLOWED_TIPES:
        out.append(("tipe_perubahan", f"tipe_perubahan '{tipe}' tidak ada dalam enum resmi"))
    substantive = [rec.get("pokok_masalah"), rec.get("bunyi_rekomendasi_saran"), rec.get("usulan_norma_baru")]
    if not any(x and len(str(x).strip()) > 2 for x in substantive):
        out.append(("<root>", "Baris kosong/header terdeteksi! Ketiganya (pokok_masalah, bunyi_rekomendasi_saran, usulan_norma_baru) kosong."))
    return out


def validate_file(jsonl_path, entity_guard: bool = True, lenient: bool = False):
    p = Path(jsonl_path)
    if not p.exists():
        print(f"❌ File tidak ditemukan: {p}")
        return False

    validator = _load_validator()
    if validator is None:
        print("⚠️  Mode legacy: skema kanonik tidak tersedia (atau `jsonschema` absen) — "
              "hanya pola ID, enum tipe, dan konten substantif yang ditegakkan.", file=sys.stderr)

    errors = []
    warnings = []
    line_num = 0
    valid_count = 0
    records = []
    tally = Counter()

    with open(p, "r", encoding="utf-8") as f:
        for line in f:
            line_num += 1
            line = line.strip()
            if not line:
                continue

            try:
                rec = json.loads(line)
            except Exception as e:
                errors.append(f"Baris {line_num}: Format JSON rusak ({e})")
                tally["<json>"] += 1
                continue

            usulan_id = rec.get("id_usulan", "?")
            violations = _schema_messages(validator, rec) if validator is not None else _legacy_messages(rec)
            violations += _arah_pindah_messages(rec)
            violations += _status_record_messages(rec)
            for loc, msg in violations:
                errors.append(f"Baris {line_num} ({usulan_id}) [{loc}]: {msg}")
                tally[loc] += 1

            records.append(rec)
            valid_count += 1

    # 3b. Guard relasi status_record/DIGABUNG (lintas-record).
    for rid, msg in _status_relation_messages(records):
        errors.append(f"[{rid}] [status_record]: {msg}")
        tally["status_record"] += 1

    # 4. Entity Completeness Guard (Zero Entity Loss)
    #    Setiap entitas bernomor (label) pada matriks usulan sumber wajib hadir di rekaman output.
    if entity_guard:
        for doc, missing in find_entity_loss(records).items():
            ids = sorted(r.get("id_usulan", "?") for r in records if r.get("dokumen_sumber") == doc)
            msg = (f"[ZERO ENTITY LOSS] '{doc}': {len(missing)} entitas sumber tidak terwakili "
                   f"di rekaman output (rekaman: {ids}). Label hilang: {missing[:6]}")
            (warnings if lenient else errors).append(msg)

    if errors:
        print(f"\n❌ Ditemukan {len(errors)} kesalahan pada {p.name}:")
        for err in errors[:20]:
            print(f"  - {err}")
        if len(errors) > 20:
            print(f"  ... dan {len(errors) - 20} kesalahan lainnya.")
        if tally:
            rekap = ", ".join(f"{k}={v}" for k, v in tally.most_common())
            print(f"  📊 Rekap pelanggaran per field: {rekap}")
        return False

    if warnings:
        print(f"\n⚠️  {len(warnings)} peringatan pada {p.name}:")
        for w in warnings[:20]:
            print(f"  - {w}")

    extra = f" ({len(warnings)} peringatan)" if warnings else ""
    print(f"✅ {p.name}: Seluruh {valid_count} record LOLOS validasi skema kanonik{extra}!")
    return True


def main():
    ap = argparse.ArgumentParser(description="Validator skema + guard kelengkapan entitas atomisasi SARM.")
    ap.add_argument("jsonl", nargs="?",
                    default="/home/aseps/MCP/storage/processed/saran_masukan_atomik/json/batch_daerah_squad1.jsonl",
                    help="Berkas .jsonl hasil atomisasi.")
    ap.add_argument("--lenient", action="store_true",
                    help="Jadikan temuan Zero Entity Loss sebagai peringatan (tidak menggagalkan).")
    ap.add_argument("--no-entity-guard", action="store_true",
                    help="Matikan pemeriksaan kelengkapan entitas.")
    args = ap.parse_args()
    ok = validate_file(args.jsonl, entity_guard=not args.no_entity_guard, lenient=args.lenient)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
