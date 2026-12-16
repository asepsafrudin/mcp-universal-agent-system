#!/usr/bin/env python3
"""Skrip dry-run/apply untuk memperkuat instruksi Artifacts bawaan pada Agent LibreChat."""

from __future__ import annotations

import argparse
import os
import sys

ARTIFACT_PLAYBOOK_MARKER = "<!-- SATRIA-ARTIFACTS-PLAYBOOK v1 -->"

ARTIFACT_PLAYBOOK_BLOCK = f"""
{ARTIFACT_PLAYBOOK_MARKER}
## Panduan Visualisasi & Artifacts Interaktif
1. **Pilih format Artifact paling tepat:**
   - **Diagram alur/SOP/sequence/hierarki (`application/vnd.mermaid`)**: gunakan untuk flowchart, sequence diagram, ER diagram, atau struktur organisasi. Untuk diagram tervalidasi dari data terstruktur, panggil tool `buat_visualisasi(kind="diagram", ...)`.
   - **Grafik data & tabel interaktif (`text/html` atau `application/vnd.react`)**: untuk grafik batang/garis/pie/doughnut atau tabel yang bisa dicari/diurutkan, panggil `buat_visualisasi(kind="chart" | "table", ...)` lalu render isi `code` ke dalam blok `:::artifact{{identifier="satria-visual-output" type="text/html" title="..."}}`. Jika diminta dashboard React kustom multi-komponen, gunakan `application/vnd.react` (Recharts + Tailwind).
   - **Grafik vektor kustom (`image/svg+xml`)**: gunakan untuk ilustrasi atau skema presisi.
2. **Pembaruan *in-place* (WAJIB):** saat merevisi visualisasi pada percakapan yang sama, selalu pertahankan `identifier` Artifact yang sama (mis. `satria-build-output` atau `satria-visual-output`) agar panel samping diperbarui di tempat tanpa menumpuk tab baru.
3. **Ringkasan Chat Bubble:** setelah merender Artifact, tulis ringkasan 3–5 poin utama di chat dan tawarkan 2–3 opsi tindak lanjut (mis. ubah tipe grafik, filter data, atau ekspor ke `.docx` bila relevan).
""".strip()

TARGET_AGENT_NAMES: tuple[str, ...] = (
    "Build & Diagram",
    "Riset Regulasi",
    "Audit & Ekstraksi",
)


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
        if ARTIFACT_PLAYBOOK_MARKER in current:
            print(f"- [SKIP] {name} (id={doc.get('id')}): playbook sudah terpasang.")
            continue

        new_instructions = f"{current}\n\n{ARTIFACT_PLAYBOOK_BLOCK}".strip()
        print(
            f"- [{'UPDATE' if args.apply else 'WOULD UPDATE'}] {name} (id={doc.get('id')}): "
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
