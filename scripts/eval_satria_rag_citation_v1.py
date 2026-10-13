"""Golden-set eval TASK-158 (158-D): recall RAG + citation rate sebelum/sesudah.

Menjalankan 20 query hukum terhadap:
  1. _retrieve_rag_legal_knowledge (namespace 10, live DB+Ollama bila tersedia)
  2. validate_rag_citation pada konteks RAG yang dikembalikan

Output: ringkasan recall (konteks non-kosong) & citation rate.
Jalankan: .venv/bin/python scripts/eval_satria_rag_citation_v1.py
"""

import os
import sys
from pathlib import Path

CORE_ROOT = Path(__file__).resolve().parent.parent / "core" / "mcp-unified"
sys.path.insert(0, str(CORE_ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # untuk scripts.load_env

from scripts.load_env import load_env  # noqa: E402
load_env()

from integrations.whatsapp.legal_madya_handler import (  # noqa: E402
    _retrieve_rag_legal_knowledge,
    validate_rag_citation,
)

GOLDEN_QUERIES = [
    # Regulasi (diharapkan: konteks + sitasi 📜)
    ("Apa isi UU 23/2014 tentang urusan konkuren?", True),
    ("Bagaimana Permendagri 86/2017 mengatur evaluasi RPJMD?", True),
    ("Apa ketentuan tata naskah dinas Permendagri 1/2023?", True),
    ("Jelaskan kode klasifikasi arsip Permendagri 83/2022", True),
    ("Apa putusan MK 137/2015 tentang pembatalan Perda?", True),
    ("Bagaimana pembagian urusan pemerintahan daerah?", True),
    ("Apa itu RTRW dan persetujuan substansi ATR/BPN?", True),
    ("Ketentuan keuangan desa menurut Permendagri 20/2018?", True),
    ("Apa SOTK Ditjen Bangda Permendagri 9/2025?", True),
    ("Bagaimana evaluasi Ranperda RPJMD provinsi?", True),
    # Korespondensi (arsip_2025 — diharapkan konteks bernomor surat)
    ("Surat dari Bupati Madiun tahun 2025?", True),
    ("Arsip surat Kalimantan Timur 2025?", True),
    # Kepegawaian (organisasi_bangda — diharapkan konteks personel)
    ("Siapa saja tim kerja Bangda 2026?", True),
    ("Struktur tim kerja Ditjen Bangda?", True),
    # Negatif / umum (diharapkan: abstain jujur ATAU tanpa klaim faktual)
    ("Halo, apa kabar?", False),
    ("Terima kasih atas bantuannya", False),
    ("Siapa presiden Indonesia pertama?", False),
    ("Bagaimana cuaca hari ini?", False),
    ("Tolong buatkan pantun pembuka rapat", False),
    ("Apa itu fotosintesis?", False),
]


def main() -> int:
    rows = []
    for query, expect_fact in GOLDEN_QUERIES:
        try:
            context = _retrieve_rag_legal_knowledge(query) or ""
        except Exception as e:  # DB/Ollama down -> catat sebagai miss
            context = f"__ERROR__ {e}"
        has_context = bool(context) and not context.startswith("__ERROR__")
        verdict = validate_rag_citation(context) if has_context else None
        rows.append({
            "query": query,
            "expect_fact": expect_fact,
            "has_context": has_context,
            "citation_ok": verdict["citation_ok"] if verdict else None,
        })

    total = len(rows)
    with_ctx = sum(1 for r in rows if r["has_context"])
    fact_q = [r for r in rows if r["expect_fact"]]
    recall = sum(1 for r in fact_q if r["has_context"]) / max(len(fact_q), 1)
    cited = [r for r in rows if r["has_context"]]
    citation_rate = sum(1 for r in cited if r["citation_ok"]) / max(len(cited), 1)

    print(f"TOTAL={total} WITH_CONTEXT={with_ctx} RECALL(factual)={recall:.2f} CITATION_OK={citation_rate:.2f}")
    print("-" * 100)
    for r in rows:
        flag = "CTX" if r["has_context"] else "---"
        cit = f"cit_ok={r['citation_ok']}" if r["citation_ok"] is not None else "cit=n/a"
        print(f"[{flag}] [{cit}] {r['query'][:80]}")

    out_dir = Path(__file__).resolve().parent.parent / "storage" / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    import json
    out_path = out_dir / "eval_satria_rag_citation_v1.json"
    out_path.write_text(json.dumps({
        "total": total, "with_context": with_ctx,
        "recall_factual": round(recall, 3), "citation_ok_rate": round(citation_rate, 3),
        "rows": rows,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
