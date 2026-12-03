#!/usr/bin/env python3
"""Kirim laporan WhatsApp melalui gateway Baileys, dengan dry-run sebagai bawaan.

Tanpa --send, skrip hanya memeriksa gateway dan menampilkan pratinjau. Pengiriman
hanya dilakukan bila pengguna meminta eksplisit. Pesan divalidasi lebih dahulu
(batas panjang, placeholder, elipsis, PDP); peringatan memblokir pengiriman
kecuali --allow-warnings disebut eksplisit.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import mimetypes
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(__file__).resolve().parents[4]
for _path in (str(HERE), str(ROOT), str(ROOT / "workspace/satria-bot/src")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

try:
    from scripts.load_env import load_env

    load_env(load_root_dotenv=True)
except Exception:  # noqa: BLE001
    pass

from build_whatsapp_report import check_message  # noqa: E402


def load_client_class():
    """Muat klien gateway secara lambat agar mode pratinjau tetap ringan."""
    try:
        from whatsapp_client import SatriaWhatsAppClient
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"Klien WhatsApp tidak dapat dimuat: {exc}") from exc
    return SatriaWhatsAppClient


def normalize(jid: str) -> str:
    value = jid.strip()
    if "@" in value:
        return value
    digits = re.sub(r"\D", "", value)
    if digits.startswith("0"):
        digits = "62" + digits[1:]
    elif digits.startswith("8"):
        digits = "62" + digits
    return f"{digits}@s.whatsapp.net"


def mask(jid: str) -> str:
    digits = re.sub(r"\D", "", jid)
    if len(digits) <= 7:
        return "…"
    return f"{digits[:4]}…{digits[-3:]}"


def read(path: str | None) -> str:
    return Path(path).read_text(encoding="utf-8").strip() if path else ""


HTML_SUFFIXES = frozenset({".html", ".htm"})
MAX_HTML_BYTES = 2 * 1024 * 1024
HTML_FORBIDDEN = ("<script src", "<iframe", "http://", "https://")


def inspect_html(document: Path) -> list[str]:
    """Guard lampiran HTML: tolak aset eksternal/iframe dan berkas kebesaran."""
    if document.stat().st_size > MAX_HTML_BYTES:
        return [f"LAMPIRAN: HTML melebihi {MAX_HTML_BYTES // (1024 * 1024)} MB"]
    teks = document.read_text(encoding="utf-8", errors="ignore").lower()
    return [
        f"LAMPIRAN: HTML memuat '{penanda}' (aset eksternal/iframe dilarang)"
        for penanda in HTML_FORBIDDEN
        if penanda in teks
    ]


def validate_outgoing(
    text: str,
    document: Path | None,
    allow_warnings: bool = False,
    allow_html: bool = False,
) -> tuple[list[str], list[str], bool]:
    """Validasi pesan sebelum dikirim.

    Mengembalikan (errors, warnings, blocked). `blocked` bernilai True bila ada
    peringatan dan pengguna belum menyetujui lewat `allow_warnings`.
    """
    suffix = document.suffix.lower() if document else ""
    lampiran_nama = None if (suffix in HTML_SUFFIXES and allow_html) else (
        document.name if document else None
    )
    errors, warnings = check_message(text, lampiran_nama)
    if document is not None:
        if suffix in HTML_SUFFIXES:
            if not allow_html:
                errors.append(f"LAMPIRAN: HTML memerlukan --allow-html ({document.name})")
            else:
                errors.extend(inspect_html(document))
        elif suffix != ".pdf":
            errors.append(
                "LAMPIRAN: hanya PDF (atau HTML dengan --allow-html) "
                f"yang boleh dikirim ({document.name})"
            )
        if not text.strip():
            errors.append("PESAN: caption pengantar wajib diisi bila melampirkan dokumen")
    return errors, warnings, bool(warnings) and not allow_warnings


async def run(args) -> int:
    text = read(args.text_file)
    caption = read(args.caption_file) or text
    document = Path(args.document).expanduser() if args.document else None

    if not text and not caption and not document:
        print("❌ Tidak ada teks atau dokumen untuk dikirim.", file=sys.stderr)
        return 1
    if document and not document.is_file():
        print(f"❌ Dokumen tidak ditemukan: {document}", file=sys.stderr)
        return 1

    errors, warnings, blocked = validate_outgoing(
        caption, document, args.allow_warnings, args.allow_html
    )
    request_id = args.request_id or f"laporan_{int(time.time() * 1000)}"
    target = normalize(args.to)

    print(f"Penerima: {mask(target)}")
    if document:
        print(f"Lampiran: {document.name} ({document.stat().st_size} bita)")
    if caption:
        print(f"Pesan: {len(caption)} karakter")
        print("--- pratinjau ---")
        print(caption if len(caption) <= 400 else caption[:400] + "…")
    for warning in warnings:
        print(f"⚠️  {warning}")
    for error in errors:
        print(f"❌ {error}")
    if errors:
        print("\n❌ Pesan tidak valid; perbaiki sebelum dikirim.", file=sys.stderr)
        return 1
    if args.send and blocked:
        print(
            "❌ Pengiriman dibatalkan: masih ada peringatan. Tinjau pesan, lalu "
            "tambahkan --allow-warnings bila memang disetujui.",
            file=sys.stderr,
        )
        return 1

    try:
        client = load_client_class()()
    except RuntimeError as exc:
        print(f"⚠️  {exc}")
        if args.send:
            print("❌ Pengiriman dibatalkan: klien gateway tidak tersedia.", file=sys.stderr)
            return 1
        print("ℹ️  Dry-run tanpa klien gateway.")
        return 0

    health = await client.check_gateway_health()
    print(f"Gateway: {health.get('status')}")
    if not health.get("reachable"):
        print("⚠️  Gateway belum aktif; pratinjau tetap dapat diperiksa.")

    if not args.send:
        print("\nℹ️  Dry-run. Tambahkan --send untuk mengirim.")
        await client.close()
        return 0

    if not health.get("reachable"):
        await client.close()
        print("❌ Gateway tidak aktif; pengiriman dibatalkan.", file=sys.stderr)
        return 1

    mimetype = mimetypes.guess_type(document.name)[0] if document else None
    if document:
        result = await client.send_document(
            user_id=target,
            document_path=document,
            caption=caption,
            document_name=document.name,
            mimetype=mimetype,
            request_id=request_id,
        )
    else:
        result = await client.send_message(
            user_id=target,
            message=text or caption,
            request_id=request_id,
            message_type=args.message_type,
        )

    await client.close()
    ok = bool(result.get("success"))
    if args.json:
        print(json.dumps({**result, "to": mask(target)}, ensure_ascii=False, indent=2))
    else:
        print(("✅ Terkirim" if ok else "❌ Gagal") + f" | request_id={request_id}")
        if ok:
            data = result.get("data") or {}
            message_id = data.get("message_id") or data.get("id")
            if message_id:
                print(f"message_id: {message_id}")
        else:
            print(f"error: {result.get('error')}")
    return 0 if ok else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--to", required=True, help="JID atau nomor WhatsApp tujuan")
    ap.add_argument("--text-file", help="Berkas teks pesan")
    ap.add_argument("--document", help="Berkas PDF yang dilampirkan")
    ap.add_argument("--caption-file", help="Berkas teks caption (opsional)")
    ap.add_argument("--request-id", help="ID idempoten pengiriman")
    ap.add_argument("--message-type", default="notification",
                    choices=["service", "notification", "otp", "poll"])
    ap.add_argument("--send", action="store_true", help="Benar-benar mengirim")
    ap.add_argument(
        "--allow-warnings",
        action="store_true",
        help="Izinkan pengiriman meski ada peringatan pesan (tinjau pratinjau lebih dahulu)",
    )
    ap.add_argument(
        "--allow-html",
        action="store_true",
        help="Izinkan lampiran HTML (self-contained) setelah guard aset eksternal",
    )
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    return asyncio.run(run(args))


if __name__ == "__main__":
    raise SystemExit(main())
