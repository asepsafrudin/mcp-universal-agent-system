#!/usr/bin/env python3
"""
Verifikasi integritas seed data regulasi Satria SEBELUM di-ingest ke knowledge base.

Pemeriksaan:
  1. Konflik nomor: satu (jenis, nomor, tahun) dipakai untuk judul berbeda
     → mustahil untuk peraturan resmi (nomor unik per tahun per jenis).
  2. Korroborasi: apakah (jenis, nomor, tahun) ditemukan di knowledge_documents
     yang sudah ada (namespace regulasi resmi).

Output: storage/admin_data/satria_seed/verification_report.json
Pakai : .venv/bin/python workspace/satria-bot/scripts/verify_seed_data.py
"""
import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

import psycopg2

SEED = Path("/home/aseps/MCP/storage/admin_data/satria_seed/regulasi_operasional_raw.json")
REPORT = SEED.parent / "verification_report.json"
REF_NAMESPACES = ("legal_regulations", "evaluasi_regulasi", "arsip_regulasi", "shared_legal", "docs_rag")
TYPE_WORDS = {
    "Permendagri": "Menteri Dalam Negeri",
    "Permenkeu": "Menteri Keuangan",
    "Permenpan RB": "Menteri Pendayagunaan Aparatur Negara",
    "PP": "Peraturan Pemerintah",
    "UU": "Undang-Undang",
}
CITE_RE = re.compile(r"(Permendagri|Permenkeu|Permenpan RB|PP|UU)\s+(\d+)/(\d{4})")


def citations(number_field: str):
    return [(t, int(n), int(y)) for t, n, y in CITE_RE.findall(number_field)]


def main() -> int:
    records = json.loads(SEED.read_text())
    dsn = os.getenv("DATABASE_URL")
    if not dsn:
        sys.exit("DATABASE_URL tidak diset (source config/env/.env.core).")

    # 1) konflik nomor
    by_cite = defaultdict(set)
    for r in records:
        for c in citations(r["number"]):
            by_cite[c].add(r["title"].strip())
    conflicts = {f"{t} {n}/{y}": sorted(ts) for (t, n, y), ts in by_cite.items() if len(ts) > 1}

    # 2) korroborasi DB (read-only)
    conn = psycopg2.connect(dsn)
    conn.set_session(readonly=True)
    cur = conn.cursor()
    results = []
    for r in records:
        cites = citations(r["number"])
        evidence = []
        for t, n, y in cites:
            pattern = rf"{TYPE_WORDS[t]}.{{0,40}}Nomor {n} Tahun {y}\M"
            cur.execute(
                """SELECT namespace, left(regexp_replace(content, '\\s+', ' ', 'g'), 160)
                     FROM knowledge_documents
                    WHERE namespace = ANY(%s) AND content ~* %s
                    LIMIT 1""",
                (list(REF_NAMESPACES), pattern),
            )
            row = cur.fetchone()
            evidence.append({"cite": f"{t} {n}/{y}", "found": bool(row),
                             "namespace": row[0] if row else None,
                             "snippet": row[1] if row else None})
        in_conflict = any(f"{t} {n}/{y}" in conflicts for t, n, y in cites)
        corroborated = bool(evidence) and all(e["found"] for e in evidence)
        status = "CONFLICT" if in_conflict else ("CORROBORATED" if corroborated else "UNVERIFIED")
        results.append({"id": r["id"], "number": r["number"], "title": r["title"],
                        "status": status, "evidence": evidence})
    conn.close()

    summary = defaultdict(int)
    for x in results:
        summary[x["status"]] += 1
    REPORT.write_text(json.dumps({"summary": summary, "conflicts": conflicts, "records": results},
                                 ensure_ascii=False, indent=2))
    print("Ringkasan:", dict(summary))
    print(f"Konflik nomor: {len(conflicts)} sitasi")
    for k, v in conflicts.items():
        print(f"  - {k}: {len(v)} judul berbeda")
    print("Laporan:", REPORT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
