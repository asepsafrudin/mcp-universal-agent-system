#!/usr/bin/env python3
"""Harness ekstraksi: menjalankan universal-document-extractor atas 17 bahan paparan.

Menghasilkan storage/extracted/<slug>.md dan _meta/<slug>.meta.json, serta
manifests/sumber.json. Tidak menulis apa pun ke direktori sumber.
"""

from __future__ import annotations

import argparse
import sys
import time
import traceback
from pathlib import Path

import yaml

import common

if str(common.ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(common.ENGINE_DIR))

from format_adapters.pdf_vector_adapter import PDFVectorAdapter  # noqa: E402
from forensic_quality_gate import ForensicQualityGate  # noqa: E402
from universal_extractor_engine import UniversalDocumentExtractor  # noqa: E402

VECTOR_MIN_CHARS_PER_PAGE = 200


def source_fingerprint(path: Path) -> dict:
    stat = path.stat()
    pages = common.pdf_page_count(path) if path.suffix.lower() == ".pdf" else 0
    return {
        "path": str(path),
        "real_path": str(path.resolve()),
        "sha256": common.sha256_file(path),
        "bytes": stat.st_size,
        "mtime": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(stat.st_mtime)),
        "pages": pages,
    }


def baseline_density(path: Path) -> dict:
    pages = common.baseline_pages(path)
    total_pages = len(pages) or common.pdf_page_count(path)
    chars = common.nonspace_len("\n".join(pages))
    return {
        "pages": total_pages,
        "chars_nonspace": chars,
        "chars_per_page": round(chars / total_pages, 1) if total_pages else 0.0,
    }


def build_override_document(path: Path, seed: dict) -> tuple[str, dict, dict]:
    """Ekstraksi ulang dengan adapter vektor ketika triage engine salah menandai pindaian."""
    with PDFVectorAdapter(str(path)) as adapter:
        raw = adapter.extract_with_styles()

    frontmatter = {
        "standar_ekstraksi": "Universal Document Extractor v1.0",
        "arketipe_dokumen": seed["archetype"]["name"],
        "kode_arketipe": seed["archetype"]["archetype"],
        "asal_instansi": "Tidak Disebutkan",
        "nomor_dokumen": "Tidak Disebutkan",
        "tanggal_dokumen": "Tidak Disebutkan",
        "perihal": path.stem,
        "format_sumber": "PDF Vektor Digital Murni",
        "total_halaman": raw.get("total_pages", 0),
        "jumlah_tabel": raw.get("table_count", 0),
        "memuat_teks_merah_norma_baru": raw.get("has_red_text", False),
        "is_scanned_raster": False,
        "adapter_override": "pdf_vector (triage engine menandai pindaian)",
    }
    draft = f"---\n{yaml.dump(frontmatter, sort_keys=False, allow_unicode=True).strip()}\n---\n\n{raw.get('markdown_content', '')}\n"
    audit = ForensicQualityGate.audit_markdown_content(draft)
    frontmatter["quality_gate_status"] = "PASSED" if audit["is_pass"] else "REMEDIATION_NEEDED"
    frontmatter["quality_score"] = f"{audit['quality_score']}%"
    final = f"---\n{yaml.dump(frontmatter, sort_keys=False, allow_unicode=True).strip()}\n---\n\n{raw.get('markdown_content', '')}\n"
    return final, audit, raw


def extract_one(path: Path, slug: str, force: bool) -> dict:
    md_path = common.EXTRACT_DIR / f"{slug}.md"
    meta_path = common.META_DIR / f"{slug}.meta.json"

    if md_path.exists() and meta_path.exists() and not force:
        existing = common.read_json(meta_path)
        existing["skipped"] = True
        return existing

    started = time.time()
    meta: dict = {
        "slug": slug,
        "file": path.name,
        "ext": path.suffix.lower(),
        "source": source_fingerprint(path),
        "baseline": baseline_density(path),
        "engine": {},
        "override": {"applied": False},
        "error": None,
    }

    conv_pdf = common.PROJECT / "storage" / "conv" / f"{path.stem}.pdf"
    converted = path.suffix.lower() == ".pptx" and conv_pdf.exists()
    extract_input = conv_pdf if converted else path

    try:
        result = UniversalDocumentExtractor(str(extract_input)).extract_document(
            perihal=path.stem,
            relasi_berkas=f"PPTX asli: {path.name}" if converted else None,
        )
        markdown = result["markdown_content"]
        gate = result["quality_gate"]
        if converted:
            conv_meta_path = common.PROJECT / "storage" / "conv" / "_meta" / f"{path.stem}.json"
            conv_meta = common.read_json(conv_meta_path) if conv_meta_path.exists() else {}
            meta["converted"] = {
                "pdf": str(conv_pdf),
                "pdf_sha256": common.sha256_file(conv_pdf),
                "soffice_version": conv_meta.get("soffice_version"),
                "token_coverage": (conv_meta.get("consistency") or {}).get("coverage"),
            }

        if result["is_scanned"] and meta["baseline"]["chars_per_page"] >= VECTOR_MIN_CHARS_PER_PAGE:
            markdown, gate, raw = build_override_document(path, result)
            meta["override"] = {
                "applied": True,
                "reason": (
                    "Engine menandai dokumen pindaian, tetapi layer teks tersedia "
                    f"({meta['baseline']['chars_per_page']} char/halaman)."
                ),
                "engine_format_sebelum": result["format"],
                "engine_gate_sebelum": {
                    "is_pass": result["quality_gate"]["is_pass"],
                    "quality_score": result["quality_gate"]["quality_score"],
                },
                "table_count_setelah": raw.get("table_count", 0),
            }
            meta["engine"] = {
                "format": "PDF Vektor Digital Murni",
                "archetype": result["archetype"],
                "total_pages": raw.get("total_pages", result["total_pages"]),
                "table_count": raw.get("table_count", 0),
                "has_red_text": raw.get("has_red_text", False),
                "is_scanned": False,
                "char_count": len(markdown),
                "gate": gate,
            }
        else:
            meta["engine"] = {
                "format": result["format"],
                "archetype": result["archetype"],
                "total_pages": result["total_pages"],
                "table_count": result["table_count"],
                "has_red_text": result["has_red_text"],
                "is_scanned": result["is_scanned"],
                "char_count": result["char_count"],
                "gate": gate,
            }

        if path.suffix.lower() == ".pptx":
            meta["images"] = getattr(common.pptx_slides, "last_image_count", 0)

        common.EXTRACT_DIR.mkdir(parents=True, exist_ok=True)
        md_path.write_text(markdown, encoding="utf-8")
        meta["output"] = {"md": str(md_path.relative_to(common.PROJECT)), "bytes": len(markdown.encode("utf-8"))}
        meta["skipped"] = False
    except Exception as exc:  # noqa: BLE001
        meta["error"] = {
            "type": type(exc).__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(limit=6),
        }

    meta["duration_s"] = round(time.time() - started, 2)
    common.write_json(meta_path, meta)
    return meta


def write_manifest(metas: list[dict], source_dir: Path) -> None:
    documents = []
    for meta in sorted(metas, key=lambda m: m["file"].lower()):
        engine = meta.get("engine") or {}
        documents.append(
            {
                "slug": meta["slug"],
                "file": meta["file"],
                "ext": meta["ext"],
                "sha256": meta["source"]["sha256"],
                "bytes": meta["source"]["bytes"],
                "pages": meta["source"]["pages"],
                "chars_per_page": meta["baseline"]["chars_per_page"],
                "format": engine.get("format"),
                "table_count": engine.get("table_count"),
                "gate_status": (engine.get("gate") or {}).get("status"),
                "gate_score": (engine.get("gate") or {}).get("quality_score"),
                "is_scanned": engine.get("is_scanned"),
                "adapter_override": meta["override"]["applied"],
                "error": bool(meta.get("error")),
            }
        )
    common.write_json(
        common.MANIFEST,
        {
            "project": "paparan-uu23-2026",
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "source_dir": str(source_dir),
            "real_source_dir": str(source_dir.resolve()),
            "count": len(documents),
            "documents": documents,
        },
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Ekstraksi bahan paparan UU 23/2014")
    parser.add_argument("--source-dir", default=str(common.source_dir()))
    parser.add_argument("--force", action="store_true", help="Ekstraksi ulang walau hasil sudah ada")
    parser.add_argument("--only", default=None, help="Substring nama berkas yang diproses")
    parser.add_argument("--clean", action="store_true", help="Hapus hasil lama sebelum jalan")
    args = parser.parse_args()

    source_dir = Path(args.source_dir)
    if not source_dir.is_dir():
        print(f"❌ Direktori sumber tidak ditemukan: {source_dir}")
        return 2

    if args.clean:
        for folder in (common.EXTRACT_DIR, common.META_DIR):
            if folder.is_dir():
                for item in folder.iterdir():
                    if item.is_file():
                        item.unlink()
        print("🧹 Hasil lama dibersihkan")

    files = common.discover_sources(source_dir)
    if args.only:
        files = [f for f in files if args.only.lower() in f.name.lower()]
    if not files:
        print("⚠️  Tidak ada berkas yang cocok")
        return 1

    slugs = common.unique_slugs(common.discover_sources(source_dir))
    print(f"📂 Sumber : {source_dir} ({source_dir.resolve()})")
    print(f"📄 Berkas : {len(files)}\n")

    metas: list[dict] = []
    for index, path in enumerate(files, start=1):
        slug = slugs[path.name]
        meta = extract_one(path, slug, args.force)
        metas.append(meta)
        engine = meta.get("engine") or {}
        gate = engine.get("gate") or {}
        status = "SKIP" if meta.get("skipped") else ("ERROR" if meta.get("error") else "OK")
        flag = " [override]" if meta["override"]["applied"] else ""
        print(
            f"[{index:02d}/{len(files)}] {status:5s} {slug}{flag}"
            f" | {engine.get('format', '-')}"
            f" | {engine.get('total_pages', '-')} hlm"
            f" | tabel {engine.get('table_count', '-')}"
            f" | gate {gate.get('quality_score', '-')}"
            f" | {meta.get('duration_s', 0)}s"
        )
        if meta.get("error"):
            print(f"        └─ {meta['error']['type']}: {meta['error']['message']}")

    all_metas = []
    for path in common.discover_sources(source_dir):
        slug = slugs[path.name]
        meta_path = common.META_DIR / f"{slug}.meta.json"
        if meta_path.exists():
            all_metas.append(common.read_json(meta_path))
    write_manifest(all_metas, source_dir)

    errors = sum(1 for m in all_metas if m.get("error"))
    print(f"\n✅ Selesai: {len(all_metas)} dokumen, {errors} error")
    print(f"   manifest: {common.MANIFEST.relative_to(common.PROJECT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
