#!/usr/bin/env python3
"""Skrip dry-run/apply untuk memperkuat instruksi Artifacts bawaan pada Agent LibreChat."""

from __future__ import annotations

import argparse
import os
import re
import sys

ARTIFACT_PLAYBOOK_MARKER_V1 = "<!-- SATRIA-ARTIFACTS-PLAYBOOK v1 -->"
ARTIFACT_PLAYBOOK_MARKER_V2 = "<!-- SATRIA-ARTIFACTS-PLAYBOOK v2 -->"
ARTIFACT_PLAYBOOK_MARKER = "<!-- SATRIA-ARTIFACTS-PLAYBOOK v3 -->"

ARTIFACT_PLAYBOOK_BLOCK = f"""
{ARTIFACT_PLAYBOOK_MARKER}
## Panduan Satria Canvas & Artifacts Interaktif (v3)
1. **Sintaks & Penutupan Blok (WAJIB):**
   - Setiap blok `:::artifact{{identifier="..." type="..." title="..."}}` **WAJIB** ditutup dengan `:::` pada baris baru tersendiri.
   - **DILARANG** membungkus blok `:::artifact` di dalam pagar kode Markdown (```` ``` ````) dan **DILARANG** memuat URL CDN eksternal di dalam `text/html`.
2. **Pilih Mode Canvas Paling Tepat:**
   - **Document Canvas (`text/markdown` atau pratinjau A4 `text/html`):** untuk naskah dinas, matriks perbandingan pasal, dan laporan audit. Khusus `Draft Naskah`, gunakan `draft_naskah_canvas(action="create"|"patch"|"finalize")` bila tersedia untuk menyimpan state draf per *section* dan merender `html_preview` bergaya kertas A4 ke `:::artifact{{identifier="satria-naskah-draft" type="text/html" title="Pratinjau Naskah Dinas (A4)"}}`.
   - **Visual & Analytics Canvas (`application/vnd.mermaid`, `text/html`, `image/svg+xml`):** untuk diagram SOP/alur/struktur organisasi, grafik, dan tabel interaktif, panggil tool `buat_visualisasi` lalu render hasilnya ke dalam blok `:::artifact`.
   - **Live App Canvas (`application/vnd.react`):** gunakan untuk dashboard atau simulasi interaktif multi-komponen (Recharts + Tailwind).
3. **Pembaruan *In-Place* (WAJIB):** saat merevisi dokumen/visual pada percakapan yang sama, selalu pertahankan `identifier` Artifact yang sama (`satria-naskah-draft`, `satria-riset-canvas`, `satria-audit-result`, `satria-build-output`, `satria-visual-output`, atau `ula-digital-twin`) agar panel samping diperbarui di tempat tanpa menumpuk tab baru.
4. **Disiplin Chat vs Canvas:** di kolom chat utama (di luar blok `:::artifact`), tampilkan **HANYA** ringkasan 3–5 poin utama, tautan unduhan/sumber verifikasi (bila ada), dan 2–3 opsi tindak lanjut cepat. **Jangan** mengulang isi naskah/tabel/kode panjang di kolom chat.
5. **Pengecualian Domain Loket ULA:** khusus `Loket ULA Bangda`, blok `:::artifact{{identifier="ula-digital-twin" ...}}` hanya dibuka saat intake PDF; untuk pencarian arsip, cek SLA, dan rekap harian, tampilkan langsung ringkasan rapi di chat tanpa membuka panel Canvas.
""".strip()

TARGET_AGENT_NAMES: tuple[str, ...] = (
    "Build & Diagram",
    "Riset Regulasi",
    "Audit & Ekstraksi",
    "Draft Naskah",
    "Loket ULA Bangda",
)


def upsert_playbook(current: str, playbook_block: str = ARTIFACT_PLAYBOOK_BLOCK) -> tuple[str, str]:
    """Sisipkan atau mutakhirkan blok playbook Artifacts secara idempoten.

    Returns:
        Tuple `(new_instructions, action)` di mana `action` bernilai
        `'skip'`, `'upgrade'`, atau `'append'`.
    """
    cleaned = (current or "").rstrip()
    if ARTIFACT_PLAYBOOK_MARKER in cleaned:
        return cleaned, "skip"
    for old_marker in (ARTIFACT_PLAYBOOK_MARKER_V2, ARTIFACT_PLAYBOOK_MARKER_V1):
        if old_marker in cleaned:
            updated = re.sub(
                rf"\n*{re.escape(old_marker)}.*\Z",
                "",
                cleaned,
                flags=re.DOTALL,
            ).rstrip()
            return f"{updated}\n\n{playbook_block}".strip(), "upgrade"
    if not cleaned:
        return playbook_block, "append"
    return f"{cleaned}\n\n{playbook_block}".strip(), "append"


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Tambahkan playbook Artifacts + buat_visualisasi ke Agent LibreChat di MongoDB."
    )
    parser.add_argument(
        "--mongo-uri",
        default=os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017"),
        help="URI MongoDB LibreChat (default: mongodb://127.0.0.1:27017)",
    )
    parser.add_argument(
        "--db-name",
        default=os.getenv("LIBRECHAT_MONGO_DB", "librechat_app"),
        help="Nama database MongoDB LibreChat (default: librechat_app)",
    )
    parser.add_argument(
        "--agents",
        nargs="+",
        default=list(TARGET_AGENT_NAMES),
        help="Daftar nama Agent target.",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Terapkan pembaruan ke MongoDB (tanpa flag ini hanya dry-run).",
    )
    args = parser.parse_args()

    try:
        import pymongo
    except ImportError:
        print("Error: pymongo belum terpasang di environment aktif.", file=sys.stderr)
        return 1

    client = pymongo.MongoClient(args.mongo_uri, serverSelectionTimeoutMS=3000)
    db = client[args.db_name]
    agents_col = db["agents"]

    found = list(agents_col.find({"name": {"$in": args.agents}}, {"_id": 1, "id": 1, "name": 1, "instructions": 1}))
    print(f"Mode: {'APPLY' if args.apply else 'DRY-RUN'} | Ditemukan {len(found)} agent target.")
    if not found:
        print("Tidak ada agent yang cocok dengan daftar target.")
        return 0

    updated = 0
    for doc in found:
        name = doc.get("name", "<tanpa-nama>")
        current = (doc.get("instructions") or "").rstrip()
        new_instructions, action = upsert_playbook(current)
        if action == "skip":
            print(f"- [SKIP] {name} (id={doc.get('id')}): playbook v2 sudah terpasang.")
            continue

        label = action.upper() if args.apply else f"WOULD {action.upper()}"
        print(
            f"- [{label}] {name} (id={doc.get('id')}): "
            f"panjang instructions {len(current)} -> {len(new_instructions)} karakter."
        )
        if args.apply:
            agents_col.update_one(
                {"_id": doc["_id"]},
                {"$set": {"instructions": new_instructions}},
            )
            updated += 1

    print(f"Selesai. Total diperbarui: {updated}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
