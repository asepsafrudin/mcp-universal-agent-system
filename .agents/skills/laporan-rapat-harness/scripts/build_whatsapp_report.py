#!/usr/bin/env python3
"""Susun laporan WhatsApp formal dari spesifikasi JSON dan periksa batasnya."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

MAX_HARD = 4096
MAX_IDEAL = 1200
MAX_BUTIR = 5
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF]")
NIP = re.compile(r"\bNIP\s*\d")
PHONE = re.compile(r"\b0?8\d{8,}\b")


class SpecError(ValueError):
    pass


def validate_spec(spec: dict) -> None:
    for key in ("judul", "butir", "penutup", "penandatangan"):
        if not str(spec.get(key, "")).strip():
            raise SpecError(f"field wajib kosong: {key}")
    if not isinstance(spec["butir"], list) or not spec["butir"]:
        raise SpecError("butir harus berupa daftar tidak kosong")
    if any(not str(b).strip() for b in spec["butir"]):
        raise SpecError("butir tidak boleh kosong")


def compose(spec: dict) -> str:
    parts = []
    if spec.get("sapaan"):
        parts.append(str(spec["sapaan"]).strip())
    parts.append(f"*{str(spec['judul']).strip()}*")
    if spec.get("konteks"):
        parts.append(str(spec["konteks"]).strip())
    butir = "\n".join(f"{i}. {str(b).strip()}" for i, b in enumerate(spec["butir"], 1))
    parts.append("Pokok hasil:\n" + butir)
    for key in ("catatan", "rekomendasi", "penutup"):
        if spec.get(key):
            parts.append(str(spec[key]).strip())
    parts.append(str(spec["penandatangan"]).strip())
    if spec.get("lampiran"):
        parts.append(f"_Lampiran: {str(spec['lampiran']).strip()}_")
    return "\n\n".join(parts)


def check_message(
    text: str,
    lampiran: str | None = None,
    butir_count: int | None = None,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    n = len(text)
    if butir_count is not None and butir_count > MAX_BUTIR:
        warnings.append(f"BUTIR: {butir_count} butir (ideal 3–{MAX_BUTIR})")
    if n > MAX_HARD:
        errors.append(f"PANJANG: {n} karakter (batas {MAX_HARD})")
    elif n > MAX_IDEAL:
        warnings.append(f"PANJANG: {n} karakter (ideal ≤ {MAX_IDEAL})")
    if "..." in text:
        errors.append("ELIPSIS: gunakan '…' (U+2026), bukan '...'")
    for token in ("TODO", "TBD", "XXX", "Lorem ipsum"):
        if token in text:
            errors.append(f"PLACEHOLDER: {token}")
    if EMOJI.search(text):
        warnings.append("EMOJI: pesan formal sebaiknya tanpa emoji")
    if NIP.search(text):
        warnings.append("PDP: NIP tidak boleh dikirim melalui WhatsApp")
    if PHONE.search(text):
        warnings.append("PDP: nomor telepon tidak boleh dikirim melalui WhatsApp")
    if lampiran and not lampiran.lower().endswith(".pdf"):
        warnings.append("LAMPIRAN: kirim hasil kerja dalam format PDF")
    return errors, warnings


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    try:
        spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
        validate_spec(spec)
        text = compose(spec)
    except (SpecError, json.JSONDecodeError) as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1

    errors, warnings = check_message(text, spec.get("lampiran"), len(spec["butir"]))
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps({"chars": len(text), "errors": errors,
                          "warnings": warnings, "text": text},
                         ensure_ascii=False, indent=2))
    else:
        print(text)
        print(f"\n--- {len(text)} karakter ---")
        for e in errors:
            print(f"❌ {e}")
        for w in warnings:
            print(f"⚠️  {w}")
        if not errors:
            print("✅ Pesan valid.")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
