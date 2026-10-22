#!/usr/bin/env python3
"""Publisher & validator kanal publik.

Sumber kebenaran = `public/manifest.json`. Skrip ini:
  1. Memvalidasi setiap `source` masih ada.
  2. Menyalin artefak ber-`publish_to` ke dalam `public/` (agar kanal publik self-contained).
  3. Merender `public/index.html` (registry) secara deterministik.
  4. Memindai artefak publik untuk indikasi data pribadi (PII) — peringatan, bukan kegagalan.

Idempoten: output deterministik (tanpa timestamp dinding), aman dijalankan berulang.
Jalankan: `python3 scripts/publish_public.py`
"""
import json
import os
import re
import shutil
import sys

WORKSPACE_DIR = os.environ.get("MCP_WORKSPACE_DIR", "/home/aseps/MCP")
PUBLIC_DIR = os.path.join(WORKSPACE_DIR, "public")
MANIFEST_PATH = os.path.join(PUBLIC_DIR, "manifest.json")
INDEX_PATH = os.path.join(PUBLIC_DIR, "index.html")

PII_PATTERNS = {
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "telepon_seluler": re.compile(r"(?:\+62|62|0)8[0-9]{7,12}"),
    "telepon_kantor": re.compile(r"\(\d{3,4}\)\s*\d{3,6}(?:[-\s]?\d{3,4})?(?!\d)"),
    "nik_16_digit": re.compile(r"\b[0-9]{16}\b"),
    "nip_berspasi": re.compile(r"\b\d{8}[\s.]?\d{6}[\s.]?\d[\s.]?\d{3}\b"),
}

INTERNAL_BLOCK_RE = re.compile(
    r"<!--\s*INTERNAL-ONLY-START\s*-->.*?<!--\s*INTERNAL-ONLY-END\s*-->\s*", re.S)


def copy_for_public(src, dst):
    """Salin artefak; untuk HTML buang blok internal (footer pipeline)."""
    if dst.lower().endswith((".html", ".htm")):
        with open(src, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()
        text = INTERNAL_BLOCK_RE.sub("", text)
        with open(dst, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        shutil.copyfile(src, dst)


def load_manifest():
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def publish_assets(manifest):
    """Salin artefak ber-publish_to ke public/. Kembalikan (ada, missing)."""
    present, missing = [], []
    for item in manifest["items"]:
        src = os.path.join(WORKSPACE_DIR, item["source"])
        if not os.path.exists(src):
            missing.append(item)
            continue
        if item.get("publish_to"):
            dst = os.path.join(PUBLIC_DIR, item["publish_to"])
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            copy_for_public(src, dst)
            item["_href"] = item["publish_to"]
        else:
            item["_href"] = os.path.relpath(src, PUBLIC_DIR)
        present.append(item)
    return present, missing


def scan_pii(items):
    findings = []
    for item in items:
        target = os.path.join(PUBLIC_DIR, item["_href"]) if item.get("publish_to") else os.path.join(WORKSPACE_DIR, item["source"])
        if not target.lower().endswith((".html", ".json", ".md", ".txt", ".csv")):
            continue
        try:
            with open(target, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
        except OSError:
            continue
        for label, pat in PII_PATTERNS.items():
            hits = pat.findall(text)
            if hits:
                findings.append((item["id"], label, len(hits)))
    return findings


def render_index(manifest, items):
    rows = []
    for it in items:
        tags = " ".join(f"<span class=\"tag\">{t}</span>" for t in it.get("tags", []))
        rows.append(
            f'        <tr>\n'
            f'          <td><a href="{it["_href"]}">{it["title"]}</a></td>\n'
            f'          <td>{it["type"]}</td>\n'
            f'          <td>{it["summary"]}</td>\n'
            f'          <td>{it.get("owner", "")}</td>\n'
            f'          <td>{tags}</td>\n'
            f'        </tr>'
        )
    body_rows = "\n".join(rows)
    return f"""<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Kanal Publik — Registry</title>
  <style>
    body {{ font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; max-width: 60rem; margin: 2rem auto; padding: 0 1rem; color: #1f2937; }}
    h1 {{ font-size: 1.5rem; }}
    table {{ border-collapse: collapse; width: 100%; margin-top: 1rem; }}
    th, td {{ text-align: left; padding: .5rem .6rem; border-bottom: 1px solid #e5e7eb; vertical-align: top; }}
    th {{ background: #f9fafb; }}
    .tag {{ display: inline-block; background: #eef2ff; color: #3730a3; border-radius: .25rem; padding: 0 .35rem; font-size: .75rem; margin: 0 .15rem .15rem 0; }}
    footer {{ margin-top: 2rem; color: #6b7280; font-size: .8rem; }}
  </style>
</head>
<body>
  <h1>Kanal Publik — Registry</h1>
  <p>Daftar resmi materi publik (keluar). Sumber kebenaran: <code>public/manifest.json</code> · versi {manifest.get("_version", "-")} · diperbarui {manifest.get("_updated", "-")}.</p>
  <table>
    <thead>
      <tr><th>Judul</th><th>Tipe</th><th>Ringkasan</th><th>Pemilik</th><th>Tag</th></tr>
    </thead>
    <tbody>
{body_rows}
    </tbody>
  </table>
  <footer>Dihasilkan otomatis oleh <code>scripts/publish_public.py</code>. Jangan sunting manual.</footer>
</body>
</html>
"""


def main():
    manifest = load_manifest()
    items, missing = publish_assets(manifest)

    with open(INDEX_PATH, "w", encoding="utf-8") as f:
        f.write(render_index(manifest, items))

    print(f"[publish] {len(items)} artefak publik terdaftar; index ditulis: {INDEX_PATH}")
    if missing:
        print("[publish] SUMBER HILANG:")
        for it in missing:
            print(f"  - {it['id']}: {it['source']}")

    findings = scan_pii(items)
    if findings:
        print("[publish] PERINGATAN potensi PII (tinjau sebelum publikasi):")
        for item_id, label, n in findings:
            print(f"  - {item_id}: {label} x{n}")
    else:
        print("[publish] PII scan bersih.")

    if missing:
        sys.exit(1)


if __name__ == "__main__":
    main()
